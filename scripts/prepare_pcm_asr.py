"""Stage the pinned faster-whisper package with lazy PyAV file decoding."""

import argparse
import ast
import importlib.metadata
import shutil
from pathlib import Path


def patch_audio_module(source: str) -> str:
    tree = ast.parse(source)
    expected_functions = {"decode_audio", "_ignore_invalid_frames", "_group_frames"}
    functions = {
        node.name: node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    if not expected_functions.issubset(functions):
        raise ValueError("Unexpected faster-whisper audio.py layout")

    def imports_av(nodes):
        return any(
            isinstance(node, ast.Import) and any(alias.name == "av" for alias in node.names)
            for node in nodes
        )

    top_level_av_imports = [node for node in tree.body if imports_av((node,))]
    if not top_level_av_imports:
        if all(imports_av(functions[name].body) for name in expected_functions):
            return source
        raise ValueError("Unexpected faster-whisper audio.py layout")
    if len(top_level_av_imports) != 1:
        raise ValueError("Unexpected faster-whisper audio.py layout")
    module_import = top_level_av_imports[0]
    if not isinstance(module_import, ast.Import) or [alias.name for alias in module_import.names] != ["av"]:
        raise ValueError("Unexpected faster-whisper audio.py layout")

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
    patched_tree = ast.parse(source)
    patched_functions = {
        node.name: node for node in patched_tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    if imports_av(patched_tree.body) or not all(
        imports_av(patched_functions[name].body) for name in expected_functions
    ):
        raise ValueError("Could not stage faster-whisper audio.py with lazy PyAV imports")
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
