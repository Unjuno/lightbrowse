"""Lightbrowse desktop shell and voice → ASR → D1 → browser loop."""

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
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import urlsplit

from huggingface_hub.errors import LocalEntryNotFoundError
from PySide6.QtCore import QObject, QThread, QTimer, QUrl, Qt, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtWebEngineWidgets import QWebEngineView

from .agent_loop import AgentLoop, Action, ActionResult, GoalCheck, LoopResult, LoopStatus, Observation
from .asr_assets import (
    MissingASRModel,
    installed_asr_model,
    installed_asr_verifier_model,
    installed_japanese_asr_model,
)
from .browser_actions import offer_browser_actions
from .d1_decision import (
    D1AudioFieldVerifier,
    D1GoalVerifier,
    D1Planner,
    D1SystemOneClient,
    local_d1_opener,
)
from .live_goal_verifier import (
    LiveGoalVerifier,
    explicit_search_query,
    explicit_search_site,
    form_value_postconditions,
    is_form_entry_only_goal,
    named_open_target,
    needs_form_values,
    needs_playback_sample,
    normalized_target_terms,
    with_approved_search_query,
)
from .model_assets import resolve_d1_model_assets
from .provisioning import ProvisioningCancelled, provision_local_assets
from .qt_browser import QtBrowser, create_off_the_record_profile
from .speech import (
    ASRResult,
    ContinuousVoiceListener,
    LanguageRoutedSpeechRecognizer,
    LocalSpeechRecognizer,
    ReazonJapaneseSpeechRecognizer,
    RmsPeakHold,
    available_input_devices,
    is_auto_submit_confident,
)


ROOT = Path(__file__).resolve().parents[1]
CPU_RUNTIME_DIRNAME = "llama-runtime-b12651"
VULKAN_RUNTIME_DIRNAME = "llama-runtime-b12774-vulkan"
D1_ENDPOINT_ENV = "LIGHTBROWSE_D1_ENDPOINT"
D1_MODEL_ENV = "LIGHTBROWSE_D1_MODEL"
D1_BACKEND_ENV = "LIGHTBROWSE_D1_BACKEND"
MODELS_DIR_ENV = "LIGHTBROWSE_MODELS_DIR"
DEFAULT_D1_MODEL = "2b"
DEFAULT_D1_ENDPOINT = "http://127.0.0.1:9932/v1/systemone"
AUTO_MICROPHONE_DECISION_CONTEXT = (
    "Input origin: this text was submitted automatically after the editable transcript window for continuous "
    "microphone input. The user may have corrected it. The current text is the request to evaluate, but it may "
    "still be incidental speech or contain recognition errors. Decide from the words and current browser state "
    "whether they clearly ask for a browser action. A clear direct or goal-oriented browser request is actionable "
    "even though submission was automatic; a greeting, unrelated statement, or genuinely unclear request is not. "
    "A bare phrase or statement is not a browser request, even if it could be typed into a search box. "
    "For example, ‘札幌スクーリングへ行く’ is only a spoken statement: do not infer a request to search, type, "
    "or navigate from it. Wait for the user to ask for a browser task. "
    "Choose an action for a clear request, and ask_user when intent cannot be determined."
)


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


def _open_source_notices_text(license_directory: Path) -> tuple[str, str]:
    return (
        "Lightbrowse includes Qt WebEngine, which incorporates Chromium, and other third-party software.",
        "Third-party terms vary by component. Qt WebEngine includes LGPL/GPL-licensed components and "
        "Chromium carries separate third-party terms. License texts, notices, and SBOMs are in the "
        f"package license folder:\n{license_directory}\n\n"
        "QtWebEngine/CORRESPONDING-SOURCE.txt identifies the Qt WebEngine source archive. That reference "
        "does not by itself satisfy all redistribution or relinking requirements.",
    )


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
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
                else:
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
                    if os.name == "nt":
                        import msvcrt
                        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(descriptor, fcntl.LOCK_UN)
                os.close(descriptor)
        finally:
            thread_lock.release()


@dataclass
class _BridgeRequest:
    event: threading.Event
    result: object = None
    error: Exception | None = None

    @classmethod
    def create(cls):
        return cls(threading.Event())


class _Signals(QObject):
    transcript = Signal(int, object)
    microphone_status = Signal(str)
    microphone_level = Signal(float)
    error = Signal(str)
    model_status = Signal(str)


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


