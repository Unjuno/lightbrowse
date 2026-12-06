"""Install pinned Windows CPU and optional Vulkan llama.cpp runtimes."""

from __future__ import annotations

import argparse
import hashlib
import os
import uuid
from pathlib import Path, PurePosixPath
import tempfile
import urllib.request
import zipfile


RUNTIME_URLS = {
    "cpu": "https://github.com/ggml-org/llama.cpp/releases/download/b12651/llama-b12651-bin-win-cpu-x64.zip",
    "vulkan": "https://github.com/ggml-org/llama.cpp/releases/download/b12774/llama-b12774-bin-win-vulkan-x64.zip",
}
RUNTIME_SHA256 = {
    "cpu": "b2d794fa7587aba29f654d717ff9b73e31caeabf50a7766692903008bbe0855d",
    "vulkan": "d29a16265d26ef7598209caaf1a544cbfa6abe2858c24b0ce4ae6bff87a76f22",
}
RUNTIME_LICENSE_URLS = {
    "cpu": "https://raw.githubusercontent.com/ggml-org/llama.cpp/b12651/LICENSE",
    "vulkan": "https://raw.githubusercontent.com/ggml-org/llama.cpp/b12774/LICENSE",
}
RUNTIME_LICENSE_SHA256 = {
    "cpu": "94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d",
    "vulkan": "94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d",
}
RUNTIME_TARGETS = {
    "cpu": "llama-runtime-b12651",
    "vulkan": "llama-runtime-b12774-vulkan",
}
MARKER = "lightbrowse-archive-sha256.txt"
RUNTIME_LICENSE_FILENAME = "LICENSE-llama.cpp"


def _download_verified_license(backend: str, destination: Path) -> None:
    urllib.request.urlretrieve(RUNTIME_LICENSE_URLS[backend], destination)
    with destination.open("rb") as stream:
        actual_digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual_digest != RUNTIME_LICENSE_SHA256[backend]:
        destination.unlink(missing_ok=True)
        raise ValueError(f"{backend} llama.cpp license failed SHA-256 verification")


def _safe_extract(bundle: zipfile.ZipFile, destination: Path) -> None:
    root = destination.resolve()
    root.mkdir(parents=True, exist_ok=True)
    for info in bundle.infolist():
        relative = PurePosixPath(info.filename)
        if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
            raise ValueError(f"Unsafe runtime archive member: {info.filename!r}")
        if relative.parts and ":" in relative.parts[0]:
            raise ValueError(f"Unsafe runtime archive member: {info.filename!r}")
        target = (root / Path(*relative.parts)).resolve()
        if target != root and root not in target.parents:
            raise ValueError(f"Runtime archive member escapes the install folder: {info.filename!r}")
        mode = info.external_attr >> 16
        if mode & 0o170000 == 0o120000:
            raise ValueError(f"Runtime archive contains a symbolic link: {info.filename!r}")
        if info.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with bundle.open(info) as source, target.open("wb") as output:
            while chunk := source.read(1024 * 1024):
                output.write(chunk)


def _download_and_install(root: Path, backend: str) -> Path:
    if backend not in RUNTIME_URLS:
        raise ValueError("backend must be 'cpu' or 'vulkan'")
    target = root / RUNTIME_TARGETS[backend]
    root_resolved = root.resolve()
    requested_staging = os.environ.get("LIGHTBROWSE_SETUP_STAGING_DIR")
    staging_root = Path(requested_staging).resolve() if requested_staging else root_resolved
    if staging_root != root_resolved and root_resolved not in staging_root.parents:
        raise ValueError("Setup staging directory must stay inside the model store")
    staging_root.mkdir(parents=True, exist_ok=True)
    digest = RUNTIME_SHA256[backend]
    if target.exists():
        stamp = target / MARKER
        if (
            (target / "llama-server.exe").is_file()
            and stamp.is_file()
            and stamp.read_text(encoding="ascii").strip() == digest
        ):
            license_path = target / RUNTIME_LICENSE_FILENAME
            if license_path.is_file():
                with license_path.open("rb") as stream:
                    license_digest = hashlib.file_digest(stream, "sha256").hexdigest()
                if license_digest != RUNTIME_LICENSE_SHA256[backend]:
                    raise ValueError(f"Existing {backend} llama.cpp license failed SHA-256 verification")
            else:
                with tempfile.TemporaryDirectory(dir=staging_root) as temporary:
                    staged_license = Path(temporary) / RUNTIME_LICENSE_FILENAME
                    _download_verified_license(backend, staged_license)
                    staged_license.replace(license_path)
            print(f"{backend} runtime already installed in {target}")
            return target
        # Preserve legacy or user-placed files instead of overwriting or blocking
        # setup forever. The replacement is fully downloaded and hash-checked
        # before this directory is moved aside.

    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=staging_root) as temporary:
        work = Path(temporary)
        archive = work / "runtime.zip"
        urllib.request.urlretrieve(RUNTIME_URLS[backend], archive)
        with archive.open("rb") as stream:
            actual_digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual_digest != digest:
            raise ValueError(f"{backend} runtime archive failed SHA-256 verification")
        staged_license = work / RUNTIME_LICENSE_FILENAME
        _download_verified_license(backend, staged_license)

        unpacked = work / "unpacked"
        with zipfile.ZipFile(archive) as bundle:
            _safe_extract(bundle, unpacked)
        servers = list(unpacked.rglob("llama-server.exe"))
        if len(servers) != 1:
            raise ValueError(f"Expected exactly one llama-server.exe in the {backend} archive; found {len(servers)}")
        runtime_dir = servers[0].parent
        (runtime_dir / MARKER).write_text(digest + "\n", encoding="ascii")
        staged_license.replace(runtime_dir / RUNTIME_LICENSE_FILENAME)
        backup = None
        if target.exists():
            backup = target.with_name(f"{target.name}.unverified-{uuid.uuid4().hex[:12]}")
            try:
                target.rename(backup)
            except OSError as exc:
                raise FileExistsError(
                    f"The existing {backend} runtime is unverified and could not be moved safely. "
                    f"Close Lightbrowse and retry; the original files remain at {target}"
                ) from exc
        try:
            runtime_dir.rename(target)
        except OSError:
            if backup is not None and backup.exists() and not target.exists():
                try:
                    backup.rename(target)
                except OSError as restore_exc:
                    raise RuntimeError(
                        f"Runtime install failed and automatic restore also failed; "
                        f"the original files remain at {backup}"
                    ) from restore_exc
            raise
    print(f"Installed {backend} runtime in {target}")
    if backup is not None:
        print(f"Preserved the previous unverified runtime at {backup}; remove it only after review")
    return target


def install_runtime(root: Path, backend: str) -> None:
    backend = backend.strip().lower()
    if backend not in {"cpu", "vulkan"}:
        raise ValueError("backend must be 'cpu' or 'vulkan'")
    if backend == "vulkan":
        # Always retain a known-good fallback when the optional preview runtime is requested.
        _download_and_install(root, "cpu")
    _download_and_install(root, backend)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--backend", choices=("cpu", "vulkan"), default="cpu")
    args = parser.parse_args(argv)
    install_runtime(args.model_dir.expanduser().resolve(), args.backend)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
