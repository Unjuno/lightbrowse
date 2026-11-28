from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "download_windows_runtime.py"
SPEC = importlib.util.spec_from_file_location("download_windows_runtime", SCRIPT)
download_windows_runtime = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(download_windows_runtime)


class WindowsRuntimeInstallerTests(unittest.TestCase):
    def test_runtime_release_pins_are_official_and_distinct(self):
        self.assertIn("b12651-bin-win-cpu-x64.zip", download_windows_runtime.RUNTIME_URLS["cpu"])
        self.assertIn("b12774-bin-win-vulkan-x64.zip", download_windows_runtime.RUNTIME_URLS["vulkan"])
        self.assertEqual(
            download_windows_runtime.RUNTIME_SHA256["cpu"],
            "b2d794fa7587aba29f654d717ff9b73e31caeabf50a7766692903008bbe0855d",
        )
        self.assertEqual(
            download_windows_runtime.RUNTIME_SHA256["vulkan"],
            "d29a16265d26ef7598209caaf1a544cbfa6abe2858c24b0ce4ae6bff87a76f22",
        )
        self.assertEqual(len(download_windows_runtime.RUNTIME_SHA256["vulkan"]), 64)
        self.assertEqual(len(download_windows_runtime.RUNTIME_SHA256["cpu"]), 64)
        self.assertNotEqual(
            download_windows_runtime.RUNTIME_SHA256["vulkan"],
            download_windows_runtime.RUNTIME_SHA256["cpu"],
        )

    def test_cpu_runtime_is_installed_to_its_pinned_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            digest = self._install_fake_archive(root, "cpu")
            target = root / download_windows_runtime.RUNTIME_TARGETS["cpu"]
            self.assertTrue((target / "llama-server.exe").is_file())
            self.assertEqual(
                (target / download_windows_runtime.MARKER).read_text(encoding="ascii").strip(),
                digest,
            )

    def test_vulkan_choice_installs_cpu_fallback_and_vulkan_backend(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(download_windows_runtime, "_download_and_install") as install:
                download_windows_runtime.install_runtime(root, "vulkan")
            self.assertEqual(
                [call.args[1] for call in install.call_args_list],
                ["cpu", "vulkan"],
            )

    def test_invalid_choice_is_rejected_before_downloading(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(
            download_windows_runtime, "_download_and_install"
        ) as install:
            with self.assertRaisesRegex(ValueError, "backend"):
                download_windows_runtime.install_runtime(Path(directory), "cuda")
            install.assert_not_called()

    def test_runtime_archive_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / "unsafe.zip"
            destination = Path(directory) / "unpacked"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("../escaped.txt", "unsafe")
            with zipfile.ZipFile(archive_path) as archive:
                with self.assertRaisesRegex(ValueError, "Unsafe runtime archive member"):
                    download_windows_runtime._safe_extract(archive, destination)
            self.assertFalse((Path(directory) / "escaped.txt").exists())

    def _install_fake_archive(self, root: Path, backend: str) -> None:
        payload = root / "fixture.zip"
        with zipfile.ZipFile(payload, "w") as archive:
            archive.writestr("package/bin/llama-server.exe", b"test executable")
        digest = hashlib.sha256(payload.read_bytes()).hexdigest()
        with (
            patch.dict(download_windows_runtime.RUNTIME_URLS, {backend: "https://example.test/runtime.zip"}),
            patch.dict(download_windows_runtime.RUNTIME_SHA256, {backend: digest}),
            patch.object(download_windows_runtime.urllib.request, "urlretrieve", side_effect=lambda _url, dest: Path(dest).write_bytes(payload.read_bytes())),
        ):
            download_windows_runtime._download_and_install(root, backend)
        return digest


if __name__ == "__main__":
    unittest.main()
