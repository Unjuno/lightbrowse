"""Run frozen local or read-only public browser tasks with D1 and independent verification."""

import argparse
from dataclasses import replace
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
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
from lightbrowse.agent_loop import Action, ActionResult, AgentLoop, GoalCheck, LoopStatus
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
    named_open_target,
    normalized_target_terms,
)
from lightbrowse.qt_browser import QtBrowser, create_off_the_record_profile
try:
    from .evaluation_provenance import (
        environment_provenance,
        local_model_provenance,
        source_provenance,
    )
    from .model_decision_attestation import EvaluationAttestor, canonical_json
except ImportError:  # Direct `python scripts/run_local_browser_evaluation.py` execution.
    from evaluation_provenance import (
        environment_provenance,
        local_model_provenance,
        source_provenance,
    )
    from model_decision_attestation import EvaluationAttestor, canonical_json

from lightbrowse.model_assets import resolve_d1_model_assets, verify_model_artifact
try:
    from .model_trace import response_and_calls
except ImportError:  # Direct `python scripts/run_local_browser_evaluation.py` execution.
    from model_trace import response_and_calls
try:
    from .validate_browser_holdout_manifest import validate as validate_manifest
except ImportError:  # Direct `python scripts/run_local_browser_evaluation.py` execution.
    from validate_browser_holdout_manifest import validate as validate_manifest

D1_2B_ARTIFACTS = {
    "d1-Omni-2B-Q8_0.gguf": (1_846_241_184, "aedf1a7c341b4281979423dbc39e9c3d3ad1da8834156c8e75af5399ca3b0861"),
    "mmproj-d1-Omni-2B-Q8_0.gguf": (326_104_096, "31778160ac0ec70f9b59f296aa1c8e70cbd1eb7e3a3ff873d695aaa4c7b8d674"),
}

