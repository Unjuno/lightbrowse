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


def _candidate(path: str, signer: str, components: dict[str, dict], runtimes: dict[str, dict]):
    folded = path.casefold()
    subject = signer.casefold()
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
        name = "PySide6_Essentials" if any(token in folded for token in ("pyside6", "shiboken")) else "QtWebEngine"
        candidates = [item for key, item in components.items() if key == name.casefold().replace("_", "-")]
        return ("Qt for Python" if name.startswith("PySide") else "Qt / Chromium WebEngine"), "Authenticode signer; confirm module from path", candidates
    if "microsoft corporation" in subject:
        return "Microsoft Windows runtime", "Authenticode signer; confirm redistribution scope", []
    if "intel corporation" in subject:
        return "Intel runtime", "Authenticode signer; confirm owning package", [runtimes["intel-openmp"]] if "intel-openmp" in runtimes else []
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
        name, basis, candidates = _candidate(binary["path"], binary["signer_subject"], components, runtimes)
        notices = []
        sources = []
        expressions = []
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
