import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.download_d1_2b import _provision_license
from lightbrowse.model_assets import verify_model_artifact


class VerifyModelArtifactTests(unittest.TestCase):
    def test_accepts_file_with_expected_size_and_hash(self):
        payload = b"small model fixture"
        with tempfile.TemporaryDirectory() as temporary_directory:
            artifact = Path(temporary_directory) / "model.gguf"
            artifact.write_bytes(payload)
            self.assertTrue(
                verify_model_artifact(
                    artifact,
                    expected_size=len(payload),
                    expected_sha256=hashlib.sha256(payload).hexdigest(),
                )
            )

    def test_rejects_wrong_size_before_hash_check(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            artifact = Path(temporary_directory) / "model.gguf"
            artifact.write_bytes(b"model")
            self.assertFalse(
                verify_model_artifact(
                    artifact, expected_size=99, expected_sha256="0" * 64
                )
            )

    def test_rejects_wrong_sha256(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            artifact = Path(temporary_directory) / "model.gguf"
            artifact.write_bytes(b"model")
            self.assertFalse(
                verify_model_artifact(
                    artifact, expected_size=5, expected_sha256="0" * 64
                )
            )

    def test_rejects_missing_file(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            self.assertFalse(
                verify_model_artifact(
                    Path(temporary_directory) / "missing.gguf",
                    expected_size=5,
                    expected_sha256="0" * 64,
                )
            )


class PinnedD1LicenseTests(unittest.TestCase):
    def test_pinned_license_hash_matches_the_provisioned_license(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            license_path = Path(temporary_directory) / "LICENSE"
            payload = b"LFM Open License v1.0\n"
            license_path.write_bytes(payload)
            with patch(
                "scripts.download_d1_2b.LICENSE_SHA256",
                hashlib.sha256(payload).hexdigest(),
            ):
                _provision_license(Path(temporary_directory), "unused-curl")

    def test_rejects_changed_license_even_when_marker_is_present(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            license_path = Path(temporary_directory) / "LICENSE"
            license_path.write_text("LFM Open License v1.0\nchanged\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                _provision_license(Path(temporary_directory), "unused-curl")


if __name__ == "__main__":
    unittest.main()
