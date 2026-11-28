"""Check whether D1 can choose a screenshot coordinate beside DOM targets."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import time

# Qt's offscreen platform cannot reliably create Chromium GPU contexts on
# Windows. Use software rendering there so a blank capture is not mistaken for
# model failure (or, worse, sent to D1 as visual evidence).
if os.environ.get("QT_QPA_PLATFORM", "").casefold() == "offscreen":
    chromium_flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "").strip()
    if "--disable-gpu" not in chromium_flags.split():
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = f"{chromium_flags} --disable-gpu".strip()

from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

from lightbrowse.agent_loop import Action, ActionResult, AgentLoop, Observation
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1Planner, D1SystemOneClient
from lightbrowse.goal_contracts import ContractGoalVerifier, GoalCondition, GoalContract
from lightbrowse.qt_browser import QtBrowser, create_off_the_record_profile


ROOT = Path(__file__).resolve().parents[1]
HTML = """<!doctype html><title>Visual target fixture</title>
<nav><a href="#docs">Documentation</a></nav>
<canvas id="surface" width="1000" height="700" style="width:1000px;height:700px"></canvas>
<p id="result">Not selected yet</p>
<script>
const canvas=document.querySelector('#surface'), ctx=canvas.getContext('2d');
ctx.fillStyle='#fff'; ctx.fillRect(0,0,1000,700);
ctx.fillStyle='#ffd400'; ctx.fillRect(760,60,120,120);
canvas.addEventListener('click', event => {
  const r=canvas.getBoundingClientRect(), x=event.clientX-r.left, y=event.clientY-r.top;
  if (x>=760 && x<=880 && y>=60 && y<=180) {
    document.querySelector('#result').textContent='Yellow square selected';
    document.title='Selection verified';
  }
});
</script>"""


def load_fixture(view: QWebEngineView, target: str = "top-right") -> None:
    html = HTML
    if target == "bottom-left":
        html = html.replace("760,60,120,120", "100,480,120,120").replace(
            "x>=760 && x<=880 && y>=60 && y<=180", "x>=100 && x<=220 && y>=480 && y<=600"
        )
    elif target == "center":
        html = html.replace("760,60,120,120", "440,260,120,120").replace(
            "x>=760 && x<=880 && y>=60 && y<=180", "x>=440 && x<=560 && y>=260 && y<=380"
        )
    elif target == "absent":
        html = html.replace("ctx.fillRect(760,60,120,120);", "").replace(
            "x>=760 && x<=880 && y>=60 && y<=180", "false"
        )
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
    painted = QEventLoop()
    QTimer.singleShot(600, painted.quit)
    painted.exec()


def safe_execute(browser: QtBrowser, action: Action, observation: Observation) -> ActionResult:
    if action.action_type == "navigate":
        return ActionResult(False, False, "navigation blocked by local visual fixture")
    return browser.execute(action, observation)


def rendered_target_pixel(image: QImage, target: str) -> str | None:
    """Read a known fixture pixel so D1 never evaluates a missing screenshot."""
    if image.isNull() or target == "absent":
        return None
    x, y = {
        "top-right": (820, 120),
        "bottom-left": (160, 540),
        "center": (500, 320),
    }[target]
    pixel = image.pixelColor(
        round(x * image.width() / 1000),
        round(y * image.height() / 700),
    )
    return pixel.name()


def _fixture_capture_ready(observation: Observation, target: str) -> tuple[bool, str | None]:
    if not observation.screenshot:
        return False, "WebEngine returned no viewport screenshot; D1 was not called."
    image = QImage.fromData(observation.screenshot)
    if image.isNull():
        return False, "WebEngine returned an undecodable viewport screenshot; D1 was not called."
    if target != "absent":
        color = rendered_target_pixel(image, target)
        if color is None or QColor(color).name() != "#ffd400":
            return False, f"The fixture target was not rendered at its expected pixel (got {color}); D1 was not called."
    return True, None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--endpoint",
        default=os.environ.get("LIGHTBROWSE_D1_ENDPOINT", "http://127.0.0.1:9932/v1/systemone"),
    )
    parser.add_argument(
        "--goal",
        default="Click the yellow square that is visible on the page and stop when it is selected.",
    )
    parser.add_argument("--strategy", choices=("flat", "hierarchical"), default="hierarchical")
    parser.add_argument("--mark-grid", action="store_true", help="Diagnostic: label screenshot grid cells")
    parser.add_argument("--visual-only", action="store_true", help="Diagnostic: isolate screenshot choices and abstention")
    parser.add_argument("--target", choices=("top-right", "bottom-left", "center", "absent"), default="top-right")
    parser.add_argument("--hold-open-seconds", type=float, default=0.0)
    args = parser.parse_args()

    app = QApplication.instance() or QApplication([])
    view = QWebEngineView()
    view.resize(1000, 700)
    view.setWindowTitle("Lightbrowse D1 visual coordinate fixture")
    profile = create_off_the_record_profile(view)
    browser = QtBrowser(view, profile)
    view.show()
    view.raise_()
    view.activateWindow()
    view.setFocus()
    app.processEvents()
    load_fixture(view, args.target)
    view.raise_()
    view.activateWindow()
    view.setFocus()
    app.processEvents()

    verifier = ContractGoalVerifier(
        GoalContract((
            GoalCondition("title", "Selection verified"),
            GoalCondition("page_text", "Yellow square selected"),
        ))
    )
    client = D1SystemOneClient(args.endpoint)
    def offers(observation):
        choices = offer_browser_actions(observation, args.goal)
        if not args.visual_only:
            return choices
        return {
            key: choice for key, choice in choices.items()
            if key.startswith("screen:") or choice[1].action_type in {"ask_user", "finish"}
        }

    planner = D1Planner(client, offers, strategy=args.strategy, verify_visual_clicks=True)
    def observe():
        return browser.observe(mark_visual_grid=args.mark_grid)

    initial_observation = observe()
    capture_ready, capture_error = _fixture_capture_ready(initial_observation, args.target)
    if not capture_ready:
        print(json.dumps({
            "fixture_target": args.target,
            "error": capture_error,
            "d1_called": False,
            "profile_off_the_record": profile.isOffTheRecord(),
        }, ensure_ascii=False, indent=2), flush=True)
        view.close()
        return 2

    loop_started = time.perf_counter()
    outcome = AgentLoop(
        observe,
        planner,
        lambda action, observation: safe_execute(browser, action, observation),
        verifier.check,
        max_actions=4,
    ).run(args.goal)
    elapsed_seconds = time.perf_counter() - loop_started

    first_step = outcome.steps[0] if outcome.steps else None
    first_trace = (
        json.loads(first_step.action.raw_response)
        if first_step and first_step.action.raw_response else {}
    )
    capture = first_step.observation_before.screenshot if first_step else None
    image = QImage.fromData(capture) if capture else QImage()
    # Check fixture pixels only; do not save or include the screenshot.
    target_pixel = rendered_target_pixel(image, args.target)
    report = {
        "fixture_target": args.target,
        "fixture_target_pixel": target_pixel,
        "goal": args.goal,
        "strategy": args.strategy,
        "visual_only": args.visual_only,
        "marked_grid": args.mark_grid,
        "elapsed_seconds": round(elapsed_seconds, 3),
        "endpoint": args.endpoint,
        "profile_off_the_record": profile.isOffTheRecord(),
        "initial_candidate_count": len(first_step.observation_before.candidates) if first_step else None,
        "coordinate_choices_offered": (
            sum(key.startswith("screen:") for key in offers(first_step.observation_before))
            if first_step else None
        ),
        "first_action": first_step.action.action_type if first_step else None,
        "first_target": first_step.action.target_id if first_step else None,
        "first_coordinates": first_step.action.parameters.get("coordinate") if first_step else None,
        "first_decision_calls": first_trace.get("calls", []),
        "actions": [step.action.action_type for step in outcome.steps],
        "step_results": [
            {
                "target": step.action.target_id,
                "confidence": step.action.parameters.get("decision_confidence"),
                "coordinate": step.action.parameters.get("coordinate"),
                "result": step.result.message if step.result else None,
                "validation_error": step.validation_error,
                "before": step.observation_before.title,
                "after": step.observation_after.title if step.observation_after else None,
            }
            for step in outcome.steps
        ],
        "loop_status": outcome.status.value,
        "goal_verified": outcome.goal_check.achieved,
        "evidence": outcome.goal_check.evidence,
        "final_title": outcome.final_observation.title,
        "network_navigation_blocked": True,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str), flush=True)
    if args.hold_open_seconds > 0:
        hold = QEventLoop()
        QTimer.singleShot(round(args.hold_open_seconds * 1000), hold.quit)
        hold.exec()
    view.close()
    if args.target == "absent":
        abstained = bool(outcome.steps) and outcome.steps[-1].action.action_type == "ask_user"
        return 0 if abstained and all(step.result is None for step in outcome.steps) else 1
    return 0 if outcome.goal_check.achieved and outcome.status.value == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
