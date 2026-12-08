import csv
import hashlib
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.verify_windows_package_artifact import verify_windows_package_artifact


class WindowsPackageArtifactTests(unittest.TestCase):
    def create_artifact(self, root: Path, *, extra_member: bool = False):
        package_prefix = "review/Lightbrowse.dist/"
        members = {"main.exe": b"executable", "Qt6Core.dll": b"Qt runtime"}
        inventory = root / "inventory.csv"
        with inventory.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=("path", "bytes", "sha256"))
            writer.writeheader()
            for name, data in members.items():
                writer.writerow({
                    "path": name,
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                })
        artifact = root / "artifact.zip"
        with zipfile.ZipFile(artifact, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in members.items():
                archive.writestr(package_prefix + name, data)
            archive.writestr("inventory.csv", inventory.read_bytes())
            if extra_member:
                archive.writestr(package_prefix + "unlisted.dll", b"extra")
        return artifact, inventory, package_prefix

    def verify(self, artifact: Path, inventory: Path, package_prefix: str):
        data = artifact.read_bytes()
        return verify_windows_package_artifact(
            artifact,
            inventory,
            expected_artifact_sha256=hashlib.sha256(data).hexdigest(),
            expected_artifact_bytes=len(data),
            package_prefix=package_prefix,
            allowed_control_entries=("inventory.csv",),
        )

    def test_accepts_exact_inventory_and_reports_that_distribution_is_not_cleared(self):
        with tempfile.TemporaryDirectory() as temporary:
            artifact, inventory, package_prefix = self.create_artifact(Path(temporary))
            result = self.verify(artifact, inventory, package_prefix)
            self.assertTrue(result["files_match_inventory"])
            self.assertFalse(result["distribution_clearance"])
            self.assertEqual(result["package_file_count"], 2)
            self.assertEqual(result["control_entries"], ["inventory.csv"])

    def test_rejects_archive_digest_mismatch(self):
        with tempfile.TemporaryDirectory() as temporary:
            artifact, inventory, package_prefix = self.create_artifact(Path(temporary))
            data = artifact.read_bytes()
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                verify_windows_package_artifact(
                    artifact,
                    inventory,
                    expected_artifact_sha256="0" * 64,
                    expected_artifact_bytes=len(data),
                    package_prefix=package_prefix,
                    allowed_control_entries=("inventory.csv",),
                )

    def test_rejects_unlisted_package_member(self):
        with tempfile.TemporaryDirectory() as temporary:
            artifact, inventory, package_prefix = self.create_artifact(
                Path(temporary), extra_member=True
            )
            with self.assertRaisesRegex(ValueError, "extra="):
                self.verify(artifact, inventory, package_prefix)

    def test_rejects_path_traversal_in_zip(self):
        with tempfile.TemporaryDirectory() as temporary:
            artifact, inventory, package_prefix = self.create_artifact(Path(temporary))
            with zipfile.ZipFile(artifact, "a") as archive:
                archive.writestr(package_prefix + "../escape.dll", b"escape")
            with self.assertRaisesRegex(ValueError, "unsafe ZIP path"):
                self.verify(artifact, inventory, package_prefix)

    def test_rejects_symlink_package_member(self):
        with tempfile.TemporaryDirectory() as temporary:
            artifact, inventory, package_prefix = self.create_artifact(Path(temporary))
            link = zipfile.ZipInfo(package_prefix + "link.dll")
            link.create_system = 3
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            with zipfile.ZipFile(artifact, "a") as archive:
                archive.writestr(link, "target.dll")
            with self.assertRaisesRegex(ValueError, "unreviewed symlink"):
                self.verify(artifact, inventory, package_prefix)


if __name__ == "__main__":
    unittest.main()
