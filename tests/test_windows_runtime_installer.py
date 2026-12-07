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
        self.assertEqual(
            download_windows_runtime.RUNTIME_LICENSE_URLS,
            {
                "cpu": "https://raw.githubusercontent.com/ggml-org/llama.cpp/b12651/LICENSE",
                "vulkan": "https://raw.githubusercontent.com/ggml-org/llama.cpp/b12774/LICENSE",
            },
        )
        self.assertEqual(
            download_windows_runtime.RUNTIME_LICENSE_SHA256,
            {
                "cpu": "94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d",
                "vulkan": "94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d",
            },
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
            license_path = target / download_windows_runtime.RUNTIME_LICENSE_FILENAME
            self.assertTrue(license_path.is_file())
            self.assertEqual(license_path.read_bytes(), b"pinned MIT license")

    def test_existing_verified_runtime_is_backfilled_with_missing_license(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            digest = self._install_fake_archive(root, "cpu")
            target = root / download_windows_runtime.RUNTIME_TARGETS["cpu"]
            (target / download_windows_runtime.RUNTIME_LICENSE_FILENAME).unlink()

            with patch.object(
                download_windows_runtime.urllib.request,
                "urlretrieve",
                side_effect=lambda _url, dest: Path(dest).write_bytes(b"pinned MIT license"),
            ), patch.dict(
                download_windows_runtime.RUNTIME_LICENSE_SHA256,
                {"cpu": hashlib.sha256(b"pinned MIT license").hexdigest()},
            ), patch.dict(download_windows_runtime.RUNTIME_SHA256, {"cpu": digest}):
                download_windows_runtime._download_and_install(root, "cpu")

            license_path = target / download_windows_runtime.RUNTIME_LICENSE_FILENAME
            self.assertEqual(license_path.read_bytes(), b"pinned MIT license")
            self.assertEqual(
                (target / download_windows_runtime.MARKER).read_text(encoding="ascii").strip(),
                digest,
            )

    def test_unverified_existing_runtime_is_preserved_and_replaced_after_staging(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / download_windows_runtime.RUNTIME_TARGETS["cpu"]
            target.mkdir()
            sentinel = target / "legacy-runtime-note.txt"
            sentinel.write_text("preserve this folder", encoding="utf-8")

            digest = self._install_fake_archive(root, "cpu")

            self.assertTrue((target / "llama-server.exe").is_file())
            self.assertEqual(
                (target / download_windows_runtime.MARKER).read_text(encoding="ascii").strip(),
                digest,
            )
            preserved = list(root.glob(target.name + ".unverified-*"))
            self.assertEqual(len(preserved), 1)
            self.assertEqual(
                (preserved[0] / "legacy-runtime-note.txt").read_text(encoding="utf-8"),
                "preserve this folder",
            )

    def test_failed_replacement_restores_the_previous_runtime_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / download_windows_runtime.RUNTIME_TARGETS["cpu"]
            target.mkdir()
            sentinel = target / "legacy-runtime-note.txt"
            sentinel.write_text("preserve this folder", encoding="utf-8")
            original_rename = Path.rename
            failed = False

            def fail_new_runtime_once(path: Path, destination):
                nonlocal failed
                destination = Path(destination)
                if path.name == "bin" and destination == target and not failed:
                    failed = True
                    raise OSError("simulated target installation failure")
                return original_rename(path, destination)

            with patch.object(Path, "rename", new=fail_new_runtime_once):
                with self.assertRaisesRegex(OSError, "simulated target installation failure"):
                    self._install_fake_archive(root, "cpu")

            self.assertTrue(failed)
            self.assertTrue(sentinel.is_file())
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "preserve this folder")
            self.assertFalse(list(root.glob(target.name + ".unverified-*")))

    def test_existing_runtime_rejects_modified_license_without_overwriting_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._install_fake_archive(root, "cpu")
            target = root / download_windows_runtime.RUNTIME_TARGETS["cpu"]
            license_path = target / download_windows_runtime.RUNTIME_LICENSE_FILENAME
            license_path.write_bytes(b"changed license")

            with (
                patch.object(download_windows_runtime.urllib.request, "urlretrieve") as download,
                patch.dict(download_windows_runtime.RUNTIME_SHA256, {
                    "cpu": (target / download_windows_runtime.MARKER).read_text(encoding="ascii").strip()
                }),
                patch.dict(download_windows_runtime.RUNTIME_LICENSE_SHA256, {
                    "cpu": hashlib.sha256(b"pinned MIT license").hexdigest()
                }),
            ):
                with self.assertRaisesRegex(ValueError, "license failed SHA-256"):
                    download_windows_runtime._download_and_install(root, "cpu")

            download.assert_not_called()
            self.assertEqual(license_path.read_bytes(), b"changed license")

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
        license_payload = b"pinned MIT license"
        with zipfile.ZipFile(payload, "w") as archive:
            archive.writestr("package/bin/llama-server.exe", b"test executable")
        digest = hashlib.sha256(payload.read_bytes()).hexdigest()
        license_digest = hashlib.sha256(license_payload).hexdigest()

        def download(url, destination):
            source = payload if url.endswith("runtime.zip") else None
            content = source.read_bytes() if source is not None else license_payload
            return Path(destination).write_bytes(content)

        with (
            patch.dict(download_windows_runtime.RUNTIME_URLS, {backend: "https://example.test/runtime.zip"}),
            patch.dict(download_windows_runtime.RUNTIME_SHA256, {backend: digest}),
            patch.dict(download_windows_runtime.RUNTIME_LICENSE_URLS, {backend: "https://example.test/LICENSE"}),
            patch.dict(download_windows_runtime.RUNTIME_LICENSE_SHA256, {backend: license_digest}),
            patch.object(download_windows_runtime.urllib.request, "urlretrieve", side_effect=download),
        ):
            download_windows_runtime._download_and_install(root, backend)
        return digest


if __name__ == "__main__":
    unittest.main()
