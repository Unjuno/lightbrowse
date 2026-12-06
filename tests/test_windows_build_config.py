from configparser import ConfigParser
import hashlib
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WindowsBuildConfigurationTests(unittest.TestCase):
    def test_deploy_spec_matches_locked_nuitka_and_sherpa_package_layout(self):
        config = ConfigParser()
        config.read(ROOT / "pysidedeploy.spec", encoding="utf-8")

        self.assertEqual(config["python"]["packages"], "Nuitka==4.4")
        args = config["nuitka"]["extra_args"].split()
        self.assertIn("--include-package=sherpa_onnx", args)
        self.assertIn("--include-package-data=sherpa_onnx", args)
        self.assertNotIn("--include-package=sherpa_onnx_core", args)

    def test_deploy_spec_uses_bytecode_for_large_pure_python_runtime_packages(self):
        config = ConfigParser()
        config.read(ROOT / "pysidedeploy.spec", encoding="utf-8")

        args = config["nuitka"]["extra_args"].split()
        expected = {
            "anyio",
            "click",
            "colorama",
            "ctranslate2",
            "faster_whisper",
            "filelock",
            "fsspec",
            "google",
            "h11",
            "httpcore2",
            "httpx2",
            "huggingface_hub",
            "idna",
            "numpy",
            "onnxruntime",
            "sherpa_onnx",
            "tokenizers",
            "tqdm",
            "truststore",
            "typing_extensions",
            "yaml",
        }
        configured = {
            item.split("=", 1)[1].removesuffix(":bytecode").replace("-", "_")
            for item in args
            if item.startswith("--noinclude-custom-mode=") and item.endswith(":bytecode")
        }
        self.assertTrue(expected <= configured, sorted(expected - configured))

        metadata = {
            item.split("=", 1)[1]
            for item in args
            if item.startswith("--include-distribution-metadata=")
        }
        metadata_names = {name.casefold().replace("-", "_") for name in metadata}
        expected_distributions = {
            "anyio", "click", "colorama", "ctranslate2", "faster_whisper", "filelock",
            "fsspec", "protobuf", "h11", "httpcore2", "httpx2", "huggingface_hub",
            "idna", "numpy", "onnxruntime", "sherpa_onnx", "tokenizers",
            "tqdm", "truststore", "typing_extensions", "pyyaml",
        }
        self.assertTrue(
            expected_distributions <= metadata_names,
            sorted(expected_distributions - metadata_names),
        )

    def test_windows_build_strips_unused_webengine_devtools_debug_pack(self):
        script = (ROOT / "scripts" / "build_windows.ps1").read_text(encoding="utf-8")

        self.assertIn("qtwebengine_devtools_resources.debug.pak", script)
        self.assertIn("Removed unused Qt WebEngine DevTools debug resources", script)
        self.assertIn("Could not remove unused Qt WebEngine DevTools debug resources", script)

    def test_windows_build_strips_unused_webengine_devtools_frontend_resources(self):
        script = (ROOT / "scripts" / "build_windows.ps1").read_text(encoding="utf-8")

        self.assertIn("qtwebengine_devtools_resources.pak", script)
        self.assertIn("Removed unused Qt WebEngine DevTools frontend resources", script)
        self.assertIn("Could not remove unused Qt WebEngine DevTools frontend resources", script)

    def test_windows_build_strips_release_unneeded_webengine_debug_resource_paks(self):
        script = (ROOT / "scripts" / "build_windows.ps1").read_text(encoding="utf-8")

        self.assertIn("qtwebengine_resources.debug.pak", script)
        self.assertIn("qtwebengine_resources_100p.debug.pak", script)
        self.assertIn("qtwebengine_resources_200p.debug.pak", script)
        self.assertIn("Removed unused Qt WebEngine debug resource pack $debugPakName", script)
        self.assertIn("Could not remove unused Qt WebEngine debug resource pack", script)

    def test_windows_build_enables_noninteractive_nuitka_and_captures_periodic_progress(self):
        script = (ROOT / "scripts" / "build_windows.ps1").read_text(encoding="utf-8")

        spec = (ROOT / "pysidedeploy.spec").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "windows-review.yml").read_text(encoding="utf-8")
        self.assertIn("--assume-yes-for-downloads", script + spec)
        self.assertIn("--show-progress", script + spec)
        self.assertIn("Package build process still running", script)
        self.assertIn("LIGHTBROWSE_BUILD_TIMEOUT_SECONDS: \"1800\"", workflow)

    def test_windows_build_fails_closed_when_supported_toolchain_is_unavailable(self):
        script = (ROOT / "scripts" / "build_windows.ps1").read_text(encoding="utf-8")

        self.assertIn("Visual Studio Installer locator (vswhere.exe) was not found", script)
        self.assertIn("No Visual Studio installation with x64 C++ build tools was found", script)
        self.assertIn("Visual Studio VsDevCmd.bat was not found", script)
        self.assertIn("Use the supported Visual Studio 2022 MSVC 14.44 toolset or later", script)

    def test_active_voice_privacy_audit_accepts_an_external_model_store(self):
        script = (ROOT / "scripts" / "audit_source_voice_smoke.ps1").read_text(encoding="utf-8")

        self.assertIn("[string]$ModelDirectory", script)
        self.assertIn("[System.IO.Path]::GetFullPath($ModelDirectory)", script)
        self.assertIn('$env:LIGHTBROWSE_MODELS_DIR = $modelStore', script)
        self.assertIn('--asr-store "{5}"', script)

    def test_windows_review_build_streams_build_progress_to_workflow_logs(self):
        workflow = (ROOT / ".github" / "workflows" / "windows-review.yml").read_text(encoding="utf-8")
        build_script = (ROOT / "scripts" / "build_windows.ps1").read_text(encoding="utf-8")

        build_step = workflow.split("      - name: Build unsigned review package", 1)[1].split(
            "      - name: Download pinned Qt WebEngine SDK archive", 1
        )[0]
        self.assertIn("LIGHTBROWSE_BUILD_TIMEOUT_SECONDS: \"1800\"", workflow)
        self.assertIn(".\\scripts\\build_windows.ps1", build_step)
        self.assertNotIn("Start-Job", build_step)
        self.assertNotIn("Tee-Object", build_step)
        self.assertIn("Package build process still running after", build_script)
        self.assertIn("Build log $([System.IO.Path]::GetFileName($logPath))", build_script)

    def test_qt_webengine_sdk_stage_uses_7zip_for_the_sdk_archive(self):
        script = (ROOT / "scripts" / "stage_windows_webengine_sdk.ps1").read_text(encoding="utf-8")

        self.assertIn("Get-Command 7z.exe", script)
        self.assertIn("& $sevenZipPath x -y", script)
        self.assertIn("Base application distribution copy", script)
        self.assertIn("-Destination $output", script)
        self.assertNotIn("tar.exe -xf $archivePath", script)
        self.assertIn("SHA-256: 82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3", script)
        self.assertIn("CORRESPONDING-SOURCE.txt", script)
        self.assertIn("$_.Name -ne 'qtwebengine_devtools_resources.debug.pak'", script)
        self.assertIn("$_.Name -ne 'qtwebengine_devtools_resources.pak'", script)
        self.assertIn("$_.Name -NotLike '*.debug.pak'", script)
        self.assertIn("-SourceLicenseMaterials $sourceLicenseMaterials", (ROOT / ".github" / "workflows" / "windows-review.yml").read_text(encoding="utf-8"))

    def test_qt_source_license_materials_match_frozen_sha256_manifest(self):
        root = ROOT / "licenses" / "QtWebEngine" / "source-materials"
        manifest = json.loads((root / "SHA256SUMS.json").read_text(encoding="utf-8-sig"))
        attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        actual_paths = {
            path.relative_to(root).as_posix()
            for path in root.rglob("*")
            if path.is_file() and path.name != "SHA256SUMS.json"
        }

        self.assertIn("licenses/QtWebEngine/source-materials/** text eol=lf", attributes)
        self.assertEqual(actual_paths, {item["path"] for item in manifest})
        self.assertEqual(len(manifest), 17)
        for item in manifest:
            payload = (root / item["path"]).read_bytes()
            self.assertEqual(len(payload), item["bytes"], item["path"])
            self.assertEqual(hashlib.sha256(payload).hexdigest(), item["sha256"], item["path"])

    def test_windows_review_uploads_component_and_native_license_audit_materials(self):
        workflow = (ROOT / ".github" / "workflows" / "windows-review.yml").read_text(encoding="utf-8")

        self.assertIn("audit_native_package.ps1", workflow)
        self.assertIn("verify_package_license_inventory.py", workflow)
        self.assertIn("Python\\components.json", workflow)
        self.assertIn("lightbrowse-native-pe-inventory.csv", workflow)
        self.assertIn("lightbrowse-license-materials", workflow)

    def test_every_package_review_builds_a_full_source_companion(self):
        workflow = (ROOT / ".github" / "workflows" / "windows-review.yml").read_text(encoding="utf-8")
        source_stage = workflow.split("- name: Prepare hash-verified Qt module and binding sources", 1)[1].split("- name:", 1)[0]
        source_bundle = workflow.split("- name: Build exact corresponding-source bundle", 1)[1].split("- name:", 1)[0]
        source_upload = workflow.split("- name: Upload exact corresponding-source bundle", 1)[1].split("- name:", 1)[0]

        self.assertNotIn("if: github.event_name", source_stage)
        self.assertIn("git archive --format=tar", source_bundle)
        self.assertIn("build_corresponding_source_bundle.py", source_bundle)
        self.assertIn("--first-party-source-archive", source_bundle)
        self.assertNotIn("if: github.event_name", source_upload)
        self.assertIn("retention-days: 30", source_upload)


if __name__ == "__main__":
    unittest.main()
