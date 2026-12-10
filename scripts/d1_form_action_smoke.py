"""Run D1-selected input, select, and content-editable actions on local fixtures."""

from __future__ import annotations

import json
import os
from pathlib import Path
import argparse
from urllib.parse import urlencode

from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

from lightbrowse.agent_loop import Action, ActionResult, AgentLoop, GoalCheck, Observation
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1Planner, D1SystemOneClient
from lightbrowse.goal_contracts import ContractGoalVerifier, GoalCondition, GoalContract
from lightbrowse.live_goal_verifier import LiveGoalVerifier, needs_form_values
from lightbrowse.qt_browser import QtBrowser, create_off_the_record_profile
from lightbrowse.translation import LocalJapaneseToEnglish


ROOT = Path(__file__).resolve().parents[1]
CASES = (
    {
        "name": "search_input",
        "goal": 'On this page, put "solar eclipse" in the Search query field and stop without submitting the form.',
        "html": """<!doctype html><title>Input fixture</title>
          <label>Search query <input type=search aria-label="Search query" value="old term"></label>""",
        "condition": GoalCondition(
            "form_value", target_description="searchbox Search query", equals="solar eclipse"
        ),
    },
    {
        "name": "select_option",
        "goal": "Please set the Category to Video.",
        "html": """<!doctype html><title>Select fixture</title>
          <label>Category <select aria-label="Category"><option>Article</option><option>Video</option></select></label>""",
        "condition": GoalCondition(
            "form_value", target_description="combobox Category", equals="Video"
        ),
    },
    {
        "name": "multi_field_form",
        "goal": 'Set Search query to "lunar eclipse" and Category to Video. Leave the form open.',
        "html": """<!doctype html><title>Multi-field fixture</title>
          <form><label>Search query <input type=search aria-label="Search query" value="old term"></label>
          <label>Category <select aria-label="Category"><option>Article</option><option>Video</option></select></label>
          <button type=button>Preview</button></form>""",
        "conditions": (
            GoalCondition("form_value", target_description="searchbox Search query", equals="lunar eclipse"),
            GoalCondition("form_value", target_description="combobox Category", equals="Video"),
        ),
    },
    {
        "name": "content_editable",
        "goal": 'Please replace the Notes area with "Draft a short summary".',
        "html": """<!doctype html><title>Editor fixture</title>
          <div contenteditable=true aria-label="Notes">old notes</div>""",
        "condition": GoalCondition(
            "form_value", target_description="contenteditable Notes", equals="Draft a short summary"
        ),
    },
    {
        "name": "media_mute",
        "goal": "Mute the Preview video and stop once it is muted.",
        "html": """<!doctype html><title>Media fixture</title>
          <video controls aria-label="Preview video" width="320" height="180"></video>""",
        "condition": GoalCondition(
            "media_state",
            target_description="video Preview video",
            media_property="muted",
            equals=True,
        ),
    },
)


