import os
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from lightbrowse.app import DEFAULT_D1_ENDPOINT, resolve_models_directory
from lightbrowse.model_runtime import (
    _D1Server,
    _d1_server_start_lock,
    _parse_local_d1_endpoint,
    _running_model_matches,
    _select_runtime_candidates,
    _vulkan_runtime_has_device,
)
from lightbrowse.agent_loop import Action, ActionResult, GoalCheck, LoopResult, LoopStatus, Observation


class LocalD1EndpointTests(unittest.TestCase):
    def test_missing_local_model_updates_visible_d1_state_instead_of_staying_loading(self):
        from lightbrowse.app import LightbrowseWindow

        class MissingModelServer:
            def ensure_running(self, _report):
                raise RuntimeError("D1 local files are missing: model.gguf")

        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window._server = MissingModelServer()
        window._closing = threading.Event()
        window._server_ready = True
        window._signals = type("Signals", (), {"error": Mock()})()
        statuses = []
        window._report_model_status = statuses.append

        LightbrowseWindow._load_d1(window)

        self.assertFalse(window._server_ready)
        self.assertEqual(statuses, ["unavailable; check local model setup"])
        window._signals.error.emit.assert_called_once_with(
            "D1 setup: D1 local files are missing: model.gguf"
        )

    def test_model_status_clears_stale_ready_state_when_server_becomes_unavailable(self):
        from lightbrowse.app import LightbrowseWindow

        label = Mock()
        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window.model_label = label
        window._server_ready = True

        LightbrowseWindow._on_model_status(window, "unavailable; check local model setup")

        self.assertFalse(window._server_ready)
        label.setText.assert_called_once_with(
            "D1: unavailable; check local model setup"
        )

    def test_explicit_page_postcondition_is_not_overruled_by_audio_goal_false_negative(self):
        from lightbrowse.workers import _AgentWorker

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
            patch("lightbrowse.workers.D1Planner", FakePlanner),
            patch("lightbrowse.workers.D1AudioFieldVerifier", FakeAudioGoalVerifier),
            patch("lightbrowse.workers.AgentLoop", FakeLoop),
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
        window.cancel_setup_button = Mock()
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
        worker.cancelled.connect.assert_called_once_with(window._on_model_setup_cancelled)
        window.setup_models_button.setEnabled.assert_called_once_with(False)
        window.cancel_setup_button.setVisible.assert_called_once_with(True)
        worker.start.assert_called_once_with()

    def test_cancel_button_requests_worker_stop_and_preserves_retryable_ui(self):
        from lightbrowse.app import LightbrowseWindow

        worker = Mock()
        worker.isRunning.return_value = True
        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window._setup_worker = worker
        window.cancel_setup_button = Mock()
        window.activity_label = Mock()

        LightbrowseWindow._cancel_model_setup(window)

        worker.cancel.assert_called_once_with()
        window.cancel_setup_button.setEnabled.assert_called_once_with(False)
        window.activity_label.setText.assert_called_once_with(
            "Stopping model downloads; resumable data is kept"
        )

    def test_cancelled_setup_reenables_setup_for_retry(self):
        from lightbrowse.app import LightbrowseWindow

        window = LightbrowseWindow.__new__(LightbrowseWindow)
        window.cancel_setup_button = Mock()
        window.setup_models_button = Mock()
        window.activity_label = Mock()

        LightbrowseWindow._on_model_setup_cancelled(window)

        window.setup_models_button.setEnabled.assert_called_once_with(True)
        window.setup_models_button.setText.assert_called_once_with("Retry model setup")
        window.activity_label.setText.assert_called_once_with(
            "Model setup cancelled; resumable downloads are kept"
        )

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


    def test_same_process_model_server_startups_are_serialized(self):
        with tempfile.TemporaryDirectory() as directory, patch(
            "lightbrowse.model_runtime.tempfile.gettempdir", return_value=directory
        ):
            cancelled = threading.Event()
            first_entered = threading.Event()
            release_first = threading.Event()
            second_started = threading.Event()
            second_entered = threading.Event()

            def hold_first_startup():
                with _d1_server_start_lock(49321, time.monotonic() + 30, cancelled):
                    first_entered.set()
                    release_first.wait(10)

            def run_second_startup():
                second_started.set()
                with _d1_server_start_lock(49321, time.monotonic() + 30, cancelled):
                    second_entered.set()

            first = threading.Thread(target=hold_first_startup)
            second = threading.Thread(target=run_second_startup)
            first.start()
            self.assertTrue(first_entered.wait(1))
            second.start()
            self.assertTrue(second_started.wait(1))
            try:
                self.assertFalse(second_entered.is_set())
            finally:
                release_first.set()
            first.join(10)
            second.join(10)

            self.assertFalse(first.is_alive())
            self.assertFalse(second.is_alive())
            self.assertTrue(second_entered.is_set())

    def test_concurrent_server_ensure_starts_only_one_model_process(self):
        servers = (_D1Server(), _D1Server())
        for server in servers:
            server.port = 49322
            server.server_url = "http://127.0.0.1:49322"
        model_started = threading.Event()
        process = Mock()
        process.poll.return_value = None

        class HealthProbe:
            def open(self, url, timeout=1):
                if url.endswith("/health") and not model_started.is_set():
                    raise OSError("server is still starting")
                return BytesIO(b"healthy")

        reports = []
        failures = []

        def ensure(server):
            try:
                server.ensure_running(reports.append)
            except Exception as exc:
                failures.append(exc)

        with (
            patch.object(Path, "is_file", return_value=True),
            patch("lightbrowse.model_runtime._vulkan_runtime_has_device", return_value=False),
            patch("lightbrowse.model_runtime.local_d1_opener", return_value=HealthProbe()),
            patch.object(_D1Server, "_verify_running_model"),
            patch("lightbrowse.model_runtime.subprocess.Popen", side_effect=lambda *a, **kw: (model_started.set() or process)) as spawn,
        ):
            workers = [threading.Thread(target=ensure, args=(server,)) for server in servers]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join(3)

        self.assertTrue(all(not worker.is_alive() for worker in workers))
        self.assertEqual(failures, [])
        spawn.assert_called_once()
        for server in servers:
            server.close()

    def test_server_start_lock_serializes_separate_processes(self):
        with tempfile.TemporaryDirectory() as directory, patch(
            "lightbrowse.model_runtime.tempfile.gettempdir", return_value=directory
        ):
            attempted = Path(directory) / "child-attempted"
            acquired = Path(directory) / "child-acquired"
            child_code = "\n".join((
                "import sys, tempfile, threading, time",
                "from pathlib import Path",
                "from lightbrowse.model_runtime import _d1_server_start_lock",
                "tempfile.tempdir = sys.argv[1]",
                "root = Path(sys.argv[1])",
                "(root / 'child-attempted').write_text('yes')",
                "with _d1_server_start_lock(49323, time.monotonic() + 5, threading.Event()):",
                "    (root / 'child-acquired').write_text('yes')",
            ))
            with _d1_server_start_lock(49323, time.monotonic() + 5, threading.Event()):
                child = subprocess.Popen(
                    [sys.executable, "-c", child_code, directory],
                    cwd=Path(__file__).resolve().parents[1],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                deadline = time.monotonic() + 3
                while not attempted.exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertTrue(attempted.exists())
                time.sleep(0.1)
                self.assertFalse(acquired.exists())

            self.assertEqual(child.wait(timeout=3), 0)
            self.assertTrue(acquired.exists())

    def test_default_models_directory_is_under_checkout(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(resolve_models_directory(Path("C:/lightbrowse")), Path("C:/lightbrowse/.models"))

    def test_models_directory_can_be_shared_outside_standalone_build(self):
        with patch.dict(os.environ, {"LIGHTBROWSE_MODELS_DIR": "D:/LightbrowseModels"}):
            self.assertEqual(resolve_models_directory(Path("C:/Lightbrowse")), Path("D:/LightbrowseModels"))

    def test_relative_models_directory_is_relative_to_application_root(self):
        with patch.dict(os.environ, {"LIGHTBROWSE_MODELS_DIR": "shared-models"}):
            self.assertEqual(resolve_models_directory(Path("C:/Lightbrowse")), Path("C:/Lightbrowse/shared-models"))

    def test_standalone_build_defaults_models_to_writable_local_app_data(self):
        self.assertEqual(
            resolve_models_directory(
                Path("C:/Program Files/Lightbrowse"),
                environ={"LOCALAPPDATA": "C:/Users/alice/AppData/Local"},
                executable=Path("C:/Program Files/Lightbrowse/main.exe"),
            ),
            Path("C:/Users/alice/AppData/Local/Lightbrowse/models"),
        )

    def test_nuitka_package_uses_local_app_data_when_python_executable_name_differs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            setup = root / "setup"
            setup.mkdir()
            (setup / "download_windows_runtime.py").write_text("", encoding="utf-8")
            self.assertEqual(
                resolve_models_directory(
                    root,
                    environ={"LOCALAPPDATA": "C:/Users/alice/AppData/Local"},
                    executable=root / "python.exe",
                ),
                Path("C:/Users/alice/AppData/Local/Lightbrowse/models"),
            )

    def test_standalone_default_uses_actual_executable_when_argv_is_not_in_install_dir(self):
        with patch("lightbrowse.model_runtime.sys.executable", "C:/Program Files/Lightbrowse/main.exe"):
            self.assertEqual(
                resolve_models_directory(
                    Path("C:/Users/alice/Documents"),
                    environ={"LOCALAPPDATA": "C:/Users/alice/AppData/Local"},
                ),
                Path("C:/Users/alice/AppData/Local/Lightbrowse/models"),
            )

    def test_standalone_models_directory_can_still_be_overridden(self):
        self.assertEqual(
            resolve_models_directory(
                Path("C:/Program Files/Lightbrowse"),
                environ={
                    "LOCALAPPDATA": "C:/Users/alice/AppData/Local",
                    "LIGHTBROWSE_MODELS_DIR": "D:/LightbrowseModels",
                },
                executable=Path("C:/Program Files/Lightbrowse/main.exe"),
            ),
            Path("D:/LightbrowseModels"),
        )

    def test_d1_model_and_runtime_use_shared_models_directory(self):
        with patch.dict(os.environ, {"LIGHTBROWSE_MODELS_DIR": "D:/LightbrowseModels"}):
            server = _D1Server(root=Path("C:/Lightbrowse"))
        self.assertEqual(server.model, Path("D:/LightbrowseModels/d1-omni-2b/d1-Omni-2B-Q8_0.gguf"))
        self.assertEqual(server.exe, Path("D:/LightbrowseModels/llama-runtime-b12651/llama-server.exe"))

    def test_auto_runtime_prefers_vulkan_with_cpu_fallback(self):
        root = Path("D:/LightbrowseModels")
        self.assertEqual(
            _select_runtime_candidates(root, "auto", vulkan_available=True),
            [
                ("vulkan", root / "llama-runtime-b12774-vulkan/llama-server.exe"),
                ("cpu", root / "llama-runtime-b12651/llama-server.exe"),
            ],
        )

    def test_auto_runtime_uses_cpu_when_no_vulkan_device_is_available(self):
        root = Path("D:/LightbrowseModels")
        self.assertEqual(
            _select_runtime_candidates(root, "auto", vulkan_available=False),
            [("cpu", root / "llama-runtime-b12651/llama-server.exe")],
        )

    def test_explicit_runtime_choice_is_respected(self):
        root = Path("D:/LightbrowseModels")
        self.assertEqual(
            _select_runtime_candidates(root, "cpu", vulkan_available=True),
            [("cpu", root / "llama-runtime-b12651/llama-server.exe")],
        )
        self.assertEqual(
            _select_runtime_candidates(root, "vulkan", vulkan_available=False),
            [("vulkan", root / "llama-runtime-b12774-vulkan/llama-server.exe")],
        )

    def test_invalid_runtime_choice_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "LIGHTBROWSE_D1_BACKEND"):
            _select_runtime_candidates(Path("C:/Lightbrowse"), "cuda", vulkan_available=False)

    def test_vulkan_device_detection_requires_a_reported_device(self):
        exe = Path("C:/models/llama-server.exe")
        with patch.object(Path, "is_file", return_value=True), patch("lightbrowse.model_runtime.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "Available devices:\n  Vulkan0: NVIDIA GeForce RTX 4060 (8 GiB)"
            self.assertTrue(_vulkan_runtime_has_device(exe))
            run.return_value.stdout = "Available devices:\n  (none)"
            self.assertFalse(_vulkan_runtime_has_device(exe))

    def test_default_endpoint_is_loopback_systemone(self):
        self.assertEqual(
            _parse_local_d1_endpoint(DEFAULT_D1_ENDPOINT),
            ("http://127.0.0.1:9932", "127.0.0.1", 9932),
        )

    def test_custom_loopback_port_is_accepted(self):
        self.assertEqual(
            _parse_local_d1_endpoint("http://localhost:55218/v1/systemone"),
            ("http://127.0.0.1:55218", "127.0.0.1", 55218),
        )

    def test_non_loopback_or_non_systemone_endpoint_is_rejected(self):
        for endpoint in (
            "https://127.0.0.1:9931/v1/systemone",
            "http://example.com:9931/v1/systemone",
            "http://127.0.0.1:9931/v1/chat/completions",
            "http://user:password@127.0.0.1:9931/v1/systemone",
            "http://127.0.0.1:9931/v1/systemone?token=secret",
        ):
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                _parse_local_d1_endpoint(endpoint)

    def test_custom_endpoint_does_not_fall_back_to_starting_the_default_model(self):
        server = _D1Server(endpoint="http://127.0.0.1:1/v1/systemone")

        with self.assertRaisesRegex(RuntimeError, "Configured local D1 endpoint is unavailable"):
            server.ensure_running(lambda _status: None)

        self.assertFalse(server.start_default_server)
        self.assertIsNone(server.process)

    def test_2b_model_setting_selects_local_2b_weights_and_projector(self):
        root = Path("C:/lightbrowse")
        with patch.dict(os.environ, {"LIGHTBROWSE_D1_MODEL": "2b"}):
            server = _D1Server(root=root)

        self.assertEqual(
            server.model,
            root / ".models/d1-omni-2b/d1-Omni-2B-Q8_0.gguf",
        )
        self.assertEqual(
            server.projector,
            root / ".models/d1-omni-2b/mmproj-d1-Omni-2B-Q8_0.gguf",
        )

    def test_default_model_uses_the_japanese_text_candidate(self):
        root = Path("C:/lightbrowse")
        with patch.dict(os.environ, {}, clear=True):
            server = _D1Server(root=root)

        self.assertEqual(server.model_name, "2b")
        self.assertEqual(
            server.model,
            root / ".models/d1-omni-2b/d1-Omni-2B-Q8_0.gguf",
        )

    def test_running_model_must_match_configured_model(self):
        response = {
            "data": [{"id": r"D:\\other\\d1-omni-600M-Q8_0.gguf"}],
            "models": [{"name": r"D:\\other\\d1-omni-600M-Q8_0.gguf"}],
        }
        self.assertFalse(_running_model_matches(response, "d1-Omni-2B-Q8_0.gguf"))

    def test_running_model_match_is_case_insensitive(self):
        response = {"models": [{"name": ".models/d1-omni-2b/D1-OMNI-2B-Q8_0.GGUF"}]}
        self.assertTrue(_running_model_matches(response, "d1-Omni-2B-Q8_0.gguf"))

    def test_existing_default_server_with_wrong_model_is_rejected(self):
        server = _D1Server(root=Path("C:/lightbrowse"))
        with patch("lightbrowse.model_runtime.local_d1_opener") as opener:
            opener.return_value.open.side_effect = [
                BytesIO(b"healthy"),
                BytesIO(
                    b'{"models":[{"name":".models/d1-omni-600m/d1-omni-600M-Q8_0.gguf"}]}'
                ),
            ]
            with self.assertRaisesRegex(RuntimeError, "running D1 model does not match"):
                server.ensure_running(lambda _status: None)

    def test_managed_server_limits_cors_to_localhost_origins(self):
        server = _D1Server(root=Path("C:/lightbrowse"))
        arguments = server._default_server_arguments()
        self.assertIn("--cors-origins", arguments)
        self.assertIn("localhost", arguments)
        self.assertIn("--no-cors-credentials", arguments)

    def test_vulkan_server_arguments_enable_gpu_layers(self):
        server = _D1Server(root=Path("C:/lightbrowse"))
        server._active_backend = "vulkan"

        arguments = server._default_server_arguments()

        self.assertEqual(arguments[-2:], ["--n-gpu-layers", "auto"])

    def test_close_during_preparation_prevents_starting_d1(self):
        server = _D1Server()
        with (
            patch("lightbrowse.model_runtime.local_d1_opener") as opener,
            patch.object(Path, "is_file", return_value=True),
            patch("lightbrowse.model_runtime._vulkan_runtime_has_device", return_value=False),
            patch("lightbrowse.model_runtime.subprocess.Popen") as spawn,
        ):
            opener.return_value.open.side_effect = OSError("not running yet")
            server.ensure_running(lambda _status: server.close())
        spawn.assert_not_called()
        self.assertIsNone(server.process)

    def test_close_releases_managed_process_once(self):
        server = _D1Server()
        process = Mock()
        process.poll.return_value = None
        server.process = process
        server.close()
        server.close()
        process.terminate.assert_called_once()
        process.wait.assert_called_once_with(timeout=8)
        self.assertIsNone(server.process)

    def test_unknown_d1_model_setting_fails_closed(self):
        with patch.dict(os.environ, {"LIGHTBROWSE_D1_MODEL": "mystery"}):
            with self.assertRaisesRegex(ValueError, "Unsupported D1 model"):
                _D1Server()

    def test_voice_typing_completion_must_match_original_audio(self):
        from lightbrowse.workers import _AgentWorker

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
                seen["approved_values"] = _approved_values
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
            patch("lightbrowse.workers.D1Planner", FakePlanner),
            patch("lightbrowse.workers.LiveGoalVerifier", FakeLiveVerifier),
            patch("lightbrowse.workers.D1AudioFieldVerifier", FakeAudioFieldVerifier),
            patch("lightbrowse.workers.AgentLoop", FakeLoop),
        ):
            worker.run()

        self.assertEqual(seen["audio_check"], 1)
        self.assertIs(seen["result"], audio_check)
        self.assertTrue(worker._verify_spoken_fields)
        self.assertEqual(seen["planner_input_language"], "ja")

    def test_audio_approved_alternative_can_be_verified_when_asr_goal_text_differs(self):
        from lightbrowse.workers import _AgentWorker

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
                seen["approved_values"] = approved_values
                if approved_values and approved_values[0].get("value") == "cat videos":
                    return verified
                return GoalCheck(False, "post-entry verification could not confirm the original audio", requires_user=True)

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
            patch("lightbrowse.workers.D1Planner", FakePlanner),
            patch("lightbrowse.workers.LiveGoalVerifier", FakeLiveVerifier),
            patch("lightbrowse.workers.D1AudioFieldVerifier", FakeAudioFieldVerifier),
            patch("lightbrowse.workers.AgentLoop", FakeLoop),
        ):
            worker.run()

        self.assertEqual(seen["audio_check"], 1)
        self.assertTrue(seen["approved_values"])
        self.assertIs(seen["result"], verified)
        self.assertFalse(seen["initial_check"].requires_user)

    def test_multi_field_voice_entry_does_not_stop_after_first_approved_value(self):
        from lightbrowse.workers import _AgentWorker

        goal = 'Set Search query to "lunar eclipse" and Category to Video. Leave the form open.'
        first = Observation(
            "observation-first", "https://fixture.test/",
            candidates=("query", "category"),
            candidate_roles={"query": "searchbox", "category": "combobox"},
            candidate_descriptions={"query": "searchbox Search query", "category": "combobox Category"},
            form_values={"query": "lunar eclipse", "category": "Article"},
        )
        second = Observation(
            "observation-second", "https://fixture.test/",
            candidates=("query", "category"),
            candidate_roles={"query": "searchbox", "category": "combobox"},
            candidate_descriptions={"query": "searchbox Search query", "category": "combobox Category"},
            form_values={"query": "lunar eclipse", "category": "Video"},
        )
        verified = GoalCheck(True, "all dictated fields match original audio")
        seen = {"audio_calls": [], "result": None, "intermediate": None}

        class FakePlanner:
            def __init__(self, *_args, **_kwargs):
                pass

        class FakeLiveVerifier:
            def begin_goal(self, _goal):
                pass

            def check(self, _goal, observation):
                return GoalCheck(observation.form_values["category"] == "Video", "live form state")

        class FakeAudioFieldVerifier:
            def __init__(self, *_args, **_kwargs):
                pass

            def check(self, _goal, _observation, approved_values=None):
                seen["audio_calls"].append(tuple(approved_values or ()))
                if len(approved_values or ()) < 2:
                    return GoalCheck(False, "second spoken field is not approved yet", requires_user=True)
                return verified

        class FakeLoop:
            def __init__(self, observe, _planner, execute, verify, **_kwargs):
                self.observe, self.execute, self.verify = observe, execute, verify

            def run(self, _goal):
                first_observation = self.observe()
                self.execute(Action(
                    "type_text", first_observation.observation_id, target_id="query",
                    parameters={
                        "text": "lunar eclipse",
                        "spoken_value_preflight_approved": "lunar eclipse",
                    },
                ), first_observation)
                seen["intermediate"] = self.verify(goal, first_observation)
                second_observation = self.observe()
                self.execute(Action(
                    "select_option", second_observation.observation_id, target_id="category",
                    parameters={
                        "option": "Video",
                        "spoken_value_preflight_approved": "Video",
                    },
                ), second_observation)
                return self.verify(goal, second_observation)

        observations = iter((first, second))
        worker = _AgentWorker(
            goal, Mock(), None,
            decision_context="microphone", input_audio_wav=b"original audio",
            input_language="en",
        )
        worker._request = lambda signal, *_args: (
            next(observations) if signal is worker.observation_requested
            else ActionResult(True, True, "entered")
        )
        worker.result_ready.connect(lambda result: seen.__setitem__("result", result))

        with (
            patch("lightbrowse.workers.D1Planner", FakePlanner),
            patch("lightbrowse.workers.LiveGoalVerifier", FakeLiveVerifier),
            patch("lightbrowse.workers.D1AudioFieldVerifier", FakeAudioFieldVerifier),
            patch("lightbrowse.workers.AgentLoop", FakeLoop),
        ):
            worker.run()

        self.assertFalse(seen["intermediate"].achieved)
        self.assertFalse(seen["intermediate"].requires_user)
        self.assertEqual(len(seen["audio_calls"]), 1)
        self.assertEqual(len(seen["audio_calls"][0]), 2)
        self.assertIs(seen["result"], verified)


if __name__ == "__main__":
    unittest.main()
