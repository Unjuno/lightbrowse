"""Lifecycle and runtime selection for Lightbrowse's local D1 server."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from .d1_transport import local_d1_opener
from .model_assets import resolve_d1_model_assets

ROOT = Path(__file__).resolve().parents[1]
CPU_RUNTIME_DIRNAME = "llama-runtime-b12651"
VULKAN_RUNTIME_DIRNAME = "llama-runtime-b12774-vulkan"
D1_ENDPOINT_ENV = "LIGHTBROWSE_D1_ENDPOINT"
D1_MODEL_ENV = "LIGHTBROWSE_D1_MODEL"
D1_BACKEND_ENV = "LIGHTBROWSE_D1_BACKEND"
MODELS_DIR_ENV = "LIGHTBROWSE_MODELS_DIR"
DEFAULT_D1_MODEL = "2b"
DEFAULT_D1_ENDPOINT = "http://127.0.0.1:9932/v1/systemone"


def resolve_models_directory(
    root: Path = ROOT,
    *,
    environ: dict[str, str] | None = None,
    executable: Path | None = None,
) -> Path:
    """Return the local model store, optionally shared with a standalone build."""
    environ = os.environ if environ is None else environ
    configured = environ.get(MODELS_DIR_ENV, "").strip()
    if not configured:
        executable = executable or Path(sys.executable)
        # Nuitka standalone builds may expose a Python runtime executable name
        # through sys.executable. The bundled setup directory identifies the
        # package reliably and keeps model downloads out of the read-only app tree.
        is_standalone = executable.name.casefold() == "main.exe" or (
            root / "setup" / "download_windows_runtime.py"
        ).is_file()
        if is_standalone:
            local_app_data = environ.get("LOCALAPPDATA")
            if local_app_data:
                return Path(local_app_data) / "Lightbrowse" / "models"
        return root / ".models"
    candidate = Path(configured).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    return candidate.resolve()


def _parse_local_d1_endpoint(endpoint: str) -> tuple[str, str, int]:
    parts = urlsplit(endpoint)
    if (
        parts.scheme != "http"
        or parts.hostname not in {"127.0.0.1", "localhost"}
        or parts.port is None
        or parts.path.rstrip("/") != "/v1/systemone"
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
    ):
        raise ValueError("D1 endpoint must be a local /v1/systemone HTTP URL")
    return f"http://127.0.0.1:{parts.port}", "127.0.0.1", parts.port


def _running_model_matches(response: object, expected_filename: str) -> bool:
    """Fail closed unless llama.cpp reports the exact configured GGUF filename."""
    if not isinstance(response, dict):
        return False
    for collection_name in ("models", "data"):
        collection = response.get(collection_name)
        if not isinstance(collection, list):
            continue
        for item in collection:
            if not isinstance(item, dict):
                continue
            for key in ("id", "name", "model", "path"):
                value = item.get(key)
                if isinstance(value, str) and Path(value.replace("\\", "/")).name.casefold() == expected_filename.casefold():
                    return True
    return False


def _select_runtime_candidates(
    models_dir: Path, backend: str, *, vulkan_available: bool,
) -> list[tuple[str, Path]]:
    backend = backend.strip().lower()
    if backend not in {"auto", "cpu", "vulkan"}:
        raise ValueError(f"{D1_BACKEND_ENV} must be auto, cpu, or vulkan")
    cpu = ("cpu", models_dir / CPU_RUNTIME_DIRNAME / "llama-server.exe")
    vulkan = ("vulkan", models_dir / VULKAN_RUNTIME_DIRNAME / "llama-server.exe")
    if backend == "cpu":
        return [cpu]
    if backend == "vulkan":
        return [vulkan]
    return ([vulkan] if vulkan_available else []) + [cpu]


def _vulkan_runtime_has_device(executable: Path) -> bool:
    if not executable.is_file():
        return False
    try:
        result = subprocess.run(
            [str(executable), "--list-devices"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=10,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and re.search(r"(?m)^\s*Vulkan\d+:", result.stdout or "") is not None


_D1_START_LOCKS_GUARD = threading.Lock()
_D1_START_LOCKS: dict[int, threading.Lock] = {}


@contextmanager
def _d1_server_start_lock(port: int, deadline: float, cancelled: threading.Event):
    """Serialize model-server startup across windows and application processes."""
    with _D1_START_LOCKS_GUARD:
        thread_lock = _D1_START_LOCKS.setdefault(port, threading.Lock())
    while not thread_lock.acquire(timeout=0.1):
        if cancelled.is_set():
            yield
            return
        if time.monotonic() >= deadline:
            raise TimeoutError("Timed out waiting for another Lightbrowse model startup")

    if os.name == "nt":
        try:
            with _windows_d1_server_mutex(port, deadline, cancelled):
                yield
        finally:
            thread_lock.release()
        return

    lock_path = Path(tempfile.gettempdir()) / f"lightbrowse-d1-server-{port}.lock"
    descriptor = None
    process_lock_held = False
    try:
        descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        if os.fstat(descriptor).st_size == 0:
            os.write(descriptor, b"0")
        while not cancelled.is_set():
            try:
                os.lseek(descriptor, 0, os.SEEK_SET)
                import fcntl
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                process_lock_held = True
                break
            except (OSError, BlockingIOError):
                if time.monotonic() >= deadline:
                    raise TimeoutError("Timed out waiting for another Lightbrowse model startup")
                cancelled.wait(0.1)
        if cancelled.is_set():
            yield
            return
        yield
    finally:
        try:
            if descriptor is not None:
                if process_lock_held:
                    os.lseek(descriptor, 0, os.SEEK_SET)
                    import fcntl
                    fcntl.flock(descriptor, fcntl.LOCK_UN)
                os.close(descriptor)
        finally:
            thread_lock.release()


@contextmanager
def _windows_d1_server_mutex(port: int, deadline: float, cancelled: threading.Event):
    """Use a kernel mutex on Windows so model startup leaves no temp lock file."""
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.ReleaseMutex.argtypes = (wintypes.HANDLE,)
    kernel32.ReleaseMutex.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL

    handle = kernel32.CreateMutexW(None, False, f"Local\\Lightbrowse-D1-server-{port}")
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    acquired = False
    try:
        while not cancelled.is_set():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Timed out waiting for another Lightbrowse model startup")
            wait_ms = min(100, max(1, int(remaining * 1000)))
            result = kernel32.WaitForSingleObject(handle, wait_ms)
            if result in (0x00000000, 0x00000080):  # WAIT_OBJECT_0 / WAIT_ABANDONED
                acquired = True
                break
            if result != 0x00000102:  # WAIT_TIMEOUT
                raise ctypes.WinError(ctypes.get_last_error())
        yield
    finally:
        if acquired:
            kernel32.ReleaseMutex(handle)
        kernel32.CloseHandle(handle)


class _D1Server:
    def __init__(self, root: Path = ROOT, endpoint: str = DEFAULT_D1_ENDPOINT) -> None:
        self.endpoint = endpoint
        self.server_url, self.host, self.port = _parse_local_d1_endpoint(endpoint)
        self.start_default_server = endpoint == DEFAULT_D1_ENDPOINT
        self.model_name = os.environ.get(D1_MODEL_ENV, DEFAULT_D1_MODEL).strip().lower()
        self.backend = os.environ.get(D1_BACKEND_ENV, "auto").strip().lower() or "auto"
        if self.backend not in {"auto", "cpu", "vulkan"}:
            raise ValueError(f"{D1_BACKEND_ENV} must be auto, cpu, or vulkan")
        self.models_dir = resolve_models_directory(root)
        assets = resolve_d1_model_assets(self.models_dir, self.model_name)
        self.exe = self.models_dir / CPU_RUNTIME_DIRNAME / "llama-server.exe"
        self._active_backend = "cpu"
        self.model = assets.model
        self.projector = assets.projector
        self.process: subprocess.Popen | None = None
        self._process_lock = threading.Lock()
        self._closed = threading.Event()

    def ensure_running(self, report) -> None:
        if self._closed.is_set():
            return
        try:
            with local_d1_opener().open(self.server_url + "/health", timeout=1):
                server_ready = True
        except Exception as exc:
            server_ready = False
            if not self.start_default_server:
                raise RuntimeError(
                    f"Configured local D1 endpoint is unavailable: {self.server_url}"
                ) from exc
        if server_ready:
            self._verify_running_model()
            report(f"D1 {self.model_name} local server is ready")
            return
        vulkan_executable = self.models_dir / VULKAN_RUNTIME_DIRNAME / "llama-server.exe"
        candidates = _select_runtime_candidates(
            self.models_dir,
            self.backend,
            vulkan_available=self.backend == "auto" and _vulkan_runtime_has_device(vulkan_executable),
        )
        candidates = [(name, executable) for name, executable in candidates if executable.is_file()]
        missing = [path for path in (self.model, self.projector) if not path.is_file()]
        if missing or not candidates:
            missing.extend(
                [self.models_dir / (VULKAN_RUNTIME_DIRNAME if self.backend == "vulkan" else CPU_RUNTIME_DIRNAME) / "llama-server.exe"]
                if not candidates else []
            )
            raise RuntimeError("D1 local files are missing: " + ", ".join(p.name for p in missing))
        report(f"Loading the local D1 {self.model_name} decision model")
        deadline = time.monotonic() + 120
        with _d1_server_start_lock(self.port, deadline, self._closed):
            if self._closed.is_set():
                return
            try:
                with local_d1_opener().open(self.server_url + "/health", timeout=1):
                    server_ready = True
            except Exception:
                server_ready = False
            if server_ready:
                self._verify_running_model()
                report(f"D1 {self.model_name} local server is ready")
                return
            for index, (backend, executable) in enumerate(candidates):
                if self._closed.is_set():
                    return
                self.exe = executable
                self._active_backend = backend
                with self._process_lock:
                    if self._closed.is_set():
                        return
                    process = subprocess.Popen(
                        self._default_server_arguments(),
                        cwd=str(ROOT),
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                    self.process = process
                attempt_deadline = min(deadline, time.monotonic() + 30) if index + 1 < len(candidates) else deadline
                while not self._closed.is_set() and time.monotonic() < attempt_deadline:
                    if process.poll() is not None:
                        if index + 1 < len(candidates):
                            report("Vulkan model server failed to start; trying the local CPU runtime")
                            break
                        raise RuntimeError(f"D1 server exited with status {process.returncode}")
                    try:
                        with local_d1_opener().open(self.server_url + "/health", timeout=1):
                            server_ready = True
                    except Exception:
                        server_ready = False
                    if server_ready:
                        self._verify_running_model()
                        report(f"D1 {self.model_name} local {backend} server is ready")
                        return
                    self._closed.wait(0.25)
                if self._closed.is_set():
                    return
                if index + 1 < len(candidates):
                    if process.poll() is None:
                        process.terminate()
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            process.kill()
                    with self._process_lock:
                        if self.process is process:
                            self.process = None
                    report("Vulkan model server did not become ready; trying the local CPU runtime")
                    continue
                if time.monotonic() >= deadline:
                    raise TimeoutError("Timed out while loading the local D1 model")

    def _default_server_arguments(self) -> list[str]:
        arguments = [
            str(self.exe), "-m", str(self.model), "-mm", str(self.projector),
            "-c", "4096", "-b", "4096", "-ub", "4096",
            "--host", self.host, "--port", str(self.port),
            "--cors-origins", "localhost", "--no-cors-credentials",
        ]
        if self._active_backend == "vulkan":
            arguments.extend(("--n-gpu-layers", "auto"))
        return arguments

    def _verify_running_model(self) -> None:
        with local_d1_opener().open(self.server_url + "/v1/models", timeout=3) as response:
            try:
                payload = json.loads(response.read().decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise RuntimeError("Could not verify the loaded local D1 model identity") from exc
        if not _running_model_matches(payload, self.model.name):
            raise RuntimeError(
                "The running D1 model does not match the configured "
                f"{self.model_name} model ({self.model.name}); stop the other local server "
                "or configure Lightbrowse to use its model explicitly."
            )

    def close(self) -> None:
        self._closed.set()
        with self._process_lock:
            process, self.process = self.process, None
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


