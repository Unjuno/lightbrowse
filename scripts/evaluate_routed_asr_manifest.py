"""Evaluate the production Japanese/English ASR router on an audio manifest.

The report stores hashes and recognition metrics only; it never writes the
recognized text or audio. Use a development manifest for tuning, not a holdout.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import time

from lightbrowse.asr_assets import installed_asr_model, installed_japanese_asr_model
from lightbrowse.asr_assets import ASR_FILES
from lightbrowse.speech import (
    ASRResult,
    LanguageRoutedSpeechRecognizer,
    LocalSpeechRecognizer,
    ReazonJapaneseSpeechRecognizer,
    auto_submit_block_reasons,
    is_auto_submit_confident,
    normalize_speech_level,
)
try:
    from evaluate_hf_asr_manifest import edit_distance, normalize_for_cer, read_mono_16khz
except ImportError:  # imported as scripts.evaluate_routed_asr_manifest by pytest
    from scripts.evaluate_hf_asr_manifest import edit_distance, normalize_for_cer, read_mono_16khz


def resolve_audio_path(audio_root: Path, relative_path: str) -> Path:
    root = audio_root.resolve(strict=True)
    path = (root / relative_path).resolve(strict=True)
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError("manifest audio path escapes the supplied audio root") from exc
    if not path.is_file():
        raise ValueError("manifest audio entry is not a file")
    return path


def load_records(manifest_path: Path) -> tuple[bytes, list[dict]]:
    raw = manifest_path.read_bytes()
    payload = json.loads(raw)
    records = payload.get("records") if isinstance(payload, dict) else payload
    if not isinstance(records, list) or not records:
        raise ValueError("manifest must contain a nonempty record list")
    for index, record in enumerate(records):
        if not isinstance(record, dict) or not isinstance(record.get("reference"), str):
            raise ValueError(f"manifest record {index} must include a reference string")
        if not isinstance(record.get("audio", record.get("wav")), str):
            raise ValueError(f"manifest record {index} must include an audio path")
    return raw, records


def prepare_audio(samples, normalization: str):
    if normalization == "none":
        return samples
    if normalization == "speech":
        return normalize_speech_level(samples)
    raise ValueError(f"unsupported audio normalization: {normalization}")


def decision_eligibility(result: ASRResult) -> dict[str, object]:
    """Record the production hands-free gate without persisting either transcript."""
    reasons = list(auto_submit_block_reasons(result))
    if result.requires_review:
        reasons.insert(0, "independent_recognizers_disagree")
    return {
        "requires_review": bool(result.requires_review),
        "auto_submit_eligible": bool(is_auto_submit_confident(result)),
        "block_reasons": reasons,
    }


def resolve_whisper_model(model_cache: Path, model_path: Path | None) -> tuple[str, Path]:
    """Resolve the pinned app model or an explicit local snapshot for diagnostics."""
    if model_path is None:
        return installed_asr_model(model_cache), model_cache.resolve()
    resolved = model_path.resolve(strict=True)
    missing = [name for name in ASR_FILES if not (resolved / name).is_file()]
    if missing:
        raise ValueError(f"model path is missing required files: {', '.join(missing)}")
    return str(resolved), resolved.parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("audio_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model-store", type=Path, required=True,
                        help="Root containing asr/ Whisper and Reazon snapshots")
    parser.add_argument("--backend", choices=("router", "whisper", "reazon-ja"), default="router")
    parser.add_argument("--whisper-model-path", type=Path,
                        help="Explicit local CTranslate2 snapshot for diagnostic comparison")
    parser.add_argument("--normalization", choices=("none", "speech"), default="none",
                        help="Compare the current app speech-level normalization with raw audio")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists; choose a new path")
    raw_manifest, records = load_records(args.manifest)
    audio_root = args.audio_root.resolve(strict=True)
    model_store = args.model_store.resolve(strict=True)
    whisper_cache = model_store / "asr"
    whisper_path, resolved_whisper_cache = resolve_whisper_model(
        whisper_cache, args.whisper_model_path
    )
    japanese_path = installed_japanese_asr_model(whisper_cache)
    whisper = LocalSpeechRecognizer(
        model_id=whisper_path,
        model_cache=resolved_whisper_cache,
        local_files_only=True,
    )
    japanese = ReazonJapaneseSpeechRecognizer(japanese_path)
    recognizer = {
        "router": lambda: LanguageRoutedSpeechRecognizer(whisper, japanese),
        "whisper": lambda: whisper,
        "reazon-ja": lambda: japanese,
    }[args.backend]()
    print("Warming local ASR models", flush=True)
    recognizer.warm_up()

    rows = []
    audio_hashes: set[str] = set()
    total_edits = total_reference_chars = 0
    category_totals: dict[str, dict[str, int]] = {}
    decision_totals: dict[str, dict[str, int]] = {}
    latencies = []
    for index, record in enumerate(records):
        audio_path = resolve_audio_path(audio_root, record.get("audio", record.get("wav")))
        digest = hashlib.sha256(audio_path.read_bytes()).hexdigest()
        if digest in audio_hashes:
            raise ValueError("manifest contains duplicate audio")
        audio_hashes.add(digest)
        reference = normalize_for_cer(record["reference"])
        started = time.perf_counter()
        samples = prepare_audio(read_mono_16khz(audio_path), args.normalization)
        result = recognizer.transcribe(samples, 16000)
        elapsed = time.perf_counter() - started
        hypothesis = normalize_for_cer(result.text)
        edits = edit_distance(reference, hypothesis)
        ref_chars = len(reference)
        total_edits += edits
        total_reference_chars += ref_chars
        latencies.append(elapsed)
        category = str(record.get("category", "unspecified"))
        aggregate = category_totals.setdefault(category, {"samples": 0, "edits": 0, "reference_characters": 0})
        aggregate["samples"] += 1
        aggregate["edits"] += edits
        aggregate["reference_characters"] += ref_chars
        eligibility = decision_eligibility(result)
        decisions = decision_totals.setdefault(
            category, {"samples": 0, "auto_submit_eligible": 0, "requires_review": 0}
        )
        decisions["samples"] += 1
        decisions["auto_submit_eligible"] += int(eligibility["auto_submit_eligible"])
        decisions["requires_review"] += int(eligibility["requires_review"])
        rows.append({
            "sample_id": str(record.get("id", f"sample-{index + 1:03d}")),
            "category": category,
            "audio_sha256": digest,
            "reference_sha256": hashlib.sha256(reference.encode("utf-8")).hexdigest(),
            "hypothesis_sha256": hashlib.sha256(hypothesis.encode("utf-8")).hexdigest(),
            "reference_characters": ref_chars,
            "hypothesis_characters": len(hypothesis),
            "edit_distance": edits,
            "cer": edits / ref_chars if ref_chars else None,
            "language": result.language,
            "language_probability": result.language_probability,
            **eligibility,
            "inference_seconds": result.inference_seconds,
            "end_to_end_seconds": elapsed,
        })
        print(f"{category} {index + 1}/{len(records)}: CER={edits / ref_chars if ref_chars else 0:.3f}; language={result.language}", flush=True)

    sorted_latencies = sorted(latencies)
    summary = {
        "samples": len(rows),
        "backend": args.backend,
        "normalization": args.normalization,
        "normalized_reference_characters": total_reference_chars,
        "normalized_edit_distance": total_edits,
        "corpus_cer": total_edits / total_reference_chars if total_reference_chars else None,
        "mean_end_to_end_seconds": sum(latencies) / len(latencies),
        "p95_end_to_end_seconds": sorted_latencies[max(0, math.ceil(0.95 * len(sorted_latencies)) - 1)],
        "categories": {
            category: {
                **totals,
                "cer": totals["edits"] / totals["reference_characters"] if totals["reference_characters"] else None,
                "auto_submit_eligible": decision_totals[category]["auto_submit_eligible"],
                "requires_review": decision_totals[category]["requires_review"],
            }
            for category, totals in sorted(category_totals.items())
        },
        "auto_submit_eligible_samples": sum(
            totals["auto_submit_eligible"] for totals in decision_totals.values()
        ),
        "requires_review_samples": sum(
            totals["requires_review"] for totals in decision_totals.values()
        ),
        "manifest_sha256": hashlib.sha256(raw_manifest).hexdigest(),
        "raw_audio_saved": False,
        "transcripts_saved": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"summary": summary, "samples": rows}, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
