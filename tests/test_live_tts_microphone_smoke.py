import unittest

from lightbrowse.agent_loop import Action, Observation
from scripts.live_tts_microphone_smoke import (
    is_allowed_media_pause_smoke_action,
    media_pause_fixture_passed,
    readiness_snapshot,
    run_voice_test_app,
)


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


class MediaPauseSmokeTests(unittest.TestCase):
    def setUp(self):
        self.observation = Observation(
            "fresh", "https://fixture.lightbrowse.test/", candidates=("video-1",),
            candidate_roles={"video-1": "video"},
            candidate_media_state={"video-1": {"paused": False}},
        )

    def test_allowlist_only_accepts_pause_on_a_fresh_playing_fixture_video(self):
        action = Action("media", "fresh", "video-1", {"command": "pause"})

        self.assertTrue(is_allowed_media_pause_smoke_action(action, self.observation))
        self.assertFalse(is_allowed_media_pause_smoke_action(
            Action("media", "fresh", "video-1", {"command": "play"}), self.observation
        ))
        self.assertFalse(is_allowed_media_pause_smoke_action(
            Action("click", "fresh", "video-1", {}), self.observation
        ))
        self.assertFalse(is_allowed_media_pause_smoke_action(
            Action("media", "fresh", "stale", {"command": "pause"}), self.observation
        ))
        already_paused = Observation(
            "fresh", "https://fixture.lightbrowse.test/", candidates=("video-1",),
            candidate_roles={"video-1": "video"},
            candidate_media_state={"video-1": {"paused": True}},
        )
        self.assertFalse(is_allowed_media_pause_smoke_action(action, already_paused))

    def test_media_fixture_requires_a_model_selected_action_and_verified_pause(self):
        self.assertTrue(media_pause_fixture_passed(
            recognized_goal_verified=True,
            selected_actions=["click", "media"],
            successful_actions=["media"],
            executed_actions=["media"],
        ))
        self.assertFalse(media_pause_fixture_passed(
            recognized_goal_verified=False,
            selected_actions=["media"],
            successful_actions=["media"],
            executed_actions=["media"],
        ))
        self.assertFalse(media_pause_fixture_passed(
            recognized_goal_verified=True,
            selected_actions=["media"],
            successful_actions=[],
            executed_actions=[],
        ))
        self.assertFalse(media_pause_fixture_passed(
            recognized_goal_verified=True,
            selected_actions=["click", "media"],
            successful_actions=["click", "media"],
            executed_actions=["click", "media"],
        ))


if __name__ == "__main__":
    unittest.main()