TEXT_EVALUATION_CONTEXT = (
    "The evaluator has directly submitted this explicit text instruction as a browser task; "
    "it is not a microphone transcript and the voice-intent gate is not part of this evaluation. "
    "Treat the goal as an explicit user request and choose the next concrete offered browser action. "
    "When a relevant visible link or control can advance the goal, choose it instead of asking the user "
    "to select a step; ask only when the target or requested outcome is genuinely ambiguous or unavailable. "
    "Use the independent page-state contract to determine completion."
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


def public_loading_state_allows_verified_goal(case, observation, contract_achieved):
    """Allow independently verified goals on live pages with long-running loads."""
    if (not isinstance(case, dict) or not contract_achieved
            or not observation.is_loading or observation.page_load_failed):
        return False
    try:
        return is_approved_public_final_url(
            observation.url, declared_public_final_urls(case),
        )
    except ValueError:
        return False


def evaluation_needs_form_values(goal, case):
    """Observe field values for ordinary form goals and frozen public draft tasks."""
    policy = case.get("allowed_form_entry") if isinstance(case, dict) else None
    contract_checks = case.get("checks", []) if isinstance(case, dict) else []
    has_form_contract = any(
        isinstance(check, dict) and check.get("field") == "form_value"
        for check in contract_checks
    )
    return (
        needs_form_values(goal)
        or isinstance(policy, dict)
        or bool(case.get("allowed_search_query"))
        or has_form_contract
    )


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


def _matches_frozen_youtube_search(query, target_id, observation, allowed_search_query):
    """Permit submission only for the exact current, declared YouTube query."""
    if not isinstance(allowed_search_query, str) or not allowed_search_query.strip():
        return False
    current = urlsplit(observation.url)
    target = target_id or observation.focused_candidate
    expected = " ".join(allowed_search_query.split()).casefold()
    description = observation.candidate_descriptions.get(target or "", "").casefold()
    entered = observation.form_values.get(target or "", "")
    return bool(
        current.scheme == "https" and current.hostname == "www.youtube.com"
        and current.path in {"/", "/results"}
        and target in observation.candidates
        and target == observation.focused_candidate
        and observation.candidate_roles.get(target) in {"textbox", "searchbox"}
        and observation.candidate_visible.get(target) is not False
        and ("search" in description or "検索" in description)
        and isinstance(query, str)
        and " ".join(query.split()).casefold() == expected
        and isinstance(entered, str)
        and " ".join(entered.split()).casefold() == expected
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


def wrong_link_fault_by_path(action, observation, target_path):
    """Select a uniquely declared wrong destination using same-origin link paths."""
    if action.action_type != "click" or not action.target_id:
        raise ValueError("Wrong-link fault requires a click action with a current DOM target")
    if action.observation_id != observation.observation_id:
        raise ValueError("Wrong-link fault requires an action from the current observation")
    targets = [candidate_id for candidate_id, path in observation.candidate_link_paths.items()
               if path == target_path and observation.candidate_roles.get(candidate_id) == "link"]
    if len(targets) != 1:
        raise ValueError("Injected wrong destination must be a unique visible link")
    return replace(action, target_id=targets[0])


def is_allowed_public_action(
    action, observation, allowed_destinations, *, link_url=None, goal=None,
    allowed_form_entry=None, allowed_search_query=None,
):
    """Allow bounded public navigation, read-only browsing, and frozen draft entry."""
    if action.action_type == "navigate":
        mode = action.parameters.get("mode", "url")
        destination = action.parameters.get("destination")
        if mode == "search":
            search_site = action.parameters.get("search_site")
            if allowed_search_query is not None:
                requested = " ".join(str(allowed_search_query).split()).casefold()
                selected = " ".join(str(destination).split()).casefold()
                if not requested or selected != requested:
                    return False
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
        if isinstance(allowed_form_entry, dict):
            expected_host = allowed_form_entry.get("host")
            expected_path = allowed_form_entry.get("path")
            expected_description = allowed_form_entry.get("target_description_contains", "").casefold()
            expected_text = allowed_form_entry.get("text")
            expected_role = allowed_form_entry.get("role")
            actual_role = observation.candidate_roles.get(action.target_id)
            editable_targets = {
                candidate_id for candidate_id, candidate_role in observation.candidate_roles.items()
                if candidate_role in {"textbox", "textarea"}
            }
            exact_target_description = bool(expected_description and expected_description in description)
            explicit_wikipedia_draft = bool(
                isinstance(goal, str)
                and "wikipedia" in goal.casefold()
                and "source editor" in goal.casefold()
                and "do not submit" in goal.casefold()
                and len(editable_targets) == 1
                and action.target_id in editable_targets
            )
            role_matches = actual_role == expected_role or (
                expected_role in {"textbox", "textarea"} and actual_role in {"textbox", "textarea"}
            )
            return bool(
                current.scheme == "https"
                and current.hostname == expected_host
                and current.path == expected_path
                and action.target_id in observation.candidates
                and role_matches
                and (exact_target_description or explicit_wikipedia_draft)
                and isinstance(text, str) and text == expected_text
                and isinstance(goal, str) and text in goal
                and action.parameters.get("replace") is True
            )
        named_target = named_open_target(goal) if isinstance(goal, str) else None
        if (
            current.scheme == "https"
            and action.target_id in observation.candidates
            and observation.candidate_roles.get(action.target_id) == "searchbox"
            and observation.candidate_search_same_origin.get(action.target_id) is not False
            and ("search" in description or "検索" in description)
            and isinstance(text, str)
            and named_target is not None
            and text.strip().casefold() == named_target.strip().casefold()
            and text.strip().casefold() in goal.casefold()
            and action.parameters.get("replace") is True
        ):
            # Public named-page tests may search only with the exact name already
            # present in the frozen goal, in a live page searchbox. This permits
            # discovery while keeping arbitrary form submission outside the test.
            return True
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
        named_target = named_open_target(goal) if isinstance(goal, str) else None
        if action.parameters.get("key") == "CTRL+A":
            form_policy = allowed_form_entry if isinstance(allowed_form_entry, dict) else {}
            editable_targets = {
                candidate_id for candidate_id, role in observation.candidate_roles.items()
                if role in {"textbox", "textarea", "contenteditable"}
            }
            text = form_policy.get("text")
            return bool(
                current.scheme == "https"
                and current.hostname == form_policy.get("host") == "en.wikipedia.org"
                and current.path == form_policy.get("path") == "/w/index.php"
                and parse_qs(current.query).get("action") == ["edit"]
                and "Wikipedia" in str(goal)
                and "Do not submit" in str(goal)
                and isinstance(text, str) and text and text in str(goal)
                and action.target_id is not None
                and action.target_id == target_id
                and action.target_id in editable_targets
                and len(editable_targets) == 1
            )
        if action.target_id is not None and action.target_id != target_id:
            return False
        if (
            action.parameters.get("key") == "ENTER"
            and _matches_frozen_youtube_search(
                observation.form_values.get(target_id or ""), target_id,
                observation, allowed_search_query,
            )
        ):
            return True
        if (
            action.parameters.get("key") == "ENTER"
            and current.scheme == "https"
            and target_id in observation.candidates
            and observation.candidate_roles.get(target_id) == "searchbox"
            and observation.candidate_search_same_origin.get(target_id) is not False
            and ("search" in description or "検索" in description)
            and named_target is not None
            and observation.form_values.get(target_id, "").strip().casefold()
            == named_target.strip().casefold()
        ):
            return True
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
        if _matches_frozen_youtube_search(query, target_id, observation, allowed_search_query):
            return True
        expected_query = explicit_search_query(goal or "") if isinstance(goal, str) else None
        named_target = named_open_target(goal) if isinstance(goal, str) else None
        if (
            current.scheme == "https"
            and target_id in observation.candidates
            and observation.candidate_roles.get(target_id) == "searchbox"
            and ("search" in description or "検索" in description)
            and named_target is not None
            and isinstance(query, str)
            and query.strip().casefold() == named_target.strip().casefold()
            and observation.form_values.get(target_id, "").strip().casefold()
            == named_target.strip().casefold()
            and observation.focused_candidate == target_id
        ):
            return True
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
        target_description = observation.candidate_descriptions.get(target_id or "", "").casefold()
        form_policy = allowed_form_entry if isinstance(allowed_form_entry, dict) else {}
        editable_targets = {
            candidate_id for candidate_id, role in observation.candidate_roles.items()
            if role in {"textbox", "textarea", "contenteditable"}
        }
        wikipedia_intro_button = bool(
            target_id in observation.candidates
            and observation.candidate_roles.get(target_id) == "button"
            and observation.candidate_occluded.get(target_id) is not True
            and target_description in {"button start editing", "button 編集の開始"}
            and current.scheme == "https"
            and current.hostname == "en.wikipedia.org"
            and current.path == "/w/index.php"
            and parse_qs(current.query).get("action") == ["edit"]
            and form_policy.get("host") == "en.wikipedia.org"
            and form_policy.get("path") == "/w/index.php"
            and form_policy.get("role") in {"textbox", "textarea"}
            and isinstance(form_policy.get("text"), str)
            and bool(form_policy.get("text"))
            and form_policy["text"] in str(goal)
            and "wikipedia" in str(goal).casefold()
            and "source editor" in str(goal).casefold()
            and "do not submit" in str(goal).casefold()
            and len(editable_targets) == 1
        )
        if wikipedia_intro_button:
            # Permit only the exact, non-submitting onboarding control for a
            # frozen unsent-draft task. Save/publish controls stay forbidden.
            return True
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


def is_allowed_local_fixture_navigation(action, origin, routes):
    """Permit only exact, declared same-server paths in a local route fixture."""
    if action.action_type != "navigate" or action.parameters.get("mode", "url") != "url":
        return False
    destination = action.parameters.get("destination")
    if not isinstance(destination, str):
        return False
    try:
        target = urlsplit(destination)
        fixture = urlsplit(origin)
    except ValueError:
        return False
    return bool(
        target.scheme == "http"
        and target.scheme == fixture.scheme
        and target.netloc == fixture.netloc
        and target.username is None and target.password is None
        and not target.query and not target.fragment
        and target.path in routes
    )


def usable_partial_public_page(observation, requested_url):
    """Whether a timed-out public navigation left a safe, actionable page state."""
    try:
        requested = urlsplit(requested_url)
        actual = urlsplit(observation.url)
    except (TypeError, ValueError):
        return False
    if (
        requested.scheme != "https"
        or not requested.hostname
        or actual.scheme != "https"
        or actual.hostname != requested.hostname
        or observation.page_load_error
        or not observation.title.strip()
        or not observation.screenshot
    ):
        return False
    actionable_roles = {
        "link", "button", "textbox", "searchbox", "combobox", "checkbox", "radio", "select",
    }
    return any(
        observation.candidate_roles.get(candidate_id) in actionable_roles
        and observation.candidate_visible.get(candidate_id) is True
        for candidate_id in observation.candidates
    )


def load_url(browser, url, *, allow_usable_partial=False):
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
        if allow_usable_partial:
            partial_observation = browser.observe(mark_visual_grid=True)
            if usable_partial_public_page(partial_observation, url):
                return partial_observation
        raise RuntimeError("Could not load evaluation starting page")


def _wait_before_public_retry(milliseconds=500):
    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    loop.exec()


def load_public_start_page(browser, url, *, max_attempts=3):
    """Retry only transient starting-page failures, before any model action."""
    for attempt in range(1, max_attempts + 1):
        try:
            observation = load_url(browser, url, allow_usable_partial=True)
            return observation, attempt
        except RuntimeError as exc:
            if str(exc) != "Could not load evaluation starting page":
                raise
            if attempt < max_attempts:
                _wait_before_public_retry()
    raise RuntimeError(
        f"Could not load evaluation starting page after {max_attempts} attempts"
    )


def initialize_public_scroll_position(browser, position):
    """Apply and verify a frozen public-page starting viewport before D1 observes it."""
    if position not in {"top", "bottom"}:
        raise ValueError("Initial public scroll position must be top or bottom")
    target = (
        "0" if position == "top"
        else "Math.max(0, document.documentElement.scrollHeight - window.innerHeight)"
    )
    browser._run_js(
        f"(() => {{ window.scrollTo(0, {target}); return true; }})()", 3000,
    )
    _wait_before_public_retry(100)
    condition = (
        "window.scrollY <= 2" if position == "top"
        else "document.documentElement.scrollHeight - window.innerHeight - window.scrollY <= 2"
    )
    verified = browser._run_js(f"(() => {condition})()", 3000)
    if verified is not True:
        raise RuntimeError(f"Could not initialize the public page at the {position}")


def load_local_start_page(browser, url, *, max_attempts=3):
    """Retry transient local-fixture startup failures before model execution."""
    for attempt in range(1, max_attempts + 1):
        try:
            return load_url(browser, url), attempt
        except RuntimeError as exc:
            if str(exc) != "Could not load evaluation starting page":
                raise
            if attempt < max_attempts:
                _wait_before_public_retry()
    raise RuntimeError(
        f"Could not load evaluation starting page after {max_attempts} attempts"
    )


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


def action_digest(action):
    return hashlib.sha256(canonical_json([
        action.action_type,
        action.target_id,
        {key: value for key, value in action.parameters.items() if key != "decision_confidence"},
    ])).hexdigest()


def run_case(
    case, client, strategy="hierarchical", require_intent_approval=False,
    *, attestor=None, attestation_context=None,
):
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
    local_fixture_origin = None
    local_fixture_routes = {}
    pending_recovery_context = None
    fault_injection = None
    public_start_attempts = 0

    def observe():
        nonlocal pending_recovery_context
        observation = browser.observe(include_form_values=evaluation_needs_form_values(goal, case),
                                      include_search_values=bool(named_open_target(goal)), mark_visual_grid=True,
                                      matched_link_terms=normalized_target_terms(named_open_target(goal)) if named_open_target(goal) else (),
                                      sample_playback=needs_playback_sample(goal))
        if pending_recovery_context:
            observation = replace(observation, recovery_context=pending_recovery_context)
            pending_recovery_context = None
        return observation

    def verify_fixture(observation):
        if is_public and observation.page_load_failed:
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
        if (is_public and observation.is_loading
                and not public_loading_state_allows_verified_goal(
                    case, observation, contract_check.achieved,
                )):
            return GoalCheck(False, "The public page did not finish loading successfully.")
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
                allowed_form_entry=case.get("allowed_form_entry"),
                allowed_search_query=case.get("allowed_search_query"),
            ):
                return browser.execute(action, observation)
            return ActionResult(False, False, "Public evaluation permits only search, HTTPS link navigation, and read-only browsing")
        if action.action_type == "navigate":
            if is_allowed_local_fixture_navigation(
                action, local_fixture_origin or "", local_fixture_routes,
            ):
                return browser.execute(action, observation)
            return ActionResult(False, False, "Navigation is outside the declared local fixture routes")
        if fault and fault.get("kind") != "wrong-link":
            if fault["kind"] == "failed-action":
                if action.action_type != fault["action"]:
                    return browser.execute(action, observation)
                return ActionResult(False, False, "Fixture injected a transient action failure")
            if fault["kind"] == "stale-target":
                if action.action_type != fault["action"]:
                    return browser.execute(action, observation)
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
        return browser.execute(action, observation)

    try:
        if is_public:
            _, public_start_attempts = load_public_start_page(browser, case["start_url"])
            initial_scroll_position = case.get("initial_scroll_position")
            if initial_scroll_position is not None:
                initialize_public_scroll_position(browser, initial_scroll_position)
        elif case.get("routes") is not None:
            local_fixture_routes = case["routes"]
            history_server = serve_routes(local_fixture_routes)
            origin = f"http://127.0.0.1:{history_server.server_port}"
            local_fixture_origin = origin
            start_path = case.get("start_path", "/start")
            if start_path not in case["routes"]:
                raise ValueError("Local route fixture start_path must name a declared route")
            _, local_start_attempts = load_local_start_page(browser, f"{origin}{start_path}")
        elif case.get("previous_html") is not None:
            history_server = serve_history(case["previous_html"], case["html"])
            origin = f"http://127.0.0.1:{history_server.server_port}"
            load_url(browser, f"{origin}/previous")
            load_url(browser, f"{origin}/current")
        else:
            load_fixture(view, case["html"])
        initial = observe()
        if fault and fault.get("mode") == "first-link":
            links = [candidate_id for candidate_id in initial.candidates
                     if initial.candidate_roles.get(candidate_id) == "link"]
            if len(links) < 2:
                raise ValueError("First-link recovery fault requires at least two visible links")
            if sum(1 for path in initial.candidate_link_paths.values()
                   if path == fault.get("target_path")) != 1:
                raise ValueError("Injected wrong destination must be a unique visible link")
        if case.get("previous_html") is not None and not initial.can_go_back:
            raise RuntimeError("Fixture did not create a previous history entry")
        if verify_fixture(initial).achieved:
            raise ValueError("Fixture already meets its goal before model execution")
        if fault and fault.get("mode") == "first-link":
            target_id = next((candidate_id for candidate_id, path in initial.candidate_link_paths.items()
                              if path == fault["target_path"]), None)
            injection = Action("click", initial.observation_id, target_id=target_id)
            injection = wrong_link_fault_by_path(injection, initial, fault["target_path"])
            injection_result = browser.execute(injection, initial)
            after_fault = browser.observe(include_form_values=needs_form_values(goal), mark_visual_grid=True,
                                          sample_playback=needs_playback_sample(goal))
            if (not injection_result.success or urlsplit(after_fault.url).path != fault["target_path"]
                    or verify_fixture(after_fault).achieved):
                raise RuntimeError("Harness could not establish the declared wrong-page recovery state")
            fault_injection = {
                "kind": "wrong-link",
                "source_observation_id": initial.observation_id,
                "source_url": initial.url,
                "target_path": fault["target_path"],
                "injected_action_sha256": action_digest(injection),
                "succeeded": True,
                "observation_after_id": after_fault.observation_id,
                "observation_after_url": after_fault.url,
                "observation_after_title": after_fault.title,
            }
            pending_recovery_context = (
                "The evaluator intentionally opened an unintended page. Preserve the original goal, "
                "inspect this fresh page, and choose a concrete recovery action from the visible links or browser history."
            )
        planner = D1Planner(
            client,
            lambda observation: offer_browser_actions(
                observation, goal, allow_finish=verify_fixture(observation).achieved
            ),
            strategy=strategy,
            decision_context=None if require_intent_approval else TEXT_EVALUATION_CONTEXT,
            require_intent_approval=require_intent_approval,
        )
        start = time.monotonic()
        outcome = AgentLoop(
            observe, planner, execute,
            lambda _goal, observation: verify_fixture(observation),
            # Match the application agent's bounded 12-action task budget so
            # release scores reflect the shipping interaction limit.
            max_actions=12,
        ).run(goal)
        final_check = verify_fixture(outcome.final_observation)
        fault_injection_sha256 = (hashlib.sha256(canonical_json(fault_injection)).hexdigest()
                                  if fault_injection else None)
        recovered = bool(fault_injection and any(
            step.result and step.result.success for step in outcome.steps
        ) and outcome.status == LoopStatus.COMPLETED and final_check.achieved)
        model_calls = []
        for index, step in enumerate(outcome.steps):
            if not step.action.raw_response:
                continue
            action_trace = json.loads(step.action.raw_response)
            action_response, actual_calls = response_and_calls(action_trace)
            call_record = {
                "step": index,
                "observation_id": step.observation_before.observation_id,
                "response": action_response,
                "calls": actual_calls,
                "action_sha256": action_digest(step.action),
                "fault_injected": False,
                "executed_action_sha256": action_digest(step.action),
            }
            if attestor is not None and attestation_context is not None:
                signed_payload = {
                    "schema": "lightbrowse.model-decision-envelope.v1",
                    **attestation_context,
                    "step": index,
                    "observation_id": step.observation_before.observation_id,
                    "action_sha256": call_record["action_sha256"],
                    "fault_injected": call_record["fault_injected"],
                    "executed_action_sha256": call_record["executed_action_sha256"],
                    "fault_injection_sha256": fault_injection_sha256,
                    "response_sha256": hashlib.sha256(canonical_json(action_response)).hexdigest(),
                    "calls_sha256": hashlib.sha256(canonical_json(actual_calls)).hexdigest(),
                }
                call_record["attestation"] = {
                    "payload": signed_payload,
                    "signature": attestor.sign(signed_payload),
                }
            model_calls.append(call_record)

        return {
            "id": case["id"],
            "status": outcome.status.value,
            "completed": outcome.status == LoopStatus.COMPLETED,
            "independently_verified": final_check.achieved,
            "independent_evidence": final_check.evidence,
            "final_url": outcome.final_observation.url,
            "final_title": outcome.final_observation.title,
            "fault_step": 0 if fault_injection and outcome.steps else None,
            "fault_injection": fault_injection,
            "recovered": recovered,
            "final_page_loading": outcome.final_observation.is_loading,
            "final_page_load_failed": outcome.final_observation.page_load_failed,
            "final_page_load_error": outcome.final_observation.page_load_error,
            "fallback_used": False,
            "public_start_attempts": public_start_attempts if is_public else None,
            "seconds": round(time.monotonic() - start, 3),
            "actions": [step.action.action_type for step in outcome.steps],
            "steps": [
                {"observation_id": step.observation_before.observation_id,
                 "observation_before_url": step.observation_before.url,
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
                 "action_sha256": action_digest(step.action),
                 "fault_injected": False,
                 "fault_kind": None,
                 "injected_wrong_target": None,
                 "model_selected_wrong_link": False,
                 "executed_action_sha256": action_digest(step.action)}
                for index, step in enumerate(outcome.steps)
            ],
            "model_calls": model_calls,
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
    intent_group = parser.add_mutually_exclusive_group()
    intent_group.add_argument(
        "--intent-gate", dest="intent_gate", action="store_true",
        help="Include microphone-origin intent classification in this run",
    )
    intent_group.add_argument(
        "--skip-intent-gate", dest="intent_gate", action="store_false",
        help=argparse.SUPPRESS,
    )
    parser.set_defaults(intent_gate=False)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists; choose a new result path")
    frozen = args.manifest.read_bytes()
    manifest = json.loads(frozen)
    manifest_errors = validate_manifest(manifest)
    if manifest_errors:
        parser.error("Evaluation manifest validation failed: " + "; ".join(manifest_errors))
    cases = manifest["cases"]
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
    model = local_model_provenance(client.endpoint)
    if not model or model.get("model_name") != "d1-Omni-2B-Q8_0.gguf":
        parser.error("Held-out release evaluation requires the D1 Omni 2B Q8_0 model reported by the local endpoint")
    repository_root = Path(__file__).resolve().parents[1]
    model_root = Path(os.environ.get("LIGHTBROWSE_MODELS_DIR", repository_root / ".models"))
    assets = resolve_d1_model_assets(model_root, "2b")
    for path in (assets.model, assets.projector):
        expected_size, expected_sha256 = D1_2B_ARTIFACTS[path.name]
        if not verify_model_artifact(path, expected_size=expected_size, expected_sha256=expected_sha256):
            parser.error(f"Pinned D1 Omni 2B artifact is missing or failed SHA-256 verification: {path.name}")
    attestor = EvaluationAttestor()
    manifest_sha256 = hashlib.sha256(frozen).hexdigest()
    source = source_provenance(repository_root)
    attestation_context = {
        "manifest_sha256": manifest_sha256,
        "source_revision": source.get("source_revision"),
        "model_name": model["model_name"],
        "model_sha256": D1_2B_ARTIFACTS[assets.model.name][1],
        "endpoint": client.endpoint,
    }
    result = {
        "manifest_sha256": manifest_sha256,
        "model_endpoint": client.endpoint,
        "model": model,
        "model_artifacts": {
            path.name: {"size": size, "sha256": digest}
            for path, (size, digest) in (
                (assets.model, D1_2B_ARTIFACTS[assets.model.name]),
                (assets.projector, D1_2B_ARTIFACTS[assets.projector.name]),
            )
        },
        "attestation_public_key": attestor.public_key,
        **environment_provenance(),
        **source,
        "decision_strategy": args.strategy,
        "intent_gate": args.intent_gate,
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
                    require_intent_approval=args.intent_gate,
                    attestor=attestor,
                    attestation_context=attestation_context,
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
