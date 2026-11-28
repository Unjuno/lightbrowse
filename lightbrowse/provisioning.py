"""Run the pinned local model provisioners from source or a standalone build."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path
from typing import Callable


SETUP_SCRIPTS = (
    "download_windows_runtime.py",
    "download_asr.py",
    "download_reazon_asr.py",
    "download_d1_2b.py",
)


def setup_script_directory(root: Path, executable: Path | None = None) -> Path:
    """Find source scripts in a checkout or copied scripts beside the packaged app."""
    executable = executable or Path(sys.executable)
    bundled = executable.resolve().parent / "setup"
    if executable.suffix.casefold() == ".exe" and all(
        (bundled / name).is_file() for name in SETUP_SCRIPTS
    ):
        return bundled
    source = root / "scripts"
    if all((source / name).is_file() for name in SETUP_SCRIPTS):
        return source
    raise FileNotFoundError("The pinned model setup tools are missing from this installation")


def provision_local_assets(
    model_dir: Path,
    *,
    root: Path,
    progress: Callable[[str], None] = lambda _message: None,
    executable: Path | None = None,
    runtime_backend: str = "cpu",
) -> None:
    """Run all hash/revision-pinned model and runtime tools in-process."""
    scripts = setup_script_directory(root, executable)
    model_dir = model_dir.expanduser().resolve()
    for script_name in SETUP_SCRIPTS:
        progress(f"Preparing {script_name.removeprefix('download_').removesuffix('.py').replace('_', ' ')}")
        script = scripts / script_name
        previous_argv = sys.argv
        sys.argv = [str(script), "--model-dir", str(model_dir)]
        if script_name == "download_windows_runtime.py":
            sys.argv.extend(("--backend", runtime_backend))
        try:
            try:
                runpy.run_path(str(script), run_name="__main__")
            except SystemExit as exc:
                if exc.code not in (None, 0):
                    raise RuntimeError(f"{script_name} exited with status {exc.code}") from exc
        finally:
            sys.argv = previous_argv
    progress(f"Local models are ready in {model_dir}")
