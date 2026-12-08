"""Create a review queue linking packaged native binaries to candidate owners/notices.

Signer and path rules are hints for a human reviewer, never proof of legal
redistribution eligibility. Every row remains explicitly unreviewed.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path, PurePosixPath
import hashlib
import re
from typing import Any


def _path(value: Any) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("inventory paths must be non-empty strings")
    normalized = value.replace("\\", "/")
    candidate = PurePosixPath(normalized)
    if (candidate.is_absolute() or ":" in normalized
            or any(part in {"", ".", ".."} for part in candidate.parts)):
        raise ValueError(f"unsafe inventory path: {value!r}")
    return candidate.as_posix()


def _csv_index(path: str | Path, *, include_signer: bool = False) -> dict[str, dict[str, str]]:
    required = {"path", "bytes", "sha256"}
    if include_signer:
        required |= {"authenticode_status", "signer_subject"}
    result = {}
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(f"CSV is missing required columns: {', '.join(sorted(required))}")
        for raw in reader:
            relative = _path(raw.get("path"))
            key = relative.casefold()
            if key in result:
                raise ValueError(f"duplicate case-insensitive inventory path: {relative}")
            try:
                size = int(raw.get("bytes", ""))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid inventory size: {relative}") from exc
            digest = str(raw.get("sha256", "")).lower()
            if size < 0 or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError(f"invalid inventory hash or size: {relative}")
            row = {"path": relative, "bytes": str(size), "sha256": digest}
            if include_signer:
                row["authenticode_status"] = str(raw.get("authenticode_status", ""))
                row["signer_subject"] = str(raw.get("signer_subject", ""))
                row["signer_thumbprint"] = str(raw.get("signer_thumbprint", ""))
            result[key] = row
    return result


def _components(document: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    raw_components = document.get("components")
    if not isinstance(raw_components, list):
        raise ValueError("Python component manifest must include a components list")
    components = {}
    for item in raw_components:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            continue
        components[item["name"].casefold().replace("_", "-")] = item
    runtime = document.get("cpython_runtime")
    runtimes = {"python": runtime} if isinstance(runtime, dict) else {}
    for item in document.get("supplemental_native_components", []):
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            runtimes[item["name"].casefold().replace("_", "-")] = item
    return components, runtimes


_ALIASES = {
    "python": ("_asyncio", "_bz2", "_ctypes", "_decimal", "_hashlib", "_lzma", "_multiprocessing", "_overlapped", "_queue", "_socket", "_sqlite3", "_ssl", "_uuid", "_wmi", "_zstd", "python3.dll", "python314.dll", "python311.dll"),
    "cffi": ("_cffi_backend",),
    "webrtcvad": ("webrtcvad",),
    "webrtcvad-wheels": ("webrtcvad",),
    "ctranslate2": ("ctranslate2",),
    "hf-xet": ("hf_xet", "hf-xet"),
    "onnxruntime": ("onnxruntime",),
    "numpy": ("numpy/", "numpy.libs/"),
    "sherpa-onnx": ("sherpa_onnx",),
    "sherpa-onnx-core": ("sherpa_onnx",),
    "tokenizers": ("tokenizers/",),
    "pyyaml": ("yaml/",),
    "sounddevice": ("sounddevice",),
    "portaudio": ("portaudio",),
    "intel-openmp": ("libiomp",),
}

_QT_MODULE_SOURCE_URLS = {
    "Qt Base": "https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtbase-everywhere-src-6.12.0.tar.xz",
    "Qt Declarative": "https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtdeclarative-everywhere-src-6.12.0.tar.xz",
    "Qt PDF": "https://download.qt.io/official_releases/qtwebengine/6.140/6.140.0/src/qtwebengine-everywhere-src-6.140.0.tar.xz",
    "Qt Positioning": "https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtpositioning-everywhere-src-6.12.0.tar.xz",
    "Qt SVG": "https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtsvg-everywhere-src-6.12.0.tar.xz",
    "Qt WebChannel": "https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtwebchannel-everywhere-src-6.12.0.tar.xz",
}

_QT_MODULE_DLLS = {
    **dict.fromkeys(("qt6core.dll", "qt6gui.dll", "qt6network.dll", "qt6opengl.dll",
                     "qt6printsupport.dll", "qt6test.dll", "qt6widgets.dll"), "Qt Base"),
    **dict.fromkeys(("qt6qml.dll", "qt6qmlmeta.dll", "qt6qmlmodels.dll",
                     "qt6qmlworkerscript.dll", "qt6quick.dll", "qt6quickwidgets.dll"),
                    "Qt Declarative"),
    "qt6pdf.dll": "Qt PDF",
    "qt6positioning.dll": "Qt Positioning",
    "qt6svg.dll": "Qt SVG",
    "qt6webchannel.dll": "Qt WebChannel",
}

# Exact Qt runtime DLL payload hashes from the pinned PySide6 Windows wheels in
# uv.lock. These identify wheel provenance only; the upstream wheel's terms,
# Qt's selected license option, and any other bundled code still need review.
_PYSIDE6_WHEEL_DLLS = {
    "pyside6-essentials": {
        "version": "6.12.0",
        "url": "https://files.pythonhosted.org/packages/03/61/9a7e32a37b224f68506785bfb0f288d516098ec71681782d72b695a6c95d/pyside6_essentials-6.12.0-cp310-abi3-win_amd64.whl",
        "wheel_sha256": "c9a95102aa23c1f86516a30d5a9be37552d324eee7e567eb7508973f1218cb42",
        "files": {
            "qt6core.dll": "f57ed38afd95d0306cca9d88d997f639f70c7628a4f1f064eae291d579487121",
            "qt6gui.dll": "abd20026e190e8cc69667d1bea042db05cd353cc05e7da74b063c20b7da3f6cd",
            "qt6network.dll": "1c7c393b264ae78f4dee211656377a086c4be714bf768d3135f94f11c1d0be61",
            "qt6opengl.dll": "788b743bfaca141ca83e28c161646d51de92a71adf7a86c653c36fdea5a9bf5b",
            "qt6printsupport.dll": "990d93790aff279a2bb94bb569c5adfce2e0d0bff9baa80b6017bc48b9bac6e0",
            "qt6qml.dll": "0be9fc8ad3b7d2d19d0ed49a9026f02b78c4498ab2f53ca574d34a0740d7888a",
            "qt6qmlmeta.dll": "6edac38b27868e69c8ae15b08145688b02358426d5d652a0d2865ca4476fde0a",
            "qt6qmlmodels.dll": "78e79eee241326da0754e29f4b372dee9ff7b75f3484099504c4750ac1f519e6",
            "qt6qmlworkerscript.dll": "475456ab8f1e9570f5f5f496b0941445a34fca4bbac0dd07ea84ee5ea15e7194",
            "qt6quick.dll": "3c93688f36ad4e5c5c2fd73587f50ee94e1dfa4891805bbe5d6d0c031450faa2",
            "qt6quickwidgets.dll": "cfa7207b667c7bb74da6ac28b1f437f90b6cad6bbb76ab35d13f11278168c1b4",
            "qt6svg.dll": "8f1de5b28aab1eedb415c751c81f9cfaa2804242868c0ceea5f3fdb4b2babca4",
            "qt6test.dll": "794b3e98d8f30e5dc88f886a501bddf752066d411e5ac45c67a839ce6c32bdb4",
            "qt6widgets.dll": "2f62cbe2869fff4e20df7369c2786e1ec7ec290d5a63d1371b7f70cf06909c3f",
        },
    },
    "pyside6-addons": {
        "version": "6.12.0",
        "url": "https://files.pythonhosted.org/packages/02/41/ba3d52fe2acd942ebf71eb02b3bdf0897f7f6f4ce8f52289cb50228e48d3/pyside6_addons-6.12.0-cp310-abi3-win_amd64.whl",
        "wheel_sha256": "98d8d62010da6605344cee83e5c96fb846170a1f2d924523f10f5d92078b02b0",
        "files": {
            "qt6positioning.dll": "79adbb23c793b10fd78c2db838a63c0cedbcf272ba3f2bd6f6230d160b0589f3",
            "qt6webchannel.dll": "2392c5e0cd524f7242919c4126f57658d47cfa6cc5ae8a464490d1abc86aaf3c",
        },
    },
    "pyside6-pdf": {
        "version": "6.12.0.140",
        "url": "https://files.pythonhosted.org/packages/0e/8a/3f5eab9eb9e6486f0334b100322bbd0aff432dd90ad7977a3910979a163f/pyside6_pdf-6.12.0.140-cp310-abi3-win_amd64.whl",
        "wheel_sha256": "4971ba1a0ca15e7c29cfd808e9600aeb46b2305dad01456eb09fa3197166268e",
        "files": {
            "qt6pdf.dll": "5caf5744e017df85455c5c7e11028c5ec2765633a7ca64a11d7b64d127f6c4cc",
        },
    },
}

_NUMPY_WHEEL_DLLS = {
    "msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll": {
        "version": "2.5.5",
        "url": "https://files.pythonhosted.org/packages/74/e2/494516771374b43060c1b778b371cba53d576abd3aee1275eecd73896e3b/numpy-2.5.5-cp314-cp314-win_amd64.whl",
        "wheel_sha256": "20145b11776d2f7570cd61351b156a51d3a341822282095baa819d87272bc710",
        "dll_sha256": "a4c2229bdc2a2a630acdc095b4d86008e5c3e3bc7773174354f3da4f5beb9cde",
    },
}

# Third-party NuGet packages that carry unmodified Microsoft runtime DLLs.
# Exact matches establish that the DLL is present in that package, but do not
# establish that this project has a Microsoft redistribution grant.
_MICROSOFT_VC_RUNTIME_NUGET_DLLS = {
    "msvcp140.dll": {
        "version": "15.0.0-beta002",
        "runtime_version": "14.44.35211.0",
        "url": "https://www.nuget.org/packages/ThinkGeo.Dependency.MicrosoftVisualCRunTime140/15.0.0-beta002",
        "nupkg_sha256": "ee97416e387cb45dee09a00f36f00e32ae9025f8ec8cde3e8fb5f6b123133d1a",
        "dll_sha256": "0f885b509a685d2bbfa652fed26b5fb31d88fbdab0a978c641d1c7b8aa460aa9",
    },
    "msvcp140_1.dll": {
        "version": "15.0.0-beta002",
        "runtime_version": "14.44.35211.0",
        "url": "https://www.nuget.org/packages/ThinkGeo.Dependency.MicrosoftVisualCRunTime140/15.0.0-beta002",
        "nupkg_sha256": "ee97416e387cb45dee09a00f36f00e32ae9025f8ec8cde3e8fb5f6b123133d1a",
        "dll_sha256": "bfad5aef4c63a669e3c140655cdfdf395b6c979b400a447bd5dcb65ed8826c3d",
    },
    "msvcp140_2.dll": {
        "version": "15.0.0-beta002",
        "runtime_version": "14.44.35211.0",
        "url": "https://www.nuget.org/packages/ThinkGeo.Dependency.MicrosoftVisualCRunTime140/15.0.0-beta002",
        "nupkg_sha256": "ee97416e387cb45dee09a00f36f00e32ae9025f8ec8cde3e8fb5f6b123133d1a",
        "dll_sha256": "3ea06f0ee098b4823cb79599df3780e7f23cce52c19aac31d2a0d47efe33a5e9",
    },
    "vcruntime140.dll": {
        "version": "15.1.0-beta001",
        "runtime_version": "14.51.36247.0",
        "url": "https://www.nuget.org/packages/ThinkGeo.Dependency.MicrosoftVisualCRunTime140/15.1.0-beta001",
        "nupkg_sha256": "252e32463afe4f076186cefc4f95fbad0f28592a1c484c963d40cfaee182d000",
        "dll_sha256": "d1f4225df2cd877dbf130d5668a021dce3f94118455ff5ec952061c30afc9ce7",
    },
    "vcruntime140_1.dll": {
        "version": "15.1.0-beta001",
        "runtime_version": "14.51.36247.0",
        "url": "https://www.nuget.org/packages/ThinkGeo.Dependency.MicrosoftVisualCRunTime140/15.1.0-beta001",
        "nupkg_sha256": "252e32463afe4f076186cefc4f95fbad0f28592a1c484c963d40cfaee182d000",
        "dll_sha256": "a7146c08f89fe5b04541ab507cdb59ff7b44534d4ba3c668a426c6450a03434e",
    },
}


def _candidate(
    path: str,
    signer: str,
    components: dict[str, dict],
    runtimes: dict[str, dict],
    *,
    binary_sha256: str | None = None,
):
    folded = path.casefold()
    subject = signer.casefold()
    dll_name = PurePosixPath(folded).name
    if binary_sha256:
        numpy_wheel = _NUMPY_WHEEL_DLLS.get(dll_name)
        if numpy_wheel and binary_sha256.casefold() == numpy_wheel["dll_sha256"]:
            return (
                "Microsoft Visual C++ runtime bundled in NumPy wheel",
                "exact SHA-256 match to pinned NumPy wheel DLL payload; Microsoft redistribution terms remain separate",
                [],
            )
        for distribution, wheel in _PYSIDE6_WHEEL_DLLS.items():
            expected_hash = wheel["files"].get(dll_name)
            if expected_hash and binary_sha256.casefold() == expected_hash:
                component = components.get(distribution)
                candidates = (
                    [component]
                    if component and component.get("version") == wheel["version"]
                    else []
                )
                return (
                    f"Qt runtime from {distribution}",
                    "exact SHA-256 match to pinned PyPI wheel DLL payload",
                    candidates,
                )
        microsoft_runtime = _MICROSOFT_VC_RUNTIME_NUGET_DLLS.get(dll_name)
        if microsoft_runtime and binary_sha256.casefold() == microsoft_runtime["dll_sha256"]:
            return (
                "Microsoft Visual C++ runtime from exact NuGet payload",
                "exact SHA-256 match to NuGet package DLL; package identifies it as an unmodified Microsoft binary; Microsoft redistribution terms remain separate",
                [],
            )
    if folded.startswith("onnxruntime/") and "onnxruntime" in components:
        return "onnxruntime", "package path; verify Microsoft-signed wheel payload", [components["onnxruntime"]]
    if (
        "python software foundation" in subject
        and folded.rsplit("/", 1)[-1].startswith(("libcrypto-", "libssl-"))
        and "openssl" in runtimes
    ):
        return "openssl", "filename and CPython runtime dependency; verify exact bundled version", [runtimes["openssl"]]
    if "python software foundation" in subject:
        return "Python runtime", "signer", [runtimes["python"]] if "python" in runtimes else []
    if "the qt company" in subject:
        module = _QT_MODULE_DLLS.get(PurePosixPath(folded).name)
        if module is not None:
            return (
                module,
                "Qt-signed DLL basename identifies a source-module candidate; verify exact build correspondence",
                [],
            )
        name = "PySide6_Essentials" if any(token in folded for token in ("pyside6", "shiboken")) else "QtWebEngine"
        candidates = [item for key, item in components.items() if key == name.casefold().replace("_", "-")]
        return ("Qt for Python" if name.startswith("PySide") else "Qt / Chromium WebEngine"), "Authenticode signer; confirm module from path", candidates
    if "microsoft corporation" in subject:
        return "Microsoft Windows runtime", "Authenticode signer; confirm redistribution scope", []
    if "intel corporation" in subject:
        owner = runtimes.get("intel-openmp")
        expected_hash = owner.get("binary_sha256", "").casefold() if owner else ""
        if expected_hash and binary_sha256 and binary_sha256.casefold() == expected_hash:
            return (
                "Intel runtime",
                "Authenticode signer and exact SHA-256 match to pinned Intel OpenMP NuGet payload",
                [owner],
            )
        return "Intel runtime", "Authenticode signer; exact owning package/version not matched", []
    if folded == "main.exe":
        return "Lightbrowse first-party", "application entry point; verify repository license and bundled obligations", [components["lightbrowse"]] if "lightbrowse" in components else []
    matches = []
    for name, aliases in _ALIASES.items():
        if any(alias in folded for alias in aliases):
            item = components.get(name) or runtimes.get(name)
            if item is not None:
                matches.append((name, item))
    match_names = {name for name, _ in matches}
    if match_names == {"sherpa-onnx", "sherpa-onnx-core"}:
        return "sherpa-onnx + sherpa-onnx-core", "native extension path; confirm split-package ownership and terms", [item for _, item in matches]
    if match_names == {"sounddevice", "portaudio"}:
        return "PortAudio bundled by sounddevice", "wheel payload path; confirm both wrapper and native-library terms", [item for _, item in matches]
    if len(matches) == 1:
        name, item = matches[0]
        return name, "filename/path heuristic; confirm linkage", [item]
    if len(matches) > 1:
        return "ambiguous: " + ", ".join(name for name, _ in matches), "multiple filename/path matches", [item for _, item in matches]
    if "qt" in folded or "pyside" in folded or "shiboken" in folded:
        notices = [item for key, item in components.items() if key.startswith(("pyside6", "shiboken6"))]
        return "Qt / Qt for Python", "filename heuristic; confirm module", notices
    return "unresolved", "no reliable component match", []


def _qt_webengine_spdx_candidates(package_root: Path) -> tuple[dict[str, str], str | None]:
    """Read package-specific Qt WebEngine file/package expressions when present.

    The generated SPDX is a candidate source, not proof that a particular
    redistributed binary is licensed under every listed alternative. Keep
    matching rows explicitly unreviewed.
    """
    spdx_directory = package_root / "licenses" / "QtWebEngine" / "SPDX"
    candidates = sorted(
        path for path in spdx_directory.glob("qtwebengine-*.spdx.json")
        if re.fullmatch(r"qtwebengine-\d+(?:\.\d+)+\.spdx\.json", path.name, re.IGNORECASE)
    )
    if not candidates:
        return {}, None
    if len(candidates) != 1:
        raise ValueError("expected at most one versioned Qt WebEngine SPDX candidate in the package")
    spdx_path = candidates[0]
    document = json.loads(spdx_path.read_text(encoding="utf-8-sig"))
    result: dict[str, str] = {}
    for item in document.get("files", []):
        if not isinstance(item, dict) or not isinstance(item.get("fileName"), str):
            continue
        name = PurePosixPath(item["fileName"].replace("\\", "/")).name.casefold()
        expression = item.get("licenseConcluded")
        if not isinstance(expression, str) or expression in {"NOASSERTION", "NONE"}:
            expression = item.get("licenseInfoInFile")
        if isinstance(expression, str) and expression not in {"NOASSERTION", "NONE"}:
            result[name] = expression
    for item in document.get("packages", []):
        if not isinstance(item, dict) or item.get("name") != "QtWebEngineProcess":
            continue
        expression = item.get("licenseConcluded")
        if not isinstance(expression, str) or expression in {"NOASSERTION", "NONE"}:
            expression = item.get("licenseDeclared")
        if isinstance(expression, str) and expression not in {"NOASSERTION", "NONE"}:
            result["qtwebengineprocess.exe"] = expression
    return result, spdx_path.relative_to(package_root).as_posix()


def build_crosswalk(package_root: str | Path, package_inventory_path: str | Path, native_inventory_path: str | Path,
                    components_path: str | Path) -> list[dict[str, str]]:
    root = Path(package_root).resolve(strict=True)
    package = _csv_index(package_inventory_path)
    native = _csv_index(native_inventory_path, include_signer=True)
    document = json.loads(Path(components_path).read_text(encoding="utf-8-sig"))
    if not isinstance(document, dict):
        raise ValueError("Python component manifest must be a JSON object")
    components, runtimes = _components(document)
    qt_spdx_candidates, qt_spdx_reference = _qt_webengine_spdx_candidates(root)
    rows = []
    for key, binary in sorted(native.items(), key=lambda item: item[1]["path"].casefold()):
        packaged = package.get(key)
        if packaged is None or any(packaged[field] != binary[field] for field in ("bytes", "sha256")):
            raise ValueError(f"native inventory does not match the package inventory: {binary['path']}")
        native_file = (root / Path(*PurePosixPath(binary["path"]).parts)).resolve(strict=True)
        try:
            native_file.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"native inventory path escapes package root: {binary['path']}") from exc
        actual_size = native_file.stat().st_size
        actual_hash = hashlib.sha256(native_file.read_bytes()).hexdigest()
        if actual_size != int(binary["bytes"]) or actual_hash != binary["sha256"]:
            raise ValueError(f"native inventory does not match exact package bytes: {binary['path']}")
        name, basis, candidates = _candidate(
            binary["path"], binary["signer_subject"], components, runtimes,
            binary_sha256=binary["sha256"],
        )
        notices = []
        sources = []
        expressions = []
        microsoft_runtime = _MICROSOFT_VC_RUNTIME_NUGET_DLLS.get(
            PurePosixPath(binary["path"].casefold()).name
        )
        if microsoft_runtime and binary["sha256"] == microsoft_runtime["dll_sha256"]:
            sources.append(
                f"{microsoft_runtime['url']} (NuGet package SHA-256 "
                f"{microsoft_runtime['nupkg_sha256']}; package declares unmodified Microsoft runtime "
                f"{microsoft_runtime['runtime_version']}; exact DLL payload match; Microsoft redistribution terms remain separate)"
            )
        for distribution, wheel in _PYSIDE6_WHEEL_DLLS.items():
            expected_hash = wheel["files"].get(PurePosixPath(binary["path"].casefold()).name)
            if expected_hash and binary["sha256"] == expected_hash:
                sources.append(
                    f"{wheel['url']} (wheel SHA-256 {wheel['wheel_sha256']}; exact DLL payload match)"
                )
                break
        numpy_wheel = _NUMPY_WHEEL_DLLS.get(PurePosixPath(binary["path"].casefold()).name)
        if numpy_wheel and binary["sha256"] == numpy_wheel["dll_sha256"]:
            sources.append(
                f"{numpy_wheel['url']} (NumPy {numpy_wheel['version']} wheel SHA-256 "
                f"{numpy_wheel['wheel_sha256']}; exact DLL payload match; bundled Microsoft runtime terms remain separate)"
            )
        if name in _QT_MODULE_SOURCE_URLS:
            sources.append(_QT_MODULE_SOURCE_URLS[name])
        qt_spdx_expression = qt_spdx_candidates.get(PurePosixPath(binary["path"]).name.casefold())
        if name == "Qt / Chromium WebEngine" and qt_spdx_expression and qt_spdx_reference:
            expressions.append(qt_spdx_expression)
            sources.append(f"{qt_spdx_reference} (Qt-generated SPDX candidate for packaged component)")
            basis += "; Qt WebEngine package-specific SPDX file/package record"
        for component in candidates:
            license_files = component.get("license_files", [])
            if isinstance(component.get("license_file"), str):
                license_files = [*license_files, {"path": component["license_file"], "source": component.get("source")}]
            for license_file in license_files:
                if not isinstance(license_file, dict):
                    continue
                reference = license_file.get("path")
                if isinstance(reference, str):
                    safe_reference = _path(reference)
                    if safe_reference.casefold() not in package:
                        raise ValueError(f"candidate notice is absent from package inventory: {safe_reference}")
                    notices.append(safe_reference)
                if isinstance(license_file.get("source"), str):
                    sources.append(license_file["source"])
            for field in ("license_expression", "license_metadata"):
                if isinstance(component.get(field), str) and component[field] not in expressions:
                    expressions.append(component[field])
            for field in ("homepage", "license_metadata_source", "source"):
                if isinstance(component.get(field), str) and component[field] not in sources:
                    sources.append(component[field])
        if name == "Qt / Chromium WebEngine":
            notices.extend(
                record["path"] for record in package.values()
                if record["path"].casefold().startswith("licenses/qtwebengine/")
            )
        rows.append({
            "path": binary["path"], "bytes": binary["bytes"], "sha256": binary["sha256"],
            "authenticode_status": binary["authenticode_status"],
            "signer_subject": binary["signer_subject"], "signer_thumbprint": binary["signer_thumbprint"],
            "candidate_component": name, "mapping_basis": basis,
            "license_expression_candidates": "; ".join(expressions),
            "notice_paths": "; ".join(sorted(set(notices))),
            "source_references": "; ".join(sorted(set(sources))),
            "review_status": "UNREVIEWED — candidate mapping only; verify ownership, linkage, terms, and source duties",
        })
    return rows


def write_crosswalk(package_root: str | Path, package_inventory_path: str | Path, native_inventory_path: str | Path,
                    components_path: str | Path, output_path: str | Path) -> dict[str, int]:
    destination = Path(output_path).resolve()
    package_root = Path(package_root).resolve(strict=True)
    if destination.exists():
        raise FileExistsError(f"refusing to overwrite crosswalk: {destination}")
    try:
        destination.relative_to(package_root)
    except ValueError:
        pass
    else:
        raise ValueError("crosswalk output must remain outside the package directory")
    rows = build_crosswalk(package_root, package_inventory_path, native_inventory_path, components_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fields = tuple(rows[0]) if rows else ("path", "review_status")
    with destination.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    unresolved = sum(row["candidate_component"].startswith(("unresolved", "ambiguous")) for row in rows)
    return {"native_files": len(rows), "unresolved_or_ambiguous": unresolved,
            "all_rows_require_manual_review": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package_root", type=Path)
    parser.add_argument("package_inventory", type=Path)
    parser.add_argument("native_inventory", type=Path)
    parser.add_argument("python_components", type=Path)
    parser.add_argument("output_csv", type=Path)
    args = parser.parse_args(argv)
    result = write_crosswalk(args.package_root, args.package_inventory, args.native_inventory,
                             args.python_components, args.output_csv)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
