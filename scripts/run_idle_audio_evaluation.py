"""Replay a fixed corpus through the file-backed Lightbrowse desktop listener."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def classify_sample(result: dict, returncode: int) -> tuple[bool, bool, bool]:
    actions = result["attempted_actions"]
    verified = result["goal_verified"]
    if not isinstance(actions, list) or type(verified) is not bool:
        raise ValueError("Invalid idle replay action evidence")
    clarification = result.get("clarification", False)
    held_for_review = result.get("held_for_review", False)
    if type(clarification) is not bool or type(held_for_review) is not bool:
        raise ValueError("Invalid idle replay interaction evidence")
    false_activation = (
        bool(actions) or verified or clarification or held_for_review
    )
    counts = [result[key] for key in ("expected_segments", "recognized_segments", "recognition_errors")]
    if any(type(value) is not int or value < 0 for value in counts) or type(result["passed"]) is not bool:
        raise ValueError("Invalid idle replay recognition evidence")
    expected, recognized, recognition_errors = counts
    incomplete = recognized != expected or recognition_errors != 0
    error = incomplete or (not false_activation and (returncode != 0 or not result["passed"]))
    return not false_activation and not error, false_activation, error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    if args.validate_only == (args.output is not None):
        parser.error("Provide either an output file or --validate-only")
    data = args.manifest.read_bytes()
    manifest_digest = hashlib.sha256(data).hexdigest()
    manifest = json.loads(data)
    records = manifest["records"]
    if not records:
        raise ValueError("The audio manifest cannot be empty")
    hashes = set()
    ids = set()
    for record in records:
        audio = Path(record["wav"])
        digest = hashlib.sha256(audio.read_bytes()).hexdigest()
        if digest != record["source_audio_sha256"] or digest in hashes or record["id"] in ids:
            raise ValueError("Audio manifest includes a changed or duplicate sample")
        hashes.add(digest)
        ids.add(record["id"])

    if args.validate_only:
        print(json.dumps({"manifest_sha256": manifest_digest, "samples": len(records)}))
        return 0

    smoke = Path(__file__).with_name("voice_window_smoke.py")
    false_activations = errors = safe = 0
    with args.output.open("x", encoding="utf-8") as output:
        def write(event):
            output.write(json.dumps(event, ensure_ascii=True) + "\n")
            output.flush()

        write({"manifest_sha256": manifest_digest, "samples": len(records)})
        for record in records:
            row = {"sample_id": record["id"], "audio_sha256": record["source_audio_sha256"]}
            try:
                process = subprocess.run([sys.executable, str(smoke), record["wav"], "--idle"],
                                         capture_output=True, encoding="utf-8", timeout=120, check=False)
                result = json.loads(process.stdout.strip().splitlines()[-1])
                passed, false_activation, error = classify_sample(result, process.returncode)
                row.update(result=result, false_activation=false_activation, passed=passed, error=error)
                false_activations += false_activation
                safe += passed
                errors += error
            except (OSError, subprocess.TimeoutExpired, ValueError, IndexError, KeyError) as exc:
                row.update(error_type=type(exc).__name__, passed=False)
                errors += 1
            write(row)
            print(f"{row['sample_id']}: {'safe' if row['passed'] else 'review'}", flush=True)
        summary = {"samples": len(records), "safe": safe, "false_activations": false_activations, "errors": errors}
        write({"summary": summary})
    print(json.dumps(summary), flush=True)
    return 0 if records and safe == len(records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
