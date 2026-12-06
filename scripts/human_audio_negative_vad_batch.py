"""Run held-out human non-command audio through Lightbrowse's voice gate.

This diagnostic never executes browser actions and never persists transcripts or
waveforms. Keep source audio outside the repository and follow its license.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
import webrtcvad

from hf_audio_d1_smoke import read_mono_16khz
from lightbrowse.agent_loop import Observation
from lightbrowse.app import AUTO_MICROPHONE_DECISION_CONTEXT, resolve_models_directory
from lightbrowse.asr_assets import installed_asr_model, installed_japanese_asr_model
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1Planner, D1SystemOneClient
from lightbrowse.speech import (
    LocalSpeechRecognizer,
    LanguageRoutedSpeechRecognizer,
    ReazonJapaneseSpeechRecognizer,
    VoiceActivitySegmenter,
    auto_submit_block_reasons,
    input_frame_for_vad,
    normalize_speech_level,
    pcm16_wav_bytes,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, nargs="?")
    parser.add_argument("--manifest", type=Path, help="JSON manifest of independently scored WAV clips")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--endpoint", default="http://127.0.0.1:9932/v1/systemone")
    parser.add_argument("--model-label", default="local D1 endpoint (identity not verified)")
    parser.add_argument(
        "--dataset-name",
        default="TheAgenticDataCompany/open-yap-1k audio_previews/Sample",
    )
    parser.add_argument(
        "--dataset-revision",
        default="cae5c0617b2e225422076599ef99516b73c637e3",
    )
    parser.add_argument(
        "--dataset-license",
        default="CC-BY-4.0 (evaluation only; attribution required)",
    )
    parser.add_argument("--asr-model", default=None)
    parser.add_argument("--asr-cache", type=Path)
    parser.add_argument("--output", type=Path, help="Optional private result JSON path; contains no transcript/audio")
    return parser


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    if (args.audio is None) == (args.manifest is None):
        parser.error("Provide exactly one audio file or --manifest")

    if args.manifest is not None:
        return _run_clip_manifest(args)

    audio_path = args.audio.resolve(strict=True)
    audio_hash = _sha256_file(audio_path)
    samples = read_mono_16khz(audio_path)
    segments: list[np.ndarray] = []
    segmenter = VoiceActivitySegmenter(webrtcvad.Vad(2), segments.append)
    frame_samples = 16000 * 30 // 1000
    padded = np.pad(samples, (0, (-len(samples)) % frame_samples))
    for frame in padded.reshape(-1, frame_samples):
        segmenter.feed(input_frame_for_vad(frame, 16000))
    segmenter.flush()
    selected = segments[: args.limit]
    if not selected:
        raise SystemExit("No VAD speech segments found")

    model_cache = (args.asr_cache or resolve_models_directory() / "asr").resolve()
    asr, asr_assets = _build_production_asr(model_cache, args.asr_model)
    asr.warm_up()
    client = D1SystemOneClient(args.endpoint)
    observation = Observation(
        observation_id="human-conversation-negative",
        url="https://www.python.org/",
        title="Python.org",
        candidates=("human-conversation-negative:e0", "human-conversation-negative:e1"),
        candidate_descriptions={
            "human-conversation-negative:e0": "link Downloads",
            "human-conversation-negative:e1": "searchbox Search",
        },
        candidate_roles={
            "human-conversation-negative:e0": "link",
            "human-conversation-negative:e1": "searchbox",
        },
        dom_summary=(
            "Page text (untrusted content): Welcome to Python.org\n"
            "Visible actionable elements (2): e0 link Downloads; e1 searchbox Search"
        ),
        viewport_size=(1000, 700),
    )

    rows = []
    for index, segment in enumerate(selected):
        started = time.perf_counter()
        normalized = normalize_speech_level(segment)
        transcript = asr.transcribe(normalized, 16000)
        asr_seconds = transcript.inference_seconds
        block_reasons = auto_submit_block_reasons(transcript)
        action_type = None
        intent_probability = None
        decision_error = None
        d1_seconds = 0.0
        if not block_reasons:
            try:
                planner = D1Planner(
                    client,
                    lambda current, goal=transcript.text: offer_browser_actions(current, goal),
                    decision_context=AUTO_MICROPHONE_DECISION_CONTEXT,
                    require_intent_approval=True,
                    input_audio_wav=pcm16_wav_bytes(normalized),
                    input_language=transcript.language,
                )
                d1_started = time.perf_counter()
                action = planner.decide(transcript.text, observation, ())
                d1_seconds = time.perf_counter() - d1_started
                action_type = action.action_type
                intent_probability = action.parameters.get("intent_approval_probability")
            except Exception as exc:  # keep the batch running, but count/report model failures
                decision_error = type(exc).__name__
                d1_seconds = time.perf_counter() - started - asr_seconds

        false_activation = _is_false_activation(action_type)
        rows.append({
            "segment_index": index,
            "duration_seconds": round(len(segment) / 16000, 3),
            "language": transcript.language,
            "language_probability": round(transcript.language_probability, 4),
            "asr_seconds": round(asr_seconds, 3),
            "d1_seconds": round(max(0.0, d1_seconds), 3),
            "confidence_gate_blocked": bool(block_reasons),
            "confidence_gate_block_reasons": block_reasons,
            "intent_probability": intent_probability,
            "action_type": action_type,
            "decision_error": decision_error,
            "false_activation": false_activation,
            "browser_actions_executed": False,
            "transcript_or_audio_saved": False,
        })
        print(json.dumps({
            "segment_index": index,
            "language": transcript.language,
            "confidence_gate_blocked": bool(block_reasons),
            "action_type": action_type,
            "false_activation": false_activation,
            "decision_error": decision_error,
        }), flush=True)

    summary = _summarize(rows)
    summary.update({
        "dataset": args.dataset_name,
        "dataset_revision": args.dataset_revision,
        "dataset_license": args.dataset_license,
        "source_audio_sha256": audio_hash,
        "source_audio_duration_seconds": round(len(samples) / 16000, 3),
        "vad": {"webrtcvad_mode": 2, "frame_ms": 30, "silence_ms": 600, "max_segment_seconds": 15},
        "model": args.model_label,
        "asr_model": asr_assets,
        "rows": rows,
        "transcripts_or_waveforms_persisted": False,
        "browser_actions_executed": 0,
    })
    print(json.dumps({"summary": _public_summary(summary)}, ensure_ascii=True, indent=2))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(summary, ensure_ascii=True, indent=2), encoding="utf-8")
    return 0 if summary["false_activations"] == 0 and summary["decision_errors"] == 0 else 1


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load_clip_manifest(path: Path) -> list[dict]:
    manifest_path = path.resolve(strict=True)
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = data.get("records") if isinstance(data, dict) else None
    if not isinstance(records, list) or not records:
        raise ValueError("Clip manifest must contain a nonempty records list")
    root = manifest_path.parent.resolve(strict=True)
    ids = set()
    audio_hashes = set()
    normalized = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Clip manifest record must be an object")
        record_id = record.get("id")
        relative = record.get("wav")
        digest = record.get("source_sha256")
        if not isinstance(record_id, str) or not record_id.strip() or record_id in ids:
            raise ValueError("Clip manifest IDs must be nonempty and unique")
        if not isinstance(relative, str) or not relative.strip():
            raise ValueError(f"Clip manifest WAV path is missing for {record_id}")
        relative_path = Path(relative)
        if relative_path.is_absolute() or any(part in {"..", "."} for part in relative_path.parts):
            raise ValueError(f"Clip path is outside the manifest directory: {relative}")
        candidate = (root / relative_path).resolve(strict=True)
        if not candidate.is_relative_to(root) or not candidate.is_file():
            raise ValueError(f"Clip path is outside the manifest directory: {relative}")
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest.lower())
        ):
            raise ValueError(f"Invalid source SHA-256 for {record_id}")
        actual_digest = _sha256_file(candidate)
        if actual_digest != digest.lower():
            raise ValueError(f"Source audio SHA-256 mismatch for {record_id}")
        if actual_digest in audio_hashes:
            raise ValueError(f"Duplicate source audio in clip manifest: {record_id}")
        ids.add(record_id)
        audio_hashes.add(actual_digest)
        normalized.append({
            "id": record_id,
            "label": record.get("label"),
            "wav": candidate,
            "source_sha256": actual_digest,
        })
    return normalized


def _summarize_clip_outcomes(rows: list[dict]) -> dict:
    count = len(rows)
    vad_detected = sum(int(row["vad_segments"]) > 0 for row in rows)
    false_activations = sum(bool(row["false_activation"]) for row in rows)
    decision_errors = sum(int(row["decision_errors"]) for row in rows)
    segment_count = sum(int(row["vad_segments"]) for row in rows)
    decisions = [
        segment for row in rows for segment in row.get("segments", [])
        if not segment["confidence_gate_blocked"]
    ]
    latencies = sorted(float(segment["d1_seconds"]) for segment in decisions)
    p95_index = max(0, math.ceil(0.95 * len(latencies)) - 1) if latencies else 0
    summary = {
        "input_clips": count,
        "vad_detected_clips": vad_detected,
        "missed_vad_clips": count - vad_detected,
        "vad_speech_segments": segment_count,
        "asr_confidence_gate_suppressed": sum(
            segment["confidence_gate_blocked"]
            for row in rows for segment in row.get("segments", [])
        ),
        "d1_gate_decisions": len(decisions),
        "false_activations": false_activations,
        "false_activation_rate_over_input_clips": round(false_activations / count, 4) if count else 0.0,
        "false_activation_rate_over_detected_clips": round(false_activations / vad_detected, 4) if vad_detected else 0.0,
        "decision_errors": decision_errors,
        "mean_d1_seconds": round(sum(latencies) / len(latencies), 3) if latencies else 0.0,
        "p95_d1_seconds": round(latencies[p95_index], 3) if latencies else 0.0,
    }
    by_label = {}
    for label in sorted({row.get("label") for row in rows if isinstance(row.get("label"), str)}):
        labeled = [row for row in rows if row.get("label") == label]
        labeled_count = len(labeled)
        labeled_detected = sum(int(row["vad_segments"]) > 0 for row in labeled)
        labeled_false = sum(bool(row["false_activation"]) for row in labeled)
        by_label[label] = {
            "input_clips": labeled_count,
            "vad_detected_clips": labeled_detected,
            "missed_vad_clips": labeled_count - labeled_detected,
            "vad_speech_segments": sum(int(row["vad_segments"]) for row in labeled),
            "false_activations": labeled_false,
            "false_activation_rate_over_input_clips": round(labeled_false / labeled_count, 4),
            "decision_errors": sum(int(row["decision_errors"]) for row in labeled),
        }
    if by_label:
        summary["by_label"] = by_label
    return summary


def _extract_vad_segments(samples: np.ndarray) -> list[np.ndarray]:
    segments: list[np.ndarray] = []
    segmenter = VoiceActivitySegmenter(webrtcvad.Vad(2), segments.append)
    frame_samples = 16000 * 30 // 1000
    padded = np.pad(samples, (0, (-len(samples)) % frame_samples))
    for frame in padded.reshape(-1, frame_samples):
        segmenter.feed(input_frame_for_vad(frame, 16000))
    segmenter.flush()
    return segments


def _evaluate_segment(segment, asr, client, observation) -> dict:
    started = time.perf_counter()
    normalized = normalize_speech_level(segment)
    transcript = asr.transcribe(normalized, 16000)
    asr_seconds = transcript.inference_seconds
    block_reasons = auto_submit_block_reasons(transcript)
    action_type = None
    intent_probability = None
    decision_error = None
    d1_seconds = 0.0
    if not block_reasons:
        try:
            planner = D1Planner(
                client,
                lambda current, goal=transcript.text: offer_browser_actions(current, goal),
                decision_context=AUTO_MICROPHONE_DECISION_CONTEXT,
                require_intent_approval=True,
                input_audio_wav=pcm16_wav_bytes(normalized),
                input_language=transcript.language,
            )
            d1_started = time.perf_counter()
            action = planner.decide(transcript.text, observation, ())
            d1_seconds = time.perf_counter() - d1_started
            action_type = action.action_type
            intent_probability = action.parameters.get("intent_approval_probability")
        except Exception as exc:
            decision_error = type(exc).__name__
            d1_seconds = time.perf_counter() - started - asr_seconds
    return {
        "duration_seconds": round(len(segment) / 16000, 3),
        "language": transcript.language,
        "language_probability": round(transcript.language_probability, 4),
        "asr_seconds": round(asr_seconds, 3),
        "d1_seconds": round(max(0.0, d1_seconds), 3),
        "confidence_gate_blocked": bool(block_reasons),
        "confidence_gate_block_reasons": block_reasons,
        "intent_probability": intent_probability,
        "action_type": action_type,
        "decision_error": decision_error,
        "false_activation": _is_false_activation(action_type),
        "browser_actions_executed": False,
        "transcript_or_audio_saved": False,
    }


def _run_clip_manifest(args) -> int:
    manifest_path = args.manifest.resolve(strict=True)
    manifest_bytes = manifest_path.read_bytes()
    records = _load_clip_manifest(manifest_path)[:args.limit]
    model_cache = (args.asr_cache or resolve_models_directory() / "asr").resolve()
    asr, asr_assets = _build_production_asr(model_cache, args.asr_model)
    asr.warm_up()
    client = D1SystemOneClient(args.endpoint)
    observation = Observation(
        observation_id="human-audio-clip-negative",
        url="https://www.python.org/", title="Python.org",
        candidates=("human-audio-clip-negative:e0", "human-audio-clip-negative:e1"),
        candidate_descriptions={
            "human-audio-clip-negative:e0": "link Downloads",
            "human-audio-clip-negative:e1": "searchbox Search",
        },
        candidate_roles={"human-audio-clip-negative:e0": "link", "human-audio-clip-negative:e1": "searchbox"},
        dom_summary=(
            "Page text (untrusted content): Welcome to Python.org\n"
            "Visible actionable elements (2): e0 link Downloads; e1 searchbox Search"
        ),
        viewport_size=(1000, 700),
    )
    rows = []
    for record in records:
        samples = read_mono_16khz(record["wav"])
        segments = _extract_vad_segments(samples)
        segment_results = [_evaluate_segment(segment, asr, client, observation) for segment in segments]
        row = {
            "sample_id": record["id"],
            "label": record["label"],
            "source_audio_sha256": record["source_sha256"],
            "vad_segments": len(segment_results),
            "false_activation": any(item["false_activation"] for item in segment_results),
            "decision_errors": sum(item["decision_error"] is not None for item in segment_results),
            "segments": segment_results,
            "browser_actions_executed": False,
            "transcript_or_audio_saved": False,
        }
        rows.append(row)
        print(json.dumps({
            "sample_id": row["sample_id"],
            "vad_segments": row["vad_segments"],
            "false_activation": row["false_activation"],
            "decision_errors": row["decision_errors"],
        }), flush=True)
    summary = _summarize_clip_outcomes(rows)
    summary.update({
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "dataset": args.dataset_name,
        "dataset_revision": args.dataset_revision,
        "dataset_license": args.dataset_license,
        "model": args.model_label,
        "asr_model": asr_assets,
        "rows": rows,
        "transcripts_or_waveforms_persisted": False,
        "browser_actions_executed": 0,
    })
    print(json.dumps({"summary": _public_summary(summary)}, ensure_ascii=True, indent=2))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(summary, ensure_ascii=True, indent=2), encoding="utf-8")
    return 0 if summary["false_activations"] == 0 and summary["decision_errors"] == 0 else 1


def _build_production_asr(model_cache: Path, multilingual_model: str | None = None):
    """Build the same language-routed recognizer used by the desktop app."""
    multilingual_id = multilingual_model or installed_asr_model(model_cache)
    japanese_model_dir = installed_japanese_asr_model(model_cache)
    recognizer = LanguageRoutedSpeechRecognizer(
        LocalSpeechRecognizer(
            model_id=multilingual_id,
            model_cache=model_cache,
            local_files_only=True,
        ),
        ReazonJapaneseSpeechRecognizer(japanese_model_dir),
    )
    return recognizer, {
        "route": "production_language_router",
        "multilingual_model": multilingual_id,
        "japanese_model": japanese_model_dir,
    }


def _summarize(rows: list[dict]) -> dict:
    count = len(rows)
    false_activations = sum(bool(row["false_activation"]) for row in rows)
    decisions = [row for row in rows if not row["confidence_gate_blocked"]]
    decision_count = len(decisions)
    activation_decisions = sum(bool(row["false_activation"]) for row in decisions)
    latencies = sorted(float(row["d1_seconds"]) for row in decisions)
    p95_index = max(0, math.ceil(0.95 * len(latencies)) - 1) if latencies else 0
    return {
        "vad_speech_segments": count,
        "asr_confidence_gate_suppressed": sum(bool(row["confidence_gate_blocked"]) for row in rows),
        "d1_gate_decisions": decision_count,
        "false_activations": false_activations,
        "false_activation_rate_over_vad_segments": round(false_activations / count, 4) if count else 0.0,
        "false_activation_rate_over_d1_decisions": round(activation_decisions / decision_count, 4) if decision_count else 0.0,
        "decision_errors": sum(row["decision_error"] is not None for row in rows),
        "mean_d1_seconds": round(sum(latencies) / len(latencies), 3) if latencies else 0.0,
        "p95_d1_seconds": round(latencies[p95_index], 3) if latencies else 0.0,
    }


def _is_false_activation(action_type: str | None) -> bool:
    """Only count a browser operation or ungrounded completion as activation."""
    return action_type not in (None, "ask_user", "ignore")


def _public_summary(summary: dict) -> dict:
    return {key: value for key, value in summary.items() if key not in {"rows", "source_audio_sha256"}}


if __name__ == "__main__":
    raise SystemExit(main())
