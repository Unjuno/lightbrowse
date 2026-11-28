"""Install pinned Windows CPU and optional Vulkan llama.cpp runtimes."""

from __future__ import annotations

import argparse
import hashlib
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
RUNTIME_TARGETS = {
    "cpu": "llama-runtime-b12651",
    "vulkan": "llama-runtime-b12774-vulkan",
}
MARKER = "lightbrowse-archive-sha256.txt"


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
    digest = RUNTIME_SHA256[backend]
    if target.exists():
        stamp = target / MARKER
        if (
            (target / "llama-server.exe").is_file()
            and stamp.is_file()
            and stamp.read_text(encoding="ascii").strip() == digest
        ):
            print(f"{backend} runtime already installed in {target}")
            return target
        raise FileExistsError(f"Existing {backend} runtime has no matching installer record: {target}")

    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        work = Path(temporary)
        archive = work / "runtime.zip"
        urllib.request.urlretrieve(RUNTIME_URLS[backend], archive)
        with archive.open("rb") as stream:
            actual_digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual_digest != digest:
            raise ValueError(f"{backend} runtime archive failed SHA-256 verification")

        unpacked = work / "unpacked"
        with zipfile.ZipFile(archive) as bundle:
            _safe_extract(bundle, unpacked)
        servers = list(unpacked.rglob("llama-server.exe"))
        if len(servers) != 1:
            raise ValueError(f"Expected exactly one llama-server.exe in the {backend} archive; found {len(servers)}")
        runtime_dir = servers[0].parent
        (runtime_dir / MARKER).write_text(digest + "\n", encoding="ascii")
        runtime_dir.rename(target)
    print(f"Installed {backend} runtime in {target}")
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
