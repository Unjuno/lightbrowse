import os
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from lightbrowse.app import (
    DEFAULT_D1_ENDPOINT,
    _D1Server,
    resolve_models_directory,
    _parse_local_d1_endpoint,
    _running_model_matches,
)


class LocalD1EndpointTests(unittest.TestCase):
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
        with patch("lightbrowse.app.local_d1_opener") as opener:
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

    def test_close_during_preparation_prevents_starting_d1(self):
        server = _D1Server()
        with (
            patch("lightbrowse.app.local_d1_opener") as opener,
            patch.object(Path, "is_file", return_value=True),
            patch("lightbrowse.app.subprocess.Popen") as spawn,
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


if __name__ == "__main__":
    unittest.main()
