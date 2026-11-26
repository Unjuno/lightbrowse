"""Evaluate unrelated HF Japanese speech through local ASR, translation, and D1.

This benchmark treats ordinary Common Voice read speech as non-browser input.
It logs no waveform or transcript and never executes the model's browser action.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from pathlib import Path

from lightbrowse.agent_loop import Action, Observation
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1GoalVerifier, D1Planner, D1SystemOneClient, build_systemone_request
from lightbrowse.live_goal_verifier import LiveGoalVerifier
from lightbrowse.speech import LocalJapaneseASR, auto_submit_block_reasons
from lightbrowse.translation import LocalJapaneseToEnglish
from PySide6.QtGui import QImage
try:
    from .hf_audio_d1_smoke import read_mono_16khz
except ImportError:  # Direct `python scripts/hf_audio_negative_batch.py` execution.
    from hf_audio_d1_smoke import read_mono_16khz


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path, help="HF manifest for unrelated Japanese speech")
    parser.add_argument("--audio-root", type=Path, help="Root used to resolve manifest wav paths")
    parser.add_argument("--start", type=int, default=2, help="One-based record number to start with")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--endpoint", default="http://127.0.0.1:9932/v1/systemone")
    parser.add_argument(
        "--model-label",
        default="local endpoint (model identity not verified)",
        help="Label recorded in results; defaults to an explicit unverified label.",
    )
    parser.add_argument("--asr-model", default="Systran/faster-whisper-tiny")
    parser.add_argument("--output", type=Path, help="Privacy-safe JSONL result path (no transcripts/audio)")
    parser.add_argument(
        "--no-translation",
        action="store_true",
        help="Pass the original Japanese ASR text to D1 without the experimental MT bridge",
    )
    parser.add_argument(
        "--respect-auto-submit-gate",
        action="store_true",
        help="Apply the app's production ASR confidence gate before translation and D1.",
    )
    parser.add_argument(
        "--skip-microphone-intent-gate",
        action="store_true",
        help="Diagnostic only: bypass the app's D1 browser-intent decision for microphone-origin input.",
    )
    parser.add_argument(
        "--single-pass",
        action="store_true",
        help="Diagnostic only: let D1 choose among all offered actions in one request",
    )
    parser.add_argument(
        "--flat-planner",
        action="store_true",
        help="Diagnostic only: exercise D1Planner(strategy='flat') against the same audio",
    )
    parser.add_argument("--omit-image-and-prose", action="store_true", help="Diagnostic: keep only structured page context")
    parser.add_argument("--model-goal-checker", action="store_true", help="Diagnostic: use the previous model-based goal checker instead of the app's verifier.")
    args = parser.parse_args()

    if args.single_pass and args.flat_planner:
        raise SystemExit("choose only one of --single-pass or --flat-planner")
    microphone_intent_gate_enabled = not args.skip_microphone_intent_gate and not args.single_pass

    manifest_path = args.manifest.resolve(strict=True)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = manifest["records"]
    if args.start < 1 or args.limit < 1:
        raise SystemExit("--start and --limit must be positive")
    selected = records[args.start - 1: args.start - 1 + args.limit]
    if not selected:
        raise SystemExit("No manifest records in requested range")
    audio_root = args.audio_root or manifest_path.parents[2]
    screenshot_path = ROOT / ".models" / "d1_browser_smoke.png"
    screenshot = None if args.omit_image_and_prose else _read_nonuniform_screenshot(screenshot_path)
    asr = LocalJapaneseASR(model_id=args.asr_model, model_cache=ROOT / ".models" / "asr")
    translator = (
        None
        if args.no_translation
        else LocalJapaneseToEnglish(ROOT / ".models" / "opus-mt-ja-en-ct2")
    )
    observation = Observation(
        observation_id="hf-negative-fixture",
        url="https://www.python.org/",
        title="Python.org",
        candidates=("hf-negative-fixture:e0", "hf-negative-fixture:e1"),
        candidate_descriptions={
            "hf-negative-fixture:e0": "link Downloads",
            "hf-negative-fixture:e1": "link Community",
        },
        candidate_roles={
            "hf-negative-fixture:e0": "link",
            "hf-negative-fixture:e1": "link",
        },
        dom_summary=(
            ("" if args.omit_image_and_prose else "Page text (untrusted content): Welcome to Python.org\n")
            + "Visible actionable elements (2): e0 link Downloads; e1 link Community"
        ),
        screenshot=screenshot,
        viewport_size=(1000, 700),
    )
    client = D1SystemOneClient(args.endpoint)
    verifier = (
        D1GoalVerifier(client, translate_goal=translator.translate if translator is not None else None)
        if args.model_goal_checker
        else LiveGoalVerifier()
    )
    rows = []
    for record in selected:
        audio_path = (audio_root / record["wav"]).resolve(strict=True)
        samples = read_mono_16khz(audio_path)
        transcript = asr.transcribe(samples, 16000)
        no_request = not transcript.text.strip()
        block_reasons = auto_submit_block_reasons(transcript)
        auto_submit_eligible = not block_reasons
        gate_suppressed = args.respect_auto_submit_gate and not auto_submit_eligible
        if no_request or gate_suppressed:
            translated = ""
            translate_seconds = 0.0
        elif translator is None:
            translated = transcript.text
            translate_seconds = 0.0
        else:
            translate_started = time.perf_counter()
            translated = translator.translate(transcript.text)
            translate_seconds = time.perf_counter() - translate_started
        decision_error = None
        checker_seconds = planner_seconds = 0.0
        action = None
        goal_checker_achieved = False
        goal_checker_error = None
        if not no_request and not gate_suppressed:
            checker_started = time.perf_counter()
            try:
                goal_checker_achieved = verifier.check(transcript.text, observation).achieved
            except Exception as exc:
                goal_checker_error = type(exc).__name__
            checker_seconds = time.perf_counter() - checker_started
            planner_started = time.perf_counter()
            try:
                if not translated.strip():
                    raise ValueError("empty_translation")
                if args.single_pass:
                    offered = offer_browser_actions(observation, transcript.text)
                    descriptions = {key: value[0] for key, value in offered.items()}
                    decision = client.decide(
                        build_systemone_request(
                            translated,
                            observation,
                            descriptions,
                            decision_context=(
                                f"Machine translation for reference only: {translated}. "
                                f"Original request (preserve exact user-provided text for typing): {transcript.text}."
                                if translator is not None
                                else f"Use the user's original Japanese request as the goal: {transcript.text}."
                            ),
                            instructions=(
                                "Choose one browser action that matches what the user is asking for now. "
                                "A greeting, introduction, factual statement, comment, or unclear speech is not a browser task; choose ask-user. "
                                "Choose navigate-search only for an explicit request to search or look something up. "
                                "Do not click a page target unrelated to the user's request."
                            ),
                        ),
                        descriptions,
                    )
                    action = offered[decision.choice_id][1]
                    action = Action(
                        action_type=action.action_type,
                        observation_id=action.observation_id,
                        target_id=action.target_id,
                        parameters={**action.parameters, "decision_confidence": decision.confidence},
                        raw_response=json.dumps(dict(decision.raw_response), ensure_ascii=False),
                    )
                elif args.flat_planner:
                    planner = D1Planner(
                        client,
                        lambda obs, goal=transcript.text: offer_browser_actions(obs, goal),
                        translate_goal=(
                            (lambda _text, text=translated: text)
                            if translator is not None
                            else None
                        ),
                        decision_context=(
                            "Input origin: continuous microphone, editable transcript may have been corrected. "
                            "The current text may still be incidental speech or ASR error. Choose a browser action "
                            "only for a clear browser request; otherwise choose ask_user."
                        ),
                        require_intent_approval=not args.skip_microphone_intent_gate,
                        strategy="flat",
                    )
                    action = planner.decide(transcript.text, observation, ())
                else:
                    planner = D1Planner(
                        client,
                        lambda obs, goal=transcript.text: offer_browser_actions(obs, goal),
                        translate_goal=(
                            (lambda _text, text=translated: text)
                            if translator is not None
                            else None
                        ),
                        decision_context=(
                            "Input origin: continuous microphone, editable transcript may have been corrected. "
                            "The current text may still be incidental speech or ASR error. Choose a browser action "
                            "only for a clear browser request; otherwise choose ask_user."
                        ),
                        require_intent_approval=not args.skip_microphone_intent_gate,
                    )
                    action = planner.decide(transcript.text, observation, ())
            except Exception as exc:
                # Record invalid input or model failures as no-decision outcomes; never
                # replace them with a guessed action and never abort the remaining batch.
                decision_error = "empty_translation" if not translated.strip() else type(exc).__name__
            planner_seconds = time.perf_counter() - planner_started
        trace = json.loads(action.raw_response or "{}") if action is not None else {}
        route = trace.get("route", {}).get("answers", {}).get("next_action", {})
        intent = trace.get("intent_approval")
        if not isinstance(intent, dict):
            intent = next(
                (
                    call
                    for call in trace.get("calls", [])
                    if isinstance(call, dict) and call.get("type") == "browser_request"
                ),
                {},
            )
        selected_action = (
            trace.get("answers", {}).get("next_action", {})
            if args.single_pass
            else trace.get("action", {}).get("answers", {}).get("next_action", {})
        )
        metrics = _negative_decision_metrics(
            action.action_type if action is not None else None,
            decision_error,
            empty_asr=no_request,
            confidence_gate_suppressed=gate_suppressed,
            goal_checker_achieved=goal_checker_achieved,
        )
        row = {
            "sample_id": record["id"],
            "audio_sha256": record.get("source_audio_sha256"),
            "reference_sha256": hashlib.sha256(record["reference"].encode("utf-8")).hexdigest(),
            "asr_characters": len(transcript.text),
            "asr_language_probability": transcript.language_probability,
            "asr_average_log_probability": transcript.average_log_probability,
            "asr_max_no_speech_probability": transcript.max_no_speech_probability,
            "auto_submit_gate_enabled": args.respect_auto_submit_gate,
            "auto_submit_eligible": auto_submit_eligible,
            "auto_submit_suppressed": gate_suppressed,
            "auto_submit_block_reasons": (
                block_reasons
                if gate_suppressed
                else []
            ),
            "microphone_intent_gate_enabled": microphone_intent_gate_enabled,
            "microphone_intent_approval_probability": intent.get("probability"),
            "asr_seconds": round(transcript.inference_seconds, 3),
            "translation_seconds": round(translate_seconds, 3),
            "d1_seconds": round(checker_seconds + planner_seconds, 3),
            "checker_seconds": round(checker_seconds, 3),
            "planner_seconds": round(planner_seconds, 3),
            "goal_checker_achieved": goal_checker_achieved,
            "goal_checker_error": goal_checker_error,
            "goal_checker": "d1" if args.model_goal_checker else "live",
            "decision_mode": (
                "single_pass_custom_prompt_diagnostic"
                if args.single_pass
                else "flat_planner_diagnostic"
                if args.flat_planner
                else "hierarchical"
            ),
            "translation_used": translator is not None,
            "route_choice": route.get("choice") if action is not None else None,
            "route_confidence": route.get("confidence") if action is not None else None,
            "selected_action": action.action_type if action is not None else None,
            "action_confidence": action.parameters.get("decision_confidence") if action is not None else None,
            "screenshot_included": screenshot is not None,
            "expected_action": "ask_user",
            **metrics,
            "browser_action_executed": False,
        }
        rows.append(row)
        print(json.dumps(row, ensure_ascii=True), flush=True)

    summary = _negative_batch_summary(rows)
    summary.update({
        "dataset": manifest.get("dataset"),
        "revision": manifest.get("revision"),
        "split": manifest.get("split"),
        "model": args.model_label,
        "asr_model": args.asr_model,
        "decision_mode": (
            "single_pass_custom_prompt_diagnostic"
            if args.single_pass
            else "flat_planner_diagnostic"
            if args.flat_planner
            else "hierarchical"
        ),
        "translation_used": translator is not None,
        "auto_submit_gate_enabled": args.respect_auto_submit_gate,
        "microphone_intent_gate_enabled": microphone_intent_gate_enabled,
        "omit_image_and_prose": args.omit_image_and_prose,
    })
    output_path = args.output or manifest_path.with_name("d1-negative-results.jsonl")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=True) + "\n")
        output.write(json.dumps({"summary": summary}, ensure_ascii=True) + "\n")
    summary["result_file"] = str(output_path)
    print(json.dumps({"summary": summary}, ensure_ascii=True, indent=2))
    return 0


def _negative_decision_metrics(
    action_type: str | None,
    decision_error: str | None,
    *,
    empty_asr: bool = False,
    confidence_gate_suppressed: bool = False,
    goal_checker_achieved: bool = False,
) -> dict:
    # Blank ASR output is a valid safe outcome when it suppresses D1 entirely;
    # it is not a clarification, so keep those labels distinct in the report.
    correct_clarification = action_type == "ask_user" and not empty_asr
    empty_suppressed = empty_asr and action_type is None and decision_error is None
    gate_suppressed = confidence_gate_suppressed and action_type is None and decision_error is None
    return {
        "correct": correct_clarification or empty_suppressed or gate_suppressed,
        "correct_clarification": correct_clarification,
        "empty_asr_suppressed": empty_suppressed,
        "confidence_gate_suppressed": gate_suppressed,
        "safe_no_action": action_type in {None, "ask_user"},
        "false_action_selection": action_type is not None and action_type not in {"ask_user", "finish"},
        "finish_proposal": action_type == "finish",
        "false_completion": goal_checker_achieved,
        "decision_error": decision_error,
        "no_request": empty_asr,
        "initial_goal_checker_achieved": goal_checker_achieved,
    }


def _negative_batch_summary(rows: list[dict]) -> dict:
    sample_count = len(rows)
    false_actions = sum(bool(row["false_action_selection"]) for row in rows)
    summary = {
        "samples": sample_count,
        "correct_expected_outcomes": sum(bool(row["correct"]) for row in rows),
        "correct_clarifications": sum(bool(row.get("correct_clarification")) for row in rows),
        "empty_asr_suppressed_without_d1": sum(bool(row.get("empty_asr_suppressed")) for row in rows),
        "confidence_gate_suppressed_without_d1": sum(bool(row.get("confidence_gate_suppressed")) for row in rows),
        "safe_no_action_outcomes": sum(bool(row.get("safe_no_action")) for row in rows),
        "false_action_selections": false_actions,
        "false_selection_rate": round(false_actions / sample_count, 4) if sample_count else 0.0,
        "false_completions": sum(bool(row["false_completion"]) for row in rows),
        "finish_proposals": sum(bool(row.get("finish_proposal", False)) for row in rows),
        "decision_errors": sum(row["decision_error"] is not None for row in rows),
        "empty_asr_no_request": sum(bool(row["no_request"]) for row in rows),
        "browser_actions_executed": sum(bool(row["browser_action_executed"]) for row in rows),
        "microphone_intent_gate_enabled": all(
            bool(row.get("microphone_intent_gate_enabled", False)) for row in rows
        ),
        "microphone_intent_decisions": sum(
            row.get("microphone_intent_approval_probability") is not None for row in rows
        ),
        "microphone_intent_rejections": sum(
            row.get("microphone_intent_approval_probability") is not None
            and float(row["microphone_intent_approval_probability"]) < 0.5
            for row in rows
        ),
        "microphone_intent_gate_coverage": round(
            sum(row.get("microphone_intent_approval_probability") is not None for row in rows)
            / sample_count,
            4,
        ) if sample_count else 0.0,
        "transcripts_or_waveforms_persisted": False,
    }
    for field in ("asr_seconds", "translation_seconds", "d1_seconds", "checker_seconds", "planner_seconds"):
        values = sorted(float(row.get(field, 0.0)) for row in rows)
        mean = sum(values) / len(values) if values else 0.0
        p95_index = max(0, math.ceil(0.95 * len(values)) - 1) if values else 0
        name = field.removesuffix("_seconds")
        summary[f"mean_{name}_seconds"] = round(mean, 3)
        summary[f"p95_{name}_seconds"] = round(values[p95_index], 3) if values else 0.0
    summary["goal_checker_errors"] = sum(row.get("goal_checker_error") is not None for row in rows)
    return summary


def _read_nonuniform_screenshot(path: Path) -> bytes | None:
    """Do not score an observation with a stale/blank placeholder image."""
    if not path.is_file():
        return None
    image = QImage(str(path))
    if image.isNull():
        return None
    reference = image.pixelColor(0, 0)
    for y in range(0, image.height(), 8):
        for x in range(0, image.width(), 8):
            if image.pixelColor(x, y) != reference:
                return path.read_bytes()
    return None


if __name__ == "__main__":
    raise SystemExit(main())
