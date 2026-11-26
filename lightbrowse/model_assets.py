"""Local D1 model artifact selection."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path


@dataclass(frozen=True)
class D1ModelAssets:
    name: str
    model: Path
    projector: Path


_MODEL_FILES = {
    "600m": (
        "d1-omni-600m",
        "d1-omni-600M-Q8_0.gguf",
        "mmproj-d1-omni-600M-Q8_0.gguf",
    ),
    "2b": (
        "d1-omni-2b",
        "d1-Omni-2B-Q8_0.gguf",
        "mmproj-d1-Omni-2B-Q8_0.gguf",
    ),
}


def resolve_d1_model_assets(model_root: Path, name: str) -> D1ModelAssets:
    normalized = name.strip().lower()
    try:
        directory, model_filename, projector_filename = _MODEL_FILES[normalized]
    except KeyError as exc:
        raise ValueError(f"Unsupported D1 model {name!r}; choose 600m or 2b") from exc
    model_directory = model_root / directory
    return D1ModelAssets(
        normalized,
        model_directory / model_filename,
        model_directory / projector_filename,
    )


def verify_model_artifact(
    path: Path, *, expected_size: int, expected_sha256: str
) -> bool:
    """Verify a provisioned model file without loading it into memory at once."""
    if not path.is_file() or path.stat().st_size != expected_size:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as artifact:
        for block in iter(lambda: artifact.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().casefold() == expected_sha256.casefold()
