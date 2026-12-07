import unittest
import sys
import types
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from lightbrowse.asr_assets import (
    ASR_FILES, ASR_MODEL_ENV, ASR_REPO, ASR_REVISION,
    JAPANESE_ASR_FILES, JAPANESE_ASR_REPO, JAPANESE_ASR_REVISION,
    MissingASRModel, configured_asr_model, installed_asr_model,
    installed_asr_verifier_model,
    installed_japanese_asr_model,
)

from lightbrowse.speech import (
    LocalJapaneseASR,
    VoiceActivitySegmenter,
    ContinuousVoiceListener,
    available_input_devices,
    input_stream_config,
    input_frame_for_vad,
    resample_pcm,
    rms_input_level,
    is_auto_submit_confident,
    ASRResult,
    RmsPeakHold,
    pcm16_wav_bytes,
    LanguageRoutedSpeechRecognizer,
    normalize_speech_level,
)


class ASRModelProvisioningTests(unittest.TestCase):
    def test_japanese_asr_requires_the_exact_pinned_snapshot(self):
        with TemporaryDirectory() as directory:
            cache = Path(directory)
            snapshots = cache / ("models--" + JAPANESE_ASR_REPO.replace("/", "--")) / "snapshots"
            other = snapshots / "other-revision"
            other.mkdir(parents=True)
            for name in JAPANESE_ASR_FILES:
                (other / name).touch()
            with self.assertRaises(MissingASRModel):
                installed_japanese_asr_model(cache)
            pinned = snapshots / JAPANESE_ASR_REVISION
            pinned.mkdir()
            for name in JAPANESE_ASR_FILES:
                (pinned / name).touch()
            self.assertEqual(installed_japanese_asr_model(cache), str(pinned))

    def test_default_multilingual_asr_is_pinned_small_model(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(ASR_MODEL_ENV, None)
            repo, revision = configured_asr_model()
        self.assertEqual(repo, "Systran/faster-whisper-small")
        self.assertNotEqual(revision, ASR_REVISION)

    def test_partial_pinned_snapshot_does_not_fall_back_to_a_different_revision(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {ASR_MODEL_ENV: "base"}):
            cache = Path(directory)
            snapshots = cache / ("models--" + ASR_REPO.replace("/", "--")) / "snapshots"
            alternate = snapshots / "other-revision"
            alternate.mkdir(parents=True)
            for name in ASR_FILES:
                (alternate / name).touch()
            with self.assertRaises(MissingASRModel):
                installed_asr_model(cache)
            pinned = snapshots / ASR_REVISION
            pinned.mkdir()
            for name in ASR_FILES:
                (pinned / name).touch()
            self.assertEqual(installed_asr_model(cache), str(pinned))

    def test_small_resolves_its_own_pinned_snapshot(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {ASR_MODEL_ENV: "small"}):
            cache = Path(directory)
            repo, revision = configured_asr_model()
            self.assertEqual(repo, "Systran/faster-whisper-small")
            self.assertNotEqual(revision, ASR_REVISION)
            snapshot = cache / "models--Systran--faster-whisper-small" / "snapshots" / revision
            snapshot.mkdir(parents=True)
            for name in ASR_FILES:
                (snapshot / name).touch()
            self.assertEqual(installed_asr_model(cache), str(snapshot))

    def test_asr_cross_check_resolves_the_other_pinned_snapshot(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {ASR_MODEL_ENV: "small"}):
            cache = Path(directory)
            snapshot = cache / "models--Systran--faster-whisper-base" / "snapshots" / ASR_REVISION
            snapshot.mkdir(parents=True)
            for name in ASR_FILES:
                (snapshot / name).touch()
            self.assertEqual(installed_asr_verifier_model(cache), str(snapshot))


class LanguageRoutedSpeechRecognizerTests(unittest.TestCase):
    def test_conflicting_japanese_asr_values_require_review_before_hands_free_dispatch(self):
        class Multilingual:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("検索欄に電気予報と入力して", "ja", 0.98, 0.4, -0.2, 0.01)

        class Japanese:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("検索欄に天気予報と入力して", "ja", 1.0, 0.3, -0.1, 0.0)

        result = LanguageRoutedSpeechRecognizer(Multilingual(), Japanese()).transcribe(
            np.ones(160, dtype=np.float32), 16000
        )

        self.assertEqual(result.text, "検索欄に天気予報と入力して")
        self.assertTrue(result.requires_review)
        self.assertEqual(result.alternative_transcript, "検索欄に電気予報と入力して")
        self.assertAlmostEqual(result.inference_seconds, 0.7)
        self.assertFalse(is_auto_submit_confident(result))

    def test_warm_up_loads_multilingual_backend_without_loading_japanese_backend(self):
        warmed = []

        class Multilingual:
            def warm_up(self):
                warmed.append("multilingual")

        class Japanese:
            def warm_up(self):
                warmed.append("japanese")

        LanguageRoutedSpeechRecognizer(Multilingual(), Japanese()).warm_up()

        self.assertEqual(warmed, ["multilingual"])

    def test_japanese_prefers_reazon_text_when_whisper_agrees(self):
        class Multilingual:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("検索ボックスに猫のドームと入力", "ja", 0.94, 2.0, -0.2, 0.01)

        class Japanese:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("検索ボックスに猫のドームと入力。", "ja", 1.0, 0.2, -0.1, 0.0)

        result = LanguageRoutedSpeechRecognizer(Multilingual(), Japanese()).transcribe(
            np.ones(160, dtype=np.float32), 16000
        )
        self.assertEqual(result.text, "検索ボックスに猫のドームと入力。")
        self.assertEqual(result.language, "ja")
        self.assertEqual(result.language_probability, 0.94)
        self.assertEqual(result.inference_seconds, 2.2)
        self.assertEqual(result.max_no_speech_probability, 0.01)
        self.assertFalse(result.requires_review)
        self.assertTrue(is_auto_submit_confident(result))

    def test_japanese_reazon_failure_requires_manual_review_of_whisper_text(self):
        class Multilingual:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("検索欄に猫の動画と入力", "ja", 0.94, 2.0, -0.2, 0.01)

        class Japanese:
            def transcribe(self, _samples, _sample_rate):
                raise RuntimeError("backend unavailable")

        result = LanguageRoutedSpeechRecognizer(Multilingual(), Japanese()).transcribe(
            np.ones(160, dtype=np.float32), 16000
        )

        self.assertEqual(result.text, "検索欄に猫の動画と入力")
        self.assertTrue(result.requires_review)
        self.assertFalse(is_auto_submit_confident(result))

    def test_japanese_uses_reazon_only_when_whisper_returns_no_text(self):
        class Multilingual:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("", "ja", 0.94, 2.0, None, 0.01)

        class Japanese:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("日本語の結果", "ja", 1.0, 0.2, -0.1, 0.0)

        result = LanguageRoutedSpeechRecognizer(Multilingual(), Japanese()).transcribe(
            np.ones(160, dtype=np.float32), 16000
        )
        self.assertEqual(result.text, "日本語の結果")
        self.assertEqual(result.language_probability, 0.94)
        self.assertEqual(result.inference_seconds, 2.2)
        self.assertFalse(result.requires_review)

    def test_english_uses_whisper_and_does_not_run_japanese_recognizer(self):
        class Multilingual:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("Type cat video", "en", 0.99, 0.4, -0.2, 0.01)

        class Japanese:
            def transcribe(self, _samples, _sample_rate):
                raise AssertionError("Japanese backend must not run for English")

        class EnglishVerifier:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("Type cat video", "en", 0.98, 0.3, -0.1, 0.0)

        result = LanguageRoutedSpeechRecognizer(Multilingual(), Japanese(), EnglishVerifier()).transcribe(
            np.ones(160, dtype=np.float32), 16000
        )
        self.assertEqual(result.text, "Type cat video")
        self.assertEqual(result.inference_seconds, 0.7)
        self.assertFalse(result.requires_review)

    def test_conflicting_english_asr_values_require_review_before_hands_free_dispatch(self):
        class Multilingual:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("Type Big Buck Bunnie into the Search box", "en", 0.99, 0.4, -0.2, 0.01)

        class Japanese:
            def transcribe(self, _samples, _sample_rate):
                raise AssertionError("Japanese backend must not run for English")

        class EnglishVerifier:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("Type Big Buck Bunny into the Search box", "en", 0.98, 1.8, -0.1, 0.0)

        result = LanguageRoutedSpeechRecognizer(Multilingual(), Japanese(), EnglishVerifier()).transcribe(
            np.ones(16000, dtype=np.float32), 16000
        )

        self.assertTrue(result.requires_review)
        self.assertEqual(result.alternative_transcript, "Type Big Buck Bunny into the Search box")
        self.assertAlmostEqual(result.inference_seconds, 2.2)
        self.assertFalse(is_auto_submit_confident(result))

    def test_english_word_boundary_disagreement_requires_review(self):
        class Multilingual:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("Type BigBuck Bunny into the Search box", "en", 0.99, 0.4)

        class Japanese:
            def transcribe(self, _samples, _sample_rate):
                raise AssertionError("Japanese backend must not run for English")

        class EnglishVerifier:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("Type Big Buck Bunny into the Search box", "en", 0.98, 1.8)

        result = LanguageRoutedSpeechRecognizer(Multilingual(), Japanese(), EnglishVerifier()).transcribe(
            np.ones(16000, dtype=np.float32), 16000
        )

        self.assertTrue(result.requires_review)
        self.assertEqual(result.alternative_transcript, "Type Big Buck Bunny into the Search box")
        self.assertFalse(is_auto_submit_confident(result))

    def test_japanese_asr_consensus_ignores_spacing_between_cjk_words(self):
        class Multilingual:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("検索欄 に 猫の動画 と入力", "ja", 0.98, 0.4)

        class Japanese:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("検索欄に猫の動画と入力", "ja", 1.0, 0.3)

        class EnglishVerifier:
            def transcribe(self, _samples, _sample_rate):
                raise AssertionError("English verifier must not run for Japanese")

        result = LanguageRoutedSpeechRecognizer(Multilingual(), Japanese(), EnglishVerifier()).transcribe(
            np.ones(16000, dtype=np.float32), 16000
        )

        self.assertFalse(result.requires_review)

    def test_japanese_backend_failure_blocks_automatic_language_routing(self):
        class Multilingual:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("", "ja", 0.99, 0.4, None, 0.01)

        class Japanese:
            def transcribe(self, _samples, _sample_rate):
                raise RuntimeError("backend failed")

        result = LanguageRoutedSpeechRecognizer(Multilingual(), Japanese()).transcribe(
            np.ones(160, dtype=np.float32), 16000
        )
        self.assertEqual(result.text, "")
        self.assertEqual(result.language, "und")
        self.assertFalse(is_auto_submit_confident(result))

    def test_japanese_route_uses_reazon_transcript_after_whisper_language_detection(self):
        decoded = []

        class Model:
            def transcribe(self, _audio, **_kwargs):
                def segments():
                    decoded.append(True)
                    yield type("Segment", (), {
                        "text": "incorrect discarded text",
                        "avg_logprob": -0.1,
                        "no_speech_prob": 0.01,
                    })()

                return segments(), type(
                    "Info", (), {"language": "ja", "language_probability": 0.98}
                )()

        class Japanese:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("日本語の結果", "ja", 1.0, 0.1, -0.2, 0.0)

        routed = LanguageRoutedSpeechRecognizer(LocalJapaneseASR(model=Model()), Japanese())
        result = routed.transcribe(np.ones(16000, dtype=np.float32), 16000)

        self.assertEqual(result.text, "日本語の結果")
        self.assertEqual(result.language, "ja")
        self.assertAlmostEqual(result.language_probability, 0.98)
        self.assertEqual(result.max_no_speech_probability, 0.01)
        self.assertTrue(result.requires_review)
        self.assertFalse(is_auto_submit_confident(result))
        self.assertEqual(decoded, [True])

    def test_english_route_consumes_the_same_whisper_segments_after_language_detection(self):
        decoded = []

        class Model:
            def transcribe(self, _audio, **_kwargs):
                def segments():
                    decoded.append(True)
                    yield type("Segment", (), {
                        "text": "English command",
                        "avg_logprob": -0.2,
                        "no_speech_prob": 0.01,
                    })()

                return segments(), type(
                    "Info", (), {"language": "en", "language_probability": 0.97}
                )()

        class Japanese:
            def transcribe(self, _samples, _sample_rate):
                raise AssertionError("Japanese backend must not run for English")

        routed = LanguageRoutedSpeechRecognizer(LocalJapaneseASR(model=Model()), Japanese())
        result = routed.transcribe(np.ones(16000, dtype=np.float32), 16000)

        self.assertEqual(result.text, "English command")
        self.assertEqual(result.language, "en")
        self.assertEqual(decoded, [True])


class FakeVAD:
    def __init__(self, speech_frames):
        self._speech_frames = iter(speech_frames)

    def is_speech(self, frame, sample_rate):
        self.last_frame = frame
        self.last_rate = sample_rate
        return next(self._speech_frames, False)


class FakeWhisperModel:
    def __init__(self):
        self.seen = None

    def transcribe(self, audio, **kwargs):
        self.seen = (audio, kwargs)
        return iter([type("Segment", (), {
            "text": "音声のテストです。",
            "avg_logprob": -0.2,
            "no_speech_prob": 0.01,
        })()]), type(
            "Info", (), {"language": "ja", "language_probability": 0.99}
        )()


class SpeechTests(unittest.TestCase):
    def test_pcm_audio_is_encoded_as_short_mono_wav_in_memory(self):
        import wave
        from io import BytesIO

        encoded = pcm16_wav_bytes(np.array([0.0, 0.5, -0.5], dtype=np.float32))
        with wave.open(BytesIO(encoded), "rb") as audio:
            self.assertEqual((audio.getnchannels(), audio.getframerate(), audio.getsampwidth()), (1, 16000, 2))
            self.assertEqual(audio.getnframes(), 3)

    def test_live_transcription_keeps_only_the_current_segment_audio_for_d1(self):
        captured = []

        class FakeASR:
            def transcribe(self, _samples, _sample_rate):
                return ASRResult("open downloads", "en", 0.99, 0.1, -0.2, 0.01)

        listener = ContinuousVoiceListener(
            FakeASR(), captured.append, lambda _status: None, lambda _error: self.fail(_error)
        )
        listener._recognize(np.zeros(3200, dtype=np.float32))

        self.assertEqual(len(captured), 1)
        self.assertTrue(captured[0].audio_wav.startswith(b"RIFF"))
        self.assertEqual(captured[0].text, "open downloads")

    def test_input_meter_holds_recent_peak_and_expires_without_retaining_audio(self):
        meter = RmsPeakHold(hold_seconds=2.0)

        self.assertAlmostEqual(meter.update(0.2, now=10.0), 0.2)
        self.assertAlmostEqual(meter.update(0.05, now=11.0), 0.2)
        self.assertAlmostEqual(meter.update(0.0, now=12.1), 0.0)

    def test_input_meter_clamps_levels_and_can_reset_when_microphone_pauses(self):
        meter = RmsPeakHold()

        self.assertEqual(meter.update(1.5, now=1.0), 1.0)
        meter.reset()
        self.assertEqual(meter.update(-1.0, now=1.1), 0.0)

    def test_quiet_speech_is_normalized_for_asr_but_silence_and_loud_audio_are_not_amplified(self):
        quiet = np.full(1600, 0.004, dtype=np.float32)
        boosted = normalize_speech_level(quiet)
        self.assertAlmostEqual(rms_input_level(boosted), 0.064, places=3)
        self.assertAlmostEqual(rms_input_level(quiet), 0.004, places=3)
        silence = np.zeros(1600, dtype=np.float32)
        np.testing.assert_array_equal(normalize_speech_level(silence), silence)
        loud = np.full(1600, 0.2, dtype=np.float32)
        np.testing.assert_array_equal(normalize_speech_level(loud), loud)

    def test_listener_sends_same_gain_adjusted_audio_to_asr_and_d1(self):
        captured = {}
        results = []

        class FakeASR:
            def transcribe(self, samples, _sample_rate):
                captured["asr_rms"] = rms_input_level(samples)
                return ASRResult("quiet speech", "en", 0.9, 0.1)

        listener = ContinuousVoiceListener(
            FakeASR(), results.append, lambda _status: None,
            lambda _error: self.fail(_error),
        )
        listener._recognize(np.full(1600, 0.004, dtype=np.float32))
        self.assertAlmostEqual(captured["asr_rms"], 0.064, places=3)
        self.assertAlmostEqual(rms_input_level(
            np.frombuffer(results[0].audio_wav[44:], dtype="<i2").astype(np.float32) / 32767.0
        ), 0.064, places=3)

    def test_missing_packaged_asr_dependency_fails_with_actionable_message(self):
        asr = LocalJapaneseASR()
        with patch("lightbrowse.speech.WhisperModel", None):
            with self.assertRaisesRegex(RuntimeError, "Could not load the local faster-whisper"):
                asr._load_model()

    def test_resample_converts_48khz_mono_to_16khz_without_disk_io(self):
        source = np.sin(np.arange(4800, dtype=np.float32) * 0.03)

        result = resample_pcm(source, 48000, 16000)

        self.assertEqual(result.dtype, np.float32)
        self.assertEqual(len(result), 1600)

    def test_stream_uses_native_device_rate_and_a_30ms_block(self):
        config = input_stream_config(48000)

        self.assertEqual(config, {"samplerate": 48000, "channels": 1, "blocksize": 1440})

    def test_listener_opens_device_at_its_native_rate(self):
        stream_options = {}

        class FakeStream:
            def __init__(self, **kwargs):
                stream_options.update(kwargs)

            def start(self):
                pass

            def stop(self):
                pass

            def close(self):
                pass

        class FakeVAD:
            def __init__(self, _mode):
                pass

            def is_speech(self, _frame, _sample_rate):
                return False

        fake_sounddevice = types.SimpleNamespace(
            query_devices=lambda _device, _kind: {"default_samplerate": 44100},
            InputStream=FakeStream,
        )
        fake_webrtcvad = types.SimpleNamespace(Vad=FakeVAD)
        listener = ContinuousVoiceListener(
            LocalJapaneseASR(model=FakeWhisperModel()),
            lambda _result: None,
            lambda _status: None,
            lambda _error: None,
            input_device=7,
        )

        with patch.dict(sys.modules, {"sounddevice": fake_sounddevice, "webrtcvad": fake_webrtcvad}):
            listener.start()
            listener.stop()

        self.assertEqual(stream_options["device"], 7)
        self.assertEqual(stream_options["samplerate"], 44100)
        self.assertEqual(stream_options["blocksize"], 1323)

    def test_input_device_enumeration_excludes_output_only_devices(self):
        fake_sounddevice = types.SimpleNamespace(
            query_devices=lambda: [
                {"name": "USB Mic", "max_input_channels": 1, "hostapi": 0},
                {"name": "Speakers", "max_input_channels": 0, "hostapi": 0},
            ],
            query_hostapis=lambda: [{"name": "WASAPI"}],
        )

        with patch.dict(sys.modules, {"sounddevice": fake_sounddevice}):
            devices = available_input_devices()

        self.assertEqual(devices, [(0, "USB Mic — WASAPI")])

    def test_native_44100hz_capture_frame_becomes_one_16khz_vad_frame(self):
        capture_frame = np.ones(1323, dtype=np.float32)

        frame = input_frame_for_vad(capture_frame, 44100)

        self.assertEqual(len(frame), 480)
        self.assertEqual(frame.dtype, np.float32)

    def test_microphone_rms_level_is_zero_for_silence_and_matches_known_signal(self):
        self.assertEqual(rms_input_level(np.zeros(480, dtype=np.float32)), 0.0)
        signal = np.array([-0.5, 0.5], dtype=np.float32)
        self.assertAlmostEqual(rms_input_level(signal), 0.5)

    def test_local_asr_auto_detects_language_and_returns_visible_transcript_metadata(self):
        model = FakeWhisperModel()
        asr = LocalJapaneseASR(model=model)

        result = asr.transcribe(np.ones(16000, dtype=np.float32), 16000)

        self.assertEqual(result.text, "音声のテストです。")
        self.assertEqual(result.language, "ja")
        self.assertAlmostEqual(result.language_probability, 0.99)
        self.assertAlmostEqual(result.average_log_probability, -0.2)
        self.assertAlmostEqual(result.max_no_speech_probability, 0.01)
        self.assertIsNone(model.seen[1]["language"])

    def test_auto_submit_requires_supported_language_and_good_asr_quality(self):
        good = ASRResult("検索して", "ja", 0.99, 0.1, -0.4, 0.02)
        self.assertTrue(is_auto_submit_confident(good))
        self.assertFalse(is_auto_submit_confident(ASRResult("", "ja", 1.0, 0, -0.1, 0.0)))
        self.assertFalse(is_auto_submit_confident(ASRResult("text", "ja", 0.49, 0.1, -0.1, 0.0)))
        self.assertFalse(is_auto_submit_confident(ASRResult("text", "ja", 0.99, 0.1, -1.01, 0.0)))
        self.assertFalse(is_auto_submit_confident(ASRResult("text", "ja", 0.99, 0.1, -0.1, 0.6)))
        self.assertTrue(is_auto_submit_confident(ASRResult("open downloads", "en", 0.99, 0.1, -0.1, 0.0)))
        self.assertFalse(is_auto_submit_confident(ASRResult("bonjour", "fr", 0.99, 0.1, -0.1, 0.0)))
        for language, log_probability, silence in (
            (float("inf"), -0.1, 0.0),
            (0.99, 0.01, 0.0),
            (0.99, -0.1, -0.01),
            (0.99, -0.1, float("nan")),
        ):
            with self.subTest(language=language, log_probability=log_probability, silence=silence):
                self.assertFalse(is_auto_submit_confident(ASRResult("検索して", "ja", language, 0.1, log_probability, silence)))

    def test_voice_segmenter_emits_after_silence_and_discards_short_noise(self):
        # 20 ms frames. Speech needs >=40 ms and ends after 40 ms silence.
        vad = FakeVAD([False, True, True, False, False, True, False, False])
        segments = []
        segmenter = VoiceActivitySegmenter(
            vad=vad,
            on_segment=segments.append,
            sample_rate=16000,
            frame_ms=20,
            silence_ms=40,
            min_speech_ms=40,
            pre_roll_ms=0,
        )
        frame = np.ones(320, dtype=np.float32)

        for _ in range(8):
            segmenter.feed(frame)

        self.assertEqual(len(segments), 1)
        self.assertEqual(len(segments[0]), 1280)  # includes 40 ms trailing silence
        self.assertEqual(vad.last_rate, 16000)

    def test_voice_segmenter_keeps_preroll_before_detected_speech_onset(self):
        vad = FakeVAD([False, False, True, True, False, False])
        segments = []
        segmenter = VoiceActivitySegmenter(
            vad=vad,
            on_segment=segments.append,
            sample_rate=16000,
            frame_ms=20,
            silence_ms=40,
            min_speech_ms=40,
            pre_roll_ms=40,
        )
        frames = [np.full(320, index, dtype=np.float32) for index in range(1, 7)]

        for frame in frames:
            segmenter.feed(frame)

        self.assertEqual(len(segments), 1)
        self.assertEqual(len(segments[0]), 6 * 320)
        self.assertEqual(
            [int(segments[0][index * 320]) for index in range(6)],
            [1, 2, 3, 4, 5, 6],
        )

    def test_voice_segmenter_does_not_duplicate_pre_roll_after_max_length_split(self):
        vad = FakeVAD([True, True, True, True])
        segments = []
        segmenter = VoiceActivitySegmenter(
            vad=vad,
            on_segment=segments.append,
            sample_rate=16000,
            frame_ms=20,
            silence_ms=80,
            min_speech_ms=20,
            max_segment_ms=40,
            pre_roll_ms=40,
        )
        frames = [np.full(320, index, dtype=np.float32) for index in range(1, 5)]

        for frame in frames:
            segmenter.feed(frame)

        self.assertEqual(len(segments), 2)
        self.assertEqual([[int(s[index]) for index in (0, 320)] for s in segments], [[1, 2], [3, 4]])


if __name__ == "__main__":
    unittest.main()
