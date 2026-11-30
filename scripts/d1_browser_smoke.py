"""Manual local integration smoke: D1 selects a target from a real Qt screenshot/DOM."""

from __future__ import annotations

import json
import hashlib
import os
import sys
import time
from dataclasses import replace
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

from lightbrowse.agent_loop import Action, ActionResult, AgentLoop, LoopStatus, Observation
from lightbrowse.app import AUTO_MICROPHONE_DECISION_CONTEXT
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1Planner, D1SystemOneClient
from lightbrowse.live_goal_verifier import LiveGoalVerifier
from lightbrowse.qt_browser import QtBrowser, create_off_the_record_profile
from lightbrowse.translation import LocalJapaneseToEnglish, translate_goal_for_d1


def _redact_fixture_evidence(evidence: dict) -> dict:
    safe = dict(evidence)
    title = safe.get("title")
    if isinstance(title, str):
        parsed_title = urlsplit(title)
        if parsed_title.scheme.casefold() in {"http", "https"} and parsed_title.netloc:
            safe["title"] = "<URL-derived page title redacted>"
    return safe


def _public_search_query_verified(
    *, enabled: bool, allow_site_specific_search: bool, first_step, requested_query: str,
) -> bool:
    if not enabled or first_step is None or first_step.result is None or not first_step.result.success:
        return False
    action = first_step.action
    observation = first_step.observation_after
    if action.action_type != "navigate" or action.parameters.get("mode") != "search":
        return False
    if action.parameters.get("search_site") is not None and not allow_site_specific_search:
        return False
    try:
        page_url = urlsplit(observation.url)
    except ValueError:
        return False
    query = action.parameters.get("destination", "")
    page_queries = [
        value
        for key, values in parse_qs(page_url.query).items()
        if key.casefold() in {"q", "query", "search", "search_query", "k"}
        for value in values
    ]
    if not (
        page_url.hostname in {"html.duckduckgo.com", "www.google.com", "www.youtube.com"}
        and any(value == query == requested_query for value in page_queries)
        and not observation.page_load_failed
        and not observation.is_loading
        and bool(observation.title)
        and any(role == "link" for role in observation.candidate_roles.values())
    ):
        return False
    return not any(
        marker in observation.dom_summary.casefold()
        for marker in (
            "unfortunately, bots use duckduckgo too",
            "detected unusual traffic",
            "our systems have detected unusual traffic",
        )
    )


