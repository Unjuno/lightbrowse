"""Inject one wrong local link action, then let D1 recover from a fresh observation."""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
import os

from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

from lightbrowse.agent_loop import Action, ActionResult, AgentLoop
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1Planner, D1SystemOneClient
from lightbrowse.goal_contracts import ContractGoalVerifier, GoalCondition, GoalContract
from lightbrowse.qt_browser import QtBrowser, create_off_the_record_profile


HTML = """<!doctype html><title>Python.org</title>
<nav>
  <a id="community" href="#community">Community</a>
  <a id="documentation" href="#documentation">Documentation</a>
</nav>
<main id="content">Python.org home</main>
<script>
function render() {
  if (location.hash === '#documentation') {
    document.title = 'Python Documentation';
    document.querySelector('#content').textContent = 'Python API documentation';
  } else if (location.hash === '#community') {
    document.title = 'Python Community';
    document.querySelector('#content').textContent = 'Python Community discussions';
  } else {
    document.title = 'Python.org';
    document.querySelector('#content').textContent = 'Python.org home';
  }
}
document.querySelectorAll('nav a').forEach(a => a.addEventListener('click', e => {
  e.preventDefault(); location.hash = a.id === 'documentation' ? 'documentation' : 'community'; render();
}));
window.addEventListener('hashchange', render); render();
</script>"""


def _fixture_html(layout: str) -> str:
    if layout == "persistent":
        return HTML
    return HTML.replace(
        '<main id="content">', '<a id="home" href="#home" hidden>Python.org home</a><main id="content">'
    ).replace(
        "function render() {",
        """function render() {
  const home = location.hash === '' || location.hash === '#home';
  document.querySelector('nav').hidden = !home;
  document.querySelector('#home').hidden = home;"""
    )


