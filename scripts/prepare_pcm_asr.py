"""Stage the pinned faster-whisper package with lazy PyAV file decoding."""

import argparse
import importlib.metadata
import shutil
from pathlib import Path


def patch_audio_module(source: str) -> str:
    replacements = (
        ("\nimport av\n", "\n"),
        ("    resampler = av.audio.resampler.AudioResampler(", "    import av\n\n    resampler = av.audio.resampler.AudioResampler("),
        ("def _ignore_invalid_frames(frames):\n", "def _ignore_invalid_frames(frames):\n    import av\n\n"),
        ("def _group_frames(frames, num_samples=None):\n", "def _group_frames(frames, num_samples=None):\n    import av\n\n"),
    )
    for original, replacement in replacements:
        if source.count(original) != 1:
            raise ValueError("Unexpected faster-whisper audio.py layout")
        source = source.replace(original, replacement, 1)
    return source


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("staging_directory", type=Path)
    args = parser.parse_args()
    distribution = importlib.metadata.distribution("faster-whisper")
    if distribution.version != "1.2.1":
        parser.error("expected faster-whisper 1.2.1")
    source = Path(distribution.locate_file("faster_whisper"))
    patched = patch_audio_module((source / "audio.py").read_text(encoding="utf-8"))
    destination = args.staging_directory / "faster_whisper"
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__"))
    (destination / "audio.py").write_text(patched, encoding="utf-8")


if __name__ == "__main__":
    main()
