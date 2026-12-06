"""Run the pinned local model provisioners from source or a standalone build."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import shutil
import uuid
from pathlib import Path
from typing import Callable


class ProvisioningCancelled(RuntimeError):
    """Raised when the user cancels local asset setup."""


def _terminate_process_tree(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill.exe", "/F", "/T", "/PID", str(process.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def run_cancellable_process(
    command: list[str], *, cancellation: threading.Event,
    progress: Callable[[str], None] = lambda _message: None,
    env: dict[str, str] | None = None,
) -> None:
    """Run a setup child, forwarding output and stopping its full process tree on cancel."""
    if cancellation.is_set():
        raise ProvisioningCancelled("Model setup cancelled")
    process = subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", bufsize=1, env=env,
    )
    def forward_output() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            progress(line.rstrip("\r\n"))

    reader = threading.Thread(target=forward_output, daemon=True)
    reader.start()
    cancelled = False
    while process.poll() is None:
        if cancellation.wait(0.1):
            cancelled = True
            _terminate_process_tree(process)
            break
    process.wait()
    reader.join(timeout=2)
    if cancelled or cancellation.is_set():
        raise ProvisioningCancelled("Model setup cancelled")
    if process.returncode:
        raise RuntimeError(f"Local model setup child exited with status {process.returncode}")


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
    cancellation: threading.Event | None = None,
) -> None:
    """Run all hash/revision-pinned model and runtime tools in a cancellable child."""
    cancellation = cancellation or threading.Event()
    executable = executable or Path(sys.executable)
    scripts = setup_script_directory(root, executable)
    packaged = (
        executable.name.casefold() == "main.exe"
        and scripts == executable.resolve().parent / "setup"
    )
    model_dir = model_dir.expanduser().resolve()
    staging_parent = model_dir / ".lightbrowse-setup-staging"
    staging_dir = staging_parent / uuid.uuid4().hex
    staging_dir.mkdir(parents=True, exist_ok=False)
    try:
        for script_name in SETUP_SCRIPTS:
            if cancellation.is_set():
                raise ProvisioningCancelled("Model setup cancelled")
            progress(f"Preparing {script_name.removeprefix('download_').removesuffix('.py').replace('_', ' ')}")
            script = scripts / script_name
            env = dict(os.environ)
            env["LIGHTBROWSE_SETUP_CHILD"] = script_name
            env["LIGHTBROWSE_SETUP_STAGING_DIR"] = str(staging_dir)
            if packaged:
                command = [str(executable), "--provision-local-assets-child", "--model-dir", str(model_dir)]
            else:
                command = [sys.executable, str(script), "--model-dir", str(model_dir)]
            if script_name == "download_windows_runtime.py":
                command.extend(("--backend", runtime_backend))
            run_cancellable_process(command, cancellation=cancellation, progress=progress, env=env)
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)
        try:
            staging_parent.rmdir()
        except OSError:
            pass
    progress(f"Local models are ready in {model_dir}")
