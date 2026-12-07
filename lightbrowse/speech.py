"""Memory-only multilingual ASR and voice-activity segmentation."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from collections import deque
from io import BytesIO
import math
from pathlib import Path
import unicodedata
import time
from typing import Callable, Iterable, Protocol
import wave

import numpy as np
import threading

try:
    # Keep this import visible to static application packagers such as Nuitka.
    from faster_whisper import WhisperModel
    WHISPER_IMPORT_ERROR = ""
except ImportError as exc:
    WhisperModel = None
    WHISPER_IMPORT_ERROR = str(exc)


class VAD(Protocol):
    def is_speech(self, frame: bytes, sample_rate: int) -> bool: ...


@dataclass(frozen=True)
class ASRResult:
    text: str
    language: str
    language_probability: float
    inference_seconds: float
    average_log_probability: float | None = None
    max_no_speech_probability: float | None = None
    # Current speech segment only. Kept out of repr/equality and never written
    # to disk; D1 Omni can compare the original waveform with the ASR transcript.
    audio_wav: bytes | None = field(default=None, repr=False, compare=False)
    # If independent Japanese recognizers disagree, the transcript remains
    # editable but must not dispatch automatically. Preserve the second
    # hypothesis only in memory so the decision model can compare it with audio.
    requires_review: bool = False
    alternative_transcript: str | None = field(default=None, repr=False, compare=False)


@dataclass(frozen=True)
class _WhisperTranscription:
    segments: Iterable
    info: object
    started_at: float

    def detected_result(self) -> ASRResult:
        return ASRResult(
            "",
            getattr(self.info, "language", ""),
            float(getattr(self.info, "language_probability", 0.0)),
            max(0.0, time.perf_counter() - self.started_at),
            None,
            None,
        )


def is_auto_submit_confident(result: ASRResult) -> bool:
    """Fail closed on empty, unsupported-language, or low-quality ASR before auto-run."""
    return not result.requires_review and not auto_submit_block_reasons(result)


def auto_submit_block_reasons(result: ASRResult) -> list[str]:
    """Explain a rejected automatic submission without exposing the transcript."""
    reasons = []
    if not result.text.strip():
        reasons.append("empty_transcript")
    if result.language not in {"ja", "en"}:
        reasons.append("language_not_supported")
    if not 0.5 <= result.language_probability <= 1.0:
        reasons.append("language_probability_outside_0.50_to_1.0")
    if result.average_log_probability is None or not -1.0 <= result.average_log_probability <= 0.0:
        reasons.append("average_log_probability_outside_-1.0_to_0.0_or_missing")
    if result.max_no_speech_probability is None or not 0.0 <= result.max_no_speech_probability < 0.6:
        reasons.append("max_no_speech_probability_outside_0.0_to_below_0.60_or_missing")
    return reasons


def resample_pcm(samples: np.ndarray, source_rate: int, target_rate: int) -> np.ndarray:
    """Resample mono float PCM in memory; live capture should request 16 kHz directly."""
    if source_rate <= 0 or target_rate <= 0:
        raise ValueError("sample rates must be positive")
    audio = np.asarray(samples, dtype=np.float32).reshape(-1)
    if source_rate == target_rate or audio.size == 0:
        return audio.copy()
    output_size = max(1, round(audio.size * target_rate / source_rate))
    source_positions = np.arange(audio.size, dtype=np.float64)
    target_positions = np.arange(output_size, dtype=np.float64) * source_rate / target_rate
    return np.interp(target_positions, source_positions, audio).astype(np.float32)


def pcm16_wav_bytes(samples: np.ndarray, sample_rate: int = 16000) -> bytes:
    """Encode one short mono segment as an in-memory WAV for local D1 Omni."""
    audio = np.asarray(samples, dtype=np.float32).reshape(-1)
    if sample_rate != 16000 or audio.size == 0 or audio.size > sample_rate * 15:
        raise ValueError("audio segment must be non-empty, mono, 16 kHz, and at most 15 seconds")
    pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2", copy=False).tobytes()
    buffer = BytesIO()
    with wave.open(buffer, "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(sample_rate)
        stream.writeframes(pcm)
    return buffer.getvalue()


def rms_input_level(samples: np.ndarray) -> float:
    """Return a transient normalized RMS level; callers must not retain samples."""
    audio = np.asarray(samples, dtype=np.float32).reshape(-1)
    if audio.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(audio))))


def normalize_speech_level(
    samples: np.ndarray, *, target_rms: float = 0.08, max_gain: float = 16.0,
    minimum_rms: float = 0.001,
) -> np.ndarray:
    """Raise quiet speech for local ASR without clipping or boosting near-silence indefinitely."""
    audio = np.asarray(samples, dtype=np.float32).reshape(-1)
    if target_rms <= 0 or max_gain < 1 or minimum_rms < 0:
        raise ValueError("speech normalization parameters must be positive")
    level = rms_input_level(audio)
    if audio.size == 0 or level < minimum_rms or level >= target_rms:
        return audio.copy()
    gain = min(max_gain, target_rms / level)
    return np.clip(audio * gain, -1.0, 1.0).astype(np.float32, copy=False)


class RmsPeakHold:
    """Hold only the highest recent numeric microphone level for a short UI window."""

    def __init__(self, hold_seconds: float = 2.0) -> None:
        if hold_seconds <= 0:
            raise ValueError("hold_seconds must be positive")
        self.hold_seconds = float(hold_seconds)
        self._peak = 0.0
        self._updated_at: float | None = None

    def update(self, level: float, *, now: float | None = None) -> float:
        timestamp = time.monotonic() if now is None else float(now)
        value = float(level)
        if not math.isfinite(value):
            value = 0.0
        value = min(1.0, max(0.0, value))
        if self._updated_at is None or value >= self._peak or timestamp - self._updated_at >= self.hold_seconds:
            self._peak = value
            self._updated_at = timestamp
        return self._peak

    def reset(self) -> None:
        self._peak = 0.0
        self._updated_at = None


def input_stream_config(sample_rate: int) -> dict[str, int]:
    """Use the device's native sample rate and request one 30 ms mono block."""
    if sample_rate <= 0:
        raise ValueError("input sample rate must be positive")
    return {
        "samplerate": int(sample_rate),
        "channels": 1,
        "blocksize": round(sample_rate * 30 / 1000),
    }


