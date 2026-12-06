import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.live_tts_microphone_smoke import (
    resolve_smoke_asr_store,
    run_voice_test_app,
    smoke_deadline_reached,
)


class LiveTtsReplayHarnessTests(unittest.TestCase):
    def test_default_asr_store_follows_application_model_store(self):
        with patch.dict("os.environ", {"LIGHTBROWSE_MODELS_DIR": "D:/external-models"}):
            self.assertEqual(
                resolve_smoke_asr_store(),
                Path("D:/external-models/asr"),
            )

    def test_explicit_asr_store_overrides_application_model_store(self):
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temporary:
            explicit = Path(temporary)
            with patch.dict("os.environ", {"LIGHTBROWSE_MODELS_DIR": "D:/external-models"}):
                self.assertEqual(resolve_smoke_asr_store(explicit), explicit.resolve())

    def test_cold_start_uses_startup_deadline_before_audio_arrives(self):
        self.assertFalse(smoke_deadline_reached(
            run_started_at=0, input_started_at=None, now=150,
            startup_timeout=300, task_timeout=100,
        ))
        self.assertTrue(smoke_deadline_reached(
            run_started_at=0, input_started_at=None, now=300,
            startup_timeout=300, task_timeout=100,
        ))

    def test_task_deadline_starts_with_audio_not_model_cold_start(self):
        self.assertFalse(smoke_deadline_reached(
            run_started_at=0, input_started_at=140, now=239.9,
            startup_timeout=300, task_timeout=100,
        ))
        self.assertTrue(smoke_deadline_reached(
            run_started_at=0, input_started_at=140, now=240,
            startup_timeout=300, task_timeout=100,
        ))

    def test_file_input_is_patched_before_microphone_start_and_event_loop(self):
        class FakeWindow:
            def __init__(self):
                self.input_stream = None
                self.sample_rate = None

            def _start_microphone(self):
                import sounddevice

                self.sample_rate = sounddevice.query_devices(None, "input")["default_samplerate"]
                self.input_stream = sounddevice.InputStream(samplerate=self.sample_rate)

        class FakeApp:
            def __init__(self, window):
                self.window = window

            def exec(self):
                self.window.input_stream.start()

        class FakeFileInput:
            def __init__(self, **kwargs):
                self.sample_rate = kwargs["samplerate"]
                self.started = False

            def start(self):
                self.started = True

        window = FakeWindow()
        app = FakeApp(window)

        run_voice_test_app(app, window, replay_samples=[0.25], file_input_stream=FakeFileInput)

        self.assertEqual(window.sample_rate, 16000)
        self.assertIsInstance(window.input_stream, FakeFileInput)
        self.assertTrue(window.input_stream.started)


if __name__ == "__main__":
    unittest.main()
