"""Measure local ASR CER on a frozen audio manifest without logging transcripts."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import time
import unicodedata

import av
import numpy as np

from lightbrowse.app import resolve_models_directory
from lightbrowse.asr_assets import ASR_MODEL_ENV, installed_asr_model
from lightbrowse.speech import LocalJapaneseASR


def normalize_for_cer(text: str) -> str:
    """Normalize width/case and ignore whitespace and punctuation for Japanese CER."""
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return "".join(
        char for char in normalized
        if not char.isspace() and unicodedata.category(char)[0] not in {"P", "Z", "C"}
    )


def edit_distance(reference: str, hypothesis: str) -> int:
    if len(reference) < len(hypothesis):
        reference, hypothesis = hypothesis, reference
    previous = list(range(len(hypothesis) + 1))
    for ref_index, ref_char in enumerate(reference, 1):
        current = [ref_index]
        for hyp_index, hyp_char in enumerate(hypothesis, 1):
            current.append(min(
                current[-1] + 1,
                previous[hyp_index] + 1,
                previous[hyp_index - 1] + (ref_char != hyp_char),
            ))
        previous = current
    return previous[-1]


def read_mono_16khz(path: Path) -> np.ndarray:
    chunks = []
    with av.open(str(path)) as container:
        if not container.streams.audio:
            raise ValueError("audio file has no audio stream")
        resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
        for frame in container.decode(container.streams.audio[0]):
            chunks.extend(
                converted.to_ndarray().reshape(-1)
                for converted in resampler.resample(frame)
            )
        chunks.extend(
            converted.to_ndarray().reshape(-1)
            for converted in resampler.resample(None)
        )
    if not chunks:
        raise ValueError("audio decoded to an empty stream")
    return np.concatenate(chunks).astype(np.float32, copy=False)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model-size", choices=("base", "small"), default="base")
    args = parser.parse_args()
    raw_manifest = args.manifest.read_bytes()
    manifest = json.loads(raw_manifest)
    records = manifest.get("records")
    if not isinstance(records, list) or not records:
        parser.error("manifest must contain nonempty records")
    if args.output.exists():
        parser.error("output already exists; choose a new path")

    project_root = Path(__file__).resolve().parents[1]
    audio_digests: set[str] = set()
    for record in records:
        audio_path = (project_root / record["wav"]).resolve(strict=True)
        try:
            audio_path.relative_to(project_root)
        except ValueError:
            parser.error("manifest audio paths must stay inside the project")
        digest = hashlib.sha256(audio_path.read_bytes()).hexdigest()
        if digest != record.get("source_audio_sha256") or digest in audio_digests:
            parser.error("manifest contains changed or duplicate audio")
        audio_digests.add(digest)

    os.environ[ASR_MODEL_ENV] = args.model_size
    models_dir = resolve_models_directory(project_root)
    model_cache = (
        models_dir / "asr" if args.model_size == "base"
        else project_root / ".models" / "asr-small-evaluation"
    )
    asr = LocalJapaneseASR(
        model_id=installed_asr_model(model_cache),
        model_cache=model_cache,
    )
    per_sample = []
    total_edits = total_reference_chars = errors = 0
    latencies = []
    for record in records:
        audio_path = (project_root / record["wav"]).resolve(strict=True)
        reference = normalize_for_cer(record["reference"])
        started = time.perf_counter()
        try:
            samples = read_mono_16khz(audio_path)
            result = asr.transcribe(samples, 16000)
            hypothesis = normalize_for_cer(result.text)
            distance = edit_distance(reference, hypothesis)
            duration = time.perf_counter() - started
            total_edits += distance
            total_reference_chars += len(reference)
            latencies.append(duration)
            per_sample.append({
                "sample_id": record["id"],
                "audio_sha256": record["source_audio_sha256"],
                "reference_sha256": hashlib.sha256(reference.encode("utf-8")).hexdigest(),
                "hypothesis_sha256": hashlib.sha256(hypothesis.encode("utf-8")).hexdigest(),
                "reference_characters": len(reference),
                "hypothesis_characters": len(hypothesis),
                "edit_distance": distance,
                "cer": distance / len(reference) if reference else None,
                "language_probability": result.language_probability,
                "inference_seconds": result.inference_seconds,
                "end_to_end_seconds": duration,
            })
            print(f"{record['id']}: CER={distance / len(reference) if reference else 0:.3f}", flush=True)
        except Exception as exc:
            errors += 1
            per_sample.append({
                "sample_id": record["id"],
                "audio_sha256": record["source_audio_sha256"],
                "error_type": type(exc).__name__,
            })
            print(f"{record['id']}: error", flush=True)

    ordered_latencies = sorted(latencies)
    summary = {
        "samples": len(records),
        "successful": len(latencies),
        "model_size": args.model_size,
        "errors": errors,
        "normalized_reference_characters": total_reference_chars,
        "normalized_edit_distance": total_edits,
        "corpus_cer": total_edits / total_reference_chars if total_reference_chars else None,
        "mean_end_to_end_seconds": sum(latencies) / len(latencies) if latencies else None,
        "p95_end_to_end_seconds": ordered_latencies[max(0, math.ceil(0.95 * len(ordered_latencies)) - 1)]
        if ordered_latencies else None,
        "manifest_sha256": hashlib.sha256(raw_manifest).hexdigest(),
        "raw_audio_saved": False,
        "transcripts_saved": False,
    }
    payload = {"summary": summary, "samples": per_sample}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=True), flush=True)
    return 0 if errors == 0 and total_reference_chars > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
