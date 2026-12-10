"""Verify a downloaded Windows package artifact against its CI inventory.

The artifact ZIP is never extracted. This verifies archive identity and package
file bytes only; it does not establish runtime behavior or distribution rights.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
from typing import Any
import zipfile


def _safe_relative(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{label} paths must be non-empty strings")
    normalized = value.replace("\\", "/")
    path = PurePosixPath(normalized)
    if (
        path.is_absolute()
        or ":" in normalized
        or any(part in {"", ".", ".."} for part in normalized.split("/"))
    ):
        raise ValueError(f"unsafe {label} path: {value!r}")
    return path.as_posix()


def _hash_stream(stream) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        size += len(chunk)
        digest.update(chunk)
    return size, digest.hexdigest()


def _read_inventory(path: str | Path) -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or not {"path", "bytes", "sha256"}.issubset(reader.fieldnames):
            raise ValueError("package inventory CSV must contain path, bytes, and sha256")
        for row in reader:
            relative = _safe_relative(row.get("path"), "inventory")
            try:
                size = int(row.get("bytes", ""))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid package byte count: {relative}") from exc
            digest = str(row.get("sha256", "")).lower()
            if size < 0 or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError(f"invalid package hash or size: {relative}")
            key = relative.casefold()
            if key in records:
                raise ValueError(f"duplicate package inventory path: {relative}")
            records[key] = {"path": relative, "bytes": size, "sha256": digest}
    return records


def verify_windows_package_artifact(
    artifact_zip: str | Path,
    inventory_csv: str | Path,
    *,
    expected_artifact_sha256: str,
    expected_artifact_bytes: int,
    package_prefix: str,
    allowed_control_entries: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Verify the outer artifact digest and every package member in its ZIP."""
    artifact = Path(artifact_zip).resolve(strict=True)
    if not artifact.is_file():
        raise ValueError("artifact_zip must be a file")
    if artifact.stat().st_size != expected_artifact_bytes:
        raise ValueError(
            f"artifact byte count mismatch: expected {expected_artifact_bytes}, "
            f"got {artifact.stat().st_size}"
        )
    if not re.fullmatch(r"[0-9a-fA-F]{64}", expected_artifact_sha256):
        raise ValueError("expected_artifact_sha256 must be a 64-character SHA-256")
    with artifact.open("rb") as stream:
        archive_bytes, archive_sha256 = _hash_stream(stream)
    if archive_bytes != expected_artifact_bytes or archive_sha256 != expected_artifact_sha256.lower():
        raise ValueError("artifact ZIP SHA-256 does not match the expected digest")

    prefix = _safe_relative(package_prefix.rstrip("/\\"), "package prefix") + "/"
    prefix_key = prefix.casefold()
    expected = _read_inventory(inventory_csv)
    controls_allowed = {
        _safe_relative(entry, "allowed control entry").casefold()
        for entry in allowed_control_entries
    }
    actual: dict[str, zipfile.ZipInfo] = {}
    controls: set[str] = set()
    with zipfile.ZipFile(artifact) as archive:
        for info in archive.infolist():
            name = info.filename.replace("\\", "/")
            if info.is_dir():
                _safe_relative(name.rstrip("/"), "ZIP")
                continue
            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                raise ValueError(f"ZIP contains an unreviewed symlink: {name}")
            normalized = _safe_relative(name, "ZIP")
            if not normalized.casefold().startswith(prefix_key):
                controls.add(normalized.casefold())
                continue
            relative = normalized[len(prefix):]
            if not relative:
                raise ValueError("ZIP contains an empty package member path")
            key = relative.casefold()
            if key in actual:
                raise ValueError(f"case-insensitive duplicate ZIP package path: {relative}")
            actual[key] = info

        if controls != controls_allowed:
            raise ValueError(
                "unexpected non-package ZIP entries: "
                f"missing={sorted(controls_allowed - controls)[:5]}, "
                f"unlisted={sorted(controls - controls_allowed)[:5]}"
            )
        missing = sorted(expected[key]["path"] for key in expected.keys() - actual.keys())
        extra = sorted(actual[key].filename for key in actual.keys() - expected.keys())
        mismatched = []
        for key in expected.keys() & actual.keys():
            record = expected[key]
            with archive.open(actual[key]) as member:
                size, digest = _hash_stream(member)
            if size != record["bytes"] or digest != record["sha256"]:
                mismatched.append(record["path"])
        if missing or extra or mismatched:
            raise ValueError(
                "package members differ from CI inventory: "
                f"missing={missing[:5]}, extra={extra[:5]}, mismatched={mismatched[:5]}"
            )

    return {
        "artifact_bytes": archive_bytes,
        "artifact_sha256": archive_sha256,
        "package_file_count": len(actual),
        "package_total_bytes": sum(record["bytes"] for record in expected.values()),
        "control_entries": sorted(controls),
        "files_match_inventory": True,
        "distribution_clearance": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact_zip", type=Path)
    parser.add_argument("inventory_csv", type=Path)
    parser.add_argument("--artifact-sha256", required=True)
    parser.add_argument("--artifact-bytes", type=int, required=True)
    parser.add_argument("--package-prefix", required=True)
    parser.add_argument("--allow-control-entry", action="append", default=[])
    args = parser.parse_args(argv)
    result = verify_windows_package_artifact(
        args.artifact_zip,
        args.inventory_csv,
        expected_artifact_sha256=args.artifact_sha256,
        expected_artifact_bytes=args.artifact_bytes,
        package_prefix=args.package_prefix,
        allowed_control_entries=tuple(args.allow_control_entry),
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
