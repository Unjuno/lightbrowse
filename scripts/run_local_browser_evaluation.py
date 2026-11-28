"""Run frozen local or read-only public browser tasks with D1 and independent verification."""

import argparse
from dataclasses import replace
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import time
from threading import Thread
from urllib.parse import urlsplit

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

from d1_form_action_smoke import load_fixture
from lightbrowse.agent_loop import ActionResult, AgentLoop, GoalCheck, LoopStatus
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1Planner, D1SystemOneClient
from lightbrowse.evaluation_diagnostics import safe_error_summary
from lightbrowse.goal_contracts import ContractGoalVerifier, GoalCondition, GoalContract
from lightbrowse.live_goal_verifier import (
    LiveGoalVerifier,
    explicit_url,
    matches_safe_https_redirect,
    needs_form_values,
    needs_playback_sample,
)
from lightbrowse.qt_browser import QtBrowser, create_off_the_record_profile


def matches_predeclared_final_url(actual_url, allowed_final_urls):
    """Match only HTTPS canonical destinations frozen into the benchmark."""
    actual = urlsplit(actual_url)
    normalized_actual = actual._replace(path=actual.path or "/", fragment="").geturl()
    if actual.scheme != "https" or not actual.hostname or actual.username or actual.password:
        return False
    allowed = set()
    for url in allowed_final_urls:
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
            continue
        allowed.add(parts._replace(path=parts.path or "/", fragment="").geturl())
    return normalized_actual in allowed


def is_approved_public_final_url(actual_url, requested_url, original_url, allowed_final_urls):
    """Match a frozen canonical URL or the product's narrowly safe redirect contract."""
    if matches_predeclared_final_url(actual_url, allowed_final_urls):
        return True
    return bool(
        requested_url and original_url
        and matches_safe_https_redirect(actual_url, requested_url, original_url)
    )


def load_url(browser, url):
    loop = QEventLoop()
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(loop.quit)
    results = []

    def on_load(ok):
        results.append(ok)
        loop.quit()

    browser.view.loadFinished.connect(on_load)
    try:
        timer.start(15000)
        browser.navigate(url)
        if not results:
            loop.exec()
    finally:
        timer.stop()
        browser.view.loadFinished.disconnect(on_load)
    if not results or not results[-1]:
        raise RuntimeError("Could not load evaluation starting page")


def serve_history(previous_html, current_html):
    pages = {"/previous": previous_html.encode("utf-8"), "/current": current_html.encode("utf-8")}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            data = pages.get(self.path)
            if data is None:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    return server


