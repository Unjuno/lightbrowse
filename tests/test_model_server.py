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

from lightbrowse.model_server import (
    DEFAULT_D1_ENDPOINT,
    _D1Server,
    _select_runtime_candidates,
    _vulkan_runtime_has_device,
    _d1_server_start_lock,
    resolve_models_directory,
    _parse_local_d1_endpoint,
    _running_model_matches,
)


class LocalD1ServerTests(unittest.TestCase):
    def test_same_process_model_server_startups_are_serialized(self):
        with tempfile.TemporaryDirectory() as directory, patch(
            "lightbrowse.model_server.tempfile.gettempdir", return_value=directory
        ):
            cancelled = threading.Event()
            first_entered = threading.Event()
            release_first = threading.Event()
            second_entered = threading.Event()

            def hold_first_startup():
                with _d1_server_start_lock(49321, time.monotonic() + 5, cancelled):
                    first_entered.set()
                    release_first.wait(2)

            def run_second_startup():
                with _d1_server_start_lock(49321, time.monotonic() + 5, cancelled):
                    second_entered.set()

            first = threading.Thread(target=hold_first_startup)
            second = threading.Thread(target=run_second_startup)
            first.start()
            self.assertTrue(first_entered.wait(1))
            second.start()
            self.assertFalse(second_entered.wait(0.1))
            release_first.set()
            first.join(2)
            second.join(2)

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
            patch("lightbrowse.model_server._vulkan_runtime_has_device", return_value=False),
            patch("lightbrowse.model_server.local_d1_opener", return_value=HealthProbe()),
            patch.object(_D1Server, "_verify_running_model"),
            patch("lightbrowse.model_server.subprocess.Popen", side_effect=lambda *a, **kw: (model_started.set() or process)) as spawn,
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
            "lightbrowse.model_server.tempfile.gettempdir", return_value=directory
        ):
            attempted = Path(directory) / "child-attempted"
            acquired = Path(directory) / "child-acquired"
            child_code = "\n".join((
                "import sys, tempfile, threading, time",
                "from pathlib import Path",
                "from lightbrowse.app import _d1_server_start_lock",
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
            if os.name == "nt":
                self.assertFalse((Path(directory) / "lightbrowse-d1-server-49323.lock").exists())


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
        with patch("lightbrowse.app.sys.executable", "C:/Program Files/Lightbrowse/main.exe"):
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
        with patch.object(Path, "is_file", return_value=True), patch("lightbrowse.model_server.subprocess.run") as run:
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
        with patch("lightbrowse.model_server.local_d1_opener") as opener:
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
            patch("lightbrowse.model_server.local_d1_opener") as opener,
            patch.object(Path, "is_file", return_value=True),
            patch("lightbrowse.model_server._vulkan_runtime_has_device", return_value=False),
            patch("lightbrowse.model_server.subprocess.Popen") as spawn,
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