def input_frame_for_vad(samples: np.ndarray, sample_rate: int) -> np.ndarray:
    """Convert one 30 ms native-rate capture block to the 16 kHz VAD frame size."""
    frame = resample_pcm(samples, sample_rate, 16000)
    expected = 16000 * 30 // 1000
    if frame.size != expected:
        raise ValueError(f"capture block must resample to {expected} VAD samples")
    return frame


def available_input_devices() -> list[tuple[int, str]]:
    """Return input device IDs and readable names without opening a microphone."""
    try:
        import sounddevice as sd

        host_apis = sd.query_hostapis()
        devices = sd.query_devices()
    except Exception:
        return []
    result = []
    for index, device in enumerate(devices):
        if int(device.get("max_input_channels", 0)) < 1:
            continue
        host_api = int(device.get("hostapi", -1))
        api_name = host_apis[host_api]["name"] if 0 <= host_api < len(host_apis) else ""
        device_name = str(device.get("name", f"Input {index}"))
        suffix = f" — {api_name}" if api_name else ""
        result.append((index, f"{device_name}{suffix}"))
    return result


class LocalSpeechRecognizer:
    """Thin local faster-whisper adapter. Raw audio is passed in memory, never staged to disk."""

    def __init__(
        self,
        model=None,
        *,
        model_id: str = "Systran/faster-whisper-tiny",
        model_cache: str | Path = ".models/asr",
        cpu_threads: int = 4,
        local_files_only: bool = False,
        beam_size: int = 1,
    ) -> None:
        if beam_size < 1:
            raise ValueError("beam_size must be positive")
        self._model = model
        self.model_id = model_id
        self.model_cache = Path(model_cache)
        self.cpu_threads = cpu_threads
        self.local_files_only = local_files_only
        self.beam_size = beam_size
        self._model_lock = threading.Lock()

    def _load_model(self):
        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    if WhisperModel is None:
                        raise RuntimeError(
                            "Could not load the local faster-whisper ASR dependency: "
                            f"{WHISPER_IMPORT_ERROR or 'module unavailable'}"
                        )
                    self.model_cache.mkdir(parents=True, exist_ok=True)
                    self._model = WhisperModel(
                        self.model_id,
                        device="cpu",
                        compute_type="int8",
                        download_root=str(self.model_cache),
                        cpu_threads=self.cpu_threads,
                        local_files_only=self.local_files_only,
                    )
        return self._model

    def warm_up(self) -> None:
        """Load local weights before speech arrives; never opens or stores audio."""
        self._load_model()

    def begin_transcription(self, samples: np.ndarray, sample_rate: int) -> _WhisperTranscription | None:
        """Run feature/language detection and return lazy text decoding for routing.

        faster-whisper returns an iterator for segment generation. For Japanese,
        the language router can use this information and discard that iterator
        without decoding a transcript it will replace with the Japanese ASR.
        """
        audio = resample_pcm(samples, sample_rate, 16000)
        if audio.size == 0:
            return None
        started = time.perf_counter()
        segments, info = self._load_model().transcribe(
            audio,
            language=None,
            task="transcribe",
            vad_filter=False,
            condition_on_previous_text=False,
            beam_size=self.beam_size,
        )
        return _WhisperTranscription(segments, info, started)

    @staticmethod
    def finish_transcription(session: _WhisperTranscription) -> ASRResult:
        segment_list = list(session.segments)
        text = "".join(segment.text for segment in segment_list).strip()
        elapsed = time.perf_counter() - session.started_at
        log_probabilities = [
            float(segment.avg_logprob)
            for segment in segment_list
            if getattr(segment, "avg_logprob", None) is not None
        ]
        no_speech_probabilities = [
            float(segment.no_speech_prob)
            for segment in segment_list
            if getattr(segment, "no_speech_prob", None) is not None
        ]
        info = session.info
        return ASRResult(
            text,
            getattr(info, "language", ""),
            float(getattr(info, "language_probability", 0.0)),
            elapsed,
            (
                sum(log_probabilities) / len(log_probabilities)
                if log_probabilities
                else None
            ),
            max(no_speech_probabilities) if no_speech_probabilities else None,
        )

    def transcribe(self, samples: np.ndarray, sample_rate: int) -> ASRResult:
        session = self.begin_transcription(samples, sample_rate)
        if session is None:
            return ASRResult("", "", 0.0, 0.0, None, None)
        return self.finish_transcription(session)


