import unittest

from scripts.live_tts_microphone_smoke import run_voice_test_app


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
