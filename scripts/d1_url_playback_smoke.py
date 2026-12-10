"""Replay a Japanese URL-and-play request against one public test video."""

import argparse
import json
import time
from urllib.parse import parse_qsl, urlsplit

from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

from d1_form_action_smoke import load_fixture
from lightbrowse.agent_loop import ActionResult, AgentLoop
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1Planner, D1SystemOneClient
from lightbrowse.live_goal_verifier import LiveGoalVerifier, matches_destination, needs_playback_sample
from lightbrowse.qt_browser import QtBrowser, create_off_the_record_profile


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fail-first-play", action="store_true", help="Inject one failed play before browser execution")
    parser.add_argument("--trace", action="store_true", help="Include model decisions and page-state diagnostics in the result")
    args = parser.parse_args()
    app = QApplication([])
    view = QWebEngineView()
    view.resize(1100, 800)
    browser = QtBrowser(view, create_off_the_record_profile(view))
    view.show()
    load_fixture(view, "<title>Start fixture</title><p>Start</p>")
    destination = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"
    goal = f"{destination} を開いて動画を再生して"
    planner = D1Planner(D1SystemOneClient(), lambda obs: offer_browser_actions(obs, goal))
    started = time.monotonic()
    navigation_events = []
    fault_observation = None

    def url_state(url):
        parsed = urlsplit(url)
        return {
            "host": parsed.hostname,
            "watch_path": parsed.path == "/watch",
            "query_keys": sorted({key for key, _ in parse_qsl(parsed.query)}),
            "on_target": matches_destination(url, destination),
        }

    view.urlChanged.connect(lambda url: navigation_events.append({
        "seconds": round(time.monotonic() - started, 3), **url_state(url.toString()),
    }))

    def execute(action, observation):
        nonlocal fault_observation
        if action.action_type == "navigate" and action.parameters.get("destination") == destination:
            return browser.execute(action, observation)
        if (action.action_type == "wait" and matches_destination(observation.url, destination)
                and not observation.candidate_media_state):
            return browser.execute(action, observation)
        if (action.action_type == "media" and action.parameters.get("command") == "play"
                and matches_destination(observation.url, destination)):
            if args.fail_first_play and fault_observation is None:
                fault_observation = observation.observation_id
                return ActionResult(False, False, "fixture injected one unavailable player before execution")
            return browser.execute(action, observation)
        return ActionResult(False, False, "Outside smoke-test action scope")

    try:
        result = AgentLoop(
            lambda: browser.observe(mark_visual_grid=True, sample_playback=needs_playback_sample(goal)),
            planner, execute, LiveGoalVerifier().check, max_actions=4,
        ).run(goal)
        recovered = bool(fault_observation) and any(
            step.action.action_type == "media" and step.result and step.result.success
            and step.observation_before.observation_id != fault_observation
            for step in result.steps
        )
        def observation_record(observation):
            return {
                "url": url_state(observation.url),
                "title": observation.title,
                "is_loading": observation.is_loading,
                "page_load_failed": observation.page_load_failed,
                "page_load_error": observation.page_load_error,
                "candidate_media_state": observation.candidate_media_state,
                "candidate_descriptions": observation.candidate_descriptions,
                "candidate_roles": observation.candidate_roles,
                "dom_summary": observation.dom_summary[:2000],
            }

        def step_record(step):
            record = {
                "action": step.action.action_type,
                "model": bool(step.action.raw_response),
                "url_before": url_state(step.observation_before.url),
                "result": step.result.message if step.result else None,
            }
            if args.trace:
                record.update({
                    "parameters": step.action.parameters,
                    "model_response": step.action.raw_response,
                    "observation_before": observation_record(step.observation_before),
                    "observation_after": (
                        observation_record(step.observation_after)
                        if step.observation_after else None
                    ),
                    "goal_check_after": (
                        {
                            "achieved": step.goal_check_after.achieved,
                            "evidence": step.goal_check_after.evidence,
                            "verifiable": step.goal_check_after.verifiable,
                            "requires_user": step.goal_check_after.requires_user,
                        }
                        if step.goal_check_after else None
                    ),
                    "validation_error": step.validation_error,
                })
            return record

        print(json.dumps({
            "status": result.status.value,
            "verified": result.goal_check.achieved,
            "goal_evidence": result.goal_check.evidence,
            "goal_verifiable": result.goal_check.verifiable,
            "reason": result.reason,
            "fault_injected": fault_observation is not None,
            "recovered_after_new_observation": recovered,
            "navigation_events": navigation_events,
            "steps": [step_record(s) for s in result.steps],
            **({"final_observation": observation_record(result.final_observation)} if args.trace else {}),
        }), flush=True)
        return 0 if result.goal_check.achieved and (not args.fail_first_play or recovered) else 1
    finally:
        view.close()


if __name__ == "__main__":
    raise SystemExit(main())
