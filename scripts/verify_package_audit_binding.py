"""Verify that a Windows package privacy report refers to one exact package.

This checks provenance and inventory identity only. It does not interpret
network activity or grant privacy, license, or distribution clearance.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from typing import Any


def _safe_relative(value: Any) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("package inventory paths must be non-empty strings")
    path = PurePosixPath(value.replace("\\", "/"))
    if (path.is_absolute() or ":" in value
            or any(part in {"", ".", ".."} for part in path.parts)):
        raise ValueError(f"unsafe package inventory path: {value!r}")
    return path.as_posix()


def _hash_file(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def package_inventory(package_root: str | Path) -> tuple[dict[str, dict[str, Any]], int]:
    """Hash all regular package files and reject unreviewed symlinks."""
    root = Path(package_root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("package_root must be a directory")
    records: dict[str, dict[str, Any]] = {}
    total_bytes = 0
    for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix().casefold()):
        if path.is_symlink():
            raise ValueError(f"package contains an unreviewed symlink: {path.relative_to(root)}")
        if not path.is_file():
            continue
        relative = _safe_relative(path.relative_to(root).as_posix())
        size, file_hash = _hash_file(path)
        key = relative.casefold()
        if key in records:
            raise ValueError(f"case-insensitive duplicate package path: {relative}")
        records[key] = {"path": relative, "bytes": size, "sha256": file_hash}
        total_bytes += size
    return records, total_bytes


def _read_inventory(path: str | Path) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or not {"path", "bytes", "sha256"}.issubset(reader.fieldnames):
            raise ValueError("package inventory CSV must contain path, bytes, and sha256")
        for row in reader:
            relative = _safe_relative(row.get("path"))
            try:
                size = int(row.get("bytes", ""))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid package byte count: {relative}") from exc
            digest = str(row.get("sha256", "")).lower()
            if size < 0 or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError(f"invalid package hash or size: {relative}")
            key = relative.casefold()
            if key in rows:
                raise ValueError(f"duplicate package inventory path: {relative}")
            rows[key] = {"path": relative, "bytes": size, "sha256": digest}
    return rows


def _read_summary(path: str | Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key in values:
            raise ValueError(f"duplicate package summary field: {key}")
        values[key] = value.strip()
    return values


def verify_package_audit_binding(
    package_root: str | Path,
    inventory_csv: str | Path,
    summary_path: str | Path,
    privacy_report_path: str | Path,
) -> dict[str, Any]:
    """Fail unless package, inventory, CI summary, and privacy report all agree."""
    root = Path(package_root).resolve(strict=True)
    actual, total_bytes = package_inventory(root)
    indexed = _read_inventory(inventory_csv)
    if actual != indexed:
        missing = sorted(set(actual) - set(indexed))
        extra = sorted(set(indexed) - set(actual))
        mismatched = sorted(
            key for key in set(actual) & set(indexed)
            if actual[key] != indexed[key]
        )
        raise ValueError(
            f"package inventory differs from package bytes: missing={missing[:5]}, "
            f"extra={extra[:5]}, mismatched={mismatched[:5]}"
        )

    summary = _read_summary(summary_path)
    inventory_file_digest = hashlib.sha256(Path(inventory_csv).read_bytes()).hexdigest()
    main = actual.get("main.exe")
    if main is None:
        raise ValueError("package inventory does not contain main.exe")
    expected_summary = {
        "file_count": str(len(actual)),
        "total_bytes": str(total_bytes),
        "main_exe_sha256": main["sha256"],
    }
    for key, expected in expected_summary.items():
        if summary.get(key) != expected:
            raise ValueError(f"package summary does not match current package: {key}")
    summary_commit = summary.get("source_commit", "")
    summary_run = summary.get("workflow_run_id", "")
    if not re.fullmatch(r"[0-9a-f]{40}", summary_commit) or not summary_run.isdecimal():
        raise ValueError("package summary must declare a full source commit and workflow run ID")

    report = json.loads(Path(privacy_report_path).read_text(encoding="utf-8-sig"))
    if not isinstance(report, dict):
        raise ValueError("privacy report must be a JSON object")
    report_commit = report.get("source_commit", report.get("package_source_commit"))
    report_run = report.get("run_id", report.get("package_workflow_run"))
    report_executable = report.get("executable_sha256", report.get("reviewed_executable_sha256"))
    if report_commit != summary_commit:
        raise ValueError("privacy report source commit differs from the package summary")
    if str(report_run) != summary_run:
        raise ValueError("privacy report workflow run differs from the package summary")
    if report_executable != main["sha256"]:
        raise ValueError("privacy report executable hash differs from the packaged main.exe")
    if report.get("package_inventory_sha256") != inventory_file_digest:
        raise ValueError("privacy report does not bind to the exact full-package inventory")
    if report.get("probe_mode") != "idle_no_microphone":
        raise ValueError("privacy report probe mode must explicitly identify the idle no-microphone scope")
    if report.get("microphone") != "disabled via --no-microphone":
        raise ValueError("privacy report must explicitly record that the microphone was disabled")
    if report.get("transcript_or_audio_recorded") is not False:
        raise ValueError("privacy report must explicitly state that no audio or transcripts were recorded")

    return {
        "source_commit": summary_commit,
        "workflow_run_id": summary_run,
        "file_count": len(actual),
        "total_bytes": total_bytes,
        "main_exe_sha256": main["sha256"],
        "package_inventory_sha256": inventory_file_digest,
        "binding_verified": True,
        "privacy_gate_passed": False,
        "scope": "package/report identity only; activity findings require separate review",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package_root", type=Path)
    parser.add_argument("inventory_csv", type=Path)
    parser.add_argument("package_summary", type=Path)
    parser.add_argument("privacy_report", type=Path)
    args = parser.parse_args(argv)
    result = verify_package_audit_binding(
        args.package_root, args.inventory_csv, args.package_summary, args.privacy_report
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
