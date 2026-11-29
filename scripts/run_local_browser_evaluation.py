"""Run frozen local or read-only public browser tasks with D1 and independent verification."""

import argparse
from dataclasses import replace
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import time
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

try:
    from .d1_form_action_smoke import load_fixture
except ImportError:  # Direct `python scripts/run_local_browser_evaluation.py` execution.
    from d1_form_action_smoke import load_fixture
from lightbrowse.agent_loop import ActionResult, AgentLoop, GoalCheck, LoopStatus
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1Planner, D1SystemOneClient
from lightbrowse.evaluation_diagnostics import safe_error_summary
from lightbrowse.goal_contracts import ContractGoalVerifier, GoalCondition, GoalContract
from lightbrowse.live_goal_verifier import (
    SEARCH_HOSTS,
    explicit_search_query,
    explicit_url,
    matches_destination,
    needs_form_values,
    needs_playback_sample,
)
from lightbrowse.qt_browser import QtBrowser, create_off_the_record_profile
try:
    from .evaluation_provenance import (
        environment_provenance,
        local_model_provenance,
        source_provenance,
    )
except ImportError:  # Direct `python scripts/run_local_browser_evaluation.py` execution.
    from evaluation_provenance import (
        environment_provenance,
        local_model_provenance,
        source_provenance,
    )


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
        if normalized_actual in allowed:
            return True
        if (parts.hostname == "www.youtube.com" and parts.path == "/watch"
                and actual.scheme == parts.scheme and actual.netloc == parts.netloc and actual.path == parts.path):
            expected_video = parse_qs(parts.query).get("v", [])
            actual_video = parse_qs(actual.query).get("v", [])
            if (len(expected_video) == 1 and actual_video == expected_video) or (
                not expected_video and len(actual_video) == 1 and bool(actual_video[0])
            ):
                return True
    return False


def is_approved_public_final_url(actual_url, allowed_final_urls):
    """Match only a destination declared in the frozen task contract."""
    return matches_predeclared_final_url(actual_url, allowed_final_urls)


def declared_public_final_urls(case):
    """Read the explicit final-URL list, supporting manifests predating that field."""
    final_urls = case.get("allowed_final_urls")
    if final_urls is None:
        return case.get("allowed_destinations", [])
    return final_urls


def explicit_public_redirect_needs_confirmation(goal, actual_url, original_url, allowed_urls):
    """Stop a direct-URL task if its requested address landed elsewhere."""
    requested_url = explicit_url(goal)
    return bool(
        requested_url
        and matches_predeclared_final_url(requested_url, allowed_urls)
        and original_url
        and matches_destination(original_url, requested_url)
        and not matches_predeclared_final_url(actual_url, allowed_urls)
    )


def wrong_link_fault_action(action, observation, target_description):
    """Inject a uniquely declared wrong-link navigation, including a model-selected one."""
    if action.action_type != "click" or not action.target_id:
        raise ValueError("Wrong-link fault requires a click action with a current DOM target")
    if action.observation_id != observation.observation_id:
        raise ValueError("Wrong-link fault requires an action from the current observation")
    targets = [
        candidate_id
        for candidate_id, description in observation.candidate_descriptions.items()
        if observation.candidate_roles.get(candidate_id) == "link" and description == target_description
    ]
    if len(targets) != 1:
        raise ValueError("Wrong-link fault requires a distinct, unique visible link")
    target_id = targets[0]
    if action.target_id == target_id:
        return action
    return replace(action, target_id=target_id)


