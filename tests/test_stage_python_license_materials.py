from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import scripts.stage_python_license_materials as staging


class FakeDistribution:
    def __init__(self, root, name, version, requires=(), files=(), license_value="MIT"):
        self.root = Path(root)
        self.metadata = {"Name": name, "Version": version, "License": license_value}
        self.requires = list(requires)
        self.files = list(files)
        self.version = version

    def locate_file(self, relative):
        return self.root / relative


class StagePythonLicenseMaterialsTests(unittest.TestCase):
    def test_help_exits_without_staging_output(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "--help"
            captured = io.StringIO()
            with redirect_stdout(captured), self.assertRaises(SystemExit) as raised:
                staging.main(["--help"])

            self.assertEqual(raised.exception.code, 0)
            self.assertIn("distribution_directory", captured.getvalue())
            self.assertFalse(output.exists())

    @staticmethod
    def _copy_native_licenses(root: Path) -> None:
        materials = Path(staging.__file__).resolve().parents[1] / "licenses" / "python-runtime"
        for supplemental in staging.SUPPLEMENTAL_NATIVE_LICENSES.values():
            license_files = supplemental.get("license_files")
            if license_files is None:
                license_files = [{"path": supplemental["path"]}]
            for license_file in license_files:
                relative = Path(license_file["path"])
                source = materials / relative
                destination = root / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(source.read_bytes())

    def test_stages_runtime_closure_license_texts_and_flags_missing_material(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            first_license = Path("lightbrowse-0.1.dist-info/LICENSE")
            second_license = Path("dep_a-2.0.dist-info/licenses/LICENSE.txt")
            metadata_helper = Path("dep_a-2.0.dist-info/licenses/AUTHORS.py")
            bytecode_helper = Path("dep_a-2.0.dist-info/licenses/__pycache__/licenses.cpython-314.pyc")
            (root / first_license).parent.mkdir(parents=True)
            (root / first_license).write_text("app license", encoding="utf-8")
            (root / second_license).parent.mkdir(parents=True)
            (root / second_license).write_text("dependency license", encoding="utf-8")
            (root / metadata_helper).write_text("not a license", encoding="utf-8")
            distributions = [
                FakeDistribution(
                    root,
                    "lightbrowse",
                    "0.1",
                    requires=("dep-a>=2", "dev-only>=1; extra == 'dev'"),
                    files=(first_license,),
                    license_value="Apache-2.0",
                ),
                FakeDistribution(
                    root,
                    "dep-a",
                    "2.0",
                    requires=("dep-b>=3",),
                    files=(second_license, metadata_helper, bytecode_helper),
                ),
                FakeDistribution(root, "dep-b", "3.1", files=()),
                FakeDistribution(root, "dev-only", "1.2", files=()),
            ]
            destination = root / "Lightbrowse.dist"

            manifest = staging.stage_python_license_materials(distributions, destination)

            self.assertEqual(
                [component["name"] for component in manifest["components"]],
                ["dep-a", "dep-b", "lightbrowse"],
            )
            self.assertNotIn("dev-only", json.dumps(manifest))
            copied = manifest["components"][0]["license_files"][0]
            copied_path = destination / copied["path"]
            self.assertEqual(copied["sha256"], hashlib.sha256(copied_path.read_bytes()).hexdigest())
            portaudio = manifest["supplemental_native_components"][0]
            portaudio_path = destination / portaudio["license_file"]
            self.assertEqual(portaudio["name"], "portaudio")
            self.assertEqual(portaudio["version"], "19.7.0")
            self.assertEqual(portaudio["sha256"], hashlib.sha256(portaudio_path.read_bytes()).hexdigest())
            openssl = next(
                item for item in manifest["supplemental_native_components"] if item["name"] == "openssl"
            )
            openssl_path = destination / openssl["license_file"]
            self.assertEqual(openssl["version"], "3.5.9")
            self.assertEqual(openssl["license_expression"], "Apache-2.0")
            self.assertEqual(openssl["source"], staging.SUPPLEMENTAL_NATIVE_LICENSES["openssl"]["source"])
            self.assertEqual(openssl["sha256"], hashlib.sha256(openssl_path.read_bytes()).hexdigest())
            self.assertIn(b"Apache License", openssl_path.read_bytes())
            intel = next(
                item for item in manifest["supplemental_native_components"]
                if item["name"] == "intel-openmp"
            )
            self.assertEqual(intel["version"], "2025.3.0.640")
            self.assertEqual(
                intel["binary_sha256"],
                staging.SUPPLEMENTAL_NATIVE_LICENSES["intel-openmp"]["binary_sha256"],
            )
            self.assertEqual(
                intel["source_package_sha256"],
                staging.SUPPLEMENTAL_NATIVE_LICENSES["intel-openmp"]["source_package_sha256"],
            )
            self.assertEqual(
                intel["license_expression"],
                "LicenseRef-Intel-Simplified-Software-License-2022",
            )
            self.assertEqual(len(intel["license_files"]), 2)
            for staged_file in intel["license_files"]:
                copied_path = destination / staged_file["path"]
                self.assertTrue(copied_path.is_file())
                self.assertEqual(
                    staged_file["sha256"],
                    hashlib.sha256(copied_path.read_bytes()).hexdigest(),
                )
            self.assertFalse((destination / "licenses/Python/dep-a-2.0/AUTHORS.py").exists())
            self.assertFalse((destination / "licenses/Python/dep-a-2.0/licenses/__pycache__/licenses.cpython-314.pyc").exists())
            missing = next(item for item in manifest["components"] if item["name"] == "dep-b")
            self.assertTrue(missing["license_material_missing"])
            self.assertTrue((destination / "licenses/Python/README.txt").is_file())

    def test_adds_reviewed_license_expression_only_for_exact_version_and_license_hash(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            license_file = Path("colorama-0.4.6.dist-info/licenses/LICENSE.txt")
            license_bytes = b"pinned BSD license text"
            (root / license_file).parent.mkdir(parents=True)
            (root / license_file).write_bytes(license_bytes)
            expected_hash = hashlib.sha256(license_bytes).hexdigest()
            dist = FakeDistribution(root, "colorama", "0.4.6", files=(license_file,), license_value=None)

            with patch.dict(staging.LICENSE_METADATA_OVERRIDES, {
                "colorama": {
                    "version": "0.4.6", "sha256": expected_hash,
                    "expression": "BSD-3-Clause", "source": "https://example.invalid/colorama/LICENSE",
                }
            }, clear=True):
                row = staging._component_record(dist, root / "package", root)

            self.assertEqual(row["license_expression"], "BSD-3-Clause")
            self.assertEqual(row["license_metadata_source"], "https://example.invalid/colorama/LICENSE")

            newer = FakeDistribution(root, "colorama", "0.4.7", files=(license_file,), license_value=None)
            with patch.dict(staging.LICENSE_METADATA_OVERRIDES, {
                "colorama": {
                    "version": "0.4.6", "sha256": expected_hash,
                    "expression": "BSD-3-Clause", "source": "https://example.invalid/colorama/LICENSE",
                }
            }, clear=True):
                row = staging._component_record(newer, root / "newer-package", root)
            self.assertIsNone(row["license_expression"])
            self.assertIsNone(row["license_metadata_source"])

    def test_all_reviewed_legacy_license_normalizations_are_version_and_hash_pinned(self):
        expected = {
            "ctranslate2", "colorama", "faster-whisper", "flatbuffers", "h11",
            "huggingface-hub", "onnxruntime", "protobuf", "pyside6",
            "pyside6-addons", "pyside6-essentials", "pyside6-pdf",
            "pyside6-webengine", "pyyaml", "sherpa-onnx", "sherpa-onnx-core",
            "shiboken6", "tqdm", "tokenizers", "webrtcvad-wheels",
        }
        self.assertEqual(set(staging.LICENSE_METADATA_OVERRIDES), expected)
        for name, override in staging.LICENSE_METADATA_OVERRIDES.items():
            with self.subTest(name=name):
                self.assertTrue(override["version"])
                self.assertRegex(override["sha256"], r"^[0-9a-f]{64}$")
                self.assertTrue(override["expression"])
                self.assertTrue(override["source"].startswith("https://"))

    def test_stages_top_level_third_party_notice_file(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self._copy_native_licenses(root)
            notice = Path("onnxruntime/ThirdPartyNotices.txt")
            (root / notice).parent.mkdir(parents=True)
            (root / notice).write_text("third-party notices", encoding="utf-8")
            app = FakeDistribution(
                root, "lightbrowse", "0.1", requires=("onnxruntime>=1.32",), files=()
            )
            runtime = FakeDistribution(root, "onnxruntime", "1.32.0", files=(notice,))

            manifest = staging.stage_python_license_materials(
                [app, runtime], root / "package", supplemental_root=root
            )

            component = next(item for item in manifest["components"] if item["name"] == "onnxruntime")
            self.assertFalse(component["license_material_missing"])
            copied = component["license_files"][0]
            self.assertEqual(copied["path"], "licenses/Python/onnxruntime-1.32.0/ThirdPartyNotices.txt")
            self.assertEqual(
                (root / "package" / copied["path"]).read_text(encoding="utf-8"),
                "third-party notices",
            )

    def test_uses_tagged_supplement_only_for_exact_dependency_version(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self._copy_native_licenses(root)
            license_source = root / "tokenizers-0.23.3" / "LICENSE"
            license_source.parent.mkdir(parents=True)
            license_source.write_text("upstream pinned license", encoding="utf-8")
            distributions = [
                FakeDistribution(
                    root,
                    "lightbrowse",
                    "0.1",
                    requires=("tokenizers>=0.23.3",),
                    files=(),
                ),
                FakeDistribution(root, "tokenizers", "0.23.3", files=()),
            ]
            with patch.dict(
                staging.SUPPLEMENTAL_LICENSES,
                {
                    "tokenizers": {
                        "version": "0.23.3",
                        "path": "tokenizers-0.23.3/LICENSE",
                        "sha256": hashlib.sha256(b"upstream pinned license").hexdigest(),
                        "source": "https://example.invalid/tokenizers/v0.23.3/LICENSE",
                    }
                },
                clear=True,
            ):
                manifest = staging.stage_python_license_materials(
                    distributions, root / "package", supplemental_root=root
                )

            component = next(item for item in manifest["components"] if item["name"] == "tokenizers")
            self.assertFalse(component["license_material_missing"])
            self.assertEqual(component["license_files"][0]["source"], "https://example.invalid/tokenizers/v0.23.3/LICENSE")
            self.assertEqual(
                (root / "package" / component["license_files"][0]["path"]).read_text(encoding="utf-8"),
                "upstream pinned license",
            )

            with patch.dict(
                staging.SUPPLEMENTAL_LICENSES,
                {
                    "tokenizers": {
                        "version": "0.23.3",
                        "path": "tokenizers-0.23.3/LICENSE",
                        "sha256": "0" * 64,
                        "source": "https://example.invalid/tokenizers/v0.23.3/LICENSE",
                    }
                },
                clear=True,
            ):
                with self.assertRaisesRegex(RuntimeError, "pinned upstream license hash mismatch"):
                    staging.stage_python_license_materials(
                        distributions, root / "bad-package", supplemental_root=root
                    )

    def test_rejects_modified_pinned_native_license(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self._copy_native_licenses(root)
            native_license = root / staging.SUPPLEMENTAL_NATIVE_LICENSES["portaudio"]["path"]
            native_license.parent.mkdir(parents=True, exist_ok=True)
            native_license.write_text("modified notice", encoding="utf-8")
            distribution = FakeDistribution(root, "lightbrowse", "0.1", files=())

            with self.assertRaisesRegex(RuntimeError, "pinned native license hash mismatch"):
                staging.stage_python_license_materials([distribution], root / "package", supplemental_root=root)

    def test_rejects_modified_pinned_openssl_license(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self._copy_native_licenses(root)
            native_license = root / staging.SUPPLEMENTAL_NATIVE_LICENSES["openssl"]["path"]
            native_license.parent.mkdir(parents=True, exist_ok=True)
            native_license.write_text("modified OpenSSL license", encoding="utf-8")
            distribution = FakeDistribution(root, "lightbrowse", "0.1", files=())

            with self.assertRaisesRegex(RuntimeError, "pinned native license hash mismatch for openssl"):
                staging.stage_python_license_materials([distribution], root / "package", supplemental_root=root)

    def test_stages_hash_pinned_cpython_runtime_license(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            distribution = FakeDistribution(root, "lightbrowse", "0.1", files=())

            manifest = staging.stage_python_license_materials(
                [distribution], root / "package", runtime_version="3.14.10"
            )

            record = manifest["cpython_runtime"]
            target = root / "package" / record["license_file"]
            self.assertEqual(record["version"], "3.14.10")
            self.assertEqual(record["license_expression"], "PSF-2.0")
            self.assertEqual(record["source"], staging.CPYTHON_RUNTIME_LICENSES["3.14.10"]["source"])
            self.assertEqual(record["sha256"], staging.CPYTHON_RUNTIME_LICENSES["3.14.10"]["sha256"])
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), record["sha256"])

    def test_rejects_modified_pinned_cpython_runtime_license(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            license_source = root / staging.CPYTHON_RUNTIME_LICENSES["3.14.10"]["path"]
            license_source.parent.mkdir(parents=True)
            license_source.write_text("tampered CPython license", encoding="utf-8")
            distribution = FakeDistribution(root, "lightbrowse", "0.1", files=())

            with self.assertRaisesRegex(RuntimeError, "pinned CPython license hash mismatch"):
                staging.stage_python_license_materials(
                    [distribution],
                    root / "package",
                    supplemental_root=root,
                    runtime_version="3.14.10",
                    runtime_license_path=license_source,
                )


if __name__ == "__main__":
    unittest.main()