class ReazonJapaneseSpeechRecognizer:
    """Japanese-only local recognizer backed by the pinned ReazonSpeech K2 model."""

    def __init__(self, model_dir: str | Path, *, num_threads: int = 4) -> None:
        if num_threads < 1:
            raise ValueError("num_threads must be positive")
        self.model_dir = Path(model_dir)
        self.num_threads = num_threads
        self._recognizer = None
        self._model_lock = threading.Lock()

    def _load_model(self):
        if self._recognizer is None:
            with self._model_lock:
                if self._recognizer is None:
                    try:
                        import sherpa_onnx
                    except ImportError as exc:
                        raise RuntimeError("The local Japanese ASR runtime sherpa-onnx is unavailable") from exc
                    self._recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
                        encoder=str(self.model_dir / "encoder-epoch-99-avg-1.int8.onnx"),
                        decoder=str(self.model_dir / "decoder-epoch-99-avg-1.int8.onnx"),
                        joiner=str(self.model_dir / "joiner-epoch-99-avg-1.int8.onnx"),
                        tokens=str(self.model_dir / "tokens.txt"),
                        num_threads=self.num_threads,
                        sample_rate=16000,
                        feature_dim=80,
                        provider="cpu",
                    )
        return self._recognizer

    def warm_up(self) -> None:
        self._load_model()

    def transcribe(self, samples: np.ndarray, sample_rate: int) -> ASRResult:
        import time

        audio = resample_pcm(samples, sample_rate, 16000)
        if audio.size == 0:
            return ASRResult("", "ja", 0.0, 0.0, None, None)
        started = time.perf_counter()
        recognizer = self._load_model()
        stream = recognizer.create_stream()
        stream.accept_waveform(16000, audio)
        recognizer.decode_stream(stream)
        decoded = stream.result
        log_probs = [float(value) for value in decoded.ys_log_probs]
        return ASRResult(
            decoded.text.strip(),
            "ja",
            1.0,
            time.perf_counter() - started,
            sum(log_probs) / len(log_probs) if log_probs else None,
            0.0,
        )


