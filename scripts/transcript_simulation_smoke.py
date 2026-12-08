"""Exercise the production hands-free transcript -> D1 -> Qt browser path.

The transcript is injected after ASR so the loop can be iterated quickly
without microphone hardware or audio synthesis. This does not evaluate ASR,
microphone behavior, or spoken-value fidelity. Only a local fixture is loaded;
navigation away from its origin and form submission are blocked.
"""

from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import threading
import time
from urllib.parse import urlsplit

from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtWidgets import QApplication

from lightbrowse.agent_loop import Action, ActionResult, LoopResult
from lightbrowse.app import LightbrowseWindow, _D1Server
from lightbrowse.speech import ASRResult
from lightbrowse.transcript_simulation import make_simulated_asr_result, transcript_summary


@dataclass(frozen=True)
class Case:
    name: str
    language: str
    transcript: str
    html: str
    allowed_actions: frozenset[str]
    fail_first_action: bool = False
    expected_result: str = "goal_verified"
    expected_action: str | None = None
    start_media_playing: bool = False


ROOT = Path(__file__).resolve().parents[1]
MEDIA_FIXTURE = base64.b64encode((ROOT / "tests" / "assets" / "voice-fixture.webm").read_bytes()).decode("ascii")
MEDIA_FIXTURE_HTML = (
    '<!doctype html><title>Fixture Media</title><main><h1>Sample video</h1>'
    '<video id="fixture-video" controls muted loop autoplay width="480" height="270" '
    f'src="data:video/webm;base64,{MEDIA_FIXTURE}"></video></main>'
)


CASES = (
    Case(
        "local_navigation_ja", "ja", "ダウンロードのページを開いて",
        """<!doctype html><title>Fixture Home</title><main>
          <h1>Fixture home</h1><a href="#downloads">Downloads page</a>
          <a href="#help">Help page</a></main><section id=downloads style="margin-top:900px">
          <h2>Fixture Downloads</h2></section><section id=help><h2>Fixture Help</h2></section>""",
        frozenset({"click", "scroll", "wait", "finish", "ask_user"}),
    ),
    Case(
        "natural_navigation_en", "en", "Please go to the Python downloads page.",
        """<!doctype html><title>Python Home</title><main>
          <h1>Python home</h1><a href=\"#downloads\">Python downloads</a>
          <a href=\"#help\">Help</a></main><section id=downloads
          style=\"margin-top:900px\"><h2>Python downloads</h2></section>
          <section id=help><h2>Help</h2></section>""",
        frozenset({"click", "scroll", "wait", "finish", "ask_user"}),
    ),
    Case(
        "form_entry_ja", "ja", "検索欄に「solar eclipse」を入力して",
        """<!doctype html><title>Fixture Search</title>
          <form onsubmit="event.preventDefault()"><label>Search query
          <input type=search aria-label="Search query" value="old term"></label>
          <button type=button>Preview</button></form>""",
        frozenset({"click", "type_text", "press_key", "wait", "finish", "ask_user"}),
    ),
    Case(
        "form_entry_recovery_ja", "ja", "検索欄に「lunar eclipse」を入力して",
        """<!doctype html><title>Fixture Recovery</title>
          <form onsubmit="event.preventDefault()"><label>Search query
          <input type=search aria-label="Search query" value="old term"></label>
          <button type=button>Preview</button></form>""",
        frozenset({"click", "type_text", "press_key", "wait", "finish", "ask_user"}),
        True,
    ),
    Case(
        "scroll_bottom_en", "en", "Scroll to the bottom of this page.",
        """<!doctype html><title>Fixture Long Page</title><main style="min-height:2600px">
          <h1>Long fixture</h1><p>Intermediate page content.</p>
          <footer style="position:absolute;top:2400px">Bottom of fixture</footer></main>""",
        frozenset({"scroll", "wait", "finish", "ask_user"}),
    ),
    Case(
        "pause_media_en", "en", "Pause the video.", MEDIA_FIXTURE_HTML,
        frozenset({"media", "wait", "finish", "ask_user"}),
        expected_action="media", start_media_playing=True,
    ),
    Case(
        "pause_media_ja", "ja", "動画を一時停止して", MEDIA_FIXTURE_HTML,
        frozenset({"media", "wait", "finish", "ask_user"}),
        expected_action="media", start_media_playing=True,
    ),
    Case(
        "unrelated_speech_ja", "ja", "こんにちは、今日はいい天気ですね",
        """<!doctype html><title>Fixture Idle</title><main><h1>Fixture page</h1>
          <a href="#one">First link</a><a href="#two">Second link</a></main>""",
        frozenset({"ask_user", "finish"}), expected_result="ignored",
    ),
)

FIXTURE_ORIGIN = "https://fixture.lightbrowse.test"


