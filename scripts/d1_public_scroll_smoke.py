"""Measure read-only Japanese page-edge scroll tasks on the public MDN video article."""

import argparse
import json
import time
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QBuffer, QEventLoop, QIODevice, QTimer, QUrl, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

from lightbrowse.agent_loop import ActionResult, AgentLoop
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1Planner, D1SystemOneClient
from lightbrowse.live_goal_verifier import LiveGoalVerifier
from lightbrowse.qt_browser import QtBrowser, create_off_the_record_profile
from lightbrowse.translation import LocalJapaneseToEnglish


class TimedD1Client(D1SystemOneClient):
    def __init__(self):
        super().__init__()
        self.call_seconds = []

    def decide(self, request, offered_options):
        start = time.perf_counter()
        try:
            return super().decide(request, offered_options)
        finally:
            self.call_seconds.append(round(time.perf_counter() - start, 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--omit-page-text", action="store_true", help="Diagnostic: retain DOM candidates but omit page prose")
    parser.add_argument("--omit-image", action="store_true", help="Diagnostic: omit screenshot from model input")
    parser.add_argument("--edge", choices=("top", "bottom"), default="bottom")
    parser.add_argument("--max-image-edge", type=int, default=0, help="Diagnostic: limit image dimensions")
    parser.add_argument("--audio", type=Path, help="Offline Japanese speech fixture to send through ASR")
    parser.add_argument("--translated-reference", action="store_true",
                        help="Diagnostic only: provide an auxiliary Japanese→English translation to D1")
    parser.add_argument("--trace-output", type=Path, help="Write structured decision evidence for this public task")
    args = parser.parse_args()
    if args.max_image_edge < 0:
        parser.error("--max-image-edge must be nonnegative")
    app = QApplication([])
    view = QWebEngineView()
    view.resize(1100, 800)
    browser = QtBrowser(view, create_off_the_record_profile(view))
    view.show()
    loaded = QEventLoop()
    view.loadFinished.connect(loaded.quit)
    view.setUrl(QUrl("https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/video"))
    QTimer.singleShot(15000, loaded.quit)
    loaded.exec()
    if "MDN" not in view.title():
        raise RuntimeError("MDN article did not load")

    if args.edge == "top":
        browser._run_js("window.scrollTo({top:document.scrollingElement.scrollHeight,behavior:'instant'})", 3000)
        goal = "ページの一番上までスクロールして"
    else:
        goal = "ページの一番下までスクロールして"
    initial_position = browser.observe().scroll_y
    if args.edge == "top" and initial_position <= 4:
        raise RuntimeError("top diagnostic must start away from the top")
    expected_goal = goal
    asr_seconds = None
    if args.audio:
        from hf_audio_d1_smoke import read_mono_16khz
        from lightbrowse.speech import LocalJapaneseASR, is_auto_submit_confident

        recognizer = LocalJapaneseASR(model_id="Systran/faster-whisper-base", local_files_only=True)
        transcript = recognizer.transcribe(read_mono_16khz(args.audio.resolve(strict=True)), 16000)
        asr_seconds = round(transcript.inference_seconds, 3)
        if not is_auto_submit_confident(transcript):
            print(json.dumps({"status": "asr_gate_blocked", "verified": False, "asr_seconds": asr_seconds}))
            view.close()
            return 1
        goal = transcript.text

    verifier = LiveGoalVerifier()
    translator = None
    if args.translated_reference:
        translator = LocalJapaneseToEnglish(".models/opus-mt-ja-en-ct2")
        translator.ensure_loaded()
    client = TimedD1Client()
    planner = D1Planner(
        client,
        lambda obs: offer_browser_actions(obs, goal),
        translate_goal=translator.translate if translator else None,
    )

    def execute(action, observation):
        if action.action_type != "scroll":
            return ActionResult(False, False, "this diagnostic only executes scroll operations")
        return browser.execute(action, observation)

    def observe():
        observation = browser.observe(mark_visual_grid=True)
        if args.omit_image:
            observation = replace(observation, screenshot=None)
        elif args.max_image_edge and observation.screenshot:
            image = QImage.fromData(observation.screenshot)
            if max(image.width(), image.height()) > args.max_image_edge:
                image = image.scaled(
                    args.max_image_edge, args.max_image_edge, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                buffer = QBuffer()
                buffer.open(QIODevice.OpenModeFlag.WriteOnly)
                if not image.save(buffer, "PNG"):
                    raise RuntimeError("Could not encode the resized diagnostic screenshot")
                observation = replace(observation, screenshot=bytes(buffer.data()))
        if not args.omit_page_text:
            return observation
        _, separator, controls = observation.dom_summary.partition("Visible actionable elements")
        return replace(observation, dom_summary=separator + controls)

    started = time.perf_counter()
    result = AgentLoop(
        observe,
        planner,
        execute,
        lambda _recognized_goal, observation: verifier.check(expected_goal, observation),
        max_actions=2,
    ).run(goal)
    final = result.final_observation
    if args.trace_output:
        turns = []
        for step in result.steps:
            decision = json.loads(step.action.raw_response or "{}")
            turns.append({
                "observation_id": step.observation_before.observation_id,
                "calls": decision.get("calls", []),
                "parsed_action": step.action.action_type,
                "validation_error": step.validation_error,
                "executed": step.result is not None,
                "success": step.result.success if step.result else None,
                "post_observation_id": step.observation_after.observation_id if step.observation_after else None,
                "goal_achieved": step.goal_check_after.achieved if step.goal_check_after else None,
            })
        args.trace_output.write_text(json.dumps({
            "task_id": f"mdn-scroll-{args.edge}",
            "status": result.status.value,
            "verified": result.goal_check.achieved,
            "elapsed_seconds": round(time.perf_counter() - started, 3),
            "turns": turns,
        }, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "edge": args.edge,
        "asr_seconds": asr_seconds,
        "initial_scroll_y": initial_position,
        "omit_page_text": args.omit_page_text,
        "omit_image": args.omit_image,
        "max_image_edge": args.max_image_edge,
        "status": result.status.value,
        "verified": result.goal_check.achieved,
        "scroll_y": final.scroll_y,
        "viewport": final.viewport_size,
        "scroll_height": final.scroll_height,
        "actions": [[step.action.action_type, step.action.parameters.get("direction")] for step in result.steps],
        "d1_call_seconds": client.call_seconds,
        "elapsed_seconds": round(time.perf_counter() - started, 3),
    }), flush=True)
    view.close()
    return 0 if result.goal_check.achieved else 1


if __name__ == "__main__":
    raise SystemExit(main())
