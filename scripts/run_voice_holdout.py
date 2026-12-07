"""Run the frozen consented-human voice set through the production voice path.

All audio remains in the selected external data directory. Result files contain
only opaque record IDs, hashes, aggregate recognition metrics, and independently
observed fixture evidence; transcripts and audio are never copied to the repo.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from typing import Any

try:
    from lightbrowse.voice_fixtures import VOICE_FIXTURE_CONTRACTS_SHA256, voice_fixture_contract
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from lightbrowse.voice_fixtures import VOICE_FIXTURE_CONTRACTS_SHA256, voice_fixture_contract


def _audio_path(root: Path, record: dict[str, Any]) -> Path:
    name = record.get("audio")
    if not isinstance(name, str):
        raise ValueError("each speech record must reference a relative WAV")
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts or "\\" in name or ":" in name:
        raise ValueError("speech audio path must remain inside the selected data root")
    path = (root.joinpath(*relative.parts)).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError("speech audio path resolves outside the selected data root") from exc
    return path


def validate_holdout(manifest: dict[str, Any], data_root: str | Path) -> tuple[Path, list[dict[str, Any]]]:
    """Validate the immutable test input and all audio hashes before starting models."""
    from scripts.record_voice_holdout import LANGUAGE_PROMPTS, load_positive_prompts, validate_data_root

    root = validate_data_root(Path(data_root))
    if (manifest.get("split") != "held-out"
            or manifest.get("fixture_contracts_sha256") != VOICE_FIXTURE_CONTRACTS_SHA256):
        raise ValueError("input must be a held-out manifest frozen against the current voice contracts")
    records = manifest.get("records")
    if not isinstance(records, list) or not records:
        raise ValueError("held-out manifest must contain records")
    ids: set[str] = set()
    hashes: set[str] = set()
    frozen_prompts = {
        language: dict(load_positive_prompts(language))
        for language in LANGUAGE_PROMPTS
    }
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("held-out records must be objects")
        record_id = record.get("id")
        language = record.get("language")
        kind = record.get("kind")
        if (not isinstance(record_id, str) or not record_id or record_id in ids
                or language not in {"ja", "en"} or kind not in {"positive", "negative", "unknown"}):
            raise ValueError("held-out record identity, language, or kind is invalid")
        if (record.get("is_human_speech") is not True
                or record.get("source_type") not in {"user_recorded", "licensed_corpus"}
                or record.get("rights_basis") not in {"speaker_consent", "dataset_license"}
                or not isinstance(record.get("rights_reference"), str)
                or not record["rights_reference"].strip()
                or not isinstance(record.get("speaker_id"), str)
                or not re.fullmatch(r"spk[-_][A-Za-z0-9_-]{1,48}", record["speaker_id"])):
            raise ValueError("held-out records require human origin, a rights basis, and a pseudonymous speaker ID")
        ids.add(record_id)
        path = _audio_path(root, record)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        expected_digest = record.get("audio_sha256")
        if digest != expected_digest or digest in hashes:
            raise ValueError(f"record {record_id} audio is missing, changed, or duplicated")
        hashes.add(digest)
        if kind == "positive":
            fixture_id = record.get("fixture_id")
            prompt_id = record.get("prompt_id")
            if (record.get("prompt_id") != fixture_id
                    or prompt_id not in frozen_prompts[language]
                    or record.get("reference") != frozen_prompts[language].get(prompt_id)
                    or not isinstance(record.get("reference"), str)
                    or hashlib.sha256(record["reference"].encode("utf-8")).hexdigest()
                    != record.get("reference_sha256")):
                raise ValueError(f"record {record_id} prompt or reference hash is invalid")
            voice_fixture_contract(fixture_id, language)
        else:
            if record.get("reference_sha256") != hashlib.sha256(b"").hexdigest():
                raise ValueError(f"negative record {record_id} must not carry a transcript")
            if record.get("negative_condition") not in {"conversation", "ambient_noise"}:
                raise ValueError(f"negative record {record_id} has an invalid condition")
    return root, records


def _failure_row(record: dict[str, Any], reason: str) -> dict[str, Any]:
    positive = record["kind"] == "positive"
    row = {
        "id": record["id"], "language": record["language"], "kind": record["kind"],
        "speaker_id": record["speaker_id"], "fixture_id": record.get("fixture_id"),
        "audio_sha256": record["audio_sha256"],
        "reference_sha256": record["reference_sha256"],
        "recognized_language": "und", "asr_seconds": 0.0, "end_to_end_seconds": 0.0,
        "reference_characters": len(record.get("reference", "")) if positive else 0,
        "edit_distance": len(record.get("reference", "")) if positive else 0,
        "goal_verified": False, "fixture_evidence": None, "action_count": 0,
        "model_trace_count": 0, "d1_decision_count": 0,
        "clarification": False, "held_for_review": False,
        "runner_error": reason,
    }
    if not positive:
        row["negative_condition"] = record["negative_condition"]
    return row


def run_record(record: dict[str, Any], audio_path: Path, *, timeout_seconds: float = 120.0) -> dict[str, Any]:
    """Run one clip, discarding child stdout except its sanitized final result line."""
    script = Path(__file__).with_name("voice_window_smoke.py")
    command = [sys.executable, str(script), str(audio_path)]
    if record["kind"] == "positive":
        command.extend(("--voice-fixture-id", record["fixture_id"], "--record-id", record["id"],
                        "--reference-text", record["reference"]))
    else:
        command.extend(("--idle", "--record-id", record["id"]))
    environment = os.environ.copy()
    try:
        process = subprocess.run(command, capture_output=True, text=True, timeout=timeout_seconds,
                                 check=False, env=environment)
    except subprocess.TimeoutExpired:
        return _failure_row(record, "voice path timeout")
    payload = None
    for line in reversed(process.stdout.splitlines()):
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and candidate.get("record_id") == record["id"]:
            payload = candidate
            break
    if payload is None:
        # Never echo stderr or stdout: those may contain user speech or paths.
        return _failure_row(record, "voice path returned no sanitized result")
    reference = record.get("reference", "")
    row = {
        "id": record["id"], "language": record["language"], "kind": record["kind"],
        "speaker_id": record["speaker_id"], "fixture_id": record.get("fixture_id"),
        "audio_sha256": record["audio_sha256"], "reference_sha256": record["reference_sha256"],
        "recognized_language": payload.get("recognized_language", "und"),
        "asr_seconds": _finite_nonnegative(payload.get("asr_seconds")),
        "end_to_end_seconds": _finite_nonnegative(payload.get("end_to_end_seconds")),
        "reference_characters": len(reference),
        "edit_distance": payload.get("edit_distance") if type(payload.get("edit_distance")) is int else len(reference),
        "goal_verified": payload.get("goal_verified") is True,
        "fixture_evidence": payload.get("fixture_evidence"),
        "action_count": _nonnegative_int(payload.get("action_count")),
        "model_trace_count": _nonnegative_int(payload.get("model_trace_count")),
        "d1_decision_count": _nonnegative_int(payload.get("d1_decision_count")),
        "clarification": payload.get("clarification") is True,
        "held_for_review": payload.get("held_for_review") is True,
    }
    if record["kind"] in {"negative", "unknown"}:
        row["negative_condition"] = record["negative_condition"]
    if process.returncode != 0 or payload.get("passed") is not True:
        row["runner_error"] = "voice path did not pass its local outcome check"
    return row


def _finite_nonnegative(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or value < 0:
        return 0.0
    return float(value)


def _nonnegative_int(value: Any) -> int:
    return value if type(value) is int and value >= 0 else 0


def run_manifest(manifest_path: str | Path, data_root: str | Path, results_path: str | Path,
                 *, timeout_seconds: float = 120.0) -> dict[str, Any]:
    from scripts.record_voice_holdout import validate_data_root

    source = Path(manifest_path).expanduser().resolve()
    root = validate_data_root(Path(data_root))
    try:
        source.relative_to(root)
    except ValueError as exc:
        raise ValueError("the frozen manifest must be stored under the external data root") from exc
    raw = source.read_bytes()
    manifest = json.loads(raw)
    root, records = validate_holdout(manifest, root)
    destination = Path(results_path).expanduser().resolve()
    try:
        destination.relative_to(Path(__file__).resolve().parents[1])
    except ValueError:
        pass
    else:
        raise ValueError("evaluation results must remain outside the repository")
    if destination.exists():
        raise FileExistsError(f"refusing to overwrite evaluation output: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".partial")
    if partial.exists():
        raise FileExistsError(f"refusing to overwrite partial evaluation output: {partial}")
    result_document = {
        "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256,
        "results": [],
    }
    try:
        for index, record in enumerate(records, start=1):
            print(f"[{index}/{len(records)}] {record['id']}", flush=True)
            row = run_record(record, _audio_path(root, record), timeout_seconds=timeout_seconds)
            result_document["results"].append(row)
            partial.write_text(json.dumps(result_document, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
        partial.replace(destination)
    except BaseException:
        # Keep only sanitized rows so a later inspection can diagnose progress.
        raise
    return result_document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("data_root", type=Path, help="private directory outside the repository")
    parser.add_argument("results", type=Path, help="new output file; existing files are never overwritten")
    parser.add_argument("--timeout", type=float, default=120.0, help="per-clip hard timeout")
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    try:
        result = run_manifest(args.manifest, args.data_root, args.results, timeout_seconds=args.timeout)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Voice holdout was not completed: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps({"results": str(args.results.resolve()), "samples": len(result["results"]),
                      "manifest_sha256": result["manifest_sha256"], "audio_saved": False,
                      "transcripts_saved": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