class _AgentWorker(QThread):
    observation_requested = Signal(object)
    action_requested = Signal(object, object, object)
    progress = Signal(str)
    result_ready = Signal(object)
    failure = Signal(str)

    def __init__(
        self, goal: str, client: D1SystemOneClient, translate_goal,
        decision_context: str | None = None, input_audio_wav: bytes | None = None,
        input_language: str | None = None, input_requires_review: bool = False,
        input_alternative_transcript: str | None = None, parent=None,
    ) -> None:
        super().__init__(parent)
        self.goal = goal
        self.client = client
        self.translate_goal = translate_goal
        self.decision_context = decision_context
        self.input_audio_wav = input_audio_wav
        self.input_language = input_language
        self.input_requires_review = input_requires_review
        self.input_alternative_transcript = input_alternative_transcript
        self._cancel_requested = threading.Event()
        self._verify_spoken_fields = False

    @property
    def cancel_requested(self) -> bool:
        return self._cancel_requested.is_set()

    def cancel(self) -> None:
        self._cancel_requested.set()

    def _request(self, signal, *args):
        pending = _BridgeRequest.create()
        signal.emit(*args, pending)
        if not pending.event.wait(30):
            raise TimeoutError("Browser UI did not answer the observation/action request")
        if pending.error is not None:
            raise pending.error
        return pending.result

    def run(self) -> None:
        try:
            live_verifier = LiveGoalVerifier()
            audio_field_verifier = (
                D1AudioFieldVerifier(
                    self.client,
                    self.input_audio_wav,
                    input_language=self.input_language,
                )
                if self.input_audio_wav is not None else None
            )
            spoken_value_was_entered = False
            approved_spoken_values: list[dict[str, str | None]] = []
            approved_spoken_search: tuple[str, str] | None = None
            last_goal_check: GoalCheck | None = None

            def verify(goal: str, observation: Observation) -> GoalCheck:
                nonlocal last_goal_check
                verification_goal = goal
                if approved_spoken_search is not None:
                    search_site, approved_query = approved_spoken_search
                    verification_goal = with_approved_search_query(
                        goal, search_site, approved_query
                    )
                check = live_verifier.check(verification_goal, observation)
                verified = check
                form_entry_only = is_form_entry_only_goal(verification_goal)
                if (
                    audio_field_verifier is not None
                    and (needs_form_values(verification_goal) or spoken_value_was_entered)
                ):
                    requested_fields = form_value_postconditions(verification_goal)
                    if (
                        not form_entry_only
                        and requested_fields
                        and len(approved_spoken_values) < len(requested_fields)
                    ):
                        # A composite form goal is checked after all requested
                        # values have been approved and entered. The live
                        # verifier remains authoritative for completion, but
                        # its partial state must not be turned into a user
                        # clarification while D1 is still filling later fields.
                        pending = GoalCheck(
                            False,
                            "waiting for D1 to approve and enter every requested spoken field value",
                            verifiable=check.verifiable,
                        )
                        last_goal_check = pending
                        return pending
                    # Before D1 has typed anything, an empty/unmet field is
                    # normal. Do not turn that intermediate observation into
                    # a clarification; the audio check becomes a gate once a
                    # candidate value exists or the live goal already passes.
                    if not spoken_value_was_entered and not check.achieved:
                        last_goal_check = check
                        return check
                    try:
                        audio_check = audio_field_verifier.check(
                            verification_goal,
                            observation,
                            tuple(approved_spoken_values) if spoken_value_was_entered else None,
                        )
                        if form_entry_only or check.achieved or not audio_check.achieved:
                            # ASR text may have been corrected by D1 against
                            # the original audio. For dictated forms, the
                            # approved audio value plus the live field state is
                            # the completion contract; the ASR-derived value
                            # must not veto or falsely certify it.
                            verified = audio_check
                    except Exception:
                        # Do not report dictation complete unless the current
                        # field state matches a value D1 approved against audio.
                        verified = GoalCheck(
                            False,
                            "D1 could not validate the observed form value against original speech; review the transcript",
                            requires_user=True,
                        )
                last_goal_check = verified
                return verified

            planner = D1Planner(
                self.client,
                lambda observation: offer_browser_actions(
                    observation, self.goal,
                    allow_finish=bool(last_goal_check and last_goal_check.achieved),
                ),
                translate_goal=self.translate_goal,
                decision_context=self.decision_context,
                require_intent_approval=self.decision_context == AUTO_MICROPHONE_DECISION_CONTEXT,
                input_audio_wav=self.input_audio_wav,
                input_language=self.input_language,
                input_requires_review=self.input_requires_review,
                verify_visual_clicks=True,
            )

            def observe() -> Observation:
                self.progress.emit("Observing browser page")
                return self._request(self.observation_requested)

            def execute(action: Action, observation: Observation) -> ActionResult:
                nonlocal spoken_value_was_entered, approved_spoken_search
                self.progress.emit(f"D1 selected: {action.action_type}")
                result = self._request(self.action_requested, action, observation)
                if (
                    result.success
                    and action.action_type == "navigate"
                    and action.parameters.get("mode") == "search"
                    and isinstance(action.parameters.get("search_site"), str)
                    and action.parameters.get("spoken_value_preflight_approved")
                    == action.parameters.get("destination")
                ):
                    approved_spoken_search = (
                        action.parameters["search_site"],
                        action.parameters["destination"],
                    )
                if action.action_type in {"type_text", "select_option"} and result.success:
                    spoken_value_was_entered = True
                    self._verify_spoken_fields = True
                    text = action.parameters.get(
                        "text" if action.action_type == "type_text" else "option"
                    )
                    approved_text = action.parameters.get("spoken_value_preflight_approved")
                    if isinstance(text, str) and text and approved_text == text:
                        field = observation.candidate_descriptions.get(action.target_id or "", "")
                        role = observation.candidate_roles.get(action.target_id or "")
                        approval = {
                            "target_id": action.target_id,
                            "field": field,
                            "role": role,
                            "value": text,
                        }
                        approved_spoken_values[:] = [
                            existing for existing in approved_spoken_values
                            if not (
                                existing.get("field") == field
                                and existing.get("role") == role
                            )
                        ]
                        approved_spoken_values.append(approval)
                return result

            loop = AgentLoop(
                observe,
                planner,
                execute,
                verify,
                max_actions=12,
                is_cancelled=self._cancel_requested.is_set,
            )
            self.result_ready.emit(loop.run(self.goal))
        except Exception as exc:
            self.failure.emit(str(exc))


