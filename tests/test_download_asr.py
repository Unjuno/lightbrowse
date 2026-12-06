from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lightbrowse.asr_assets import ASR_FILES, ASR_MODEL_SNAPSHOTS
from scripts import download_asr


class DownloadAsrTests(unittest.TestCase):
    def test_provisions_and_checks_both_pinned_whisper_snapshots(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []

            def downloader(repo, *, revision, allow_patterns, cache_dir):
                calls.append((repo, revision, allow_patterns, cache_dir))
                snapshot = Path(cache_dir) / (repo.replace("/", "--")) / revision
                snapshot.mkdir(parents=True)
                for name in ASR_FILES:
                    (snapshot / name).touch()
                return str(snapshot)

            snapshots = download_asr.provision_asr_models(Path(directory), downloader)
            self.assertEqual(len(snapshots), len(ASR_MODEL_SNAPSHOTS))
            self.assertEqual(
                {(repo, revision) for repo, revision, _patterns, _cache in calls},
                set(ASR_MODEL_SNAPSHOTS),
            )
            self.assertTrue(all(set(patterns) == set(ASR_FILES) for _, _, patterns, _ in calls))
            self.assertTrue(all(path.is_dir() for path in snapshots))

    def test_incomplete_snapshot_fails_provisioning(self):
        with tempfile.TemporaryDirectory() as directory:
            snapshot = Path(directory) / "partial"
            snapshot.mkdir()
            (snapshot / ASR_FILES[0]).touch()

            with self.assertRaisesRegex(RuntimeError, "incomplete.*config.json"):
                download_asr.provision_asr_models(
                    Path(directory), lambda *_args, **_kwargs: str(snapshot)
                )


if __name__ == "__main__":
    unittest.main()