class LanguageRoutedSpeechRecognizer:
    """Route Japanese through Reazon and require two Whisper hypotheses for English."""

    def __init__(
        self,
        multilingual: LocalSpeechRecognizer,
        japanese: ReazonJapaneseSpeechRecognizer,
        english_verifier: LocalSpeechRecognizer | None = None,
    ) -> None:
        self.multilingual = multilingual
        self.japanese = japanese
        self.english_verifier = english_verifier

    def warm_up(self) -> None:
        # Reazon loads only for Japanese; the second English model is
        # warmed before listening so model loading does not stall a command.
        self.multilingual.warm_up()
        if self.english_verifier is not None:
            self.english_verifier.warm_up()

    def transcribe(self, samples: np.ndarray, sample_rate: int) -> ASRResult:
        begin = getattr(self.multilingual, "begin_transcription", None)
        if begin is None:
            detected = self.multilingual.transcribe(samples, sample_rate)
            session = None
        else:
            session = begin(samples, sample_rate)
            if session is None:
                return ASRResult("", "", 0.0, 0.0, None, None)
            detected = session.detected_result()
        if detected.language.casefold() not in {"ja", "jpn"}:
            primary = (
                self.multilingual.finish_transcription(session)
                if session is not None
                else detected
            )
            if primary.language.casefold() not in {"en", "eng"}:
                return primary
            if self.english_verifier is None:
                return replace(primary, requires_review=True)
            try:
                verifier = self.english_verifier.transcribe(samples, sample_rate)
            except Exception:
                return replace(primary, requires_review=True)
            if not verifier.text.strip() or verifier.language.casefold() not in {"en", "eng"}:
                return replace(
                    primary,
                    inference_seconds=primary.inference_seconds + verifier.inference_seconds,
                    requires_review=True,
                    alternative_transcript=verifier.text or None,
                )
            conflict = _normalize_transcript_for_consensus(primary.text) != _normalize_transcript_for_consensus(
                verifier.text
            )
            return replace(
                primary,
                inference_seconds=primary.inference_seconds + verifier.inference_seconds,
                requires_review=conflict,
                alternative_transcript=verifier.text if conflict else None,
            )
        primary = (
            self.multilingual.finish_transcription(session)
            if session is not None
            else detected
        )
        if primary.text.strip():
            try:
                japanese = self.japanese.transcribe(samples, sample_rate)
            except Exception:
                # A second-recognizer failure means the transcript has no
                # independent cross-check; keep it editable, not hands-free.
                return replace(primary, language="ja", requires_review=True)
            if not japanese.text.strip():
                return replace(
                    primary,
                    language="ja",
                    inference_seconds=primary.inference_seconds + japanese.inference_seconds,
                    requires_review=True,
                )
            conflict = _normalize_transcript_for_consensus(primary.text) != _normalize_transcript_for_consensus(
                japanese.text
            )
            return replace(
                japanese,
                language="ja",
                language_probability=primary.language_probability,
                inference_seconds=primary.inference_seconds + japanese.inference_seconds,
                max_no_speech_probability=(
                    primary.max_no_speech_probability
                    if primary.max_no_speech_probability is not None
                    else japanese.max_no_speech_probability
                ),
                requires_review=conflict,
                alternative_transcript=primary.text if conflict else None,
            )
        try:
            japanese = self.japanese.transcribe(samples, sample_rate)
        except Exception:
            # A missing fallback must never auto-submit an empty transcript.
            return replace(detected, text="", language="und")
        return replace(
            japanese,
            language="ja",
            language_probability=detected.language_probability,
            inference_seconds=primary.inference_seconds + japanese.inference_seconds,
            max_no_speech_probability=(
                primary.max_no_speech_probability
                if primary.max_no_speech_probability is not None
                else japanese.max_no_speech_probability
            ),
        )


