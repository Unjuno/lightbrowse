"""Desktop entry point and packaged-startup smoke checks."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from .model_runtime import D1_ENDPOINT_ENV, MODELS_DIR_ENV, ROOT


def main() -> int:
    """Start Lightbrowse or dispatch a constrained packaged setup child."""
    if "--provision-local-assets-child" in sys.argv:
        from .provisioning import SETUP_SCRIPTS, setup_script_directory

        child_index = sys.argv.index("--provision-local-assets-child")
        args = sys.argv[child_index + 1 :]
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
        return _packaged_smoke_test(app)

    from .app import LightbrowseWindow

    no_microphone = "--no-microphone" in sys.argv
    window = LightbrowseWindow(start_microphone=not no_microphone)
    window.show()
    return app.exec()


def _packaged_smoke_test(app: QApplication) -> int:
    """Check packaged window startup, WebEngine, JavaScript, and local rendering."""
    from .app import LightbrowseWindow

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


def _packaged_first_run_smoke_test(app: QApplication) -> int:
    """Verify an empty model store presents setup instead of a stuck loading state."""
    from .app import LightbrowseWindow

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
