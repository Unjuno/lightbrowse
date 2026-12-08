import csv
import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch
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

    def test_maps_qt_dlls_to_pinned_pyside_wheels_only_by_exact_hash(self):
        owner = {"name": "pyside6-essentials", "version": "6.12.0", "license_expression": "candidate"}
        name, basis, candidates = _candidate(
            "PySide6/Qt6Core.dll", "CN=The QT Company Oy",
            {"pyside6-essentials": owner}, {},
            binary_sha256="f57ed38afd95d0306cca9d88d997f639f70c7628a4f1f064eae291d579487121",
        )
        self.assertEqual(name, "Qt runtime from pyside6-essentials")
        self.assertIn("exact SHA-256 match", basis)
        self.assertEqual(candidates, [owner])

        name, basis, candidates = _candidate(
            "PySide6/Qt6Core.dll", "CN=The QT Company Oy",
            {"pyside6-essentials": owner}, {},
            binary_sha256="0" * 64,
        )
        self.assertEqual(name, "Qt Base")
        self.assertIn("verify exact build correspondence", basis)
        self.assertEqual(candidates, [])

    def test_maps_numpy_bundled_msvc_runtime_only_by_exact_locked_wheel_hash(self):
        path = "numpy.libs/msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll"
        signer = "CN=Microsoft Corporation, O=Microsoft Corporation"
        name, basis, candidates = _candidate(
            path, signer, {}, {},
            binary_sha256="a4c2229bdc2a2a630acdc095b4d86008e5c3e3bc7773174354f3da4f5beb9cde",
        )
        self.assertEqual(name, "Microsoft Visual C++ runtime bundled in NumPy wheel")
        self.assertIn("exact SHA-256 match", basis)
        self.assertIn("terms remain separate", basis)
        self.assertEqual(candidates, [])

        name, basis, candidates = _candidate(
            path, signer, {}, {}, binary_sha256="0" * 64,
        )
        self.assertEqual(name, "Microsoft Windows runtime")
        self.assertIn("confirm redistribution scope", basis)
        self.assertEqual(candidates, [])

    def test_maps_microsoft_runtime_nuget_payloads_only_by_exact_hash(self):
        binaries = {
            "msvcp140.dll": "0f885b509a685d2bbfa652fed26b5fb31d88fbdab0a978c641d1c7b8aa460aa9",
            "msvcp140_1.dll": "bfad5aef4c63a669e3c140655cdfdf395b6c979b400a447bd5dcb65ed8826c3d",
            "msvcp140_2.dll": "3ea06f0ee098b4823cb79599df3780e7f23cce52c19aac31d2a0d47efe33a5e9",
            "vcruntime140.dll": "d1f4225df2cd877dbf130d5668a021dce3f94118455ff5ec952061c30afc9ce7",
            "vcruntime140_1.dll": "a7146c08f89fe5b04541ab507cdb59ff7b44534d4ba3c668a426c6450a03434e",
        }
        signer = "CN=Microsoft Corporation, O=Microsoft Corporation"
        for filename, digest in binaries.items():
            with self.subTest(filename=filename):
                name, basis, candidates = _candidate(
                    filename, signer, {}, {}, binary_sha256=digest,
                )
                self.assertEqual(name, "Microsoft Visual C++ runtime from exact NuGet payload")
                self.assertIn("exact SHA-256 match", basis)
                self.assertIn("terms remain separate", basis)
                self.assertEqual(candidates, [])

                name, basis, candidates = _candidate(
                    filename, signer, {}, {}, binary_sha256="0" * 64,
                )
                self.assertEqual(name, "Microsoft Windows runtime")
                self.assertIn("confirm redistribution scope", basis)
                self.assertEqual(candidates, [])

    def test_adds_microsoft_nuget_source_reference_without_claiming_license_clearance(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            package = root / "package"
            package.mkdir()
            runtime = package / "msvcp140.dll"
            runtime.write_bytes(b"exact test payload")
            digest = hashlib.sha256(runtime.read_bytes()).hexdigest()
            source_url = "https://www.nuget.org/packages/Example/1.0.0"
            crosswalk_source = {
                runtime.name: {
                    "version": "1.0.0",
                    "runtime_version": "14.44.0.0",
                    "url": source_url,
                    "nupkg_sha256": "a" * 64,
                    "dll_sha256": digest,
                },
            }
            components = root / "components.json"
            components.write_text(json.dumps({"components": []}), encoding="utf-8")

            inventory = root / "package.csv"
            native = root / "native.csv"
            package_row = {"path": runtime.name, "bytes": runtime.stat().st_size, "sha256": digest}
            with inventory.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=tuple(package_row))
                writer.writeheader()
                writer.writerow(package_row)
            with native.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=(
                    "path", "bytes", "sha256", "authenticode_status", "signer_subject", "signer_thumbprint",
                ))
                writer.writeheader()
                writer.writerow({
                    **package_row,
                    "authenticode_status": "Valid",
                    "signer_subject": "CN=Microsoft Corporation",
                    "signer_thumbprint": "test",
                })

            with patch(
                "scripts.create_native_component_crosswalk._MICROSOFT_VC_RUNTIME_NUGET_DLLS",
                crosswalk_source,
            ):
                row = build_crosswalk(package, inventory, native, components)[0]

        self.assertIn(source_url, row["source_references"])
        self.assertIn("exact DLL payload match", row["source_references"])
        self.assertEqual(row["license_expression_candidates"], "")
        self.assertEqual(row["notice_paths"], "")
        self.assertTrue(row["review_status"].startswith("UNREVIEWED"))

    def test_maps_cpython_bundled_openssl_before_python_signer_fallback(self):
        owner = {"name": "openssl", "version": "3.5.9", "license_expression": "Apache-2.0"}
        signer = "CN=Python Software Foundation, O=Python Software Foundation"
        for path in ("libcrypto-3.dll", "libssl-3.dll"):
            with self.subTest(path=path):
                name, basis, candidates = _candidate(path, signer, {}, {"openssl": owner})
                self.assertEqual(name, "openssl")
                self.assertIn("CPython runtime dependency", basis)
                self.assertEqual(candidates, [owner])

    def test_maps_hash_pinned_intel_openmp_runtime_to_both_candidate_notice_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            package = root / "package"
            runtime = package / "libiomp5md.dll"
            runtime.parent.mkdir(parents=True)
            runtime.write_bytes(b"pinned Intel runtime test payload")
            license_path = "licenses/Native/intel-openmp-2025.3.0.640/LICENSE.txt"
            third_party_path = "licenses/Native/intel-openmp-2025.3.0.640/third-party-programs.txt"
            for relative, contents in (
                (license_path, b"Intel license candidate"),
                (third_party_path, b"third-party notice candidate"),
            ):
                path = package / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(contents)
            source = "https://www.nuget.org/packages/intelopenmp.redist.win/2025.3.0.640"
            components = root / "components.json"
            components.write_text(json.dumps({
                "components": [],
                "supplemental_native_components": [{
                    "name": "intel-openmp",
                    "version": "2025.3.0.640",
                    "binary_sha256": hashlib.sha256(runtime.read_bytes()).hexdigest(),
                    "license_expression": "LicenseRef-Intel-Simplified-Software-License-2022",
                    "license_files": [
                        {"path": license_path, "source": source},
                        {"path": third_party_path, "source": source},
                    ],
                }],
            }), encoding="utf-8")
            package_files = [runtime, package / license_path, package / third_party_path]
            inventory = root / "package.csv"
            with inventory.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=("path", "bytes", "sha256"))
                writer.writeheader()
                for path in package_files:
                    data = path.read_bytes()
                    writer.writerow({
                        "path": path.relative_to(package).as_posix(),
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                    })
            native = root / "native.csv"
            data = runtime.read_bytes()
            with native.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(
                    stream,
                    fieldnames=("path", "bytes", "sha256", "authenticode_status", "signer_subject", "signer_thumbprint"),
                )
                writer.writeheader()
                writer.writerow({
                    "path": "libiomp5md.dll",
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "authenticode_status": "Valid",
                    "signer_subject": "CN=Intel Corporation, O=Intel Corporation",
                    "signer_thumbprint": "test",
                })

            rows = build_crosswalk(package, inventory, native, components)

        self.assertEqual(rows[0]["candidate_component"], "Intel runtime")
        self.assertEqual(
            rows[0]["license_expression_candidates"],
            "LicenseRef-Intel-Simplified-Software-License-2022",
        )
        self.assertEqual(set(rows[0]["notice_paths"].split("; ")), {license_path, third_party_path})
        self.assertIn("intelopenmp.redist.win/2025.3.0.640", rows[0]["source_references"])
        self.assertTrue(rows[0]["review_status"].startswith("UNREVIEWED"))

    def test_does_not_attach_pinned_intel_license_to_hash_mismatched_binary(self):
        owner = {
            "name": "intel-openmp",
            "binary_sha256": "a" * 64,
            "license_expression": "LicenseRef-Intel-Simplified-Software-License-2022",
        }
        signer = "CN=Intel Corporation, O=Intel Corporation"
        name, basis, candidates = _candidate(
            "libiomp5md.dll", signer, {}, {"intel-openmp": owner},
            binary_sha256="b" * 64,
        )

        self.assertEqual(name, "Intel runtime")
        self.assertIn("not matched", basis)
        self.assertEqual(candidates, [])

    def test_uses_qt_webengine_package_spdx_as_candidate_for_matching_native_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            package = root / "package"
            spdx = package / "licenses" / "QtWebEngine" / "SPDX" / "qtwebengine-6.140.0.spdx.json"
            spdx.parent.mkdir(parents=True)
            (package / "qt6core.dll").write_bytes(b"Qt Core")
            (package / "qt6qml.dll").write_bytes(b"Qt QML")
            (package / "qt6pdf.dll").write_bytes(b"Qt PDF")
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

            package_files = [
                package / "qt6core.dll", package / "qt6qml.dll", package / "qt6pdf.dll",
                package / "qt6webenginecore.dll", package / "QtWebEngineProcess.exe", spdx,
            ]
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
                for path in package_files[:5]:
                    data = path.read_bytes()
                    writer.writerow({"path": path.relative_to(package).as_posix(), "bytes": len(data),
                                     "sha256": hashlib.sha256(data).hexdigest(),
                                     "authenticode_status": "Valid", "signer_subject": "CN=The Qt Company",
                                     "signer_thumbprint": "test"})

            rows = build_crosswalk(package, inventory, native, components)

        by_path = {row["path"].casefold(): row for row in rows}
        self.assertEqual(by_path["qt6core.dll"]["candidate_component"], "Qt Base")
        self.assertIn("qtbase-everywhere-src-6.12.0.tar.xz",
                      by_path["qt6core.dll"]["source_references"])
        self.assertEqual(by_path["qt6qml.dll"]["candidate_component"], "Qt Declarative")
        self.assertIn("qtdeclarative-everywhere-src-6.12.0.tar.xz",
                      by_path["qt6qml.dll"]["source_references"])
        self.assertEqual(by_path["qt6pdf.dll"]["candidate_component"], "Qt PDF")
        self.assertIn("qtwebengine-everywhere-src-6.140.0.tar.xz",
                      by_path["qt6pdf.dll"]["source_references"])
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