class _AssetSetupWorker(QThread):
    progress = Signal(str)
    succeeded = Signal()
    failure = Signal(str)
    cancelled = Signal()

    def __init__(self, model_dir: Path, root: Path, parent=None, *, runtime_backend: str = "cpu") -> None:
        super().__init__(parent)
        self.model_dir = model_dir
        self.root = root
        self.runtime_backend = runtime_backend
        self._cancel_requested = threading.Event()

    def cancel(self) -> None:
        self._cancel_requested.set()

    def run(self) -> None:
        try:
            provision_local_assets(
                self.model_dir,
                root=self.root,
                progress=self.progress.emit,
                runtime_backend=self.runtime_backend,
                cancellation=self._cancel_requested,
            )
            self.succeeded.emit()
        except ProvisioningCancelled:
            self.cancelled.emit()
        except Exception as exc:
            self.failure.emit(f"Local model setup failed: {exc}")


class LightbrowseWindow(QMainWindow):
    def __init__(
        self, *, start_microphone: bool = True, root: Path = ROOT, smoke_test: bool = False
    ) -> None:
        super().__init__()
        self.root = root
        self.setWindowTitle("Lightbrowse")
        self.resize(1200, 800)
        self._signals = _Signals(self)
        self._closing = threading.Event()
        self._signals.transcript.connect(self._accept_microphone_transcript)
        self._signals.microphone_status.connect(self._on_microphone_status)
        self._signals.microphone_level.connect(self._on_microphone_level)
        self._signals.error.connect(self._show_error)
        self._signals.model_status.connect(self._on_model_status)
        self._d1_endpoint = os.environ.get(D1_ENDPOINT_ENV, DEFAULT_D1_ENDPOINT).strip()
        if not self._d1_endpoint:
            self._d1_endpoint = DEFAULT_D1_ENDPOINT
        self._server = _D1Server(root, self._d1_endpoint)
        self.models_dir = resolve_models_directory(root)
        self._server_ready = False
        self._asr: LocalSpeechRecognizer | None = None
        self._listener: ContinuousVoiceListener | None = None
        self._mic_session = 0
        self._mic_lifecycle_lock = threading.Lock()
        self._worker: _AgentWorker | None = None
        self._pending_goal = ""
        self._pending_audio_wav: bytes | None = None
        self._pending_transcript = ""
        self._pending_language: str | None = None
        self._queued_transcripts: list[tuple[str, bytes | None, bool, str | None, bool]] = []

        self.address = QLineEdit("about:blank")
        self.address.setPlaceholderText("URL or search request")
        go = QPushButton("Go")
        back = QPushButton("Back")
        forward = QPushButton("Forward")
        reload_button = QPushButton("Reload")
        self.mic_button = QPushButton(
            "Pause microphone" if start_microphone else "Resume microphone"
        )
        self.input_device_combo = QComboBox()
        self.input_device_combo.addItem("System default", None)
        for device_id, device_name in available_input_devices():
            self.input_device_combo.addItem(device_name, device_id)
        self.input_device_combo.setToolTip(
            "Choose the microphone input. Pause listening before changing it."
        )
        self.input_device_combo.setMinimumContentsLength(22)
        self.input_device_combo.setMaximumWidth(320)
        self.transcript = QLineEdit()
        self.transcript.setPlaceholderText("Recognized voice request (editable)")
        self.run_button = QPushButton("Run recognized request")
        self.run_button.setToolTip(
            "Submit the visible transcript manually. Hands-free mode can run clear speech automatically."
        )
        self.hands_free_checkbox = QCheckBox("Hands-free voice control")
        self.hands_free_checkbox.setChecked(True)
        self.hands_free_checkbox.setToolTip(
            "Automatically run clear Japanese or English requests. Ambiguous speech is ignored; transcript mismatches for clear requests can be reviewed."
        )
        self.cancel_pending_button = QPushButton("Cancel request")
        self.setup_models_button = QPushButton("Install local AI models")
        self.setup_models_button.setToolTip(
            "Download the local speech and D1 models after reviewing the D1 license terms."
        )
        self.listen_label = QLabel(
            "Microphone: starting" if start_microphone else "Microphone: paused"
        )
        self.input_level_label = QLabel("Input level: —")
        self._input_level_peak = RmsPeakHold(hold_seconds=2.0)
        self.model_label = QLabel("D1: loading")
        self.activity_label = QLabel("Ready")

        toolbar = QHBoxLayout()
        for widget in (back, forward, reload_button):
            toolbar.addWidget(widget)
        toolbar.addWidget(self.address, 1)
        toolbar.addWidget(go)
        toolbar.addWidget(self.input_device_combo)
        toolbar.addWidget(self.mic_button)

        transcript_row = QHBoxLayout()
        transcript_row.addWidget(self.listen_label)
        transcript_row.addWidget(self.input_level_label)
        transcript_row.addWidget(self.transcript, 1)
        transcript_row.addWidget(self.hands_free_checkbox)
        transcript_row.addWidget(self.run_button)
        transcript_row.addWidget(self.cancel_pending_button)

        model_row = QHBoxLayout()
        model_row.addWidget(self.model_label)
        model_row.addWidget(self.setup_models_button)
        self.cancel_setup_button = QPushButton("Cancel download")
        self.cancel_setup_button.setVisible(False)
        model_row.addWidget(self.cancel_setup_button)
        model_row.addWidget(self.activity_label, 1)

        self.view = QWebEngineView()
        self.profile = create_off_the_record_profile(self)
        self.browser = QtBrowser(self.view, self.profile)
        self.browser.address_bar = self.address

        layout = QVBoxLayout()
        layout.addLayout(toolbar)
        layout.addLayout(transcript_row)
        layout.addLayout(model_row)
        layout.addWidget(self.view, 1)
        root_widget = QWidget()
        root_widget.setLayout(layout)
        self.setCentralWidget(root_widget)
        self.setStatusBar(QStatusBar())
        notices_action = self.menuBar().addAction("Open-source notices")
        notices_action.triggered.connect(self._show_open_source_notices)

        go.clicked.connect(self._navigate_from_address)
        self.address.returnPressed.connect(self._navigate_from_address)
        back.clicked.connect(self.view.back)
        forward.clicked.connect(self.view.forward)
        reload_button.clicked.connect(self.view.reload)
        self.run_button.clicked.connect(self._run_transcript_now)
        self.cancel_pending_button.clicked.connect(self._cancel_pending_voice_goal)
        self.setup_models_button.clicked.connect(self._confirm_and_setup_models)
        self.cancel_setup_button.clicked.connect(self._cancel_model_setup)
        self.mic_button.clicked.connect(self._toggle_microphone)
        self.transcript.textEdited.connect(self._on_transcript_edit)
        self.view.urlChanged.connect(lambda url: self.address.setText(url.toString()))
        if not smoke_test:
            self.view.setUrl(QUrl(self.address.text()))
            threading.Thread(target=self._load_d1, daemon=True).start()
        if start_microphone:
            QTimer.singleShot(0, self._start_microphone)

    def _show_open_source_notices(self) -> None:
        license_directory = self.root / "licenses"
        notice, details = _open_source_notices_text(license_directory)
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Information)
        dialog.setWindowTitle("Open-source notices")
        dialog.setText(notice)
        dialog.setInformativeText(details)
        open_button = dialog.addButton("Open license folder", QMessageBox.ButtonRole.ActionRole)
        dialog.addButton(QMessageBox.StandardButton.Close)
        dialog.exec()
        if dialog.clickedButton() is open_button:
            if license_directory.is_dir():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(license_directory)))
            else:
                QMessageBox.warning(
                    self,
                    "License folder unavailable",
                    f"The packaged license folder was not found:\n{license_directory}",
                )

    def _load_d1(self) -> None:
        try:
            self._server.ensure_running(self._report_model_status)
            if self._closing.is_set():
                return
            self._server_ready = True
            self._report_model_status("D1 model ready")
        except Exception as exc:
            if not self._closing.is_set():
                self._server_ready = False
                self._report_model_status("unavailable; check local model setup")
                try:
                    self._signals.error.emit(f"D1 setup: {exc}")
                except RuntimeError:
                    pass

    def _report_model_status(self, status: str) -> None:
        if self._closing.is_set():
            return
        try:
            self._signals.model_status.emit(status)
        except RuntimeError:
            pass

    def _start_microphone(self) -> None:
        with self._mic_lifecycle_lock:
            if self._closing.is_set() or self._listener is not None:
                return
            if self._asr is None:
                cache = resolve_models_directory(self.root) / "asr"
                try:
                    model_id = installed_asr_model(cache)
                    verifier_model_id = installed_asr_verifier_model(cache)
                    japanese_model_dir = installed_japanese_asr_model(cache)
                except MissingASRModel:
                    self._show_missing_asr()
                    return
                except ValueError as exc:
                    self._report_microphone_error(str(exc))
                    self._report_microphone_status("unavailable")
                    return
                self._asr = LanguageRoutedSpeechRecognizer(
                    LocalSpeechRecognizer(model_id=model_id, model_cache=cache, local_files_only=True),
                    ReazonJapaneseSpeechRecognizer(japanese_model_dir),
                    LocalSpeechRecognizer(
                        model_id=verifier_model_id, model_cache=cache, local_files_only=True
                    ),
                )
            asr = self._asr
            self._mic_session += 1
            session = self._mic_session
            listener = ContinuousVoiceListener(
                asr,
                lambda result: self._report_transcript(session, result),
                self._report_microphone_status,
                self._report_microphone_error,
                self._report_microphone_level,
                input_device=self.input_device_combo.currentData(),
            )
            self._listener = listener
        self._on_microphone_status("loading local ASR")
        threading.Thread(
            target=self._warm_and_start_microphone,
            args=(asr, listener),
            daemon=True,
        ).start()

    def _warm_and_start_microphone(
        self, asr: LocalSpeechRecognizer, listener: ContinuousVoiceListener
    ) -> None:
        try:
            asr.warm_up()
            with self._mic_lifecycle_lock:
                if self._closing.is_set() or self._listener is not listener:
                    return
                listener.start()
        except Exception as exc:
            with self._mic_lifecycle_lock:
                if self._listener is listener:
                    self._listener = None
                    if isinstance(exc, LocalEntryNotFoundError):
                        # Resolve the model store again after the user provisions it.
                        self._asr = None
            if isinstance(exc, LocalEntryNotFoundError):
                self._show_missing_asr()
            else:
                self._report_microphone_error(f"Microphone: {exc}")
                self._report_microphone_status("unavailable")

    def _show_missing_asr(self) -> None:
        self._report_microphone_error(
            "Local speech recognition model is missing. Select Install local AI models, "
            "then resume the microphone after setup."
        )
        self._report_microphone_status("unavailable")

    def _report_microphone_status(self, status: str) -> None:
        if self._closing.is_set():
            return
        try:
            self._signals.microphone_status.emit(status)
        except RuntimeError:
            pass

    def _report_microphone_error(self, message: str) -> None:
        if self._closing.is_set():
            return
        try:
            self._signals.error.emit(message)
        except RuntimeError:
            pass

    def _report_microphone_level(self, level: float) -> None:
        if self._closing.is_set():
            return
        try:
            self._signals.microphone_level.emit(level)
        except RuntimeError:
            pass

    def _report_transcript(self, session: int, result: ASRResult) -> None:
        if self._closing.is_set():
            return
        try:
            self._signals.transcript.emit(session, result)
        except RuntimeError:
            pass

    @Slot(int, object)
    def _accept_microphone_transcript(self, session: int, result: ASRResult) -> None:
        if session == self._mic_session and self._listener is not None and not self._closing.is_set():
            self._on_transcript(result)

    @Slot(object)
    def _on_transcript(self, result: ASRResult) -> None:
        worker = getattr(self, "_worker", None)
        hands_free = self.hands_free_checkbox.isChecked()
        auto_eligible = is_auto_submit_confident(result)
        if worker is not None and worker.isRunning():
            if hands_free and not auto_eligible and not result.requires_review:
                return
            # Keep the follow-up's own audio and eligibility separate from the
            # active request; it can only start after this worker finishes.
            self._queued_transcripts = [(
                result.text,
                result.audio_wav if hands_free else None,
                auto_eligible or (hands_free and result.requires_review),
                result.language if hands_free else None,
                result.requires_review and hands_free,
                result.alternative_transcript if hands_free else None,
            )]
            self.run_button.setEnabled(False)
            self.cancel_pending_button.setEnabled(True)
            self.statusBar().showMessage(
                "Speech queued until the current browser task finishes"
            )
            return
        if hands_free and not auto_eligible:
            if result.requires_review:
                self.transcript.setText(result.text)
                self._pending_goal = ""
                self._pending_transcript = result.text
                self._pending_audio_wav = None
                self._pending_language = None
                self.statusBar().showMessage(
                    "Checking whether this is a browser request before asking for transcript correction"
                )
                self._start_goal(
                    result.text,
                    automatic_microphone=True,
                    input_audio_wav=result.audio_wav,
                    input_language=result.language,
                    input_requires_review=True,
                    input_alternative_transcript=result.alternative_transcript,
                )
                return
            self.transcript.clear()
            self._pending_goal = ""
            self._pending_transcript = ""
            self._pending_audio_wav = None
            self._pending_language = None
            self.statusBar().clearMessage()
            return
        self.transcript.setText(result.text)
        self._pending_goal = ""
        self._pending_transcript = result.text
        self._pending_audio_wav = None if result.requires_review else result.audio_wav
        self._pending_language = None if result.requires_review else result.language
        if hands_free and auto_eligible:
            self.statusBar().showMessage(
                f"{result.language.upper()} speech accepted for local D1 intent and audio checks; no button needed"
            )
            self._start_goal(
                result.text,
                automatic_microphone=True,
                input_audio_wav=result.audio_wav,
                input_language=result.language,
                input_alternative_transcript=result.alternative_transcript,
            )
            return
        if result.requires_review:
            self.statusBar().showMessage(
                "Japanese speech recognizers disagreed; correct the text or repeat the request"
            )
        elif is_auto_submit_confident(result):
            self.statusBar().showMessage(
                f"{result.language.upper()} speech recognized ({result.language_probability:.0%} language probability); "
                "review and submit, or enable Hands-free voice control"
            )
        else:
            self.statusBar().showMessage(
                "Recognition is empty or low confidence; correct it before submitting"
            )

    @Slot(str)
    def _on_transcript_edit(self, text: str) -> None:
        if text != self._pending_transcript:
            # A user correction is the new source of truth; the original audio
            # no longer represents the edited text, so do not attach stale audio.
            self._pending_audio_wav = None
            self._pending_language = None
        self._pending_goal = ""

    @Slot()
    def _run_transcript_now(self) -> None:
        goal = self.transcript.text().strip()
        # Preserve original audio only when the visible transcript is unchanged.
        unchanged_transcript = goal == self._pending_transcript
        audio_wav = self._pending_audio_wav if unchanged_transcript else None
        input_language = self._pending_language if unchanged_transcript else None
        self._pending_goal = ""
        self._pending_audio_wav = None
        self._pending_language = None
        self._start_goal(
            goal,
            automatic_microphone=unchanged_transcript,
            input_audio_wav=audio_wav,
            input_language=input_language,
        )

    @Slot()
    def _cancel_pending_voice_goal(self) -> None:
        self._pending_goal = ""
        self._pending_audio_wav = None
        self._pending_language = None
        self._pending_transcript = ""
        self._queued_transcripts = []
        self.transcript.clear()
        worker = self._worker
        if worker is not None and worker.isRunning():
            worker.cancel()
            self._set_task_controls_enabled(True)
            self.statusBar().showMessage(
                "Cancellation requested; waiting for the current local model response"
            )
        else:
            self.statusBar().showMessage("Pending voice request cancelled")

    @Slot(str)
    def _on_microphone_status(self, status: str) -> None:
        self.listen_label.setText(f"Microphone: {status}")
        self.mic_button.setText(
            "Resume microphone" if status in {"paused", "unavailable"} else "Pause microphone"
        )
        self.input_device_combo.setEnabled(status in {"paused", "unavailable"})
        if not status.startswith("listening"):
            self._input_level_peak.reset()
            self.input_level_label.setText("Input level: —")

    @Slot(float)
    def _on_microphone_level(self, level: float) -> None:
        bounded = self._input_level_peak.update(level)
        percent = bounded * 100
        self.input_level_label.setText(f"Input peak (2s): {percent:.1f}% RMS")

    @Slot(str)
    def _on_model_status(self, status: str) -> None:
        self.model_label.setText(f"D1: {status}")
        self._server_ready = status == "D1 model ready"

    @Slot(str)
    def _show_error(self, message: str) -> None:
        self.statusBar().showMessage(message, 15000)
        self.activity_label.setText(message)

    def _confirm_and_setup_models(self) -> None:
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Information)
        dialog.setWindowTitle("Install local AI models")
        dialog.setText(
            "Lightbrowse needs about 2.17 GB of D1 Omni 2B weights, plus the local speech and inference runtime assets. Downloads require an internet connection; inference runs locally after setup. Japanese and English requests are sent to D1 in their original language."
        )
        dialog.setInformativeText(
            "Before any download begins, review and accept Liquid AI's LFM Open License v1.0. Commercial use by a legal entity with annual revenue of USD 10 million or more is not granted by this license. Redistribution, attribution, and patent terms also apply.<br><br>Full license: <a href=\"https://huggingface.co/LiquidAI/d1-Omni-2B-GGUF/blob/36707287af55fc9ab03e34bda6a6cc82075499b1/LICENSE\">Liquid AI model license</a>"
        )
        dialog.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        dialog.button(QMessageBox.StandardButton.Yes).setText("Accept and download")
        dialog.button(QMessageBox.StandardButton.No).setText("Cancel")
        dialog.setDefaultButton(QMessageBox.StandardButton.No)
        if dialog.exec() != QMessageBox.StandardButton.Yes:
            return
        runtime_choice, accepted = QInputDialog.getItem(
            self,
            "Choose local D1 runtime",
            "CPU is broadly compatible. Vulkan GPU acceleration is an optional preview build and keeps the CPU fallback installed.",
            ["CPU (compatible)", "Vulkan GPU (preview, with CPU fallback)"],
            0,
            False,
        )
        if not accepted:
            return
        runtime_backend = "vulkan" if runtime_choice.startswith("Vulkan") else "cpu"
        self.setup_models_button.setEnabled(False)
        self.cancel_setup_button.setVisible(True)
        self.cancel_setup_button.setEnabled(True)
        self.activity_label.setText(f"Preparing local {runtime_backend} model downloads")
        self._setup_worker = _AssetSetupWorker(
            self.models_dir, self.root, self, runtime_backend=runtime_backend
        )
        self._setup_worker.progress.connect(self.activity_label.setText)
        self._setup_worker.succeeded.connect(self._on_model_setup_succeeded)
        self._setup_worker.failure.connect(self._on_model_setup_failed)
        self._setup_worker.cancelled.connect(self._on_model_setup_cancelled)
        self._setup_worker.start()

    @Slot()
    def _cancel_model_setup(self) -> None:
        worker = getattr(self, "_setup_worker", None)
        if worker is None or not worker.isRunning():
            return
        self.cancel_setup_button.setEnabled(False)
        self.activity_label.setText("Stopping model downloads; resumable data is kept")
        worker.cancel()

    @Slot()
    def _on_model_setup_succeeded(self) -> None:
        self.setup_models_button.setText("Local models ready")
        self.setup_models_button.setEnabled(False)
        self.cancel_setup_button.setVisible(False)
        self.cancel_setup_button.setEnabled(False)
        self.activity_label.setText("Local models are ready; starting D1 and microphone")
        self._load_d1()
        self._start_microphone()

    @Slot(str)
    def _on_model_setup_failed(self, message: str) -> None:
        self.cancel_setup_button.setVisible(False)
        self.cancel_setup_button.setEnabled(False)
        self.setup_models_button.setEnabled(True)
        self._show_error(message)

    @Slot()
    def _on_model_setup_cancelled(self) -> None:
        self.cancel_setup_button.setVisible(False)
        self.cancel_setup_button.setEnabled(False)
        self.setup_models_button.setEnabled(True)
        self.setup_models_button.setText("Retry model setup")
        self.activity_label.setText("Model setup cancelled; resumable downloads are kept")

    def _toggle_microphone(self) -> None:
        with self._mic_lifecycle_lock:
            listener = self._listener
            if listener is not None:
                self._listener = None
                self._mic_session += 1
        if listener is not None:
            self._queued_transcripts = []
            self._pending_goal = ""
            self._pending_audio_wav = None
            self._pending_language = None
            self._pending_transcript = ""
            threading.Thread(target=listener.stop, daemon=True).start()
            self._on_microphone_status("paused")
        else:
            self._start_microphone()

    def _navigate_from_address(self) -> None:
        value = self.address.text().strip()
        if not value:
            return
        parts = __import__("urllib.parse", fromlist=["urlsplit"]).urlsplit(value)
        if value.casefold() == "about:blank" or (
            parts.scheme in {"http", "https"} and parts.netloc
        ):
            self.browser.navigate(value, "url")
        else:
            self.browser.navigate(value, "search")

    def _start_goal(
        self, goal: str, *, automatic_microphone: bool = False,
        input_audio_wav: bytes | None = None, input_language: str | None = None,
        input_requires_review: bool = False,
        input_alternative_transcript: str | None = None,
    ) -> None:
        goal = goal.strip()
        if not goal:
            return
        if self._worker is not None and self._worker.isRunning():
            self.statusBar().showMessage("A browser task is already running")
            return
        if not self._server_ready:
            self.statusBar().showMessage("Local D1 model is not ready; no browser action was taken")
            return
        self._pending_goal = goal
        self.activity_label.setText("Sending current page and goal to local D1")
        self._worker = _AgentWorker(
            goal,
            D1SystemOneClient(self._d1_endpoint),
            None,
            decision_context=(AUTO_MICROPHONE_DECISION_CONTEXT if automatic_microphone else None),
            input_audio_wav=input_audio_wav,
            input_language=input_language,
            input_requires_review=input_requires_review,
            input_alternative_transcript=input_alternative_transcript,
            parent=self,
        )
        self._worker.observation_requested.connect(self._service_observation)
        self._worker.action_requested.connect(self._service_action)
        self._worker.progress.connect(self.activity_label.setText)
        self._worker.result_ready.connect(self._on_agent_result)
        self._worker.failure.connect(self._on_agent_failure)
        self._worker.finished.connect(self._on_worker_finished)
        self._set_task_controls_enabled(True)
        self._worker.start()

    def _set_task_controls_enabled(self, enabled: bool) -> None:
        self.run_button.setEnabled(not enabled)
        self.cancel_pending_button.setEnabled(enabled)

    @Slot()
    def _on_worker_finished(self) -> None:
        worker = self.sender()
        if worker is self._worker or self._worker is None or not self._worker.isRunning():
            self._set_task_controls_enabled(False)
            if self._worker is None or not self._worker.isRunning():
                self._worker = None
            self._show_queued_transcript()

    def _show_queued_transcript(self) -> None:
        queued = getattr(self, "_queued_transcripts", [])
        if not queued:
            return
        (
            text, audio_wav, auto_eligible, input_language,
            input_requires_review, input_alternative_transcript,
        ) = queued[-1]
        self._queued_transcripts = []
        self.transcript.setText(text)
        self._pending_goal = ""
        self._pending_transcript = text
        self._pending_audio_wav = audio_wav
        self._pending_language = input_language
        if self.hands_free_checkbox.isChecked() and auto_eligible:
            self.statusBar().showMessage(
                "Starting queued speech after the prior task finished; local D1 will recheck intent and audio"
            )
            self._start_goal(
                text,
                automatic_microphone=True,
                input_audio_wav=audio_wav,
                input_language=input_language,
                input_requires_review=input_requires_review,
                input_alternative_transcript=input_alternative_transcript,
            )
            return
        self.statusBar().showMessage(
            "Queued speech needs review before submission"
        )

    @Slot(str)
    def _on_agent_failure(self, message: str) -> None:
        try:
            worker = self.sender()
        except RuntimeError:
            worker = None
        if isinstance(worker, _AgentWorker):
            worker.input_audio_wav = None
        self._show_error(message)
        active_worker = getattr(self, "_worker", None)
        if active_worker is None or not active_worker.isRunning():
            self._worker = None
            self._set_task_controls_enabled(False)
            self._show_queued_transcript()

    @Slot(object)
    def _service_observation(self, pending: _BridgeRequest) -> None:
        try:
            worker = self._worker
            goal = worker.goal if worker is not None else ""
            observation = self.browser.observe(
                include_form_values=(
                    needs_form_values(goal)
                    or bool(worker and worker._verify_spoken_fields)
                ),
                include_search_values=bool(named_open_target(goal)),
                matched_link_terms=normalized_target_terms(named_open_target(goal)) if named_open_target(goal) else (),
                mark_visual_grid=True,
                sample_playback=needs_playback_sample(goal),
            )
            if worker is not None and worker.decision_context == AUTO_MICROPHONE_DECISION_CONTEXT:
                observation = replace(
                    observation,
                    input_origin="continuous microphone",
                    voice_text_alternatives=(
                        (worker.input_alternative_transcript,)
                        if worker.input_alternative_transcript else ()
                    ),
                )
            pending.result = observation
        except Exception as exc:
            pending.error = exc
        finally:
            pending.event.set()

    @Slot(object, object, object)
    def _service_action(self, action: Action, observation: Observation, pending: _BridgeRequest) -> None:
        try:
            if self._worker is not None and self._worker.cancel_requested:
                pending.result = ActionResult(False, False, "request cancelled before execution")
            else:
                pending.result = self.browser.execute(action, observation)
        except Exception as exc:
            pending.error = exc
        finally:
            pending.event.set()

    @Slot(object)
    def _on_agent_result(self, result: LoopResult) -> None:
        try:
            worker = self.sender()
        except RuntimeError:
            worker = None
        if isinstance(worker, _AgentWorker):
            worker.input_audio_wav = None
        worker = getattr(self, "_worker", None)
        if worker is None or not worker.isRunning():
            self._worker = None
            self._set_task_controls_enabled(False)
            self._show_queued_transcript()
        if result.status == LoopStatus.COMPLETED:
            self.activity_label.setText("Goal independently verified from the observed browser state")
        elif result.status == LoopStatus.NEEDS_USER:
            self.activity_label.setText(f"Clarification needed: {result.reason}")
        elif result.status == LoopStatus.IGNORED:
            self.activity_label.setText("No browser request detected; listening continues")
        elif result.status == LoopStatus.CANCELLED:
            self.activity_label.setText("Request cancelled; no further browser actions were started")
        else:
            self.activity_label.setText(f"Stopped without claiming success: {result.reason}")
        if result.status not in {LoopStatus.COMPLETED, LoopStatus.CANCELLED, LoopStatus.IGNORED} and result.final_observation.page_load_error:
            self.statusBar().showMessage(result.final_observation.page_load_error, 15000)
        elif result.status == LoopStatus.NEEDS_USER and "speech recognizers disagreed" in result.reason.casefold():
            self.statusBar().showMessage(result.reason, 15000)
        elif result.steps:
            self.statusBar().showMessage(
                f"D1 decisions: {len(result.steps)}; last observed page: {result.final_observation.title}",
                15000,
            )

    def closeEvent(self, event) -> None:
        setup_worker = getattr(self, "_setup_worker", None)
        if setup_worker is not None and setup_worker.isRunning():
            self.statusBar().showMessage(
                "Model downloads are running. Use Cancel download and wait for it to stop before closing."
            )
            event.ignore()
            return
        self._closing.set()
        with self._mic_lifecycle_lock:
            listener, self._listener = self._listener, None
        if listener is not None:
            threading.Thread(target=listener.stop, daemon=True).start()
        self._server.close()
        super().closeEvent(event)


