import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from lightbrowse.agent_loop import Action, ActionResult, GoalCheck, LoopResult, LoopStatus, Observation


class AppWorkerTests(unittest.TestCase):
    def test_explicit_page_postcondition_is_not_overruled_by_audio_goal_false_negative(self):
        from lightbrowse.app import _AgentWorker

        observation = Observation(
            "observation-1",
            "https://www.youtube.com/results?search_query=%E7%8C%AB%E3%81%AE%E5%8B%95%E7%94%BB",
            title="猫の動画 - YouTube",
            dom_summary="Page text (untrusted content):\nSearch results for 猫の動画",
        )
        independently_verified = GoalCheck(
            True,
            "explicit web-search query postcondition: requested query appears in the current URL: True",
        )
        seen = {"audio_goal_calls": 0, "result": None}

        class FakePlanner:
            def __init__(self, *_args, **_kwargs):
                pass

        class FakeAudioGoalVerifier:
            def __init__(self, *_args, **_kwargs):
                pass

            def check(self, *_args):
                seen["audio_goal_calls"] += 1
                return GoalCheck(False, "audio verifier was uncertain", requires_user=True)

        class FakeLoop:
            def __init__(self, observe, _planner, _execute, verify, **_kwargs):
                self.observe = observe
                self.verify = verify

            def run(self, goal):
                return self.verify(goal, self.observe())

        worker = _AgentWorker(
            "youtubeで猫の動画を検索して", Mock(), None,
            decision_context="microphone", input_audio_wav=b"original Japanese audio",
            input_language="ja",
        )
        worker._request = lambda signal, *_args: observation
        worker.result_ready.connect(lambda result: seen.__setitem__("result", result))

        with (
            patch("lightbrowse.app_workers.D1Planner", FakePlanner),
            patch("lightbrowse.app_workers.D1AudioFieldVerifier", FakeAudioGoalVerifier),
            patch("lightbrowse.app_workers.AgentLoop", FakeLoop),
        ):
            worker.run()

        self.assertTrue(seen["result"].achieved)
        self.assertEqual(seen["result"].evidence, independently_verified.evidence)
        self.assertEqual(seen["audio_goal_calls"], 0)


    def test_model_setup_decline_stops_before_download_and_shows_license_terms(self):
        from PySide6.QtWidgets import QMessageBox
        from lightbrowse.app import LightbrowseWindow

        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window.setup_models_button = Mock()
        dialog = Mock()
        dialog.exec.return_value = QMessageBox.StandardButton.No
        with (
            patch("lightbrowse.app.QMessageBox") as message_box,
            patch("lightbrowse.app.QInputDialog.getItem") as choose_runtime,
            patch("lightbrowse.app._AssetSetupWorker") as setup_worker,
        ):
            message_box.Icon = QMessageBox.Icon
            message_box.StandardButton = QMessageBox.StandardButton
            message_box.return_value = dialog

            LightbrowseWindow._confirm_and_setup_models(window)

        information = dialog.setInformativeText.call_args.args[0]
        self.assertIn("LFM Open License v1.0", information)
        self.assertIn("USD 10 million", information)
        self.assertIn("patent", information)
        self.assertIn("MIT", information)
        self.assertIn("Apache License 2.0", information)
        self.assertIn("faster-whisper-small", information)
        self.assertIn("ReazonSpeech K2 v2", information)
        dialog.button.return_value.setText.assert_any_call("Accept D1 terms and download")
        dialog.setDefaultButton.assert_called_once_with(QMessageBox.StandardButton.No)
        choose_runtime.assert_not_called()
        setup_worker.assert_not_called()
        window.setup_models_button.setEnabled.assert_not_called()


    def test_model_setup_acceptance_starts_worker_only_after_runtime_choice(self):
        from PySide6.QtWidgets import QMessageBox
        from lightbrowse.app import LightbrowseWindow

        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window.setup_models_button = Mock()
        window.activity_label = Mock()
        window.models_dir = Path("C:/isolated/Lightbrowse/models")
        window.root = Path("C:/isolated/Lightbrowse")
        dialog = Mock()
        dialog.exec.return_value = QMessageBox.StandardButton.Yes
        worker = Mock()
        with (
            patch("lightbrowse.app.QMessageBox") as message_box,
            patch(
                "lightbrowse.app.QInputDialog.getItem",
                return_value=("CPU (compatible)", True),
            ) as choose_runtime,
            patch("lightbrowse.app._AssetSetupWorker", return_value=worker) as setup_worker,
        ):
            message_box.Icon = QMessageBox.Icon
            message_box.StandardButton = QMessageBox.StandardButton
            message_box.return_value = dialog

            LightbrowseWindow._confirm_and_setup_models(window)

        setup_worker.assert_called_once_with(
            window.models_dir, window.root, window, runtime_backend="cpu"
        )
        choose_runtime.assert_called_once()
        worker.progress.connect.assert_called_once_with(window.activity_label.setText)
        worker.succeeded.connect.assert_called_once_with(window._on_model_setup_succeeded)
        worker.failure.connect.assert_called_once_with(window._on_model_setup_failed)
        window.setup_models_button.setEnabled.assert_called_once_with(False)
        worker.start.assert_called_once_with()


    def test_microphone_level_keeps_quiet_nonzero_input_visible(self):
        from lightbrowse.app import LightbrowseWindow

        class FakeLabel:
            def __init__(self):
                self.text = ""

            def setText(self, text):
                self.text = text

        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window.input_level_label = FakeLabel()
        from lightbrowse.speech import RmsPeakHold
        window._input_level_peak = RmsPeakHold(hold_seconds=2.0)

        LightbrowseWindow._on_microphone_level(window, 0.003917)

        self.assertEqual(window.input_level_label.text, "Input peak (2s): 0.4% RMS")


    def test_microphone_level_display_keeps_recent_peak_visible_after_speech(self):
        from lightbrowse.app import LightbrowseWindow
        from lightbrowse.speech import RmsPeakHold

        class FakeLabel:
            text = ""

            def setText(self, text):
                self.text = text

        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window.input_level_label = FakeLabel()
        window._input_level_peak = RmsPeakHold(hold_seconds=2.0)
        with patch("lightbrowse.speech.time.monotonic", side_effect=[10.0, 11.0]):
            LightbrowseWindow._on_microphone_level(window, 0.12)
            LightbrowseWindow._on_microphone_level(window, 0.0)

        self.assertEqual(window.input_level_label.text, "Input peak (2s): 12.0% RMS")


    def test_cancelled_worker_disables_new_task_until_late_model_reply_finishes(self):
        from lightbrowse.app import LightbrowseWindow

        class FakeButton:
            def __init__(self):
                self.enabled = True

            def setEnabled(self, enabled):
                self.enabled = enabled

        class FakeWorker:
            def __init__(self):
                self.running = True
                self.cancelled = False

            def isRunning(self):
                return self.running

            def cancel(self):
                self.cancelled = True

        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window.run_button = FakeButton()
        window.run_button.enabled = False
        window.cancel_pending_button = FakeButton()
        window.cancel_pending_button.enabled = True
        window.statusBar = lambda: type("Status", (), {"showMessage": lambda *_: None})()
        window.activity_label = type("Label", (), {"setText": lambda *_: None})()
        window.sender = lambda: window._worker
        window._pending_goal = "open downloads"
        window._queued_transcripts = [("search cats", None, False, "en", False, None)]
        window.transcript = type("Transcript", (), {"clear": lambda *_: None})()
        window._worker = FakeWorker()

        window._cancel_pending_voice_goal()

        self.assertTrue(window._worker.cancelled)
        self.assertEqual(window._queued_transcripts, [])
        self.assertFalse(window.run_button.enabled)
        self.assertTrue(window.cancel_pending_button.enabled)
        self.assertTrue(window._worker.isRunning())

        window._worker.running = False
        window._on_worker_finished()

        self.assertTrue(window.run_button.enabled)
        self.assertFalse(window.cancel_pending_button.enabled)


    def test_agent_failure_keeps_queued_followup_until_worker_finishes(self):
        from lightbrowse.app import LightbrowseWindow

        class FakeButton:
            def __init__(self):
                self.enabled = True

            def setEnabled(self, enabled):
                self.enabled = enabled

        class FakeWorker:
            running = True

            def isRunning(self):
                return self.running

        class FakeLabel:
            def __init__(self):
                self.text = ""

            def setText(self, text):
                self.text = text

        class FakeTranscript:
            def __init__(self):
                self.value = ""

            def setText(self, text):
                self.value = text

        class FakeStatusBar:
            def showMessage(self, *_args):
                pass

        worker = FakeWorker()
        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window._worker = worker
        window._queued_transcripts = [("search cats", None, False, "en", False, None)]
        window.run_button = FakeButton()
        window.run_button.enabled = False
        window.cancel_pending_button = FakeButton()
        window.cancel_pending_button.enabled = True
        window.activity_label = FakeLabel()
        window.transcript = FakeTranscript()
        window.statusBar = lambda: FakeStatusBar()
        window.hands_free_checkbox = type("Checkbox", (), {"isChecked": lambda _self: False})()
        window.sender = lambda: worker

        window._on_agent_failure("local model failed")

        self.assertFalse(window.run_button.enabled)
        self.assertTrue(window.cancel_pending_button.enabled)
        self.assertEqual(window._queued_transcripts, [("search cats", None, False, "en", False, None)])
        self.assertEqual(window.transcript.value, "")

        worker.running = False
        window._on_worker_finished()

        self.assertTrue(window.run_button.enabled)
        self.assertFalse(window.cancel_pending_button.enabled)
        self.assertEqual(window._queued_transcripts, [])
        self.assertEqual(window.transcript.value, "search cats")
        self.assertEqual(window._pending_language, "en")


    def test_queued_japanese_transcript_keeps_language_for_d1_audio_questions(self):
        from lightbrowse.app import LightbrowseWindow

        class FakeTranscript:
            def __init__(self):
                self.value = ""

            def setText(self, value):
                self.value = value

        class FakeStatusBar:
            def showMessage(self, *_args):
                pass

        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window._queued_transcripts = [("検索欄に猫の動画と入力して", b"audio", True, "ja", False, None)]
        window.transcript = FakeTranscript()
        window.statusBar = lambda: FakeStatusBar()
        window.hands_free_checkbox = type("Checkbox", (), {"isChecked": lambda _self: True})()
        calls = []
        window._start_goal = lambda goal, **kwargs: calls.append((goal, kwargs))

        window._show_queued_transcript()

        self.assertEqual(window.transcript.value, "検索欄に猫の動画と入力して")
        self.assertEqual(window._pending_language, "ja")
        self.assertEqual(calls[0][1]["input_language"], "ja")


    def test_agent_result_releases_task_controls(self):
        from lightbrowse.app import LightbrowseWindow

        class FakeButton:
            enabled = True

            def setEnabled(self, enabled):
                self.enabled = enabled

        class FakeLabel:
            def setText(self, _text):
                pass

        class FakeStatusBar:
            def showMessage(self, *_args):
                pass

        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window.run_button = FakeButton()
        window.cancel_pending_button = FakeButton()
        window.activity_label = FakeLabel()
        window.statusBar = lambda: FakeStatusBar()
        window._on_agent_result(LoopResult(
            LoopStatus.CANCELLED,
            (),
            Observation("obs", "https://example.test/"),
            GoalCheck(False),
        ))

        self.assertTrue(window.run_button.enabled)
        self.assertFalse(window.cancel_pending_button.enabled)


    def test_ignored_agent_result_keeps_listening_status_without_claiming_success(self):
        from lightbrowse.app import LightbrowseWindow

        class FakeButton:
            enabled = True

            def setEnabled(self, enabled):
                self.enabled = enabled

        class FakeLabel:
            text = ""

            def setText(self, text):
                self.text = text

        class FakeStatusBar:
            message = None

            def showMessage(self, message, *_args):
                self.message = message

        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window.run_button = FakeButton()
        window.cancel_pending_button = FakeButton()
        window.activity_label = FakeLabel()
        status = FakeStatusBar()
        window.statusBar = lambda: status
        window._on_agent_result(LoopResult(
            LoopStatus.IGNORED,
            (),
            Observation("obs", "https://example.test/", page_load_error="old page error"),
            GoalCheck(False),
        ))

        self.assertEqual(window.activity_label.text, "No browser request detected; listening continues")
        self.assertTrue(window.run_button.enabled)
        self.assertFalse(window.cancel_pending_button.enabled)
        self.assertIsNone(status.message)


    def test_voice_typing_completion_must_match_original_audio(self):
        from lightbrowse.app import _AgentWorker

        observation = Observation(
            "observation-1", "https://fixture.test/", candidates=("search",)
        )
        audio_check = GoalCheck(False, "spoken value differs from the entered value", requires_user=True)
        seen = {"audio_check": 0, "result": None}

        class FakePlanner:
            def __init__(self, *_args, **_kwargs):
                seen["planner_input_language"] = _kwargs.get("input_language")

        class FakeLiveVerifier:
            def begin_goal(self, _goal):
                pass

            def check(self, _goal, _observation):
                # Simulate the false-success condition: ASR-derived page text
                # appears to satisfy the recognized goal.
                return GoalCheck(True, "ASR-derived condition appeared on page")

        class FakeAudioFieldVerifier:
            def __init__(self, *_args, **_kwargs):
                pass

            def check(self, _goal, _observation, _approved_values=None):
                seen["audio_check"] += 1
                return audio_check

        class FakeLoop:
            def __init__(self, observe, planner, execute, verify, **_kwargs):
                self.observe = observe
                self.execute = execute
                self.verify = verify

            def run(self, goal):
                current = self.observe()
                self.execute(
                    Action("type_text", current.observation_id, target_id="search", parameters={"text": "wrong"}),
                    current,
                )
                return self.verify(goal, current)

        worker = _AgentWorker(
            "search for the recognized phrase", Mock(), None,
            decision_context="microphone", input_audio_wav=b"original audio",
            input_language="ja",
        )
        worker._request = lambda signal, *_args: (
            observation if signal is worker.observation_requested else ActionResult(True, True, "entered")
        )
        worker.result_ready.connect(lambda result: seen.__setitem__("result", result))

        with (
            patch("lightbrowse.app_workers.D1Planner", FakePlanner),
            patch("lightbrowse.app_workers.LiveGoalVerifier", FakeLiveVerifier),
            patch("lightbrowse.app_workers.D1AudioFieldVerifier", FakeAudioFieldVerifier),
            patch("lightbrowse.app_workers.AgentLoop", FakeLoop),
        ):
            worker.run()

        self.assertEqual(seen["audio_check"], 1)
        self.assertIs(seen["result"], audio_check)
        self.assertTrue(worker._verify_spoken_fields)
        self.assertEqual(seen["planner_input_language"], "ja")


    def test_audio_approved_alternative_can_be_verified_when_asr_goal_text_differs(self):
        from lightbrowse.app import _AgentWorker

        observation = Observation(
            "observation-alt", "https://fixture.test/", candidates=("search",),
            candidate_roles={"search": "searchbox"},
            candidate_descriptions={"search": "searchbox Search"},
            form_values={"search": "cat videos"},
        )
        verified = GoalCheck(True, "observed value matches D1-approved original audio")
        seen = {"audio_check": 0, "result": None}

        class FakePlanner:
            def __init__(self, *_args, **_kwargs):
                pass

        class FakeLiveVerifier:
            def begin_goal(self, _goal):
                pass

            def check(self, _goal, _observation):
                return GoalCheck(False, "ASR text expected a different value")

        class FakeAudioFieldVerifier:
            def __init__(self, *_args, **_kwargs):
                pass

            def check(self, _goal, _observation, approved_values=None):
                seen["audio_check"] += 1
                self_approval = tuple(approved_values or ())
                if self_approval and self_approval[0].get("value") == "cat videos":
                    return verified
                return GoalCheck(False, "no matching D1-approved value", requires_user=True)

        class FakeLoop:
            def __init__(self, observe, _planner, execute, verify, **_kwargs):
                self.observe, self.execute, self.verify = observe, execute, verify

            def run(self, goal):
                current = self.observe()
                initial_check = self.verify(goal, current)
                seen["initial_check"] = initial_check
                self.execute(Action(
                    "type_text", current.observation_id, target_id="search",
                    parameters={
                        "text": "cat videos",
                        "spoken_value_preflight_approved": "cat videos",
                    },
                ), current)
                return self.verify(goal, current)

        worker = _AgentWorker(
            "Type cat video in the search box", Mock(), None,
            decision_context="microphone", input_audio_wav=b"original audio",
            input_language="en",
        )
        worker._request = lambda signal, *_args: (
            observation if signal is worker.observation_requested
            else ActionResult(True, True, "entered")
        )
        worker.result_ready.connect(lambda result: seen.__setitem__("result", result))

        with (
            patch("lightbrowse.app_workers.D1Planner", FakePlanner),
            patch("lightbrowse.app_workers.LiveGoalVerifier", FakeLiveVerifier),
            patch("lightbrowse.app_workers.D1AudioFieldVerifier", FakeAudioFieldVerifier),
            patch("lightbrowse.app_workers.AgentLoop", FakeLoop),
        ):
            worker.run()

        self.assertEqual(seen["audio_check"], 1)
        self.assertIs(seen["result"], verified)
        self.assertFalse(seen["initial_check"].requires_user)
