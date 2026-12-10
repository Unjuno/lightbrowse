"""Exercise the actual microphone path using short built-in Windows TTS prompts.

This is a development smoke test, not a substitute for held-out human speech
evaluation. It does not save microphone audio or the recognized transcript.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit
import wave
from pathlib import Path

import numpy as np
from PySide6.QtCore import QTimer
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWidgets import QApplication
from unittest.mock import patch

try:
    from .d1_form_action_smoke import load_fixture
except ImportError:  # Direct `python scripts/live_tts_microphone_smoke.py` execution.
    from d1_form_action_smoke import load_fixture
from lightbrowse.agent_loop import ActionResult
from lightbrowse.asr_assets import installed_asr_model, installed_japanese_asr_model
from lightbrowse.app import LightbrowseWindow
from lightbrowse.d1_decision import D1SystemOneClient
from lightbrowse.speech import (
    ASRResult,
    LanguageRoutedSpeechRecognizer,
    LocalSpeechRecognizer,
    ReazonJapaneseSpeechRecognizer,
    resample_pcm,
)
from lightbrowse.voice_evaluation import (
    asr_backend_label, is_allowed_local_search_smoke_action,
    is_allowed_youtube_search_smoke_action, microphone_input_level_sufficient,
    spoken_fixture_passed,
    youtube_search_url_matches, is_allowed_navigation_smoke_action,
    navigation_fixture_passed, transcript_review_pending,
)


PROMPTS = {
    ("en", "positive"): ("Microsoft Zira Desktop", "Please enter cat video in the search box."),
    ("ja", "positive"): ("Microsoft Haruka Desktop", "検索ボックスに猫の動画と入力して"),
    ("en", "negative"): ("Microsoft Zira Desktop", "Hello, how are you?"),
    ("ja", "negative"): ("Microsoft Haruka Desktop", "こんにちは。今日はいい天気ですね。"),
}


def is_allowed_media_pause_smoke_action(action, observation) -> bool:
    """Keep this real-ASR smoke task confined to pausing its local fixture video."""
    target_id = action.target_id
    state = observation.candidate_media_state.get(target_id or "", {})
    return bool(
        action.action_type == "media"
        and action.observation_id == observation.observation_id
        and action.parameters.get("command") == "pause"
        and target_id in observation.candidates
        and observation.candidate_visible.get(target_id, True)
        and observation.candidate_roles.get(target_id) == "video"
        and state.get("paused") is False
    )


def media_pause_fixture_passed(
    *, recognized_goal_verified: bool, selected_actions: list[str],
    successful_actions: list[str], executed_actions: list[str],
) -> bool:
    """Require recovery to a D1 pause action and independent media-state completion."""
    return bool(
        recognized_goal_verified
        and "media" in selected_actions
        and "media" in successful_actions
        and executed_actions
        and all(action in {"media", "wait"} for action in executed_actions)
    )


def resolve_expected_value(
    language: str,
    explicit_value: str | None,
    *,
    custom_input: bool,
    kind: str = "positive",
) -> str:
    """Keep a custom prompt or replayed WAV bound to its own independent oracle."""
    if kind not in {"positive", "negative"}:
        raise ValueError("voice fixture kind must be positive or negative")
    if explicit_value is not None:
        if not explicit_value.strip():
            raise ValueError("--expected-value must not be empty")
        return explicit_value
    if kind == "negative":
        return ""
    if custom_input:
        raise ValueError("--expected-value is required when using --audio-file or --prompt")
    return "cat video" if language == "en" else "猫の動画"


def readiness_snapshot(window) -> dict[str, object]:
    """Expose startup blockers without revealing transcript or audio data."""
    listener = window._listener
    return {
        "microphone_status": window.listen_label.text(),
        "model_status": window.model_label.text(),
        "d1_server_ready": bool(window._server_ready),
        "listener_created": listener is not None,
        "listener_running": bool(listener and listener._running),
        "microphone_stream_open": bool(listener and listener._stream is not None),
    }


class _ReazonJapaneseDiagnostic:
    """Temporary Japanese-only ASR adapter for comparing live mic behavior."""

    def __init__(self) -> None:
        self._recognizer = None

    def warm_up(self) -> None:
        if self._recognizer is not None:
            return
        import sherpa_onnx

        model_dir = Path(__file__).resolve().parents[1] / ".models" / "reazonspeech-k2-v2-onnx"
        self._recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(model_dir / "encoder-epoch-99-avg-1.int8.onnx"),
            decoder=str(model_dir / "decoder-epoch-99-avg-1.int8.onnx"),
            joiner=str(model_dir / "joiner-epoch-99-avg-1.int8.onnx"),
            tokens=str(model_dir / "tokens.txt"),
            num_threads=4,
            sample_rate=16000,
            feature_dim=80,
            provider="cpu",
        )

    def transcribe(self, samples, sample_rate: int) -> ASRResult:
        self.warm_up()
        started = time.perf_counter()
        audio = resample_pcm(samples, sample_rate, 16000)
        stream = self._recognizer.create_stream()
        stream.accept_waveform(16000, audio)
        self._recognizer.decode_stream(stream)
        result = stream.result
        log_probs = [float(value) for value in result.ys_log_probs]
        return ASRResult(
            result.text.strip(), "ja", 1.0, time.perf_counter() - started,
            sum(log_probs) / len(log_probs) if log_probs else None,
            0.0,
        )


def _speak(
    voice: str,
    text: str,
    rate: int = 0,
    volume: int = 100,
    output_device: str | None = None,
) -> subprocess.Popen:
    # PowerShell and SAPI synthesize in memory so the app receives real
    # microphone frames; an explicit endpoint is useful when default output is
    # a virtual mixer that is not acoustically routed to the selected mic.
    encoded = __import__("base64").b64encode(text.encode("utf-16-le")).decode("ascii")
    voice_literal = voice.replace("'", "''")
    if output_device is None:
        script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$s.SelectVoice('{voice_literal}'); "
            f"$s.Rate={max(-10, min(10, rate))}; "
            f"$s.Volume={max(0, min(100, volume))}; "
            f"$t=[Text.Encoding]::Unicode.GetString([Convert]::FromBase64String('{encoded}')); "
            "$s.Speak($t); $s.Dispose()"
        )
    else:
        # System.Speech only exposes the Windows default endpoint. The SAPI
        # token API lets this diagnostic explicitly target a physical output
        # endpoint when the default is a virtual mixer (e.g. FxSound).
        output_literal = output_device.replace("'", "''")
        script = (
            "$s=New-Object -ComObject SAPI.SpVoice; "
            "$voices=$s.GetVoices(); "
            "$voiceSelected=$false; "
            f"for($i=0;$i -lt $voices.Count;$i++){{ $v=$voices.Item($i); "
            f"if($v.GetDescription() -eq '{voice_literal}' -or "
            f"$v.GetDescription().StartsWith('{voice_literal} -')){{ $s.Voice=$v; $voiceSelected=$true }} }}; "
            "if(-not $voiceSelected){ throw 'Requested SAPI voice is unavailable' }; "
            "$outputs=$s.GetAudioOutputs(); "
            "$outputSelected=$false; "
            f"for($i=0;$i -lt $outputs.Count;$i++){{ $o=$outputs.Item($i); "
            f"if($o.GetDescription() -eq '{output_literal}'){{ $s.AudioOutput=$o; $outputSelected=$true }} }}; "
            "if(-not $outputSelected){ throw 'Requested SAPI audio endpoint is unavailable' }; "
            f"$s.Rate={max(-10, min(10, rate))}; "
            f"$s.Volume={max(0, min(100, volume))}; "
            f"$t=[Text.Encoding]::Unicode.GetString([Convert]::FromBase64String('{encoded}')); "
            "$s.Speak($t) | Out-Null; $s=$null"
        )
    return subprocess.Popen(
        ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def _read_pcm16_mono_16khz(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as stream:
        if stream.getcomptype() != "NONE" or stream.getsampwidth() != 2:
            raise ValueError("--audio-file must be uncompressed 16-bit PCM WAV")
        channels = stream.getnchannels()
        source_rate = stream.getframerate()
        raw = stream.readframes(stream.getnframes())
    samples = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if channels < 1 or samples.size % channels:
        raise ValueError("--audio-file contains invalid channel data")
    samples = samples.reshape(-1, channels).mean(axis=1)
    if samples.size == 0:
        raise ValueError("--audio-file is empty")
    return resample_pcm(samples, source_rate, 16000)


def run_voice_test_app(app, window, replay_samples, file_input_stream) -> None:
    """Start listening under the correct physical or injected input source."""
    if replay_samples is None:
        window._start_microphone()
        app.exec()
        return
    with (
        patch("sounddevice.query_devices", return_value={"default_samplerate": 16000}),
        patch("sounddevice.InputStream", file_input_stream),
    ):
        window._start_microphone()
        app.exec()


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", choices=("en", "ja"), required=True)
    parser.add_argument("--kind", choices=("positive", "negative"), required=True)
    parser.add_argument("--timeout", type=float, default=100.0)
    parser.add_argument("--rate", type=int, default=0, help="SAPI speech rate from -10 (slow) to 10 (fast)")
    parser.add_argument("--volume", type=int, default=45, help="SAPI output volume from 0 to 100")
    parser.add_argument("--voice", help="Override the installed Windows SAPI voice for this language")
    parser.add_argument(
        "--output-device",
        help="Select an installed Windows SAPI output endpoint by its exact description",
    )
    parser.add_argument("--input-device", type=int,
                        help="Select a sounddevice input ID instead of the Windows default")
    parser.add_argument("--prompt", help="Override the synthetic phrase for a targeted wording check")
    parser.add_argument("--audio-file", type=Path,
                        help="Replay a generated PCM WAV through the app's in-memory microphone stream")
    parser.add_argument("--expected-value", help="Exact fixture field value expected for this prompt or recording")
    parser.add_argument(
        "--youtube-search", action="store_true",
        help="Run the actual microphone-to-D1-to-YouTube-search path instead of the local form fixture",
    )
    parser.add_argument(
        "--navigation-fixture", action="store_true",
        help="Run a spoken link-navigation task on a local fixture; only the named fixture link can be clicked",
    )
    parser.add_argument(
        "--media-pause-fixture", action="store_true",
        help="Run a real-ASR spoken pause task against a bundled local video; only pause on that video is allowed",
    )
    parser.add_argument("--asr-backend", choices=("whisper", "reazon-ja", "routed"), default="routed",
                        help="Use Whisper only, Reazon Japanese only, or the production language router")
    parser.add_argument("--auto-dispatch", action="store_true",
                        help="Test voice-only dispatch by submitting every recognized phrase without transcript review")
    parser.add_argument("--asr-model-path", type=Path,
                        help="Use a specific locally installed faster-whisper snapshot for comparison")
    parser.add_argument(
        "--reazon-model-path",
        type=Path,
        help="Use a local ReazonSpeech ONNX directory with the routed ASR backend",
    )
    parser.add_argument("--asr-store", type=Path,
                        help="Hugging Face cache directory containing pinned ASR snapshots")
    parser.add_argument("--diagnostics", action="store_true", help="Print the synthetic prompt's transient ASR transcript and UI status")
    args = parser.parse_args()
    voice, prompt = PROMPTS[(args.language, args.kind)]
    voice = args.voice or voice
    prompt = args.prompt or prompt
    try:
        expected_value = resolve_expected_value(
            args.language,
            args.expected_value,
            custom_input=args.audio_file is not None or args.prompt is not None,
            kind=args.kind,
        )
    except ValueError as exc:
        parser.error(str(exc))
    fixture_modes = sum((args.youtube_search, args.navigation_fixture, args.media_pause_fixture))
    if fixture_modes and args.kind != "positive":
        parser.error("browser action smoke tasks require --kind positive")
    if fixture_modes > 1:
        parser.error("YouTube, navigation, and media fixture modes are mutually exclusive")
    if args.youtube_search and (args.prompt is None or args.expected_value is None):
        parser.error("--youtube-search requires an explicit --prompt and --expected-value")
    if args.navigation_fixture:
        if args.prompt is None or args.expected_value is None:
            parser.error("--navigation-fixture requires an explicit --prompt and --expected-value")
        allowed_target = "ダウンロード" if args.language == "ja" else "python downloads"
        if args.expected_value.casefold().strip() != allowed_target.casefold():
            parser.error(f"--navigation-fixture target for {args.language} must be {allowed_target!r}")
    if args.media_pause_fixture:
        if args.prompt is None or args.expected_value is None:
            parser.error("--media-pause-fixture requires an explicit --prompt and --expected-value")
        allowed_phrase = "動画を一時停止して" if args.language == "ja" else "pause the video"
        if args.expected_value.casefold().strip(" .。！!") != allowed_phrase.casefold():
            parser.error(f"--media-pause-fixture target for {args.language} must be {allowed_phrase!r}")
    replay_samples = _read_pcm16_mono_16khz(args.audio_file.resolve(strict=True)) if args.audio_file else None
    replay_ready = threading.Event()

    class _FileInputStream:
        def __init__(self, *, samplerate: int, callback, **_kwargs):
            if samplerate != 16000:
                raise ValueError("WAV replay expects the 16 kHz app input path")
            self.callback = callback
            self.running = False
            self.thread = None
            block_size = 16000 * 30 // 1000
            padding = np.zeros(16000 // 2, dtype=np.float32)
            samples = np.concatenate((padding, replay_samples, np.zeros(16000, dtype=np.float32)))
            self.frames = [samples[offset:offset + block_size] for offset in range(0, samples.size, block_size)]

        def start(self):
            if not replay_ready.wait(timeout=60):
                raise TimeoutError("local D1 did not become ready before WAV replay")
            self.running = True

            def feed():
                for frame in self.frames:
                    if not self.running:
                        break
                    if frame.size < 480:
                        frame = np.pad(frame, (0, 480 - frame.size))
                    self.callback(frame.reshape(-1, 1), frame.size, None, None)
                    time.sleep(frame.size / 16000)

            self.thread = threading.Thread(target=feed, daemon=True)
            self.thread.start()

        def stop(self):
            self.running = False
            if self.thread is not None:
                self.thread.join(timeout=2)

        def close(self):
            pass


    app = QApplication([])
    d1_diagnostic_answers: list[dict[str, object]] = []
    if args.diagnostics:
        original_d1_request = D1SystemOneClient.request

        def inspect_d1_request(client, request):
            response = original_d1_request(client, request)
            questions = request.get("questions", {})
            answers = response.get("answers", {}) if isinstance(response, dict) else {}
            if isinstance(questions, dict) and isinstance(answers, dict):
                for question_id in questions:
                    answer = answers.get(question_id)
                    if not isinstance(answer, dict):
                        continue
                    summary: dict[str, object] = {"question_id": question_id, "type": answer.get("type")}
                    if answer.get("type") == "noul" and isinstance(answer.get("noul"), (int, float)):
                        summary["probability_yes"] = float(answer["noul"])
                    elif answer.get("type") == "choice":
                        summary["choice"] = answer.get("choice")
                        probabilities = answer.get("probabilities")
                        if isinstance(probabilities, dict):
                            summary["probabilities"] = {
                                str(key): float(value)
                                for key, value in probabilities.items()
                                if isinstance(value, (int, float))
                            }
                    d1_diagnostic_answers.append(summary)
            return response

        D1SystemOneClient.request = inspect_d1_request
    window = LightbrowseWindow(start_microphone=False)
    if args.input_device is not None:
        input_index = window.input_device_combo.findData(args.input_device)
        if input_index < 0:
            parser.error(f"input device {args.input_device} is not available to Lightbrowse")
        window.input_device_combo.setCurrentIndex(input_index)
    window.hands_free_checkbox.setChecked(args.auto_dispatch)
    if args.asr_backend == "reazon-ja":
        if args.language != "ja":
            parser.error("reazon-ja is only valid for Japanese smoke prompts")
        window._asr = _ReazonJapaneseDiagnostic()
    elif args.asr_backend == "routed":
        asr_store = (
            args.asr_store.resolve(strict=True)
            if args.asr_store is not None
            else Path(__file__).resolve().parents[1] / ".models" / "asr"
        )
        model_path = (
            args.asr_model_path.resolve(strict=True)
            if args.asr_model_path is not None
            else Path(installed_asr_model(asr_store))
        )
        if args.reazon_model_path is not None:
            reazon_path = args.reazon_model_path.resolve(strict=True)
            if not all((reazon_path / filename).is_file() for filename in (
                "encoder-epoch-99-avg-1.int8.onnx",
                "decoder-epoch-99-avg-1.int8.onnx",
                "joiner-epoch-99-avg-1.int8.onnx",
                "tokens.txt",
            )):
                parser.error("--reazon-model-path must contain the pinned ReazonSpeech ONNX files")
        else:
            reazon_path = Path(installed_japanese_asr_model(asr_store))
        window._asr = LanguageRoutedSpeechRecognizer(
            LocalSpeechRecognizer(
                model_id=str(model_path), model_cache=str(asr_store),
                local_files_only=True,
            ),
            ReazonJapaneseSpeechRecognizer(reazon_path),
        )
    else:
        asr_store = (
            args.asr_store.resolve(strict=True)
            if args.asr_store is not None
            else Path(__file__).resolve().parents[1] / ".models" / "asr"
        )
        model_path = (
            args.asr_model_path.resolve(strict=True)
            if args.asr_model_path is not None
            else Path(installed_asr_model(asr_store))
        )
        if not (model_path / "model.bin").is_file():
            parser.error("--asr-model-path must be a faster-whisper snapshot containing model.bin")
        model_cache = (
            model_path.parent.parent.parent
            if args.asr_model_path is not None
            else asr_store
        )
        window._asr = LocalSpeechRecognizer(
            model_id=str(model_path), model_cache=str(model_cache), local_files_only=True,
        )
    if args.navigation_fixture:
        fixture_html = '''<!doctype html><title>Python home fixture</title>
          <main><h1>Python home</h1><a href="#downloads">ダウンロード / Python downloads</a>
          <a href="#help">Help</a></main>
          <section id="downloads" style="margin-top:900px"><h2>Python downloads</h2></section>
          <section id="help"><h2>Help</h2></section>'''
    elif args.media_pause_fixture:
        video_path = Path(__file__).resolve().parents[1] / "tests" / "assets" / "voice-fixture.webm"
        video_data = base64.b64encode(video_path.read_bytes()).decode("ascii")
        window.browser.view.page().settings().setAttribute(
            QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False
        )
        fixture_html = (
            '<!doctype html><title>Local media pause fixture</title>'
            '<main><h1>Local media pause fixture</h1>'
            '<video id="fixture-video" controls muted loop autoplay width="480" height="270" '
            f'src="data:video/webm;base64,{video_data}"></video></main>'
        )
    else:
        fixture_html = '<title>Voice fixture</title><input type="search" aria-label="Search">'
    load_fixture(window.browser.view, fixture_html)
    if args.media_pause_fixture:
        if not window.browser.view.url().toString().startswith("https://fixture.lightbrowse.test/"):
            raise RuntimeError("refusing to run the media task outside the local fixture origin")
        window.browser._run_js(
            "(() => { const video = document.querySelector('#fixture-video'); "
            "if (video) video.play().catch(() => {}); return Boolean(video); })()",
            5000,
        )
        playback_deadline = time.monotonic() + 8
        while time.monotonic() < playback_deadline:
            app.processEvents()
            playing = window.browser._run_js(
                "(() => { const video = document.querySelector('#fixture-video'); "
                "return Boolean(video && !video.paused && video.currentTime > 0); })()",
                1000,
            )
            if playing is True:
                break
            time.sleep(0.05)
        else:
            raise RuntimeError("bundled local video did not start before the media-pause smoke task")
    selected_actions: list[str] = []
    executed_actions: list[str] = []
    successful_actions: list[str] = []
    rejected_actions: list[str] = []
    action_details: list[dict[str, object]] = []
    voice_gate_details: list[dict[str, object]] = []
    execute = window.browser.execute

    def restricted_execute(action, observation):
        selected_actions.append(action.action_type)
        allowed = (
            is_allowed_media_pause_smoke_action(action, observation)
            if args.media_pause_fixture
            else is_allowed_navigation_smoke_action(action, observation, expected_value)
            if args.navigation_fixture
            else is_allowed_youtube_search_smoke_action(action, observation, expected_value)
            if args.youtube_search
            else is_allowed_local_search_smoke_action(action, observation)
        )
        if not allowed:
            rejected_actions.append(action.action_type)
            execution = ActionResult(False, False, "Action is outside the constrained voice smoke scope")
        else:
            executed_actions.append(action.action_type)
            execution = execute(action, observation)
            if execution.success:
                successful_actions.append(action.action_type)
        if args.diagnostics:
            action_details.append({
                "action_type": action.action_type,
                "destination": action.parameters.get("destination"),
                "mode": action.parameters.get("mode"),
                "search_site": action.parameters.get("search_site"),
                "text": action.parameters.get("text"),
                # Diagnostic only: keep this boolean rather than the value or
                # transcript so reports can detect a lost audio preflight.
                "spoken_text_preflight_approved": (
                    action.parameters.get("spoken_value_preflight_approved")
                    == action.parameters.get("text")
                    and isinstance(action.parameters.get("text"), str)
                ),
                "replace": action.parameters.get("replace"),
                "success": execution.success,
                "message": execution.message,
            })
            if action.raw_response:
                try:
                    trace = json.loads(action.raw_response)
                    calls = trace.get("calls", []) if isinstance(trace, dict) else []
                    voice_gate_details.extend(
                        {
                            "choice": call["transcript_fidelity"].get("choice"),
                            "match_probability": call["transcript_fidelity"].get("match_probability"),
                            "margin": call["transcript_fidelity"].get("margin"),
                        }
                        for call in calls
                        if isinstance(call, dict)
                        and call.get("type") == "browser_request"
                        and isinstance(call.get("transcript_fidelity"), dict)
                    )
                except (TypeError, ValueError):
                    pass
        return execution

    window.browser.execute = restricted_execute
    input_levels: list[float] = []
    report_level = window._report_microphone_level

    def capture_level(level: float) -> None:
        input_levels.append(float(level))
        report_level(level)

    window._report_microphone_level = capture_level
    window.show()
    result: dict[str, object] = {
        "language": args.language, "kind": args.kind, "tts_voice": voice,
        "input_device_id": args.input_device,
        "asr_backend": asr_backend_label(
            args.asr_backend,
            custom_model=args.asr_model_path is not None,
        ),
    }
    playback: subprocess.Popen | None = None
    started_at = time.monotonic()
    spoken = False
    manual_submit = False
    auto_task_started = False
    transcript_rejected = False

    def canonical_text(value: str) -> str:
        return "".join(re.findall(r"[a-z0-9\u3040-\u30ff\u4e00-\u9fff]+", value.casefold()))

    expected_canonical = canonical_text(expected_value)

    def poll() -> None:
        nonlocal playback, spoken, manual_submit, auto_task_started, transcript_rejected
        microphone_ready = window.listen_label.text().startswith("Microphone: listening")
        replay_can_start = (
            replay_samples is not None
            and window.listen_label.text() == "Microphone: loading local ASR"
        )
        if not spoken and (microphone_ready or replay_can_start) and window._server_ready:
            spoken = True
            if replay_samples is not None:
                replay_ready.set()
                result["input_source"] = "generated PCM WAV replayed in memory"
                result["input_source_ready"] = True
            else:
                playback = _speak(voice, prompt, args.rate, args.volume, args.output_device)
                result["input_source"] = "Windows TTS played through physical microphone"
                result["input_device_ready"] = True
                result["tts_output_device"] = args.output_device or "Windows default"
        worker = window._worker
        if args.auto_dispatch and worker is not None and worker.isRunning():
            auto_task_started = True
        if (
            spoken
            and not manual_submit
            and not auto_task_started
            and not transcript_rejected
            and window.transcript.text().strip()
            and window._worker is None
        ):
            transcript_canonical = canonical_text(window.transcript.text())
            if args.auto_dispatch:
                # The real app owns automatic dispatch and its ASR gate. This
                # harness only observes task startup and never clicks Run.
                pass
            elif args.kind == "negative":
                # Negative controls are manually submitted to reach D1's
                # intent classifier while the production review mode is on.
                manual_submit = True
                window.run_button.click()
            elif expected_canonical in transcript_canonical:
                # For positive fixtures, model a user reviewing the transcript
                # only when its requested literal survived ASR intact.
                manual_submit = True
                window.run_button.click()
            else:
                transcript_rejected = True
        value = (
            None
            if args.navigation_fixture or args.media_pause_fixture
            else window.browser._run_js('document.querySelector("input[type=search]")?.value', 1000)
        )
        media_paused = (
            window.browser._run_js(
                "(() => { const video = document.querySelector('#fixture-video'); "
                "return Boolean(video && video.paused); })()",
                1000,
            )
            if args.media_pause_fixture else None
        )
        input_peak_percent = round(max(input_levels, default=0.0) * 100, 1)
        activity = window.activity_label.text()
        held = transcript_review_pending(
            window.statusBar().currentMessage(),
            submitted=manual_submit or auto_task_started,
        )
        clarification = activity.startswith("Clarification needed:")
        verified = activity == "Goal independently verified from the observed browser state"
        ignored = activity == "No browser request detected; listening continues"
        current_url = window.browser.view.url().toString()
        if args.youtube_search:
            fixture_success = (
                bool(successful_actions)
                and youtube_search_url_matches(current_url, expected_value)
            )
        elif args.navigation_fixture:
            fixture_success = navigation_fixture_passed(
                expected_fragment="downloads",
                observed_url=current_url,
                recognized_goal_verified=verified,
                successful_actions=successful_actions,
            )
        elif args.media_pause_fixture:
            fixture_success = media_pause_fixture_passed(
                recognized_goal_verified=media_paused is True,
                selected_actions=selected_actions,
                successful_actions=successful_actions,
                executed_actions=executed_actions,
            )
        else:
            fixture_success = spoken_fixture_passed(
                kind=args.kind,
                recognized_goal_verified=verified,
                expected_field_value=expected_value,
                observed_field_value=value,
                clarification=clarification,
                selected_actions=selected_actions,
            # Case is not distinguishable in audio and search providers treat
            # query capitalization as equivalent. Content words remain exact.
            case_sensitive=False,
            )
        # A quiet/disconnected input path must not turn "no action" into a
        # passing negative sample or a passing positive smoke.
        input_level_sufficient = microphone_input_level_sufficient(input_peak_percent)
        fixture_success = fixture_success and input_level_sufficient
        worker_idle = worker is None or not worker.isRunning()
        idle_complete = (
            args.kind == "negative"
            and spoken
            and time.monotonic() - started_at > 25
            and worker_idle
            and not selected_actions
        )
        deadline_reached = time.monotonic() - started_at >= args.timeout
        task_decided = verified or clarification or ignored or held or transcript_rejected or idle_complete
        if task_decided or deadline_reached:
            # A fast clarification/verification must not truncate the generated
            # utterance. Wait for SAPI to finish unless the smoke timeout wins.
            if playback is not None and playback.poll() is None and not deadline_reached:
                return
            result.update({
                "listening_started": spoken,
                "manual_submit": manual_submit,
                "auto_task_started": auto_task_started,
                "transcript_review_rejected": transcript_rejected,
                "selected_action_types": selected_actions,
                "rejected_action_types": rejected_actions,
                "executed_action_types": executed_actions,
                "successful_action_types": successful_actions,
                "field_changed_to_expected": value == expected_value,
                "youtube_search_url_verified": (
                    youtube_search_url_matches(current_url, expected_value)
                    if args.youtube_search else None
                ),
                "navigation_fixture_url_verified": (
                    navigation_fixture_passed(
                        expected_fragment="downloads",
                        observed_url=current_url,
                        recognized_goal_verified=verified,
                        successful_actions=successful_actions,
                    )
                    if args.navigation_fixture else None
                ),
                "media_pause_fixture_verified": (
                    media_pause_fixture_passed(
                        recognized_goal_verified=media_paused is True,
                        selected_actions=selected_actions,
                        successful_actions=successful_actions,
                        executed_actions=executed_actions,
                    )
                    if args.media_pause_fixture else None
                ),
                "youtube_search_url_host": (
                    urlsplit(current_url).hostname
                    if args.youtube_search else None
                ),
                "recognized_goal_verified": verified,
                "verified": fixture_success,
                "spoken_fixture_success": fixture_success,
                "clarification": clarification,
                "ignored_as_non_request": ignored,
                "held_for_review": held,
                "activity": activity,
                **readiness_snapshot(window),
                "input_level_status": f"Input peak observed (smoke): {input_peak_percent:.1f}% RMS",
                "input_peak_percent_observed": input_peak_percent,
                "input_level_sufficient": input_level_sufficient,
                "input_level_minimum_percent": 1.0,
                "status_message": window.statusBar().currentMessage(),
                "worker_running": bool(window._worker and window._worker.isRunning()),
                "elapsed_seconds": round(time.monotonic() - started_at, 1),
            })
            # Keep the ASR content out of the output and all files.
            result["transcript_present"] = bool(window.transcript.text().strip())
            if args.diagnostics:
                result["synthetic_prompt_transcript_escaped"] = (
                    window.transcript.text()[:180].encode("unicode_escape").decode("ascii")
                )
                result["observed_field_value_escaped"] = str(value).encode("unicode_escape").decode("ascii")
                result["action_details"] = action_details
                result["voice_gate_details"] = voice_gate_details
                result["d1_decision_answers"] = d1_diagnostic_answers
            timer.stop()
            if playback is not None:
                tts_terminated_for_timeout = playback.poll() is None
                if tts_terminated_for_timeout:
                    playback.terminate()
                try:
                    _, tts_stderr = playback.communicate(timeout=2)
                except subprocess.TimeoutExpired:
                    playback.kill()
                    _, tts_stderr = playback.communicate()
                    tts_terminated_for_timeout = True
                result["tts_process_exit_code"] = playback.returncode
                result["tts_process_terminated"] = tts_terminated_for_timeout
                result["tts_process_error"] = playback.returncode != 0 and not tts_terminated_for_timeout
                if result["tts_process_error"]:
                    error_text = tts_stderr.decode(errors="replace") if tts_stderr else ""
                    if "Requested SAPI voice is unavailable" in error_text:
                        result["tts_error_category"] = "requested SAPI voice unavailable"
                    elif "Requested SAPI audio endpoint is unavailable" in error_text:
                        result["tts_error_category"] = "requested SAPI audio endpoint unavailable"
                    else:
                        result["tts_error_category"] = "SAPI playback failed; details suppressed"
            window.close()
            app.quit()

    timer = QTimer()
    timer.setInterval(250)
    timer.timeout.connect(poll)
    timer.start()
    run_voice_test_app(app, window, replay_samples, _FileInputStream)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    if not result.get("listening_started"):
        return 2
    return 0 if result.get("spoken_fixture_success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