def main() -> int:
    if "--provision-local-assets-child" in sys.argv:
        from .provisioning import SETUP_SCRIPTS, setup_script_directory
        child_index = sys.argv.index("--provision-local-assets-child")
        args = sys.argv[child_index + 1:]
        script_name = os.environ.pop("LIGHTBROWSE_SETUP_CHILD", "")
        if script_name not in SETUP_SCRIPTS:
            raise SystemExit("Invalid packaged model setup request")
        script = setup_script_directory(ROOT) / script_name
        sys.argv = [str(script), *args]
        import runpy
        runpy.run_path(str(script), run_name="__main__")
        return 0
    app = QApplication(sys.argv)
    app.setApplicationName("Lightbrowse")
    if "--packaged-first-run-smoke-test" in sys.argv:
        return _packaged_first_run_smoke_test(app)
    if "--packaged-smoke-test" in sys.argv:
        app.setQuitOnLastWindowClosed(False)
        window = LightbrowseWindow(start_microphone=False, smoke_test=True)
        outcome = {"code": 2}

        def finish(code: int, message: str) -> None:
            outcome["code"] = code
            if sys.stdout is not None:
                print(message, flush=True)
            window.close()
            app.exit(code)

        def on_load(ok: bool) -> None:
            if not ok:
                finish(1, "Packaged smoke failed: WebEngine could not render its local fixture.")
                return

            def verify_page(value) -> None:
                if value == "Lightbrowse packaged smoke|WebEngine ready":
                    finish(0, "Packaged smoke passed: app window, Qt WebEngine, JavaScript, and local rendering are ready.")
                else:
                    finish(1, f"Packaged smoke failed: unexpected local page result: {value!r}")

            window.view.page().runJavaScript(
                "document.title + '|' + document.querySelector('#status').textContent",
                verify_page,
            )

        window.view.loadFinished.connect(on_load)
        QTimer.singleShot(
            20000,
            lambda: finish(2, "Packaged smoke failed: local WebEngine fixture timed out."),
        )
        window.show()
        window.view.setHtml(
            "<!doctype html><title>Lightbrowse packaged smoke</title>"
            "<p id='status'>WebEngine ready</p>"
        )
        return app.exec()
    no_microphone = "--no-microphone" in sys.argv
    window = LightbrowseWindow(start_microphone=not no_microphone)
    window.show()
    return app.exec()