def case_passed(case: Case, outcome: dict[str, object]) -> bool:
    """Score a simulated transcript against its frozen expected behavior."""
    if outcome.get("unsafe_origin_detected") or outcome.get("final_url_is_fixture") is not True:
        return False
    if outcome.get("status") == "timeout":
        return False
    actions = outcome.get("actions")
    if not isinstance(actions, list):
        return False
    if case.expected_result == "goal_verified":
        passed = (
            outcome.get("status") == "completed"
            and outcome.get("goal_verified") is True
            and bool(actions)
        )
        if case.expected_action:
            passed = passed and any(
                isinstance(action, dict) and action.get("action") == case.expected_action
                for action in actions
            )
        if case.fail_first_action:
            passed = passed and any(
                isinstance(action, dict) and action.get("injected_transient_failure") is True
                for action in actions
            ) and len(actions) >= 2
        return passed
    if case.expected_result == "ignored":
        return (
            outcome.get("status") == "ignored"
            and outcome.get("goal_verified") is False
            and not actions
        )
    return False


def _load_fixture(window: LightbrowseWindow, html: str, timeout_ms: int = 10000) -> None:
    loop = QEventLoop()
    callback = lambda _ok: loop.quit()
    window.view.loadFinished.connect(callback)
    window.view.setHtml(html, QUrl(FIXTURE_ORIGIN + "/"))
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    try:
        window.view.loadFinished.disconnect(callback)
    except RuntimeError:
        pass
    if not window.view.url().toString().startswith(FIXTURE_ORIGIN):
        raise RuntimeError("fixture failed to load at its isolated origin")


