"""Provision the pinned D1 Omni 2B Q8 model, vision/audio projector, and license."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

from lightbrowse.model_assets import verify_model_artifact


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "LiquidAI/d1-Omni-2B-GGUF"
REVISION = "36707287af55fc9ab03e34bda6a6cc82075499b1"
ARTIFACTS = (
    ("d1-Omni-2B-Q8_0.gguf", 1_846_241_184, "aedf1a7c341b4281979423dbc39e9c3d3ad1da8834156c8e75af5399ca3b0861"),
    ("mmproj-d1-Omni-2B-Q8_0.gguf", 326_104_096, "31778160ac0ec70f9b59f296aa1c8e70cbd1eb7e3a3ff873d695aaa4c7b8d674"),
)
LICENSE_MARKER = "LFM Open License v1.0"
LICENSE_SHA256 = "4d28ca14dedc0b3d0fcc2b3339f0e79931faa33874f3d24f522183a8fc70068c"


def _download(url: str, destination: Path, curl: str) -> None:
    part = destination.with_name(destination.name + ".part")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if part.exists() and part.stat().st_size > max(size for _, size, _ in ARTIFACTS):
        raise RuntimeError(f"Partial download is unexpectedly large: {part.name}")
    subprocess.run(
        [curl, "--fail", "--location", "--retry", "3", "--continue-at", "-", "--output", str(part), url],
        check=True,
    )
    part.replace(destination)


def _provision_artifact(directory: Path, filename: str, size: int, sha256: str, curl: str) -> None:
    destination = directory / filename
    if destination.exists():
        if verify_model_artifact(destination, expected_size=size, expected_sha256=sha256):
            print(f"Verified existing {filename}")
            return
        raise RuntimeError(f"Existing model artifact failed size/SHA-256 verification: {destination}")
    url = f"https://huggingface.co/{REPOSITORY}/resolve/{REVISION}/{filename}?download=true"
    part = destination.with_name(destination.name + ".part")
    if part.exists() and part.stat().st_size > size:
        raise RuntimeError(f"Partial download exceeds expected size: {part}")
    _download(url, destination, curl)
    if not verify_model_artifact(destination, expected_size=size, expected_sha256=sha256):
        destination.replace(part)
        raise RuntimeError(f"Downloaded artifact failed size/SHA-256 verification: {filename}")
    print(f"Verified {filename}")


def _provision_license(directory: Path, curl: str) -> None:
    destination = directory / "LICENSE"
    if not destination.exists():
        url = f"https://huggingface.co/{REPOSITORY}/resolve/{REVISION}/LICENSE?download=true"
        _download(url, destination, curl)
    if LICENSE_MARKER not in destination.read_text(encoding="utf-8", errors="replace"):
        raise RuntimeError("Downloaded model license did not contain the expected LFM Open License marker")
    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    if digest != LICENSE_SHA256:
        raise RuntimeError("Downloaded model license failed its pinned SHA-256 check")
    print("Verified pinned model license text")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT, help="Lightbrowse checkout root")
    parser.add_argument(
        "--model-dir", type=Path,
        help="Model store root (defaults to <root>/.models); writes d1-omni-2b beneath it",
    )
    args = parser.parse_args()
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if curl is None:
        raise SystemExit("curl is required to download the pinned model assets")
    model_root = (args.model_dir or (args.root / ".models")).expanduser().resolve()
    model_directory = model_root / "d1-omni-2b"
    model_directory.mkdir(parents=True, exist_ok=True)
    for filename, size, sha256 in ARTIFACTS:
        _provision_artifact(model_directory, filename, size, sha256, curl)
    _provision_license(model_directory, curl)
    print(f"D1 Omni 2B assets are ready in {model_directory}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print(f"Download failed with curl exit status {exc.returncode}", file=sys.stderr)
        raise SystemExit(exc.returncode)