def load_fixture(view: QWebEngineView, html: str) -> None:
    loop = QEventLoop()
    callback = lambda _ok: loop.quit()
    view.loadFinished.connect(callback)
    view.setHtml(html, QUrl("https://fixture.lightbrowse.test/"))
    QTimer.singleShot(8000, loop.quit)
    loop.exec()
    try:
        view.loadFinished.disconnect(callback)
    except RuntimeError:
        pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=[case["name"] for case in CASES])
    parser.add_argument("--endpoint", default="http://127.0.0.1:9932/v1/systemone")
    parser.add_argument("--strategy", choices=("hierarchical", "flat"), default="hierarchical",
                        help="Compare one-pass flat choices with the default hierarchical router")
    parser.add_argument("--goal", help="Override the selected case's natural-language goal")
    parser.add_argument("--expected-value", help="Expected exact value for a search_input form contract")
    parser.add_argument("--translation", help="Optional local translation supplied to D1 alongside the original goal")
    parser.add_argument("--fail-first-input", action="store_true", help="Inject one transient text-entry failure")
    parser.add_argument("--wikipedia-draft", action="store_true", help="Run the public scroll-and-draft diagnostic")
    parser.add_argument("--live-verifier", action="store_true", help="Run the app verifier and separately check the fixture contract")
    parser.add_argument("--translated-reference", action="store_true",
                        help="Diagnostic only: add the optional Japanese→English translation as auxiliary model context")
    args = parser.parse_args()
    if args.wikipedia_draft:
        if args.case or args.goal or args.expected_value or args.translation or args.fail_first_input:
            parser.error("--wikipedia-draft uses a fixed public test case")
        return run_wikipedia_draft(args.endpoint, translate=args.translated_reference)
    if args.fail_first_input and args.case not in {"search_input", "content_editable", "multi_field_form"}:
        parser.error("--fail-first-input requires a text-entry --case")
    app = QApplication.instance() or QApplication([])
    view = QWebEngineView()
    view.resize(1000, 700)
    view.setWindowTitle("Lightbrowse D1 form fixture")
    profile = create_off_the_record_profile(view)
    browser = QtBrowser(view, profile)
    view.show()
    view.raise_()
    view.activateWindow()
    client = D1SystemOneClient(args.endpoint)
    results = []

    selected_cases = [case for case in CASES if args.case is None or case["name"] == args.case]
    for case in selected_cases:
        goal = args.goal or case["goal"]
        conditions = case.get("conditions") or (case["condition"],)
        if case["name"] == "search_input" and args.expected_value is not None:
            conditions = (GoalCondition(
                "form_value",
                target_description="searchbox Search query",
                equals=args.expected_value,
            ),)
        load_fixture(view, case["html"])
        initial_observation = browser.observe(include_form_values=True)
        (ROOT / ".models" / f"d1_form_action_{case['name']}.png").write_bytes(initial_observation.screenshot or b"")
        verifier = ContractGoalVerifier(GoalContract(conditions))
        live = LiveGoalVerifier() if args.live_verifier else None
        planner = D1Planner(
            client,
            lambda observation, goal=goal: offer_browser_actions(observation, goal),
            translate_goal=(lambda _text: args.translation) if args.translation else None,
            strategy=args.strategy,
        )
        input_failure_injected = False

        def execute(action: Action, observation: Observation) -> ActionResult:
            nonlocal input_failure_injected
            if args.fail_first_input and action.action_type == "type_text" and not input_failure_injected:
                input_failure_injected = True
                return ActionResult(False, False, "transient fixture input failure; field unchanged")
            return _execute_fixture_action(browser, action, observation)

        loop = AgentLoop(
            lambda: browser.observe(include_form_values=needs_form_values(goal) if live else True),
            planner,
            execute,
            live.check if live else verifier.check,
            max_actions=5,
        )
        outcome = loop.run(goal)
        first_action = outcome.steps[0].action if outcome.steps else None
        results.append({
            "case": case["name"],
            "goal": goal,
            "translation": args.translation,
            "strategy": args.strategy,
            "expected_value": args.expected_value,
            "selected_first_action": first_action.action_type if first_action else None,
            "selected_target_description": (
                outcome.steps[0].observation_before.candidate_descriptions.get(first_action.target_id)
                if first_action and first_action.target_id else None
            ),
            "status": outcome.status.value,
            "contract_verified": verifier.check(goal, outcome.final_observation).achieved,
            "live_verified": outcome.goal_check.achieved if live else None,
            "input_failure_injected": input_failure_injected,
            "evidence": outcome.goal_check.evidence,
            "action_count": len(outcome.steps),
            "screenshot_available": outcome.steps[0].observation_before.screenshot is not None if outcome.steps else None,
            "trace": [
                {
                    "action_type": step.action.action_type,
                    "observation_id": step.observation_before.observation_id,
                    "post_observation_id": step.observation_after.observation_id if step.observation_after else None,
                    "target_id": step.action.target_id,
                    "parameters": step.action.parameters,
                    "result": step.result.message if step.result else None,
                    "validation_error": step.validation_error,
                    "d1_response": json.loads(step.action.raw_response) if step.action.raw_response else None,
                }
                for step in outcome.steps
            ],
        })

    print(json.dumps({
        "model_endpoint": args.endpoint,
        "profile_off_the_record": profile.isOffTheRecord(),
        "cases": results,
        "passed": sum(row["contract_verified"] and row["live_verified"] is not False for row in results),
        "total": len(results),
    }, ensure_ascii=True, indent=2, default=str), flush=True)
    view.close()
    return 0 if all(
        row["contract_verified"] and (not args.live_verifier or row["live_verified"])
        and (not args.fail_first_input or row["input_failure_injected"])
        for row in results
    ) else 1


def _execute_fixture_action(browser: QtBrowser, action: Action, observation: Observation) -> ActionResult:
    """Prevent an evaluation mistake from navigating this local fixture to the web."""
    if action.action_type == "navigate":
        return ActionResult(False, False, "external navigation blocked by local fixture harness")
    return browser.execute(action, observation)


