from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from lightbrowse.provisioning import SETUP_SCRIPTS, provision_local_assets, setup_script_directory


class LocalAssetProvisioningTests(unittest.TestCase):
    def test_standalone_setup_tools_are_resolved_next_to_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            setup = root / "setup"
            setup.mkdir()
            for name in SETUP_SCRIPTS:
                (setup / name).write_text("pass\n", encoding="utf-8")

            self.assertEqual(
                setup_script_directory(root / "source", root / "main.exe"), setup
            )

    def test_default_setup_lookup_uses_actual_executable_location(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            setup = root / "setup"
            setup.mkdir()
            for name in SETUP_SCRIPTS:
                (setup / name).write_text("pass\n", encoding="utf-8")

            with patch("lightbrowse.provisioning.sys.executable", str(root / "main.exe")):
                self.assertEqual(setup_script_directory(root / "unrelated-cwd"), setup)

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
            self.assertTrue(all(item[1][-2:] == ["--model-dir", str(model_dir.resolve())] for item in observed))
            self.assertEqual(len(progress), len(SETUP_SCRIPTS) + 1)


if __name__ == "__main__":
    unittest.main()