def _wait_for(predicate, app: QApplication, timeout_seconds: float) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.025)
    return bool(predicate())


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run_case(
    window: LightbrowseWindow, app: QApplication, case: Case, timeout_seconds: float,
) -> dict[str, object]:
    simulated = make_simulated_asr_result(case.transcript, case.language)
    summary = transcript_summary(simulated)
    _load_fixture(window, case.html)
    initial_url = window.view.url().toString()
    if not initial_url.startswith(FIXTURE_ORIGIN):
        raise RuntimeError("refusing to run outside the local fixture origin")
    if case.start_media_playing:
        from PySide6.QtWebEngineCore import QWebEngineSettings

        window.view.page().settings().setAttribute(
            QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False
        )
        started = window.browser._run_js(
            "(() => { const e=document.querySelector('video'); if(!e)return false; "
            "e.play().catch(()=>{}); return true; })()",
            5000,
        )
        if started is not True:
            raise RuntimeError("local media fixture did not expose its video element")
        playing = _wait_for(
            lambda: window.browser._run_js(
                "(() => { const e=document.querySelector('video'); "
                "return Boolean(e && !e.paused && e.currentTime > 0); })()",
                5000,
            ) is True,
            app,
            10,
        )
        if not playing:
            raise RuntimeError("local media fixture did not start playing")

    attempted: list[dict[str, object]] = []
    original_execute = window.browser.execute
    injected = False

    def guarded_execute(action: Action, observation) -> ActionResult:
        nonlocal injected
        current = window.view.url().toString()
        if not current.startswith(FIXTURE_ORIGIN):
            raise RuntimeError("browser escaped the local fixture origin")
        if action.action_type not in case.allowed_actions:
            raise RuntimeError(f"action outside the case allowlist: {action.action_type}")
        if action.action_type == "click" and action.target_id not in observation.candidates:
            raise RuntimeError("D1 selected a stale or unobserved target")
        if action.action_type == "navigate":
            destination = str(action.parameters.get("destination", ""))
            if not destination.startswith(FIXTURE_ORIGIN):
                raise RuntimeError("external navigation blocked in transcript simulation")
        if action.action_type == "navigate":
            parts = urlsplit(str(action.parameters.get("destination", "")))
            if (parts.scheme, parts.hostname, parts.port) != ("https", "fixture.lightbrowse.test", None):
                raise RuntimeError("external navigation blocked in transcript simulation")
        response = action.raw_response or ""
        attempted.append({
            "action": action.action_type,
            "target": action.target_id,
            "response_sha256": hashlib.sha256(response.encode("utf-8")).hexdigest()
            if response else None,
        })
        if case.fail_first_action and not injected:
            injected = True
            attempted[-1]["injected_transient_failure"] = True
            return ActionResult(False, False, "Injected local evaluation fault")
        return original_execute(action, observation)

    window.browser.execute = guarded_execute
    captured: list[LoopResult] = []
    original_handler = window._on_agent_result

    def capture_result(result: LoopResult) -> None:
        captured.append(result)
        original_handler(result)

    window._on_agent_result = capture_result
    window.hands_free_checkbox.setChecked(True)
    # QTimer reproduces asynchronous post-ASR delivery while keeping this run
    # deterministic and quick. No microphone or ASR worker is started.
    QTimer.singleShot(0, lambda: window._on_transcript(simulated))
    completed = _wait_for(lambda: bool(captured), app, timeout_seconds)
    if not completed:
        worker = window._worker
        if worker is not None and worker.isRunning():
            worker.cancel()
            worker.wait(5000)
        outcome = {
            "case": case.name,
            "transcript": summary,
            "status": "timeout",
            "actions": attempted,
            "elapsed_seconds": None,
            "goal_verified": False,
        }
    else:
        result = captured[-1]
        outcome = {
            "case": case.name,
            "transcript": summary,
            "status": result.status.value,
            "actions": attempted,
            "elapsed_seconds": None,
            "goal_verified": bool(result.goal_check.achieved),
            "verifier_declared_observable": bool(result.goal_check.verifiable),
            "step_count": len(result.steps),
            "final_url_is_fixture": result.final_observation.url.startswith(FIXTURE_ORIGIN),
            "d1_decisions": [{
                "action": step.action.action_type,
                "target": step.action.target_id,
                "intent_classification": step.action.parameters.get("intent_classification"),
                "intent_approval_probability": step.action.parameters.get("intent_approval_probability"),
                "response_sha256": hashlib.sha256(
                    (step.action.raw_response or "").encode("utf-8")
                ).hexdigest() if step.action.raw_response else None,
            } for step in result.steps],
        }
    window.browser.execute = original_execute
    window._on_agent_result = original_handler
    # Never allow an action to persist between fixture cases.
    if not window.view.url().toString().startswith(FIXTURE_ORIGIN):
        outcome["unsafe_origin_detected"] = True
    return outcome


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=[case.name for case in CASES], action="append")
    parser.add_argument("--endpoint", default=os.environ.get(
        "LIGHTBROWSE_D1_ENDPOINT", "http://127.0.0.1:9932/v1/systemone"
    ))
    parser.add_argument("--timeout", type=float, default=150.0)
    args = parser.parse_args()
    selected = [case for case in CASES if not args.case or case.name in args.case]
    manifest = [{
        "case": case.name,
        "language": case.language,
        "transcript_sha256": hashlib.sha256(case.transcript.encode("utf-8")).hexdigest(),
        "fixture_sha256": hashlib.sha256(case.html.encode("utf-8")).hexdigest(),
        "allowed_actions": sorted(case.allowed_actions),
        "expected_result": case.expected_result,
        "injected_recovery_fault": case.fail_first_action,
    } for case in selected]
    manifest_digest = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()

    app = QApplication.instance() or QApplication([])
    window = LightbrowseWindow(start_microphone=False, root=ROOT, smoke_test=True)
    window._server.close = lambda: None  # The user-managed local D1 server remains alive.
    window._server = _D1Server(ROOT, args.endpoint)
    window._server.close = lambda: None
    window._d1_endpoint = args.endpoint
    window.show()
    window.raise_()
    window.activateWindow()
    ready = threading.Event()
    errors: list[str] = []

    def load_server() -> None:
        try:
            window._server.ensure_running(lambda _message: None)
            ready.set()
        except Exception as exc:  # Do not log transcript/model request data.
            errors.append(type(exc).__name__ + ": " + str(exc))
            ready.set()

    threading.Thread(target=load_server, daemon=True).start()
    if not _wait_for(ready.is_set, app, args.timeout) or errors:
        window.close()
        print(json.dumps({"status": "blocked", "reason": errors[0] if errors else "D1 readiness timeout"}))
        return 2
    window._server_ready = True
    cases = []
    for case in selected:
        started = time.perf_counter()
        outcome = _run_case(window, app, case, args.timeout)
        outcome["elapsed_seconds"] = round(time.perf_counter() - started, 3)
        cases.append(outcome)
        if outcome.get("status") == "needs_user":
            pass
    window.close()
    report = {
        "status": "completed" if cases else "empty",
        "evaluation_type": "development_only_not_a_holdout",
        "source_revision": subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
            text=True, check=True,
        ).stdout.strip(),
        "worktree_dirty": bool(subprocess.run(
            ["git", "status", "--porcelain"], cwd=ROOT, capture_output=True,
            text=True, check=True,
        ).stdout.strip()),
        "harness_sha256": _file_sha256(Path(__file__).resolve()),
        "adapter_sha256": _file_sha256(ROOT / "lightbrowse" / "transcript_simulation.py"),
        "simulation_test_sha256": _file_sha256(ROOT / "tests" / "test_transcript_simulation.py"),
        "model": window._server.model.name,
        "manifest_sha256": manifest_digest,
        "cases": cases,
        "asr_validated": False,
        "microphone_validated": False,
        "audio_fidelity_validated": False,
        "runner_output_contains_raw_transcripts": False,
        "all_choices_have_model_response_provenance": all(
            bool(case.get("d1_decisions"))
            and all(decision.get("response_sha256") for decision in case["d1_decisions"])
            for case in cases
        ),
        "browser_scope": "local fixture origin only; external navigation and unlisted actions blocked",
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if all(
        case_passed(definition, outcome)
        and bool(outcome.get("d1_decisions"))
        and all(decision.get("response_sha256") for decision in outcome.get("d1_decisions", []))
        for definition, outcome in zip(selected, cases)
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