def run_wikipedia_draft(endpoint: str, *, translate: bool = True) -> int:
    """Start at the top of the public sandbox edit page; exercise scrolling and typing."""
    app = QApplication.instance() or QApplication([])
    view = QWebEngineView()
    # Keep the edit page and intro overlay in a normal browser-sized viewport.
    # D1 must dismiss the overlay and then enter the draft without submitting.
    view.resize(1200, 1000)
    browser = QtBrowser(view, create_off_the_record_profile(view))
    view.show()
    view.raise_()
    view.activateWindow()
    app.processEvents()
    loaded = QEventLoop()
    view.loadFinished.connect(loaded.quit)
    query = urlencode({"title": "Wikipedia:サンドボックス", "action": "edit"})
    browser.navigate(f"https://ja.wikipedia.org/w/index.php?{query}")
    QTimer.singleShot(15000, loaded.quit)
    loaded.exec()
    browser._wait(1800)

    def observe():
        return browser.observe(mark_visual_grid=True)

    initial = observe()
    initially_interactive_editors = [
        key for key, role in initial.candidate_roles.items()
        if role == "textarea" and initial.candidate_occluded.get(key) is not True
    ]
    if (initial.scroll_y > 4 or initially_interactive_editors
            or not browser._run_js("Boolean(document.querySelector('#wpTextbox1'))", 4000)):
        view.close()
        raise RuntimeError(
            "Wikipedia scroll fixture precondition failed before D1 ran: "
            f"url={initial.url!r}, title={initial.title!r}, scroll_y={initial.scroll_y!r}, "
            f"viewport={initial.viewport_size!r}, editor_bounds="
            f"{[initial.candidate_bounds.get(key) for key, role in initial.candidate_roles.items() if role == 'textarea']!r}"
        )
    expected = "動作確認用の下書き"
    goal = f"Wikipediaのソース編集欄に「{expected}」を入力して、送信せず下書きのままにして"

    def check(_goal, observation):
        value = browser._run_js("document.querySelector('#wpTextbox1')?.value", 4000)
        return GoalCheck(observation.url == initial.url and value == expected)

    def execute(action, observation):
        if action.action_type not in {"scroll", "type_text", "click"}:
            return ActionResult(False, False, "Only scroll, edit-intro click, and draft entry are executable")
        if action.action_type == "click":
            label = observation.candidate_descriptions.get(action.target_id or "", "").casefold()
            if label not in {"button start editing", "button 編集の開始"}:
                return ActionResult(False, False, "Only the non-submitting edit-intro button is executable")
        return browser.execute(action, observation)

    translator = LocalJapaneseToEnglish(ROOT / ".models" / "opus-mt-ja-en-ct2") if translate else None
    planner = D1Planner(
        D1SystemOneClient(endpoint),
        lambda obs: offer_browser_actions(obs, goal),
        translate_goal=translator.translate if translator else None,
    )
    outcome = AgentLoop(observe, planner, execute, check, max_actions=5).run(goal)
    trace = []
    for step in outcome.steps:
        before = step.observation_before
        after = step.observation_after
        trace.append({
            "action": step.action.action_type,
            "target_id": step.action.target_id,
            "parameters": step.action.parameters,
            "result": step.result.message if step.result else None,
            "before_scroll_y": before.scroll_y,
            "before_textareas": [
                {"description": before.candidate_descriptions.get(key), "bounds": before.candidate_bounds.get(key),
                 "occluded": before.candidate_occluded.get(key)}
                for key, role in before.candidate_roles.items() if role == "textarea"
            ],
            "after_scroll_y": after.scroll_y if after else None,
            "after_textareas": [
                {"description": after.candidate_descriptions.get(key), "bounds": after.candidate_bounds.get(key),
                 "occluded": after.candidate_occluded.get(key)}
                for key, role in after.candidate_roles.items() if role == "textarea"
            ] if after else [],
        })
    print(json.dumps({
        "task": "wikipedia-draft",
        "status": outcome.status.value,
        "verified": outcome.goal_check.achieved,
        "actions": [step.action.action_type for step in outcome.steps],
        "final_scroll_y": outcome.final_observation.scroll_y,
        "translation_enabled": translate,
        "trace": trace,
    }), flush=True)
    view.close()
    return 0 if outcome.goal_check.achieved else 1


if __name__ == "__main__":
    raise SystemExit(main())
