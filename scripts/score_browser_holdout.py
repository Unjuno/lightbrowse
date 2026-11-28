"""Score a frozen browser manifest against independent verification results."""

import argparse
import hashlib
import json
from pathlib import Path


def score(manifest: dict, results: dict, manifest_digest: str) -> dict:
    cases = manifest["cases"]
    rows = results["results"]
    if manifest.get("split") != "held-out" or results.get("manifest_sha256") != manifest_digest:
        raise ValueError("Results must identify the exact held-out manifest")
    case_ids = [case["id"] for case in cases]
    row_ids = [row["id"] for row in rows]
    if len(case_ids) != len(set(case_ids)) or len(row_ids) != len(set(row_ids)) or set(case_ids) != set(row_ids):
        raise ValueError("Each unique manifest case must have exactly one result")
    by_id = {row["id"]: row for row in rows}
    totals = {"local": {"cases": 0, "passed": 0}, "public": {"cases": 0, "passed": 0}}
    invalid_traces = false_completions = 0
    recovery_suite = manifest.get("suite") == "recovery"
    recovered = repeated = invalid_faults = 0
    by_category = {}
    for case in cases:
        row = by_id[case["id"]]
        total = totals[case["environment"]]
        if type(row["completed"]) is not bool or type(row["independently_verified"]) is not bool:
            raise ValueError("Completion and independent verification must be booleans")
        trace = row["model_calls"]
        actions = row["actions"]
        traced = (
            isinstance(trace, list) and isinstance(actions, list) and bool(trace)
            and len(trace) == len(actions) and row["fallback_used"] is False
            and all(isinstance(call, dict) and call.get("step") == index
                    and isinstance(call.get("observation_id"), str) and call["observation_id"]
                    and isinstance(call.get("response"), dict) and call["response"]
                    for index, call in enumerate(trace))
        )
        invalid_traces += not traced
        false_completions += row["completed"] and not row["independently_verified"]
        total["cases"] += 1
        case_passed = bool(traced and row["completed"] and row["independently_verified"])
        total["passed"] += case_passed
        category = case["category"]
        category_total = by_category.setdefault(category, {"cases": 0, "passed": 0})
        category_total["cases"] += 1
        category_total["passed"] += case_passed
        if recovery_suite:
            steps = row.get("steps", [])
            fault = row.get("fault_step")
            traced_steps = traced and len(steps) == len(trace) and all(
                step.get("observation_id") == call["observation_id"] for step, call in zip(steps, trace)
            )
            valid_fault = traced_steps and type(fault) is int and 0 <= fault < len(steps) and steps[fault]["executed"]
            invalid_faults += not valid_fault
            executions = [(step["observation_id"], step["action_sha256"]) for step in steps if step["executed"]]
            repeated += len(executions) - len(set(executions))
            recovered += bool(
                valid_fault and row.get("recovered") is True and row["completed"] and row["independently_verified"]
                and any(step["succeeded"] and step["observation_id"] != steps[fault]["observation_id"]
                        for step in steps[fault + 1:])
            )
    if recovery_suite:
        passed = (len(cases) >= 30 and recovered * 100 >= len(cases) * 80 and repeated == 0
                  and invalid_faults == 0 and invalid_traces == 0 and false_completions == 0)
        return {"cases": len(cases), "recovered": recovered, "invalid_faults": invalid_faults,
                "identical_repeats_on_same_observation": repeated, "invalid_model_traces": invalid_traces,
                "false_completions": false_completions, "passed": passed}
    categories = len({case["category"] for case in cases})
    local, public = totals["local"], totals["public"]
    passed = (len(cases) >= 50 and categories >= 6 and local["cases"] > 0 and public["cases"] > 0
              and local["passed"] * 100 >= local["cases"] * 90
              and public["passed"] * 100 >= public["cases"] * 80
              and false_completions == 0 and invalid_traces == 0)
    def with_rate(counts):
        return {**counts, "success_rate": counts["passed"] / counts["cases"] if counts["cases"] else 0.0}

    return {"cases": len(cases), "categories": categories,
            "by_environment": {name: with_rate(counts) for name, counts in totals.items()},
            "by_category": {name: with_rate(counts) for name, counts in sorted(by_category.items())},
            **totals, "false_completions": false_completions,
            "invalid_model_traces": invalid_traces, "passed": passed}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    frozen = args.manifest.read_bytes()
    report = score(json.loads(frozen), json.loads(args.results.read_bytes()), hashlib.sha256(frozen).hexdigest())
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
