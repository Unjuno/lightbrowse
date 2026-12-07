import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.create_native_component_crosswalk import _candidate, build_crosswalk, write_crosswalk


class NativeComponentCrosswalkTests(unittest.TestCase):
    def test_maps_known_wheel_native_payloads_to_manifest_owners(self):
        components = {
            "numpy": {"name": "numpy"},
            "pyyaml": {"name": "pyyaml"},
            "tokenizers": {"name": "tokenizers"},
            "webrtcvad-wheels": {"name": "webrtcvad-wheels"},
        }
        expected = {
            "numpy/_core/_multiarray_umath.pyd": "numpy",
            "numpy.libs/libscipy_openblas.dll": "numpy",
            "yaml/_yaml.pyd": "pyyaml",
            "tokenizers/tokenizers.pyd": "tokenizers",
            "_webrtcvad.pyd": "webrtcvad-wheels",
        }
        for path, owner in expected.items():
            with self.subTest(path=path):
                name, _, candidates = _candidate(path, "", components, {})
                self.assertEqual(name, owner)
                self.assertEqual(candidates[0]["name"], owner)

    def test_maps_microsoft_signed_onnxruntime_payload_by_package_path(self):
        owner = {"name": "onnxruntime", "license_expression": "MIT"}
        components = {"onnxruntime": owner}
        signer = "CN=Microsoft Corporation, O=Microsoft Corporation"
        for path in (
            "onnxruntime/capi/onnxruntime.dll",
            "onnxruntime/capi/onnxruntime_providers_shared.dll",
            "onnxruntime/capi/onnxruntime_pybind11_state.pyd",
        ):
            with self.subTest(path=path):
                name, _, candidates = _candidate(path, signer, components, {})
                self.assertEqual(name, "onnxruntime")
                self.assertEqual(candidates, [owner])

    def test_maps_cpython_bundled_openssl_before_python_signer_fallback(self):
        owner = {"name": "openssl", "version": "3.5.9", "license_expression": "Apache-2.0"}
        signer = "CN=Python Software Foundation, O=Python Software Foundation"
        for path in ("libcrypto-3.dll", "libssl-3.dll"):
            with self.subTest(path=path):
                name, basis, candidates = _candidate(path, signer, {}, {"openssl": owner})
                self.assertEqual(name, "openssl")
                self.assertIn("CPython runtime dependency", basis)
                self.assertEqual(candidates, [owner])

    def test_uses_qt_webengine_package_spdx_as_candidate_for_matching_native_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            package = root / "package"
            spdx = package / "licenses" / "QtWebEngine" / "SPDX" / "qtwebengine-6.140.0.spdx.json"
            spdx.parent.mkdir(parents=True)
            (package / "qt6webenginecore.dll").write_bytes(b"webengine core")
            (package / "QtWebEngineProcess.exe").write_bytes(b"webengine helper")
            spdx.write_text(json.dumps({
                "files": [{
                    "fileName": "./bin/Qt6WebEngineCore.dll",
                    "licenseConcluded": "LicenseRef-Qt-Commercial OR LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only",
                }],
                "packages": [{
                    "name": "QtWebEngineProcess",
                    "licenseConcluded": "LicenseRef-Qt-Commercial OR GPL-3.0-only WITH Qt-GPL-exception-1.0",
                }],
            }), encoding="utf-8")
            components = root / "components.json"
            components.write_text(json.dumps({"components": []}), encoding="utf-8")

            package_files = [package / "qt6webenginecore.dll", package / "QtWebEngineProcess.exe", spdx]
            inventory = root / "package.csv"
            with inventory.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=("path", "bytes", "sha256"))
                writer.writeheader()
                for path in package_files:
                    data = path.read_bytes()
                    writer.writerow({"path": path.relative_to(package).as_posix(), "bytes": len(data),
                                     "sha256": hashlib.sha256(data).hexdigest()})
            native = root / "native.csv"
            with native.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=("path", "bytes", "sha256", "authenticode_status",
                                                            "signer_subject", "signer_thumbprint"))
                writer.writeheader()
                for path in package_files[:2]:
                    data = path.read_bytes()
                    writer.writerow({"path": path.relative_to(package).as_posix(), "bytes": len(data),
                                     "sha256": hashlib.sha256(data).hexdigest(),
                                     "authenticode_status": "Valid", "signer_subject": "CN=The Qt Company",
                                     "signer_thumbprint": "test"})

            rows = build_crosswalk(package, inventory, native, components)

        by_path = {row["path"].casefold(): row for row in rows}
        self.assertIn("LGPL-3.0-only", by_path["qt6webenginecore.dll"]["license_expression_candidates"])
        self.assertIn("qtwebengine-6.140.0.spdx.json", by_path["qt6webenginecore.dll"]["source_references"])
        self.assertIn("GPL-3.0-only WITH Qt-GPL-exception-1.0",
                      by_path["qtwebengineprocess.exe"]["license_expression_candidates"])
        self.assertTrue(all(row["review_status"].startswith("UNREVIEWED") for row in rows))

    def test_marks_composite_native_dependencies_without_calling_them_ambiguous(self):
        components = {
            "sherpa-onnx": {"name": "sherpa-onnx"},
            "sherpa-onnx-core": {"name": "sherpa-onnx-core"},
            "sounddevice": {"name": "sounddevice"},
        }
        runtimes = {"portaudio": {"name": "portaudio"}}
        name, _, candidates = _candidate("sherpa_onnx/lib/_sherpa_onnx.pyd", "", components, runtimes)
        self.assertEqual(name, "sherpa-onnx + sherpa-onnx-core")
        self.assertEqual({item["name"] for item in candidates}, {"sherpa-onnx", "sherpa-onnx-core"})

        name, _, candidates = _candidate("_sounddevice_data/portaudio-binaries/libportaudio64bit.dll", "", components, runtimes)
        self.assertEqual(name, "PortAudio bundled by sounddevice")
        self.assertEqual({item["name"] for item in candidates}, {"sounddevice", "portaudio"})

    def test_maps_application_executable_to_first_party_notice_candidate(self):
        components = {"lightbrowse": {"name": "lightbrowse"}}
        name, _, candidates = _candidate("main.exe", "", components, {})
        self.assertEqual(name, "Lightbrowse first-party")
        self.assertEqual(candidates, [{"name": "lightbrowse"}])

    def create_inputs(self, root: Path):
        package = root / "package"
        package.mkdir()
        (package / "_cffi_backend.pyd").write_bytes(b"native extension")
        (package / "licenses" / "Python" / "cffi-1.0" / "LICENSE").parent.mkdir(parents=True)
        notice = package / "licenses" / "Python" / "cffi-1.0" / "LICENSE"
        notice.write_text("MIT", encoding="utf-8")
        files = [package / "_cffi_backend.pyd", notice]
        inventory = root / "package.csv"
        with inventory.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=("path", "bytes", "sha256"))
            writer.writeheader()
            for path in files:
                data = path.read_bytes()
                writer.writerow({"path": path.relative_to(package).as_posix(), "bytes": len(data),
                                 "sha256": hashlib.sha256(data).hexdigest()})
        native = root / "native.csv"
        data = files[0].read_bytes()
        with native.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=("path", "bytes", "sha256", "authenticode_status",
                                                        "signer_subject", "signer_thumbprint"))
            writer.writeheader()
            writer.writerow({"path": "_cffi_backend.pyd", "bytes": len(data),
                             "sha256": hashlib.sha256(data).hexdigest(),
                             "authenticode_status": "NotSigned", "signer_subject": "",
                             "signer_thumbprint": ""})
        components = root / "components.json"
        components.write_text(json.dumps({"components": [{
            "name": "cffi", "version": "1.0", "license_expression": "MIT",
            "homepage": "https://example.invalid/cffi",
            "license_files": [{"path": "licenses/Python/cffi-1.0/LICENSE", "source": "installed distribution"}],
        }]}), encoding="utf-8")
        return package, inventory, native, components

    def test_maps_native_binary_to_candidate_notice_without_claiming_clearance(self):
        with tempfile.TemporaryDirectory() as temporary:
            package, inventory, native, components = self.create_inputs(Path(temporary))
            rows = build_crosswalk(package, inventory, native, components)
            self.assertEqual(rows[0]["candidate_component"], "cffi")
            self.assertEqual(rows[0]["notice_paths"], "licenses/Python/cffi-1.0/LICENSE")
            self.assertTrue(rows[0]["review_status"].startswith("UNREVIEWED"))

    def test_rejects_native_hash_not_present_in_exact_package_inventory(self):
        with tempfile.TemporaryDirectory() as temporary:
            package, inventory, native, components = self.create_inputs(Path(temporary))
            data = native.read_text(encoding="utf-8").replace(
                hashlib.sha256(b"native extension").hexdigest(), "0" * 64
            )
            native.write_text(data, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match"):
                build_crosswalk(package, inventory, native, components)

    def test_writes_review_csv_outside_package_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            package, inventory, native, components = self.create_inputs(Path(temporary))
            output = Path(temporary) / "crosswalk.csv"
            result = write_crosswalk(package, inventory, native, components, output)
            self.assertEqual(result["native_files"], 1)
            with output.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(rows[0]["review_status"].split(" — ")[0], "UNREVIEWED")
            with self.assertRaises(FileExistsError):
                write_crosswalk(package, inventory, native, components, output)


if __name__ == "__main__":
    unittest.main()