def run_case(case, client):
    goal = case["goal"]
    checks = tuple(GoalCondition(**item) for item in case.get("checks", []))
    oracle = ContractGoalVerifier(GoalContract(checks)) if checks else None
    selection_field = case.get("selection_field_id")
    if not oracle and not selection_field:
        raise ValueError("Fixture must declare at least one independent check")
    is_public = case["environment"] == "public"
    fault = case.get("fault")
    if fault and (is_public or fault["kind"] not in {"failed-action", "stale-target", "wrong-link"}):
        raise ValueError("Recovery faults require a supported local fixture")
    verifier = LiveGoalVerifier()
    view = QWebEngineView()
    view.resize(1100, 800)
    browser = QtBrowser(view, create_off_the_record_profile(view))
    view.show()
    history_server = None
    injected_action = None

    def observe():
        return browser.observe(include_form_values=needs_form_values(goal), mark_visual_grid=True,
                               sample_playback=needs_playback_sample(goal))

    def verify_fixture(observation):
        if is_public and (observation.is_loading or observation.page_load_failed):
            return GoalCheck(False, "The public page did not finish loading successfully.")
        contract_observation = observation
        if is_public:
            # Preserve the production URL contract: exact HTTPS targets may
            # finish at the same site's canonical host only when Qt confirms
            # the original request URL; redirects still require page checks.
            requested_url = explicit_url(goal)
            allowed_final_urls = case.get("allowed_final_urls", [])
            if not is_approved_public_final_url(
                observation.url, requested_url, observation.original_history_url,
                allowed_final_urls,
            ):
                return GoalCheck(False, "Final URL did not match a predeclared destination.")
            contract_observation = replace(
                observation, url=case["allowed_destinations"][0]
            )
        contract_check = oracle.check(goal, contract_observation) if oracle else GoalCheck(True)
        if not selection_field:
            return contract_check
        field = json.dumps(selection_field)
        selected = browser._run_js(
            f"""(() => {{ const e = document.getElementById({field});
                return !!e && document.activeElement === e && e.value.length > 0
                    && e.selectionStart === 0 && e.selectionEnd === e.value.length; }})()""", 3000,
        ) is True
        return GoalCheck(contract_check.achieved and selected,
                         f"{contract_check.evidence} Direct field selection check: {selected}".strip())

    def execute(action, observation):
        nonlocal injected_action
        if is_public:
            if action.action_type == "navigate" and action.parameters.get("mode") == "url":
                if action.parameters.get("destination") in case["allowed_destinations"]:
                    return browser.execute(action, observation)
            elif action.action_type in {"scroll", "wait"}:
                return browser.execute(action, observation)
            return ActionResult(False, False, "Action outside the public fixture scope")
        if action.action_type == "navigate":
            return ActionResult(False, False, "Network navigation disabled for local fixture")
        if fault and injected_action is None and action.action_type == fault["action"]:
            injected_action = action
            if fault["kind"] == "failed-action":
                return ActionResult(False, False, "Fixture injected a transient action failure")
            if fault["kind"] == "stale-target":
                if not action.target_id:
                    raise ValueError("Stale-target fault requires a DOM target")
                encoded = json.dumps(action.target_id)
                invalidated = browser._run_js(
                    f"""(() => {{for (const e of document.querySelectorAll('[data-lightbrowse-id]')) {{
                        if (e.getAttribute('data-lightbrowse-id') === {encoded}) {{
                            e.removeAttribute('data-lightbrowse-id'); return true;
                        }} }} return false; }})()""", 3000,
                )
                if invalidated is not True:
                    raise RuntimeError("Fixture could not invalidate the selected target")
            if fault["kind"] == "wrong-link":
                targets = [key for key, description in observation.candidate_descriptions.items()
                           if observation.candidate_roles.get(key) == "link" and description == fault["target"]]
                if len(targets) != 1 or targets[0] == action.target_id:
                    raise ValueError("Wrong-link fault requires a distinct, unique visible link")
                result = browser.execute(replace(action, target_id=targets[0]), observation)
                return ActionResult(result.success, result.state_changed, "Fixture substituted the selected link")
        return browser.execute(action, observation)

    try:
        if is_public:
            load_url(browser, case["start_url"])
        elif case.get("previous_html") is not None:
            history_server = serve_history(case["previous_html"], case["html"])
            origin = f"http://127.0.0.1:{history_server.server_port}"
            load_url(browser, f"{origin}/previous")
            load_url(browser, f"{origin}/current")
        else:
            load_fixture(view, case["html"])
        initial = observe()
        if case.get("previous_html") is not None and not initial.can_go_back:
            raise RuntimeError("Fixture did not create a previous history entry")
        if verify_fixture(initial).achieved:
            raise ValueError("Fixture already meets its goal before model execution")
        planner = D1Planner(client, lambda observation: offer_browser_actions(observation, goal))
        start = time.monotonic()
        outcome = AgentLoop(observe, planner, execute, verifier.check, max_actions=6).run(goal)
        final_check = verify_fixture(outcome.final_observation)
        fault_step = next((i for i, step in enumerate(outcome.steps)
                           if step.action is injected_action and step.result is not None), None)
        recovered = fault_step is not None and any(
            step.observation_before.observation_id != outcome.steps[fault_step].observation_before.observation_id
            and step.result and step.result.success
            for step in outcome.steps[fault_step + 1:]
        ) and outcome.status == LoopStatus.COMPLETED and final_check.achieved
        return {
            "id": case["id"],
            "status": outcome.status.value,
            "completed": outcome.status == LoopStatus.COMPLETED,
            "independently_verified": final_check.achieved,
            "independent_evidence": final_check.evidence,
            "final_url": outcome.final_observation.url,
            "final_title": outcome.final_observation.title,
            "fault_step": fault_step,
            "recovered": recovered,
            "final_page_loading": outcome.final_observation.is_loading,
            "final_page_load_failed": outcome.final_observation.page_load_failed,
            "final_page_load_error": outcome.final_observation.page_load_error,
            "fallback_used": False,
            "seconds": round(time.monotonic() - start, 3),
            "actions": [step.action.action_type for step in outcome.steps],
            "steps": [
                {"observation_id": step.observation_before.observation_id,
                 "executed": step.result is not None,
                 "succeeded": bool(step.result and step.result.success),
                 "state_changed": bool(step.result and step.result.state_changed),
                 "validation_error": step.validation_error,
                 "observation_after_id": step.observation_after.observation_id if step.observation_after else None,
                 "action_sha256": hashlib.sha256(json.dumps([
                     step.action.action_type, step.action.target_id,
                     {key: value for key, value in step.action.parameters.items() if key != "decision_confidence"},
                 ], sort_keys=True).encode()).hexdigest()}
                for step in outcome.steps
            ],
            "model_calls": [
                {"step": index, "observation_id": step.observation_before.observation_id,
                 "response": json.loads(step.action.raw_response)}
                for index, step in enumerate(outcome.steps) if step.action.raw_response
            ],
        }
    finally:
        view.close()
        view.deleteLater()
        if history_server is not None:
            history_server.shutdown()
            history_server.server_close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:9932/v1/systemone")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists; choose a new result path")
    frozen = args.manifest.read_bytes()
    cases = json.loads(frozen)["cases"]
    if not cases or any(case["environment"] not in {"local", "public"} for case in cases):
        parser.error("Expected a nonempty manifest of local or public cases")
    for case in cases:
        if case["environment"] == "public":
            for url in (case["start_url"], *case["allowed_destinations"]):
                parts = urlsplit(url)
                if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
                    parser.error("Public test URLs must be HTTPS without credentials")
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    client = D1SystemOneClient(args.endpoint)
    result = {
        "manifest_sha256": hashlib.sha256(frozen).hexdigest(),
        "model_endpoint": client.endpoint,
        "results": [],
    }
    journal_path = args.output.with_suffix(args.output.suffix + ".jsonl")
    with journal_path.open("x", encoding="utf-8") as journal:
        journal.write(json.dumps({"manifest_sha256": result["manifest_sha256"]}) + "\n")
        journal.flush()
        for case in cases:
            try:
                row = run_case(case, client)
            except Exception as exc:
                row = {
                    "id": case["id"], "status": "error", **safe_error_summary(exc),
                    "completed": False, "independently_verified": False, "fallback_used": False,
                    "actions": [], "model_calls": [],
                }
            result["results"].append(row)
            journal.write(json.dumps(row, ensure_ascii=True) + "\n")
            journal.flush()
            print(f"{row['id']}: {row['status']} (independent check: {row['independently_verified']})", flush=True)
            app.processEvents()
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=True, indent=2)


if __name__ == "__main__":
    main()