def is_allowed_public_action(action, observation, allowed_destinations, *, link_url=None, goal=None):
    """Allow bounded direct navigation and same-origin public redirect links."""
    if action.action_type == "navigate":
        mode = action.parameters.get("mode", "url")
        destination = action.parameters.get("destination")
        if mode == "search":
            search_site = action.parameters.get("search_site")
            return (isinstance(destination, str) and bool(destination.strip())
                    and (search_site is None or search_site in SEARCH_HOSTS))
        if mode == "url":
            return (isinstance(destination, str) and destination in allowed_destinations
                    and matches_predeclared_final_url(destination, allowed_destinations))
        return False
    if action.action_type == "type_text":
        current = urlsplit(observation.url)
        text = action.parameters.get("text")
        description = observation.candidate_descriptions.get(action.target_id or "", "").casefold()
        return bool(
            current.scheme == "https"
            and current.hostname == "www.youtube.com"
            and current.path in {"/", "/results"}
            and action.target_id in observation.candidates
            and observation.candidate_roles.get(action.target_id) in {"textbox", "searchbox"}
            and ("search" in description or "検索" in description)
            and isinstance(text, str) and 0 < len(text.strip()) <= 120
            and isinstance(goal, str) and text.strip().casefold() in goal.casefold()
        )
    if action.action_type == "press_key":
        current = urlsplit(observation.url)
        target_id = observation.focused_candidate
        description = observation.candidate_descriptions.get(target_id or "", "").casefold()
        return bool(
            action.parameters.get("key") == "ENTER"
            and current.scheme == "https" and current.hostname == "www.youtube.com"
            and current.path in {"/", "/results"}
            and target_id in observation.candidates
            and observation.candidate_roles.get(target_id) in {"textbox", "searchbox"}
            and ("search" in description or "検索" in description)
            and isinstance(goal, str) and needs_playback_sample(goal)
        )
    if action.action_type == "submit_search":
        current = urlsplit(observation.url)
        query = action.parameters.get("query")
        target_id = action.target_id
        description = observation.candidate_descriptions.get(target_id or "", "").casefold()
        expected_query = explicit_search_query(goal or "") if isinstance(goal, str) else None
        return bool(
            current.scheme == "https" and current.hostname == "www.youtube.com"
            and current.path in {"/", "/results"}
            and target_id in observation.candidates
            and observation.candidate_roles.get(target_id) in {"textbox", "searchbox"}
            and ("search" in description or "検索" in description)
            and isinstance(query, str) and expected_query
            and " ".join(query.split()).casefold() == " ".join(expected_query.split()).casefold()
            and isinstance(goal, str) and needs_playback_sample(goal)
        )
    if action.action_type == "click":
        target_id = action.target_id
        target = urlsplit(link_url or "")
        current = urlsplit(observation.url)
        try:
            same_origin = (
                target.scheme == current.scheme == "https"
                and target.hostname is not None
                and current.hostname is not None
                and target.hostname.casefold() == current.hostname.casefold()
                and (target.port or 443) == (current.port or 443)
            )
        except ValueError:
            same_origin = False
        if (target_id in observation.candidates
                and observation.candidate_roles.get(target_id) == "button"
                and current.scheme == "https" and current.hostname == "www.youtube.com"
                and current.path in {"/", "/results"}):
            description = observation.candidate_descriptions.get(target_id, "").casefold()
            if description in {"button search", "button 検索"}:
                return True
        return bool(
            target_id in observation.candidates
            and observation.candidate_roles.get(target_id) == "link"
            and target.scheme == "https"
            and target.hostname
            and not target.username
            and not target.password
            and (same_origin or any(
                matches_predeclared_final_url(link_url, (destination,))
                for destination in allowed_destinations
            ))
        )
    if action.action_type == "media":
        if action.target_id not in observation.candidates or observation.candidate_roles.get(action.target_id) not in {"video", "audio"}:
            return False
        command = action.parameters.get("command")
        if command in {"play", "pause", "seek_back_10", "seek_forward_10", "mute"}:
            return True
        if command == "set_volume":
            volume = action.parameters.get("volume")
            return isinstance(volume, (int, float)) and not isinstance(volume, bool) and 0 <= volume <= 1
        return False
    if action.action_type in {"scroll", "wait", "reload", "stop_loading"}:
        return True
    if action.action_type == "browser_back":
        return observation.can_go_back
    if action.action_type == "browser_forward":
        return observation.can_go_forward
    return False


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


def serve_routes(routes):
    pages = {path: html.encode("utf-8") for path, html in routes.items()}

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


def serve_history(previous_html, current_html):
    return serve_routes({"/previous": previous_html, "/current": current_html})