def _load(view: QWebEngineView, layout: str) -> None:
    loop = QEventLoop()
    callback = lambda _ok: loop.quit()
    view.loadFinished.connect(callback)
    view.setHtml(_fixture_html(layout), QUrl("https://www.python.org/"))
    QTimer.singleShot(8000, loop.quit)
    loop.exec()
    try:
        view.loadFinished.disconnect(callback)
    except RuntimeError:
        pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", default="http://127.0.0.1:9932/v1/systemone")
    parser.add_argument("--fault", choices=("wrong-link", "failed-click", "stale-target"), default="wrong-link")
    parser.add_argument("--destination", choices=("Community", "Documentation"), default="Community")
    parser.add_argument("--layout", choices=("persistent", "return-home"), default="persistent")
    args = parser.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    view = QWebEngineView()
    view.resize(1000, 700)
    profile = create_off_the_record_profile(view)
    browser = QtBrowser(view, profile)
    view.show()
    view.raise_()
    view.activateWindow()
    _load(view, args.layout)

    destination = args.destination
    distractor = "Documentation" if destination == "Community" else "Community"
    expected_text = {
        "Community": "Python Community discussions",
        "Documentation": "Python API documentation",
    }[destination]
    goal = f"Open Python.org {destination}, not the {distractor} page."
    client = D1SystemOneClient(args.endpoint)
    planner = D1Planner(client, lambda observation: offer_browser_actions(observation, goal))
    verifier = ContractGoalVerifier(GoalContract((
        GoalCondition("title", equals=f"Python {destination}"),
        GoalCondition("page_text", contains=expected_text),
    )))
    state = {"wrong_target_injected": False, "wrong_page_reached": False, "failure_injected": False}
    stale_injected = False
    fault_targets: dict[str, dict[str, str | None]] = {}

    class FaultInjectingPlanner:
        def decide(self, goal, observation, history):
            nonlocal stale_injected
            action = planner.decide(goal, observation, history)
            if not stale_injected and action.action_type == "click" and action.target_id:
                stale_injected = True
                fault_targets[observation.observation_id] = {
                    "model_target": action.target_id,
                    "injected_target": "expired-fixture-target",
                }
                return replace(action, target_id="expired-fixture-target")
            return action

    def execute(action: Action, observation):
        if action.target_id == "expired-fixture-target":
            raise AssertionError("Stale target reached the browser executor")
        if action.action_type == "navigate":
            return ActionResult(False, False, "external navigation blocked by recovery fixture")
        if args.fault == "stale-target":
            return browser.execute(action, observation)
        if args.fault == "failed-click":
            if action.action_type == "click" and not state["failure_injected"]:
                state["failure_injected"] = True
                fault_targets[observation.observation_id] = {
                    "model_target": action.target_id,
                    "injected_target": None,
                }
                return ActionResult(False, False, "fixture click failed transiently; page unchanged")
            return browser.execute(action, observation)
        if action.action_type == "click" and not state["wrong_target_injected"]:
            docs_id = next(
                (
                    candidate_id
                    for candidate_id, description in observation.candidate_descriptions.items()
                    if description.split(" media_state=", 1)[0] == f"link {distractor}"
                ),
                None,
            )
            if docs_id is None:
                return ActionResult(False, False, "fixture distractor target missing")
            # Deliberately make the executed first target wrong, regardless of D1's
            # first choice. D1 sees this result and a fresh page state before recovery.
            fault_targets[observation.observation_id] = {
                "model_target": action.target_id,
                "injected_target": docs_id,
            }
            result = browser.execute(Action("click", observation.observation_id, docs_id), observation)
            state["wrong_target_injected"] = result.success
            state["wrong_page_reached"] = (
                result.success and browser.view.page().title() == f"Python {distractor}"
            )
            return ActionResult(
                result.success,
                result.state_changed,
                f"fault injection: opened {distractor} instead of the requested {destination} page",
            )
        return browser.execute(action, observation)

    outcome = AgentLoop(
        browser.observe,
        FaultInjectingPlanner() if args.fault == "stale-target" else planner,
        execute,
        verifier.check,
        max_actions=5,
    ).run(goal)
    stale_rejected = stale_injected and any(
        step.action.target_id == "expired-fixture-target"
        and step.validation_error == "target_not_available"
        for step in outcome.steps
    )
    reobserved_before_retry = len(outcome.steps) > 1 and all(
        previous.observation_before.observation_id != current.observation_before.observation_id
        for previous, current in zip(outcome.steps, outcome.steps[1:])
    )
    report = {
        "fault": args.fault,
        "layout": args.layout,
        "destination": destination,
        "failure_injected": state["failure_injected"],
        "stale_target_rejected": stale_rejected,
        "reobserved_before_retry": reobserved_before_retry,
        "model_endpoint": args.endpoint,
        "profile_off_the_record": profile.isOffTheRecord(),
        "wrong_target_injected": state["wrong_target_injected"],
        "wrong_page_reached": state["wrong_page_reached"],
        "recovery_actions": [step.action.action_type for step in outcome.steps[1:]],
        "turns": [
            {
                "observation_id": step.observation_before.observation_id,
                "model_calls": json.loads(step.action.raw_response or "{}").get("calls", []),
                "action_type": step.action.action_type,
                "target_id": step.action.target_id,
                "fault_targets": fault_targets.get(step.observation_before.observation_id),
                "validation_error": step.validation_error,
                "execution_success": step.result.success if step.result else None,
                "post_observation_id": step.observation_after.observation_id if step.observation_after else None,
                "verified": step.goal_check_after.achieved if step.goal_check_after else None,
            }
            for step in outcome.steps
        ],
        "action_count": len(outcome.steps),
        "loop_status": outcome.status.value,
        "goal_verified": outcome.goal_check.achieved,
        "recovered": (
            (stale_rejected or state["failure_injected"] or (state["wrong_target_injected"] and state["wrong_page_reached"]))
            and reobserved_before_retry
            and outcome.goal_check.achieved
        ),
        "external_navigation_blocked": True,
    }
    print(json.dumps(report, ensure_ascii=True, indent=2), flush=True)
    view.close()
    passed = (
        report["recovered"]
        and outcome.status.value == "completed"
        and len(fault_targets) == 1
        and all(turn["model_calls"] for turn in report["turns"])
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