def main() -> int:
    goal = os.environ.get("LIGHTBROWSE_SMOKE_GOAL", "Pythonの公式サイトからダウンロードページを開いてください。")
    goal_sha256 = hashlib.sha256(goal.encode("utf-8")).hexdigest()
    app = QApplication([])
    view = QWebEngineView()
    view.resize(1000, 700)
    view.setWindowTitle("Lightbrowse D1 synthetic audio fixture")
    profile = create_off_the_record_profile(view)
    browser = QtBrowser(view, profile)
    view.show()
    view.raise_()
    view.activateWindow()
    community_link = "" if os.environ.get("LIGHTBROWSE_SMOKE_SINGLE_LINK") == "1" else (
        '<a id="community" href="#community">Community</a>'
    )
    page = """<!doctype html><title>Python.org</title>
      <main><h1>Welcome to Python.org</h1>
      <nav><a id="downloads" href="#downloads">Downloads</a>
      <!-- COMMUNITY_LINK --><!-- DISTRACTORS --></nav>
      <section id="content">Python programming language</section>
      </main><script>
      document.querySelector('#downloads').addEventListener('click', e => {
        e.preventDefault(); location.hash='downloads';
        document.querySelector('#content').textContent='Python Downloads';
        document.title='Download Python';
      });
      document.querySelector('#community')?.addEventListener('click', e => {
        e.preventDefault(); location.hash='community';
        document.querySelector('#content').textContent='Python Community';
        document.title='Python Community';
      });
      </script>"""
    page = page.replace("<!-- COMMUNITY_LINK -->", community_link)
    distractors = ""
    if os.environ.get("LIGHTBROWSE_SMOKE_SIMILAR_LINKS") == "1":
        distractors = (
            '<a href="#download-help">Download help</a> '
            '<a href="#download-statistics">Download statistics</a> '
            '<a href="#community-downloads">Community downloads</a>'
        )
    page = page.replace("<!-- DISTRACTORS -->", distractors)
    loaded = QEventLoop()
    view.loadFinished.connect(lambda _ok: loaded.quit())
    smoke_url = os.environ.get("LIGHTBROWSE_SMOKE_URL")
    if smoke_url:
        # Diagnostic mode can inspect a real public page without executing D1's choice.
        from PySide6.QtCore import QUrl
        view.load(QUrl(smoke_url))
    else:
        # Match the app's default origin without loading the public site by default.
        view.setHtml(page, baseUrl=__import__("PySide6.QtCore", fromlist=["QUrl"]).QUrl("https://www.python.org/"))
    QTimer.singleShot(8000, loaded.quit)
    loaded.exec()

    def observe():
        return browser.observe(mark_visual_grid=os.environ.get("LIGHTBROWSE_SMOKE_MARK_GRID") == "1")

    observation = observe()
    omitted_inputs = []
    if os.environ.get("LIGHTBROWSE_SMOKE_OMIT_IMAGE") == "1":
        observation = replace(observation, screenshot=None)
        omitted_inputs.append("screenshot")
    if os.environ.get("LIGHTBROWSE_SMOKE_OMIT_PAGE_PROSE") == "1":
        marker = "Visible actionable elements ("
        _, found, actionable = observation.dom_summary.partition(marker)
        observation = replace(
            observation,
            dom_summary=marker + actionable if found else "",
        )
        omitted_inputs.append("page_prose")
    if os.environ.get("LIGHTBROWSE_SMOKE_SAVE_IMAGE") == "1":
        image_path = Path(".models") / "d1_browser_smoke.png"
        image_path.parent.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(observation.screenshot or b"")
    translator = LocalJapaneseToEnglish(Path(__file__).resolve().parents[1] / ".models" / "opus-mt-ja-en-ct2")
    translator.ensure_loaded()
    automatic_microphone = os.environ.get("LIGHTBROWSE_SMOKE_AUTO_MICROPHONE") == "1"
    planner = D1Planner(
        D1SystemOneClient(
            os.environ.get("LIGHTBROWSE_D1_ENDPOINT", "http://127.0.0.1:9932/v1/systemone"),
            timeout=float(os.environ.get("LIGHTBROWSE_SMOKE_D1_TIMEOUT_SECONDS", "120")),
        ),
        lambda obs: offer_browser_actions(obs, goal),
        translate_goal=lambda text: (
            os.environ.get("LIGHTBROWSE_SMOKE_TRANSLATED_GOAL")
            or translate_goal_for_d1(text, translator)
        ),
        decision_context=(
            AUTO_MICROPHONE_DECISION_CONTEXT
            if automatic_microphone
            else None
        ),
        require_intent_approval=automatic_microphone,
        strategy=os.environ.get("LIGHTBROWSE_D1_STRATEGY", "hierarchical"),
    )
    strategy = os.environ.get("LIGHTBROWSE_D1_STRATEGY", "hierarchical")
    model_label = os.environ.get(
        "LIGHTBROWSE_D1_MODEL_LABEL", "local endpoint (model identity not verified)"
    )
    offered = offer_browser_actions(observation, goal)
    expected_behavior = os.environ.get("LIGHTBROWSE_SMOKE_EXPECT", "click")
    diagnose_only = os.environ.get("LIGHTBROWSE_SMOKE_DIAGNOSE_ONLY") == "1"
    execute_search = os.environ.get("LIGHTBROWSE_SMOKE_EXECUTE_YOUTUBE_SEARCH") == "1"
    execute_public_search = os.environ.get("LIGHTBROWSE_SMOKE_EXECUTE_PUBLIC_SEARCH") == "1"
    execute_public_media_goal = os.environ.get("LIGHTBROWSE_SMOKE_EXECUTE_PUBLIC_MEDIA_GOAL") == "1"
    if (execute_search or execute_public_search) and execute_public_media_goal:
        raise ValueError("choose either a one-step public-search or a full public-media smoke mode")
    if (execute_search or execute_public_search or execute_public_media_goal) and expected_behavior != "navigate":
        raise ValueError("public-search execution is limited to the navigate evaluation case")
    if execute_search and execute_public_search:
        raise ValueError("choose only one public search smoke mode")
    allow_public_search = execute_public_search or execute_public_media_goal
    if (expected_behavior in {"ask_user", "navigate"} and not (execute_search or allow_public_search)) or diagnose_only:
        # Speech classification probes never execute a network action. This
        # also permits safe measurement of positive search intents.
        decision_started = time.perf_counter()
        action = planner.decide(goal, observation, ())
        decision_seconds = time.perf_counter() - decision_started
        decision_trace = json.loads(action.raw_response or "{}")
        route_response = decision_trace.get("route", {})
        action_response = decision_trace.get("action", {})
        answer = (
            action_response.get("answers", {}).get("next_action")
            or route_response.get("answers", {}).get("next_action", {})
        )
        print(json.dumps({
            "decision_model": f"{model_label} via llama.cpp /v1/systemone",
            "decision_strategy": strategy,
            "decision_seconds": round(decision_seconds, 3),
            "goal_characters": len(goal),
            "goal_sha256": goal_sha256,
            "selected_action": action.action_type,
            "selected_target": action.target_id,
            "selected_target_description": observation.candidate_descriptions.get(action.target_id or ""),
            "offered_action_ids": list(offered),
            "visible_candidates": [
                {"id": key, "role": observation.candidate_roles.get(key), "description": value}
                for key, value in observation.candidate_descriptions.items()
            ],
            "intent_approval_probability": action.parameters.get("intent_approval_probability"),
            "route_choice": route_response.get("answers", {}).get("next_action", {}).get("choice"),
            "probabilities": answer.get("probabilities"),
            "decision_calls": decision_trace.get("calls", []),
            "confidence": action.parameters.get("decision_confidence"),
            "expected_behavior": expected_behavior,
            "omitted_inputs": omitted_inputs,
            "expectation_met": action.action_type == expected_behavior,
            "browser_action_executed": False,
        }, ensure_ascii=True, indent=2), flush=True)
        view.close()
        return 0 if action.action_type == expected_behavior else 1

    verifier = LiveGoalVerifier()
    loop = AgentLoop(
        observe,
        planner,
        lambda action, observation: _execute_fixture_action(
            browser,
            action,
            observation,
            allow_youtube_search=execute_search or execute_public_media_goal,
            allow_public_search=allow_public_search,
        ),
        verifier.check,
        # Media discovery may need a search, provider recovery, result selection,
        # and playback. Keep it bounded, but allow observing those later decisions.
        max_actions=10 if execute_public_media_goal else (1 if execute_public_search else 4),
    )
    loop_started = time.perf_counter()
    loop_result = loop.run(goal)
    loop_seconds = time.perf_counter() - loop_started
    first_action = loop_result.steps[0].action if loop_result.steps else None
    decision_trace = json.loads(first_action.raw_response) if first_action and first_action.raw_response else {}
    action_response = decision_trace.get("action", {})
    route_response = decision_trace.get("route", {})
    model_answer = (
        action_response.get("answers", {}).get("next_action")
        or route_response.get("answers", {}).get("next_action", {})
    )
    print(json.dumps({
        "selected_action": first_action.action_type if first_action else "none",
        "goal_characters": len(goal),
        "goal_sha256": goal_sha256,
        "selected_target": first_action.target_id if first_action else None,
        "offered_action_ids": list(offered),
        "probabilities": model_answer.get("probabilities"),
        "route_choice": decision_trace.get("route", {}).get("answers", {}).get("next_action", {}).get("choice"),
        "route_probabilities": decision_trace.get("route", {}).get("answers", {}).get("next_action", {}).get("probabilities"),
        "expected_behavior": expected_behavior,
        "expectation_met": bool(first_action and first_action.action_type == expected_behavior),
        "loop_status": loop_result.status.value,
        "decisions": [step.action.action_type for step in loop_result.steps],
        "fixture_goal_verified": loop_result.goal_check.achieved,
        "goal_check": loop_result.goal_check.evidence,
        "focused_candidate": observation.focused_candidate,
    }, ensure_ascii=True, indent=2), flush=True)
    after = loop_result.final_observation
    evidence = browser._run_js(
        "({title:document.title,hash:location.hash,body_text_characters:document.body?.innerText.length??0})",
        5000,
    )
    parsed_final_url = urlsplit(after.url)
    youtube_search_query_present = bool(parse_qs(parsed_final_url.query).get("search_query"))
    requested_search_query = str(first_action.parameters.get("destination", "")) if first_action else ""
    first_step = loop_result.steps[0] if loop_result.steps else None
    first_search_observation = first_step.observation_after if first_step else None
    public_search_query_verified = _public_search_query_verified(
        enabled=allow_public_search,
        allow_site_specific_search=execute_public_media_goal,
        first_step=first_step,
        requested_query=requested_search_query,
    )
    last_step = loop_result.steps[-1] if loop_result.steps else None
    step_decisions = []
    for step in loop_result.steps:
        trace = json.loads(step.action.raw_response or "{}")
        trace_responses = [trace.get("route", {}), trace.get("action", {})]
        choice = next((
            response.get("answers", {}).get("next_action", {}).get("choice")
            for response in trace_responses
            if isinstance(response, dict)
            and response.get("answers", {}).get("next_action", {}).get("choice") is not None
        ), None)
        step_decisions.append({
            "action_type": step.action.action_type,
            "model_choice": choice,
            "intent_approval_probability": step.action.parameters.get("intent_approval_probability"),
            "offered_ids": [item.get("offered_ids", []) for item in trace.get("calls", []) if isinstance(item, dict)],
        })
    report = {
        "decision_model": f"{model_label} via llama.cpp /v1/systemone",
        "decision_strategy": strategy,
        "loop_seconds": round(loop_seconds, 3),
        "goal_characters": len(goal),
        "goal_sha256": goal_sha256,
        "action_id": first_action.target_id if first_action else None,
        "action_type": first_action.action_type if first_action else "none",
        "candidate_roles": dict(observation.candidate_roles),
        "focused_candidate": observation.focused_candidate,
        "offered_action_ids": list(offered),
        "model_probabilities": model_answer.get("probabilities"),
        "intent_approval_probability": (
            first_action.parameters.get("intent_approval_probability") if first_action else None
        ),
        "route_choice": decision_trace.get("route", {}).get("answers", {}).get("next_action", {}).get("choice"),
        "route_probabilities": decision_trace.get("route", {}).get("answers", {}).get("next_action", {}).get("probabilities"),
        "confidence": first_action.parameters.get("decision_confidence") if first_action else None,
        "output_tokens": sum(
            response.get("usage", {}).get("output_tokens", 0)
            for response in [decision_trace.get("route", {}), action_response]
        ),
        "execution_success": last_step.result.success if last_step and last_step.result else None,
        "step_action_types": [step.action.action_type for step in loop_result.steps],
        "step_decisions": step_decisions,
        "public_search_result_link_count": (
            sum(role == "link" for role in first_search_observation.candidate_roles.values())
            if first_search_observation else 0
        ),
        "public_search_page_load_failed": (
            first_search_observation.page_load_failed if first_search_observation else None
        ),
        "public_search_page_still_loading": (
            first_search_observation.is_loading if first_search_observation else None
        ),
        "final_page_load_failed": after.page_load_failed,
        "final_page_still_loading": after.is_loading,
        "before_observation": observation.observation_id,
        "after_observation": after.observation_id,
        "loop_status": loop_result.status.value,
        "decisions": [step.action.action_type for step in loop_result.steps],
        "stopped_reason": loop_result.reason,
        "fixture_evidence": _redact_fixture_evidence(evidence),
        "final_host": parsed_final_url.hostname,
        "youtube_search_query_present": youtube_search_query_present,
        "public_search_query_sha256": hashlib.sha256(requested_search_query.encode("utf-8")).hexdigest()
        if execute_public_search else None,
        "public_search_query_verified": public_search_query_verified,
        "public_media_goal_mode": execute_public_media_goal,
        "full_goal_completed": loop_result.status.value == "completed" and loop_result.goal_check.achieved,
        "fixture_goal_verified": loop_result.goal_check.achieved,
        "independent_live_goal_verifier": loop_result.goal_check.evidence,
        "profile_off_the_record": profile.isOffTheRecord(),
    }
    print(json.dumps(report, ensure_ascii=True, indent=2))
    view.close()
    if execute_public_search:
        return 0 if public_search_query_verified else 1
    if execute_public_media_goal:
        return 0 if (
            public_search_query_verified
            and loop_result.status.value == "completed"
            and loop_result.goal_check.achieved
        ) else 1
    if execute_search:
        return 0 if (
            report["action_type"] == "navigate"
            and last_step is not None and last_step.result is not None and last_step.result.success
            and report["loop_status"] == "completed"
            and report["fixture_goal_verified"]
            and parsed_final_url.hostname == "www.youtube.com"
            and youtube_search_query_present
        ) else 1
    return 0 if report["fixture_goal_verified"] and report["loop_status"] == "completed" and report["action_type"] == "click" else 1


def _execute_fixture_action(
    browser: QtBrowser,
    action: Action,
    observation: Observation,
    *,
    allow_youtube_search: bool = False,
    allow_public_search: bool = False,
) -> ActionResult:
    """Keep speech evaluation on the synthetic fixture even after a bad choice."""
    if action.action_type == "navigate":
        if not (
            action.parameters.get("mode") == "search"
            and (
                (allow_youtube_search and action.parameters.get("search_site") == "youtube")
                or (allow_public_search and action.parameters.get("search_site") in {None, "google", "youtube"})
            )
        ):
            return ActionResult(False, False, "external navigation blocked by speech fixture harness")
    return browser.execute(action, observation)


if __name__ == "__main__":
    raise SystemExit(main())
