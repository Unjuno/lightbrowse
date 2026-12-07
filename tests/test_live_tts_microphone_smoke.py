import unittest

from scripts.live_tts_microphone_smoke import readiness_snapshot, run_voice_test_app


class ReadinessSnapshotTests(unittest.TestCase):
    def test_reports_startup_state_without_audio_or_transcript(self):
        class FakeLabel:
            def __init__(self, text):
                self._text = text

            def text(self):
                return self._text

        class FakeWindow:
            listen_label = FakeLabel("Microphone: loading local ASR")
            model_label = FakeLabel("D1: model ready")
            _server_ready = True
            _listener = None

        self.assertEqual(
            readiness_snapshot(FakeWindow()),
            {
                "microphone_status": "Microphone: loading local ASR",
                "model_status": "D1: model ready",
                "d1_server_ready": True,
                "listener_created": False,
                "listener_running": False,
                "microphone_stream_open": False,
            },
        )


class LiveTtsReplayHarnessTests(unittest.TestCase):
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
