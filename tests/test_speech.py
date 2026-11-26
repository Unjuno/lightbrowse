import unittest
import sys
import types
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from lightbrowse.asr_assets import (
    ASR_FILES, ASR_MODEL_ENV, ASR_REPO, ASR_REVISION, MissingASRModel,
    configured_asr_model, installed_asr_model,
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
)


class ASRModelProvisioningTests(unittest.TestCase):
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

    def test_local_asr_forces_japanese_and_returns_visible_transcript_metadata(self):
        model = FakeWhisperModel()
        asr = LocalJapaneseASR(model=model)

        result = asr.transcribe(np.ones(16000, dtype=np.float32), 16000)

        self.assertEqual(result.text, "音声のテストです。")
        self.assertEqual(result.language, "ja")
        self.assertAlmostEqual(result.language_probability, 0.99)
        self.assertAlmostEqual(result.average_log_probability, -0.2)
        self.assertAlmostEqual(result.max_no_speech_probability, 0.01)
        self.assertEqual(model.seen[1]["language"], "ja")

    def test_auto_submit_requires_nonempty_japanese_and_good_asr_quality(self):
        good = ASRResult("検索して", "ja", 0.99, 0.1, -0.4, 0.02)
        self.assertTrue(is_auto_submit_confident(good))
        self.assertFalse(is_auto_submit_confident(ASRResult("", "ja", 1.0, 0, -0.1, 0.0)))
        self.assertFalse(is_auto_submit_confident(ASRResult("text", "ja", 0.49, 0.1, -0.1, 0.0)))
        self.assertFalse(is_auto_submit_confident(ASRResult("text", "ja", 0.99, 0.1, -1.01, 0.0)))
        self.assertFalse(is_auto_submit_confident(ASRResult("text", "ja", 0.99, 0.1, -0.1, 0.6)))
        self.assertFalse(is_auto_submit_confident(ASRResult("text", "en", 0.99, 0.1, -0.1, 0.0)))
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
        )
        frame = np.ones(320, dtype=np.float32)

        for _ in range(8):
            segmenter.feed(frame)

        self.assertEqual(len(segments), 1)
        self.assertEqual(len(segments[0]), 1280)  # includes 40 ms trailing silence
        self.assertEqual(vad.last_rate, 16000)


if __name__ == "__main__":
    unittest.main()
