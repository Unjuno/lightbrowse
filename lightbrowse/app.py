"""Lightbrowse desktop shell and voice → ASR → D1 → browser loop."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from huggingface_hub.errors import LocalEntryNotFoundError
from PySide6.QtCore import QObject, QThread, QTimer, QUrl, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtWebEngineWidgets import QWebEngineView

from .agent_loop import AgentLoop, Action, ActionResult, GoalCheck, LoopResult, LoopStatus, Observation
from .asr_assets import MissingASRModel, installed_asr_model
from .browser_actions import offer_browser_actions
from .d1_decision import D1Planner, D1SystemOneClient, local_d1_opener
from .live_goal_verifier import LiveGoalVerifier, needs_form_values, needs_playback_sample
from .model_assets import resolve_d1_model_assets
from .provisioning import provision_local_assets
from .qt_browser import QtBrowser, create_off_the_record_profile
from .speech import (
    ASRResult,
    ContinuousVoiceListener,
    LocalJapaneseASR,
    available_input_devices,
    is_auto_submit_confident,
)
from .translation import LocalJapaneseToEnglish


ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIR = ROOT / ".models" / "llama-runtime-b12651"
D1_ENDPOINT_ENV = "LIGHTBROWSE_D1_ENDPOINT"
D1_MODEL_ENV = "LIGHTBROWSE_D1_MODEL"
MODELS_DIR_ENV = "LIGHTBROWSE_MODELS_DIR"
DEFAULT_D1_MODEL = "2b"
DEFAULT_D1_ENDPOINT = "http://127.0.0.1:9932/v1/systemone"
ASR_AUTO_RUN_DELAY_MS = 1800
AUTO_MICROPHONE_DECISION_CONTEXT = (
    "Input origin: this text was submitted automatically after the editable transcript window for continuous "
    "microphone input. The user may have corrected it. The current text is the request to evaluate, but it may "
    "still be incidental speech or contain recognition errors. Decide from the words and current browser state "
    "whether they clearly ask for a browser action. A clear direct or goal-oriented browser request is actionable "
    "even though submission was automatic; a greeting, unrelated statement, or genuinely unclear request is not. "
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
        if executable.name.casefold() == "main.exe":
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
        self.models_dir = resolve_models_directory(root)
        assets = resolve_d1_model_assets(self.models_dir, self.model_name)
        runtime_dir = self.models_dir / "llama-runtime-b12651"
        self.exe = runtime_dir / "llama-server.exe"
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
        except Exception:
            server_ready = False
        if server_ready:
            self._verify_running_model()
            report(f"D1 {self.model_name} local server is ready")
            return
        if not self.start_default_server:
            raise RuntimeError(
                f"Configured local D1 endpoint is unavailable: {self.server_url}"
            )
        missing = [path for path in (self.exe, self.model, self.projector) if not path.is_file()]
        if missing:
            raise RuntimeError("D1 local files are missing: " + ", ".join(p.name for p in missing))
        report(f"Loading the local D1 {self.model_name} decision model")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        with self._process_lock:
            if self._closed.is_set():
                return
            process = subprocess.Popen(
                self._default_server_arguments(),
                cwd=str(ROOT),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=flags,
            )
            self.process = process
        deadline = time.monotonic() + 120
        while not self._closed.is_set() and time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"D1 server exited with status {process.returncode}")
            try:
                with local_d1_opener().open(self.server_url + "/health", timeout=1):
                    server_ready = True
            except Exception:
                server_ready = False
            if server_ready:
                self._verify_running_model()
                report(f"D1 {self.model_name} local server is ready")
                return
            else:
                self._closed.wait(0.25)
        if not self._closed.is_set():
            raise TimeoutError("Timed out while loading the local D1 model")

    def _default_server_arguments(self) -> list[str]:
        return [
            str(self.exe), "-m", str(self.model), "-mm", str(self.projector),
            "-c", "4096", "-b", "4096", "-ub", "4096",
            "--host", self.host, "--port", str(self.port),
            "--cors-origins", "localhost", "--no-cors-credentials",
        ]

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
        decision_context: str | None = None, parent=None,
    ) -> None:
        super().__init__(parent)
        self.goal = goal
        self.client = client
        self.translate_goal = translate_goal
        self.decision_context = decision_context
        self._cancel_requested = threading.Event()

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
            planner = D1Planner(
                self.client,
                lambda observation: offer_browser_actions(observation, self.goal),
                translate_goal=self.translate_goal,
                decision_context=self.decision_context,
                require_intent_approval=self.decision_context == AUTO_MICROPHONE_DECISION_CONTEXT,
            )
            verifier = LiveGoalVerifier()

            def observe() -> Observation:
                self.progress.emit("Observing browser page")
                return self._request(self.observation_requested)

            def execute(action: Action, observation: Observation) -> ActionResult:
                self.progress.emit(f"D1 selected: {action.action_type}")
                return self._request(self.action_requested, action, observation)

            loop = AgentLoop(
                observe,
                planner,
                execute,
                verifier.check,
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

    def __init__(self, model_dir: Path, root: Path, parent=None) -> None:
        super().__init__(parent)
        self.model_dir = model_dir
        self.root = root

    def run(self) -> None:
        try:
            provision_local_assets(
                self.model_dir, root=self.root, progress=self.progress.emit
            )
            self.succeeded.emit()
        except Exception as exc:
            self.failure.emit(f"Local model setup failed: {exc}")


class LightbrowseWindow(QMainWindow):
    def __init__(self, *, start_microphone: bool = True, root: Path = ROOT) -> None:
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
        self._translator = LocalJapaneseToEnglish(self.models_dir / "opus-mt-ja-en-ct2")
        self._server_ready = False
        self._asr: LocalJapaneseASR | None = None
        self._listener: ContinuousVoiceListener | None = None
        self._mic_session = 0
        self._mic_lifecycle_lock = threading.Lock()
        self._worker: _AgentWorker | None = None
        self._pending_goal = ""
        self._auto_run_timer = QTimer(self)
        self._auto_run_timer.setSingleShot(True)
        self._auto_run_timer.setInterval(ASR_AUTO_RUN_DELAY_MS)
        self._auto_run_timer.timeout.connect(self._run_pending_voice_goal)

        self.address = QLineEdit("https://www.python.org/")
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
        self.run_button = QPushButton("Run request")
        self.cancel_pending_button = QPushButton("Cancel request")
        self.setup_models_button = QPushButton("Install local AI models")
        self.setup_models_button.setToolTip(
            "Download the local speech, translation, and D1 models after reviewing the D1 license terms."
        )
        self.listen_label = QLabel(
            "Microphone: starting" if start_microphone else "Microphone: paused"
        )
        self.input_level_label = QLabel("Input level: —")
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
        transcript_row.addWidget(self.run_button)
        transcript_row.addWidget(self.cancel_pending_button)

        model_row = QHBoxLayout()
        model_row.addWidget(self.model_label)
        model_row.addWidget(self.setup_models_button)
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

        go.clicked.connect(self._navigate_from_address)
        self.address.returnPressed.connect(self._navigate_from_address)
        back.clicked.connect(self.view.back)
        forward.clicked.connect(self.view.forward)
        reload_button.clicked.connect(self.view.reload)
        self.run_button.clicked.connect(self._run_transcript_now)
        self.cancel_pending_button.clicked.connect(self._cancel_pending_voice_goal)
        self.setup_models_button.clicked.connect(self._confirm_and_setup_models)
        self.mic_button.clicked.connect(self._toggle_microphone)
        self.transcript.textEdited.connect(self._on_transcript_edit)
        self.view.urlChanged.connect(lambda url: self.address.setText(url.toString()))
        self.view.setUrl(QUrl(self.address.text()))
        threading.Thread(target=self._load_d1, daemon=True).start()
        if start_microphone:
            QTimer.singleShot(0, self._start_microphone)

    def _load_d1(self) -> None:
        try:
            self._server.ensure_running(self._report_model_status)
            self._report_model_status("Loading local Japanese→English bridge")
            self._translator.ensure_loaded()
            if self._closing.is_set():
                return
            self._server_ready = True
            self._report_model_status("D1 and translation are ready")
        except Exception as exc:
            if not self._closing.is_set():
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
                except MissingASRModel:
                    self._show_missing_asr()
                    return
                except ValueError as exc:
                    self._report_microphone_error(str(exc))
                    self._report_microphone_status("unavailable")
                    return
                self._asr = LocalJapaneseASR(
                    model_id=model_id,
                    model_cache=cache,
                    local_files_only=True,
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
        self, asr: LocalJapaneseASR, listener: ContinuousVoiceListener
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
        self.transcript.setText(result.text)
        self._pending_goal = result.text.strip() if is_auto_submit_confident(result) else ""
        if self._pending_goal:
            self._auto_run_timer.start()
            self.statusBar().showMessage(
                f"Japanese ASR ({result.language_probability:.0%} language probability); "
                f"edit or cancel within {ASR_AUTO_RUN_DELAY_MS / 1000:.1f}s"
            )
        else:
            self._auto_run_timer.stop()
            self.statusBar().showMessage(
                "Recognition is empty or low confidence; review the transcript and press Run request"
            )

    @Slot(str)
    def _on_transcript_edit(self, text: str) -> None:
        if not self._pending_goal:
            return
        self._pending_goal = text.strip()
        if self._pending_goal:
            self._auto_run_timer.start()
        else:
            self._auto_run_timer.stop()

    @Slot()
    def _run_pending_voice_goal(self) -> None:
        if not self._pending_goal:
            return
        if self._worker is not None and self._worker.isRunning():
            # Preserve a newer spoken goal while the current model loop finishes.
            self._auto_run_timer.start(500)
            return
        if not self._server_ready:
            self.statusBar().showMessage("Waiting for local D1 and translation models")
            return
        goal, self._pending_goal = self._pending_goal, ""
        self._start_goal(goal, automatic_microphone=True)

    @Slot()
    def _run_transcript_now(self) -> None:
        self._auto_run_timer.stop()
        goal = self.transcript.text().strip()
        if goal == self._pending_goal:
            self._pending_goal = ""
        self._start_goal(goal)

    @Slot()
    def _cancel_pending_voice_goal(self) -> None:
        self._auto_run_timer.stop()
        self._pending_goal = ""
        self.transcript.clear()
        worker = self._worker
        if worker is not None and worker.isRunning():
            worker.cancel()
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
            self.input_level_label.setText("Input level: —")

    @Slot(float)
    def _on_microphone_level(self, level: float) -> None:
        bounded = max(0.0, min(1.0, level))
        percent = round(bounded * 100)
        self.input_level_label.setText(f"Input level: {percent}% RMS")

    @Slot(str)
    def _on_model_status(self, status: str) -> None:
        self.model_label.setText(f"D1: {status}")
        if status == "D1 and translation are ready":
            self._server_ready = True
        if self._server_ready and self._pending_goal and not self._auto_run_timer.isActive():
            self._auto_run_timer.start()

    @Slot(str)
    def _show_error(self, message: str) -> None:
        self.statusBar().showMessage(message, 15000)
        self.activity_label.setText(message)

    def _confirm_and_setup_models(self) -> None:
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Information)
        dialog.setWindowTitle("Install local AI models")
        dialog.setText(
            "Lightbrowse needs about 2.17 GB of D1 Omni 2B weights, plus the local speech, translation, and inference runtime assets. Downloads require an internet connection; inference runs locally after setup."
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
        self.setup_models_button.setEnabled(False)
        self.activity_label.setText("Preparing local model downloads")
        self._setup_worker = _AssetSetupWorker(self.models_dir, self.root, self)
        self._setup_worker.progress.connect(self.activity_label.setText)
        self._setup_worker.succeeded.connect(self._on_model_setup_succeeded)
        self._setup_worker.failure.connect(self._on_model_setup_failed)
        self._setup_worker.start()

    @Slot()
    def _on_model_setup_succeeded(self) -> None:
        self.setup_models_button.setText("Local models ready")
        self.setup_models_button.setEnabled(False)
        self.activity_label.setText("Local models are ready; starting D1 and microphone")
        self._load_d1()
        self._start_microphone()

    @Slot(str)
    def _on_model_setup_failed(self, message: str) -> None:
        self.setup_models_button.setEnabled(True)
        self._show_error(message)

    def _toggle_microphone(self) -> None:
        with self._mic_lifecycle_lock:
            listener = self._listener
            if listener is not None:
                self._listener = None
                self._mic_session += 1
        if listener is not None:
            self._auto_run_timer.stop()
            self._pending_goal = ""
            threading.Thread(target=listener.stop, daemon=True).start()
            self._on_microphone_status("paused")
        else:
            self._start_microphone()

    def _navigate_from_address(self) -> None:
        value = self.address.text().strip()
        if not value:
            return
        parts = __import__("urllib.parse", fromlist=["urlsplit"]).urlsplit(value)
        if parts.scheme in {"http", "https"} and parts.netloc:
            self.browser.navigate(value, "url")
        else:
            self.browser.navigate(value, "search")

    def _start_goal(self, goal: str, *, automatic_microphone: bool = False) -> None:
        goal = goal.strip()
        if not goal:
            return
        self._auto_run_timer.stop()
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
            self._translator.translate,
            decision_context=(AUTO_MICROPHONE_DECISION_CONTEXT if automatic_microphone else None),
            parent=self,
        )
        self._worker.observation_requested.connect(self._service_observation)
        self._worker.action_requested.connect(self._service_action)
        self._worker.progress.connect(self.activity_label.setText)
        self._worker.result_ready.connect(self._on_agent_result)
        self._worker.failure.connect(self._show_error)
        self._worker.start()

    @Slot(object)
    def _service_observation(self, pending: _BridgeRequest) -> None:
        try:
            goal = self._worker.goal if self._worker is not None else ""
            pending.result = self.browser.observe(
                include_form_values=needs_form_values(goal),
                mark_visual_grid=True,
                sample_playback=needs_playback_sample(goal),
            )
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
        if result.status == LoopStatus.COMPLETED:
            self.activity_label.setText("Goal independently verified from the observed browser state")
        elif result.status == LoopStatus.NEEDS_USER:
            self.activity_label.setText(f"Clarification needed: {result.reason}")
        elif result.status == LoopStatus.CANCELLED:
            self.activity_label.setText("Request cancelled; no further browser actions were started")
        else:
            self.activity_label.setText(f"Stopped without claiming success: {result.reason}")
        if result.status not in {LoopStatus.COMPLETED, LoopStatus.CANCELLED} and result.final_observation.page_load_error:
            self.statusBar().showMessage(result.final_observation.page_load_error, 15000)
        elif result.steps:
            self.statusBar().showMessage(
                f"D1 decisions: {len(result.steps)}; last observed page: {result.final_observation.title}",
                15000,
            )

    def closeEvent(self, event) -> None:
        setup_worker = getattr(self, "_setup_worker", None)
        if setup_worker is not None and setup_worker.isRunning():
            self.statusBar().showMessage(
                "Model downloads are still running. Wait for setup to finish before closing."
            )
            event.ignore()
            return
        self._closing.set()
        self._auto_run_timer.stop()
        with self._mic_lifecycle_lock:
            listener, self._listener = self._listener, None
        if listener is not None:
            threading.Thread(target=listener.stop, daemon=True).start()
        self._server.close()
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Lightbrowse")
    no_microphone = "--no-microphone" in sys.argv
    window = LightbrowseWindow(start_microphone=not no_microphone)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
