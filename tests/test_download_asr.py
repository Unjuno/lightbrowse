import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lightbrowse.asr_assets import ASR_FILES
from scripts import download_asr


class DownloadAsrTests(unittest.TestCase):
    def test_provisioning_rejects_a_successful_snapshot_download_with_missing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            model_dir = Path(directory) / "models"
            snapshot = Path(directory) / "snapshot"
            snapshot.mkdir()
            (snapshot / "config.json").write_text("{}", encoding="utf-8")
            argv = ["download_asr.py", "--model-dir", str(model_dir)]

            with patch.object(sys, "argv", argv), patch.object(
                download_asr, "snapshot_download", return_value=str(snapshot)
            ):
                with self.assertRaisesRegex(RuntimeError, "Multilingual ASR snapshot is incomplete"):
                    download_asr.main()

    def test_provisioning_accepts_a_complete_pinned_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            model_dir = Path(directory) / "models"
            snapshot = Path(directory) / "snapshot"
            snapshot.mkdir()
            for name in ASR_FILES:
                (snapshot / name).write_bytes(b"fixture")
            argv = ["download_asr.py", "--model-dir", str(model_dir)]

            with patch.object(sys, "argv", argv), patch.object(
                download_asr, "snapshot_download", return_value=str(snapshot)
            ) as download:
                download_asr.main()

            self.assertEqual(download.call_args.kwargs["cache_dir"], model_dir.resolve() / "asr")


if __name__ == "__main__":
    unittest.main()
