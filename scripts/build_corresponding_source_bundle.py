"""Assemble a hash-verified Qt/PySide source companion for a Windows build."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "licenses" / "QtWebEngine" / "source-materials" / "qt-source-archives.json"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_GIT_REVISION = re.compile(r"^[0-9a-f]{40}$")


def _sha256(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def _load_archive_manifest(path: Path) -> list[dict[str, str]]:
    document = json.loads(path.read_text(encoding="utf-8"))
    archives = document.get("archives") if isinstance(document, dict) else None
    if document.get("schema_version") != 1 or not isinstance(archives, list) or not archives:
        raise ValueError("Source archive manifest must have schema_version 1 and a nonempty archives list")
    seen: set[str] = set()
    validated = []
    for item in archives:
        if not isinstance(item, dict):
            raise ValueError("Source archive manifest entries must be objects")
        filename = item.get("filename")
        url = item.get("url")
        digest = item.get("sha256")
        if (
            not isinstance(filename, str)
            or not filename
            or PurePosixPath(filename).name != filename
            or "\\" in filename
        ):
            raise ValueError("Source archive filenames must be plain basenames")
        key = filename.casefold()
        if key in seen:
            raise ValueError(f"Duplicate source archive filename: {filename}")
        seen.add(key)
        parsed = urlsplit(url) if isinstance(url, str) else None
        if parsed is None or parsed.scheme != "https" or parsed.hostname != "download.qt.io" or parsed.query or parsed.fragment:
            raise ValueError(f"Source archive URL must be a direct HTTPS download.qt.io URL: {filename}")
        if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
            raise ValueError(f"Invalid SHA-256 in source archive manifest: {filename}")
        if not isinstance(item.get("component"), str) or not item["component"].strip():
            raise ValueError(f"Source archive component description is missing: {filename}")
        validated.append({
            "filename": filename,
            "version": str(item.get("version", "")),
            "component": item["component"],
            "url": url,
            "sha256": digest,
        })
    return validated


def build_source_bundle(
    *,
    source_dir: Path,
    manifest_path: Path = DEFAULT_MANIFEST,
    license_materials_dir: Path,
    first_party_source_archive: Path,
    output_path: Path,
    source_revision: str,
    binary_sha256: str,
    build_revision: str | None = None,
) -> dict[str, int | str]:
    """Verify pinned source archives and assemble them with package notices."""
    if not _GIT_REVISION.fullmatch(source_revision):
        raise ValueError("source_revision must be a full 40-character lowercase Git commit hash")
    if build_revision is not None and not _GIT_REVISION.fullmatch(build_revision):
        raise ValueError("build_revision must be a full 40-character lowercase Git commit hash")
    if not _SHA256.fullmatch(binary_sha256):
        raise ValueError("binary_sha256 must be a 64-character lowercase SHA-256")
    source_dir = Path(source_dir).resolve(strict=True)
    manifest_path = Path(manifest_path).resolve(strict=True)
    license_materials_dir = Path(license_materials_dir).resolve(strict=True)
    first_party_source_archive = Path(first_party_source_archive).absolute()
    output_path = Path(output_path).absolute()
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing source bundle: {output_path}")
    if not license_materials_dir.is_dir():
        raise ValueError("license_materials_dir must be a directory")
    if not first_party_source_archive.is_file() or first_party_source_archive.is_symlink():
        raise FileNotFoundError(f"first-party source archive must be a regular file: {first_party_source_archive}")
    first_party_source_archive = first_party_source_archive.resolve(strict=True)
    first_party_source_size, first_party_source_hash = _sha256(first_party_source_archive)

    archives = _load_archive_manifest(manifest_path)
    verified_archives = []
    for item in archives:
        path = source_dir / item["filename"]
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Pinned source archive is missing or not a regular file: {item['filename']}")
        size, actual = _sha256(path)
        if actual != item["sha256"]:
            raise ValueError(f"SHA-256 mismatch for {item['filename']}: expected {item['sha256']}, got {actual}")
        verified_archives.append({**item, "bytes": size})

    license_files = []
    for path in sorted(license_materials_dir.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Symlinks are not accepted in license materials: {path}")
        if path.is_file():
            size, digest = _sha256(path)
            license_files.append({
                "path": path.relative_to(license_materials_dir).as_posix(),
                "bytes": size,
                "sha256": digest,
            })
    if not license_files:
        raise ValueError("No license materials found for the source bundle")

    metadata = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_revision": source_revision,
        "first_party_source_url": f"https://github.com/Unjuno/lightbrowse/tree/{source_revision}",
        "build_revision": build_revision,
        "binary_sha256": binary_sha256,
        "first_party_source_archive": {
            "path": f"first-party/{first_party_source_archive.name}",
            "filename": first_party_source_archive.name,
            "bytes": first_party_source_size,
            "sha256": first_party_source_hash,
        },
        "archives": verified_archives,
        "license_materials": license_files,
        "scope_note": (
            "Integrity-checked corresponding-source companion. This bundle is not legal clearance and does not "
            "by itself establish complete source correspondence, build equivalence, relinking instructions, or "
            "installation information."
        ),
    }
    checksums = (
        f"{first_party_source_hash}  first-party/{first_party_source_archive.name}\n"
        + "".join(f"{item['sha256']}  sources/{item['filename']}\n" for item in verified_archives)
    )
    readme = (
        "Lightbrowse Qt/PySide corresponding-source companion\n"
        "====================================================\n\n"
        f"Lightbrowse source revision: {source_revision}\n"
        f"First-party source: https://github.com/Unjuno/lightbrowse/tree/{source_revision}\n"
        f"Build checkout revision: {build_revision or 'not provided'}\n"
        f"Associated Windows main.exe SHA-256: {binary_sha256}\n\n"
        "The first-party/ folder contains the exact source snapshot used by the package workflow. The sources/ "
        "folder contains the hash-pinned upstream Qt WebEngine, PySide6, and Qt module source "
        "archives listed in SOURCE-BUNDLE-METADATA.json. The licenses/ folder contains the notice and license "
        "materials from the associated Windows package. Verify archives with SOURCE-CHECKSUMS.sha256.\n\n"
        "This bundle is a source-material delivery component. It is not a legal opinion or release approval; "
        "see SOURCE-BUNDLE-METADATA.json for explicit scope limits. Build, relinking, installation, and complete "
        "binary/source correspondence instructions must be finalized and tested for the actual release.\n"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{output_path.name}.", suffix=".tmp", dir=output_path.parent)
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    try:
        with zipfile.ZipFile(temporary_path, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as bundle:
            bundle.writestr("README.txt", readme.encode("utf-8"))
            bundle.writestr(
                "PROJECT-SOURCE.txt",
                (
                    "First-party Lightbrowse source\n"
                    f"Repository: https://github.com/Unjuno/lightbrowse\n"
                    f"Commit: {source_revision}\n"
                    f"Source URL: https://github.com/Unjuno/lightbrowse/tree/{source_revision}\n"
                ).encode("utf-8"),
            )
            bundle.writestr(
                "SOURCE-BUNDLE-METADATA.json",
                (json.dumps(metadata, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
            )
            bundle.writestr("SOURCE-CHECKSUMS.sha256", checksums.encode("ascii"))
            bundle.write(first_party_source_archive, f"first-party/{first_party_source_archive.name}")
            for item in verified_archives:
                bundle.write(source_dir / item["filename"], f"sources/{item['filename']}")
            for item in license_files:
                bundle.write(license_materials_dir / Path(*PurePosixPath(item["path"]).parts), f"licenses/{item['path']}")
        os.replace(temporary_path, output_path)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise

    bundle_size, bundle_hash = _sha256(output_path)
    return {
        "archive_count": len(verified_archives),
        "license_material_count": len(license_files),
        "source_bytes": sum(item["bytes"] for item in verified_archives),
        "bundle_bytes": bundle_size,
        "bundle_sha256": bundle_hash,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True, help="Directory containing the 8 pinned source archives")
    parser.add_argument("--license-materials-dir", type=Path, required=True, help="Package licenses/ directory from the exact build")
    parser.add_argument("--first-party-source-archive", type=Path, required=True, help="Exact source snapshot archive from the package checkout")
    parser.add_argument("--output", type=Path, required=True, help="New ZIP path; existing files are not overwritten")
    parser.add_argument("--source-revision", required=True, help="Full Git commit hash associated with the Windows package")
    parser.add_argument("--build-revision", help="Full Git commit checked out by the Windows package workflow")
    parser.add_argument("--binary-sha256", required=True, help="Exact packaged main.exe SHA-256")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="Pinned archive manifest")
    arguments = parser.parse_args()
    result = build_source_bundle(
        source_dir=arguments.source_dir,
        manifest_path=arguments.manifest,
        license_materials_dir=arguments.license_materials_dir,
        first_party_source_archive=arguments.first_party_source_archive,
        output_path=arguments.output,
        source_revision=arguments.source_revision,
        binary_sha256=arguments.binary_sha256,
        build_revision=arguments.build_revision,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
