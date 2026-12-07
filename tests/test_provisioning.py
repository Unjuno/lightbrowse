from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from lightbrowse.provisioning import SETUP_SCRIPTS, provision_local_assets, setup_script_directory


class LocalAssetProvisioningTests(unittest.TestCase):
    def test_setup_includes_every_asset_required_by_the_live_bilingual_microphone(self):
        self.assertEqual(
            SETUP_SCRIPTS,
            (
                "download_windows_runtime.py",
                "download_asr.py",
                "download_reazon_asr.py",
                "download_d1_2b.py",
            ),
        )

    def test_standalone_setup_tools_are_resolved_next_to_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            setup = root / "setup"
            setup.mkdir()
            for name in SETUP_SCRIPTS:
                (setup / name).write_text("pass\n", encoding="utf-8")

            self.assertTrue(
                setup_script_directory(
                    root / "source", root / "main.exe"
                ).samefile(setup)
            )

    def test_default_setup_lookup_uses_actual_executable_location(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            setup = root / "setup"
            setup.mkdir()
            for name in SETUP_SCRIPTS:
                (setup / name).write_text("pass\n", encoding="utf-8")

            with patch("lightbrowse.provisioning.sys.executable", str(root / "main.exe")):
                self.assertTrue(
                    setup_script_directory(root / "unrelated-cwd").samefile(setup)
                )

    def test_standalone_lookup_fails_if_a_setup_tool_is_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "setup").mkdir()
            with self.assertRaisesRegex(FileNotFoundError, "setup tools are missing"):
                setup_script_directory(root / "source", root / "main.exe")

    def test_provisioning_runs_pinned_tools_in_order_and_restores_argv(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            setup = root / "setup"
            setup.mkdir()
            for name in SETUP_SCRIPTS:
                (setup / name).write_text("pass\n", encoding="utf-8")
            executable = root / "main.exe"
            model_dir = root / "models"
            original_argv = sys.argv
            observed = []
            progress = []

            def fake_run_path(path, *, run_name):
                observed.append((Path(path).name, list(sys.argv), run_name))

            with patch("lightbrowse.provisioning.runpy.run_path", side_effect=fake_run_path):
                provision_local_assets(
                    model_dir,
                    root=root / "source",
                    executable=executable,
                    progress=progress.append,
                )

            self.assertIs(sys.argv, original_argv)
            self.assertEqual([item[0] for item in observed], list(SETUP_SCRIPTS))
            self.assertTrue(all(item[2] == "__main__" for item in observed))
            self.assertEqual(
                observed[0][1][-4:],
                ["--model-dir", str(model_dir.resolve()), "--backend", "cpu"],
            )
            self.assertTrue(all(
                item[1][-2:] == ["--model-dir", str(model_dir.resolve())]
                for item in observed[1:]
            ))
            self.assertEqual(len(progress), len(SETUP_SCRIPTS) + 1)

    def test_vulkan_backend_is_passed_only_to_runtime_setup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            setup = root / "setup"
            setup.mkdir()
            for name in SETUP_SCRIPTS:
                (setup / name).write_text("pass\n", encoding="utf-8")
            observed = []

            def fake_run_path(path, *, run_name):
                observed.append((Path(path).name, list(sys.argv)))

            with patch("lightbrowse.provisioning.runpy.run_path", side_effect=fake_run_path):
                provision_local_assets(
                    root / "models",
                    root=root / "source",
                    executable=root / "main.exe",
                    runtime_backend="vulkan",
                )

            runtime_argv = observed[0][1]
            self.assertEqual(runtime_argv[-2:], ["--backend", "vulkan"])
            for _, argv in observed[1:]:
                self.assertNotIn("--backend", argv)

    def test_failed_setup_step_stops_later_downloads_and_restores_argv(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            setup = root / "setup"
            setup.mkdir()
            for name in SETUP_SCRIPTS:
                (setup / name).write_text("pass\n", encoding="utf-8")
            original_argv = sys.argv
            observed = []

            def fail_on_asr(path, *, run_name):
                observed.append(Path(path).name)
                if Path(path).name == "download_asr.py":
                    raise SystemExit(7)

            with patch("lightbrowse.provisioning.runpy.run_path", side_effect=fail_on_asr):
                with self.assertRaisesRegex(RuntimeError, "download_asr.py exited with status 7"):
                    provision_local_assets(
                        root / "models",
                        root=root / "source",
                        executable=root / "main.exe",
                    )

            self.assertIs(sys.argv, original_argv)
            self.assertEqual(observed, list(SETUP_SCRIPTS[:2]))


if __name__ == "__main__":
    unittest.main()