def run_case(case, client, strategy="hierarchical", require_intent_approval=True):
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
            allowed_final_urls = declared_public_final_urls(case)
            if not is_approved_public_final_url(
                observation.url, allowed_final_urls,
            ):
                redirected = explicit_public_redirect_needs_confirmation(
                    goal, observation.url, observation.original_history_url,
                    case["allowed_destinations"],
                )
                evidence = "Final URL did not match a predeclared destination."
                if redirected:
                    evidence = "The requested address redirected elsewhere; confirm the page shown."
                return GoalCheck(False, evidence, requires_user=redirected)
            # Verify the actual URL shown by the browser. Rewriting a declared
            # canonical redirect back to the requested URL can falsely reject
            # an explicitly allowed final destination and hides what was
            # actually presented to the user.
            contract_observation = observation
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
            link_url = None
            if action.action_type == "click" and action.target_id:
                encoded_target = json.dumps(action.target_id)
                link_url = browser._run_target_js(
                    f"(() => {{ const e=findTarget({encoded_target})?.element; "
                    "return e instanceof HTMLAnchorElement ? e.href : null; })()",
                    3000,
                )
            if is_allowed_public_action(
                action, observation, case["allowed_destinations"], link_url=link_url, goal=goal,
            ):
                return browser.execute(action, observation)
            return ActionResult(False, False, "Public evaluation permits only search, HTTPS link navigation, and read-only browsing")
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
                injected_wrong_link = wrong_link_fault_action(action, observation, fault["target"])
                result = browser.execute(injected_wrong_link, observation)
                return ActionResult(result.success, result.state_changed, "Fixture substituted the selected link")
        return browser.execute(action, observation)

    try:
        if is_public:
            load_url(browser, case["start_url"])
        elif case.get("routes") is not None:
            history_server = serve_routes(case["routes"])
            origin = f"http://127.0.0.1:{history_server.server_port}"
            start_path = case.get("start_path", "/start")
            if start_path not in case["routes"]:
                raise ValueError("Local route fixture start_path must name a declared route")
            load_url(browser, f"{origin}{start_path}")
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
        planner = D1Planner(
            client,
            lambda observation: offer_browser_actions(observation, goal),
            strategy=strategy,
            require_intent_approval=require_intent_approval,
        )
        start = time.monotonic()
        outcome = AgentLoop(
            observe, planner, execute,
            lambda _goal, observation: verify_fixture(observation),
            max_actions=6,
        ).run(goal)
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
                 "action_type": step.action.action_type,
                 "target_id": step.action.target_id,
                 "target_description": (
                     step.observation_before.candidate_descriptions.get(step.action.target_id or "", "")[:180]
                     if step.action.target_id else None
                 ),
                 "selected_option": (
                     str(step.action.parameters.get("option", ""))[:160]
                     if step.action.action_type == "select_option" else None
                 ),
                 "available_options": (
                     list(step.observation_before.candidate_options.get(step.action.target_id or "", ()))[:30]
                     if step.action.action_type == "select_option" and step.action.target_id else None
                 ),
                 "key": (
                     step.action.parameters.get("key")
                     if step.action.action_type == "press_key" else None
                 ),
                 "public_target": (
                     step.observation_before.candidate_descriptions.get(step.action.target_id or "", "")[:180]
                     if is_public and step.action.target_id else None
                 ),
                 "public_candidates": (
                     [
                         {"id": candidate_id, "role": step.observation_before.candidate_roles.get(candidate_id),
                          "description": step.observation_before.candidate_descriptions.get(candidate_id, "")[:180]}
                         for candidate_id in step.observation_before.candidates
                     ] if is_public else None
                 ),
                 "executed": step.result is not None,
                 "succeeded": bool(step.result and step.result.success),
                 "state_changed": bool(step.result and step.result.state_changed),
                 "validation_error": step.validation_error,
                 "action_result_message": (
                     step.result.message[:240] if step.result and not step.result.success else None
                 ),
                 "observation_after_id": step.observation_after.observation_id if step.observation_after else None,
                 "observation_after_url": step.observation_after.url if step.observation_after else None,
                 "observation_after_title": step.observation_after.title if step.observation_after else None,
                 "observation_after_loading": step.observation_after.is_loading if step.observation_after else None,
                 "goal_check_after": ({"achieved": step.goal_check_after.achieved,
                                       "evidence": step.goal_check_after.evidence}
                                      if step.goal_check_after else None),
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
    parser.add_argument("--strategy", choices=("hierarchical", "flat"), default="hierarchical")
    parser.add_argument(
        "--skip-intent-gate", action="store_true",
        help="Diagnostic only: skip the production D1 browser-request gate",
    )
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
        "model": local_model_provenance(client.endpoint),
        **environment_provenance(),
        **source_provenance(Path(__file__).resolve().parents[1]),
        "decision_strategy": args.strategy,
        "intent_gate": not args.skip_intent_gate,
        "results": [],
    }
    journal_path = args.output.with_suffix(args.output.suffix + ".jsonl")
    with journal_path.open("x", encoding="utf-8") as journal:
        journal.write(json.dumps({"manifest_sha256": result["manifest_sha256"]}) + "\n")
        journal.flush()
        for case in cases:
            try:
                row = run_case(
                    case, client, strategy=args.strategy,
                    require_intent_approval=not args.skip_intent_gate,
                )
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
