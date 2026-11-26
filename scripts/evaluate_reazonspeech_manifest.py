"""Measure local ReazonSpeech K2 ASR CER without persisting transcripts."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import time

try:
    from scripts.evaluate_hf_asr_manifest import edit_distance, normalize_for_cer, read_mono_16khz
except ModuleNotFoundError:  # Support direct `python scripts/evaluate_reazonspeech_manifest.py` execution.
    from evaluate_hf_asr_manifest import edit_distance, normalize_for_cer, read_mono_16khz


MODEL_REPO = "reazon-research/reazonspeech-k2-v2"
MODEL_REVISION = "291488c8151be24d7da4bf7af26e533fad96e407"
MODEL_FILES = (
    "encoder-epoch-99-avg-1.int8.onnx",
    "decoder-epoch-99-avg-1.int8.onnx",
    "joiner-epoch-99-avg-1.int8.onnx",
    "tokens.txt",
)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model-dir", type=Path, default=Path(".models/reazonspeech-k2-v2-onnx"))
    parser.add_argument("--num-threads", type=int, default=4)
    args = parser.parse_args()
    if args.num_threads < 1:
        parser.error("--num-threads must be positive")
    if args.output.exists():
        parser.error("output already exists; choose a new path")

    root = Path(__file__).resolve().parents[1]
    model_dir = (root / args.model_dir).resolve(strict=True)
    manifest_bytes = args.manifest.read_bytes()
    manifest = json.loads(manifest_bytes)
    records = manifest.get("records")
    if not isinstance(records, list) or not records:
        parser.error("manifest must contain nonempty records")
    model_paths = {name: model_dir / name for name in MODEL_FILES}
    for path in model_paths.values():
        if not path.is_file():
            parser.error(f"model file is missing: {path.name}")

    hashes = set()
    audio_paths = []
    for record in records:
        path = (root / record["wav"]).resolve(strict=True)
        try:
            path.relative_to(root)
        except ValueError:
            parser.error("manifest audio paths must stay inside the project")
        digest = file_sha256(path)
        if digest != record.get("source_audio_sha256") or digest in hashes:
            parser.error("manifest contains changed or duplicate audio")
        hashes.add(digest)
        audio_paths.append(path)

    load_started = time.perf_counter()
    import sherpa_onnx

    recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(model_paths[MODEL_FILES[0]]),
        decoder=str(model_paths[MODEL_FILES[1]]),
        joiner=str(model_paths[MODEL_FILES[2]]),
        tokens=str(model_paths[MODEL_FILES[3]]),
        num_threads=args.num_threads,
        sample_rate=16000,
        feature_dim=80,
        provider="cpu",
    )
    model_load_seconds = time.perf_counter() - load_started

    per_sample = []
    total_edits = total_reference_chars = 0
    latencies = []
    errors = 0
    for record, audio_path in zip(records, audio_paths, strict=True):
        reference = normalize_for_cer(record["reference"])
        started = time.perf_counter()
        try:
            samples = read_mono_16khz(audio_path)
            stream = recognizer.create_stream()
            stream.accept_waveform(16000, samples)
            recognizer.decode_stream(stream)
            recognition = stream.result
            hypothesis = normalize_for_cer(recognition.text)
            distance = edit_distance(reference, hypothesis)
            elapsed = time.perf_counter() - started
            token_log_probs = [float(value) for value in recognition.ys_log_probs]
            total_edits += distance
            total_reference_chars += len(reference)
            latencies.append(elapsed)
            per_sample.append({
                "sample_id": record["id"],
                "audio_sha256": record["source_audio_sha256"],
                "reference_sha256": hashlib.sha256(reference.encode("utf-8")).hexdigest(),
                "hypothesis_sha256": hashlib.sha256(hypothesis.encode("utf-8")).hexdigest(),
                "reference_characters": len(reference),
                "hypothesis_characters": len(hypothesis),
                "edit_distance": distance,
                "cer": distance / len(reference) if reference else None,
                "token_count": len(recognition.tokens),
                "mean_token_log_probability": (
                    sum(token_log_probs) / len(token_log_probs) if token_log_probs else None
                ),
                "minimum_token_log_probability": min(token_log_probs) if token_log_probs else None,
                "end_to_end_seconds": elapsed,
            })
            print(json.dumps({"sample_id": record["id"], "cer": distance / len(reference) if reference else 0}, ensure_ascii=True), flush=True)
        except Exception as exc:
            errors += 1
            per_sample.append({
                "sample_id": record["id"],
                "audio_sha256": record["source_audio_sha256"],
                "error_type": type(exc).__name__,
            })
            print(json.dumps({"sample_id": record["id"], "error": type(exc).__name__}, ensure_ascii=True), flush=True)

    ordered = sorted(latencies)
    summary = {
        "samples": len(records),
        "successful": len(latencies),
        "errors": errors,
        "normalized_reference_characters": total_reference_chars,
        "normalized_edit_distance": total_edits,
        "corpus_cer": total_edits / total_reference_chars if total_reference_chars else None,
        "mean_end_to_end_seconds": sum(latencies) / len(latencies) if latencies else None,
        "p95_end_to_end_seconds": ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)] if ordered else None,
        "model_load_seconds": model_load_seconds,
        "num_threads": args.num_threads,
        "model_repo": MODEL_REPO,
        "model_revision": MODEL_REVISION,
        "model_license": "apache-2.0",
        "model_file_sha256": {name: file_sha256(path) for name, path in model_paths.items()},
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "raw_audio_saved": False,
        "transcripts_saved": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"summary": summary, "samples": per_sample}, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=True), flush=True)
    return 0 if errors == 0 and total_reference_chars > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