def _normalize_transcript_for_consensus(text: str) -> str:
    """Ignore case/punctuation and Japanese spacing, but preserve English word boundaries."""
    characters = list(text.casefold())
    normalized: list[str] = []
    for index, character in enumerate(characters):
        if character.isspace():
            previous = next((item for item in reversed(characters[:index]) if not item.isspace()), "")
            following = next((item for item in characters[index + 1 :] if not item.isspace()), "")
            if previous.isascii() and previous.isalnum() and following.isascii() and following.isalnum():
                if not normalized or normalized[-1] != " ":
                    normalized.append(" ")
            continue
        if unicodedata.category(character)[0] not in {"P", "S", "Z"}:
            normalized.append(character)
    return "".join(normalized).strip()


class VoiceActivitySegmenter:
    """Segment continuous 16-bit-friendly mono frames using a VAD, not command rules."""

    def __init__(
        self,
        vad: VAD,
        on_segment: Callable[[np.ndarray], None],
        *,
        sample_rate: int = 16000,
        frame_ms: int = 30,
        silence_ms: int = 600,
        min_speech_ms: int = 250,
        max_segment_ms: int = 15000,
        pre_roll_ms: int = 210,
    ) -> None:
        if sample_rate != 16000:
            raise ValueError("WebRTC VAD segmenter currently requires 16 kHz mono audio")
        if frame_ms not in (10, 20, 30):
            raise ValueError("VAD frame_ms must be 10, 20, or 30")
        self.vad = vad
        self.on_segment = on_segment
        self.sample_rate = sample_rate
        self.frame_ms = frame_ms
        self.silence_frames = max(1, round(silence_ms / frame_ms))
        self.min_speech_frames = max(1, round(min_speech_ms / frame_ms))
        self.max_frames = max(1, round(max_segment_ms / frame_ms))
        if pre_roll_ms < 0:
            raise ValueError("pre_roll_ms cannot be negative")
        self.pre_roll_frames = round(pre_roll_ms / frame_ms)
        self._pre_roll: deque[np.ndarray] = deque(maxlen=self.pre_roll_frames or None)
        self.frame_samples = sample_rate * frame_ms // 1000
        self._frames: list[np.ndarray] = []
        self._speech_count = 0
        self._silence_count = 0

    def feed(self, frame: np.ndarray) -> None:
        samples = np.asarray(frame, dtype=np.float32).reshape(-1)
        if samples.size != self.frame_samples:
            raise ValueError(f"VAD expects {self.frame_samples} samples per frame")
        clipped = np.clip(samples, -1.0, 1.0)
        pcm16 = (clipped * 32767.0).astype("<i2", copy=False).tobytes()
        voiced = bool(self.vad.is_speech(pcm16, self.sample_rate))

        if voiced:
            if not self._frames and self.pre_roll_frames:
                self._frames.extend(frame.copy() for frame in self._pre_roll)
            self._frames.append(samples.copy())
            self._speech_count += 1
            self._silence_count = 0
        elif self._frames:
            self._frames.append(samples.copy())
            self._silence_count += 1

        if self.pre_roll_frames:
            self._pre_roll.append(samples.copy())

        if self._frames and len(self._frames) >= self.max_frames:
            self._emit()
            # A length-bounded split can happen mid-speech. Do not include the
            # previous chunk's tail again as the next segment's pre-roll.
            self._pre_roll.clear()
        elif self._frames and self._silence_count >= self.silence_frames:
            self._emit()

    def flush(self) -> None:
        """Flush the pending segment when capture stops; discard short non-speech noise."""
        if self._frames:
            self._emit()

    def reset(self) -> None:
        self._frames.clear()
        self._speech_count = 0
        self._silence_count = 0

    def _emit(self) -> None:
        frames = list(self._frames)
        speech_count = self._speech_count
        self.reset()
        if speech_count >= self.min_speech_frames:
            self.on_segment(np.concatenate(frames).astype(np.float32, copy=False))