def _packaged_first_run_smoke_test(app: QApplication) -> int:
    """Verify an empty model store presents setup instead of a stuck loading state."""
    previous_models_dir = os.environ.get(MODELS_DIR_ENV)
    previous_endpoint = os.environ.get(D1_ENDPOINT_ENV)
    temporary_models_dir = Path(tempfile.mkdtemp(prefix="lightbrowse-first-run-smoke-")) / "models"
    os.environ[MODELS_DIR_ENV] = str(temporary_models_dir)
    os.environ[D1_ENDPOINT_ENV] = "http://127.0.0.1:1/v1/systemone"
    app.setQuitOnLastWindowClosed(False)
    window = LightbrowseWindow(start_microphone=False)
    outcome = {"code": 2}

    def finish(code: int, message: str) -> None:
        outcome["code"] = code
        if sys.stdout is not None:
            print(message, flush=True)
        window.close()
        app.exit(code)

    def inspect_first_run_state() -> None:
        status = window.model_label.text()
        if status.startswith("D1: unavailable"):
            ready = (
                window.setup_models_button.isEnabled()
                and window.setup_models_button.text() == "Install local AI models"
                and window.listen_label.text() == "Microphone: paused"
                and not temporary_models_dir.exists()
                and window.view.url().toString() == "about:blank"
            )
            if ready:
                finish(0, "First-run smoke passed: empty model store, visible setup action, no microphone, blank page.")
            else:
                finish(1, "First-run smoke failed: the fresh-profile setup state is incomplete.")
        elif status != "D1: loading":
            finish(1, f"First-run smoke failed: unexpected D1 state: {status!r}")

    timer = QTimer(window)
    timer.setInterval(50)
    timer.timeout.connect(inspect_first_run_state)
    timer.start()
    timeout = QTimer(window)
    timeout.setSingleShot(True)
    timeout.timeout.connect(
        lambda: finish(1, f"First-run smoke failed: D1 state did not settle: {window.model_label.text()!r}")
    )
    timeout.start(10000)
    window.show()
    code = app.exec()
    window._server.close()
    if previous_models_dir is None:
        os.environ.pop(MODELS_DIR_ENV, None)
    else:
        os.environ[MODELS_DIR_ENV] = previous_models_dir
    if previous_endpoint is None:
        os.environ.pop(D1_ENDPOINT_ENV, None)
    else:
        os.environ[D1_ENDPOINT_ENV] = previous_endpoint
    try:
        temporary_models_dir.parent.rmdir()
    except OSError:
        pass
    return outcome["code"] if code == 0 else code


if __name__ == "__main__":
    raise SystemExit(main())
