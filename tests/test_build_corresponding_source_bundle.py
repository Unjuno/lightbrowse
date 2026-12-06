import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from scripts.build_corresponding_source_bundle import build_source_bundle


class BuildCorrespondingSourceBundleTests(unittest.TestCase):
    def _fixture(self, root: Path):
        source_dir = root / "source"
        source_dir.mkdir()
        archives = []
        for name, content, component in (
            ("qtbase-src.tar.xz", b"qt base source", "QtBase"),
            ("pyside-src.tar.xz", b"pyside source", "PySide"),
        ):
            (source_dir / name).write_bytes(content)
            archives.append({
                "filename": name,
                "version": "test-version",
                "component": component,
                "url": f"https://download.qt.io/test/{name}",
                "sha256": hashlib.sha256(content).hexdigest(),
            })
        manifest = root / "archives.json"
        manifest.write_text(json.dumps({"schema_version": 1, "archives": archives}), encoding="utf-8")
        licenses = root / "license_materials"
        (licenses / "QtWebEngine").mkdir(parents=True)
        (licenses / "QtWebEngine" / "NOTICE.txt").write_text("Qt notice", encoding="utf-8")
        first_party_source = root / "lightbrowse-source.tar"
        first_party_source.write_bytes(b"exact first-party source snapshot")
        return source_dir, manifest, licenses, first_party_source

    def test_builds_hash_pinned_bundle_with_license_materials_and_binary_provenance(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir, manifest, licenses, first_party_source = self._fixture(root)
            output = root / "corresponding-sources.zip"
            result = build_source_bundle(
                source_dir=source_dir,
                manifest_path=manifest,
                license_materials_dir=licenses,
                first_party_source_archive=first_party_source,
                output_path=output,
                source_revision="8d5b7472e186c758a90d20a409314751ca4fde38",
                build_revision="1b824850f0e3c7e8ae8fb85c844cba0d52052e2f",
                binary_sha256="a" * 64,
            )

            self.assertEqual(result["archive_count"], 2)
            self.assertTrue(output.is_file())
            with zipfile.ZipFile(output) as bundle:
                names = set(bundle.namelist())
                self.assertIn("sources/qtbase-src.tar.xz", names)
                self.assertIn("first-party/lightbrowse-source.tar", names)
                self.assertIn("licenses/QtWebEngine/NOTICE.txt", names)
                self.assertIn("PROJECT-SOURCE.txt", names)
                provenance = json.loads(bundle.read("SOURCE-BUNDLE-METADATA.json"))
                self.assertEqual(provenance["source_revision"], "8d5b7472e186c758a90d20a409314751ca4fde38")
                self.assertEqual(provenance["build_revision"], "1b824850f0e3c7e8ae8fb85c844cba0d52052e2f")
                self.assertEqual(provenance["binary_sha256"], "a" * 64)
                self.assertEqual(
                    provenance["first_party_source_archive"]["sha256"],
                    hashlib.sha256(first_party_source.read_bytes()).hexdigest(),
                )
                self.assertIn(
                    f"{provenance['first_party_source_archive']['sha256']}  first-party/lightbrowse-source.tar",
                    bundle.read("SOURCE-CHECKSUMS.sha256").decode("ascii"),
                )
                self.assertEqual(hashlib.sha256(bundle.read("sources/pyside-src.tar.xz")).hexdigest(),
                                 next(item["sha256"] for item in provenance["archives"] if item["filename"] == "pyside-src.tar.xz"))

    def test_refuses_source_archive_with_wrong_hash(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir, manifest, licenses, first_party_source = self._fixture(root)
            (source_dir / "qtbase-src.tar.xz").write_bytes(b"modified source")
            output = root / "should-not-exist.zip"
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                build_source_bundle(
                    source_dir=source_dir,
                    manifest_path=manifest,
                    license_materials_dir=licenses,
                    first_party_source_archive=first_party_source,
                    output_path=output,
                    source_revision="8d5b7472e186c758a90d20a409314751ca4fde38",
                    binary_sha256="a" * 64,
                )
            self.assertFalse(output.exists())

    def test_requires_first_party_source_snapshot(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir, manifest, licenses, first_party_source = self._fixture(root)
            first_party_source.unlink()
            with self.assertRaisesRegex(FileNotFoundError, "first-party source archive"):
                build_source_bundle(
                    source_dir=source_dir,
                    manifest_path=manifest,
                    license_materials_dir=licenses,
                    first_party_source_archive=first_party_source,
                    output_path=root / "missing-first-party-source.zip",
                    source_revision="8d5b7472e186c758a90d20a409314751ca4fde38",
                    binary_sha256="a" * 64,
                )


if __name__ == "__main__":
    unittest.main()
