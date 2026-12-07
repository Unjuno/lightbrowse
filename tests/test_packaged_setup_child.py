import os
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lightbrowse.provisioning import SETUP_SCRIPTS


class PackagedSetupChildTests(unittest.TestCase):
    def test_packaged_child_dispatches_only_the_requested_pinned_setup_script(self):
        from lightbrowse.app import main

        with tempfile.TemporaryDirectory() as directory:
            setup_dir = Path(directory) / "setup"
            setup_dir.mkdir()
            for script_name in SETUP_SCRIPTS:
                (setup_dir / script_name).write_text("pass\n", encoding="utf-8")
            command_line = [
                "main.exe", "--provision-local-assets-child", "--model-dir",
                "C:\\isolated\\models", "--backend", "cpu",
            ]
            with (
                patch("lightbrowse.startup.sys.argv", command_line),
                patch.dict(os.environ, {"LIGHTBROWSE_SETUP_CHILD": "download_asr.py"}),
                patch("lightbrowse.provisioning.setup_script_directory", return_value=setup_dir),
                patch.object(runpy, "run_path") as run_path,
            ):
                self.assertEqual(main(), 0)

            run_path.assert_called_once_with(
                str(setup_dir / "download_asr.py"), run_name="__main__"
            )

    def test_packaged_child_rejects_unlisted_scripts_before_execution(self):
        from lightbrowse.app import main

        with (
            patch("lightbrowse.startup.sys.argv", ["main.exe", "--provision-local-assets-child"]),
            patch.dict(os.environ, {"LIGHTBROWSE_SETUP_CHILD": "arbitrary.py"}),
            patch.object(runpy, "run_path") as run_path,
        ):
            with self.assertRaisesRegex(SystemExit, "Invalid packaged model setup request"):
                main()

        run_path.assert_not_called()


if __name__ == "__main__":
    unittest.main()