class ContinuousVoiceListener:
    """Always-on local microphone capture with bounded in-memory VAD buffering."""

    def __init__(
        self,
        asr: LocalSpeechRecognizer,
        on_transcript: Callable[[ASRResult], None],
        on_status: Callable[[str], None],
        on_error: Callable[[str], None],
        on_level: Callable[[float], None] | None = None,
        *,
        input_device: int | str | None = None,
    ) -> None:
        self.asr = asr
        self.on_transcript = on_transcript
        self.on_status = on_status
        self.on_error = on_error
        self.on_level = on_level or (lambda _level: None)
        self.input_device = input_device
        self._stream = None
        self._worker = None
        self._queue = None
        self._running = False
        self._lock = None
        self._level_frame_count = 0
        self._capture_rate = 16000

    def start(self) -> None:
        import queue
        import threading

        if self._running:
            return
        try:
            import sounddevice as sd
            import webrtcvad
        except ImportError as exc:
            raise RuntimeError(
                "Continuous microphone listening needs sounddevice and webrtcvad-wheels"
            ) from exc

        self._queue = queue.Queue(maxsize=1000)  # <= 30 seconds of 30 ms mono input frames
        try:
            device_info = sd.query_devices(self.input_device, "input")
            self._capture_rate = int(round(float(device_info["default_samplerate"])))
            stream_config = input_stream_config(self._capture_rate)
        except Exception as exc:
            raise RuntimeError(f"Could not configure microphone input: {exc}") from exc
        self._running = True
        self._worker = threading.Thread(target=self._consume, args=(webrtcvad.Vad(2),), daemon=True)
        self._worker.start()

        def receive(indata, frames, time_info, status):
            if status:
                self.on_error(f"microphone: {status}")
            # The app uses this transient RMS meter only to distinguish a silent
            # input device from speech that VAD/ASR fails to recognize. Throttle
            # reporting so the realtime audio callback stays lightweight.
            self._level_frame_count += 1
            if self._level_frame_count % 6 == 0:
                level = rms_input_level(indata[:, 0])
                self.on_level(level)
            try:
                self._queue.put_nowait(indata[:, 0].copy())
            except queue.Full:
                # Drop overflow rather than accumulating unbounded microphone audio.
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    pass
                try:
                    self._queue.put_nowait(indata[:, 0].copy())
                except queue.Full:
                    pass

        try:
            self._stream = sd.InputStream(
                device=self.input_device,
                **stream_config,
                dtype="float32",
                callback=receive,
            )
            self._stream.start()
        except Exception:
            self._running = False
            self._queue.put(None)
            self._worker.join(timeout=2)
            raise
        self.on_status(f"listening ({self._capture_rate} Hz)")

    def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        stream, self._stream = self._stream, None
        if stream is not None:
            stream.stop()
            stream.close()
        self._queue.put(None)
        if self._worker is not None:
            self._worker.join(timeout=20)
        self._worker = None
        self.on_status("paused")

    def _consume(self, vad: VAD) -> None:
        import queue

        segmenter = VoiceActivitySegmenter(vad, self._recognize)
        while True:
            try:
                frame = self._queue.get(timeout=0.25)
            except queue.Empty:
                if not self._running:
                    break
                continue
            if frame is None:
                break
            try:
                segmenter.feed(input_frame_for_vad(frame, self._capture_rate))
            except Exception as exc:
                self.on_error(f"voice activity detection failed: {exc}")
        segmenter.flush()

    def _recognize(self, audio: np.ndarray) -> None:
        # Keep the raw capture peak in the UI, but normalize a short segment
        # before local ASR/D1 so quiet microphone inputs remain intelligible.
        # The same normalized samples are used for recognition and audio checks.
        speech_audio = normalize_speech_level(audio)
        try:
            result = self.asr.transcribe(speech_audio, 16000)
        except Exception as exc:
            self.on_error(f"local ASR failed: {exc}")
            return
        if result.text:
            try:
                result = replace(result, audio_wav=pcm16_wav_bytes(speech_audio))
            except ValueError as exc:
                self.on_error(f"microphone segment could not be passed to the local decision model: {exc}")
                return
            self.on_transcript(result)


# Backwards-compatible import for existing integrations; recognition is multilingual.
LocalJapaneseASR = LocalSpeechRecognizer
