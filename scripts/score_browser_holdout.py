"""Score a frozen browser manifest against independent verification results."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from urllib.parse import urlsplit

try:
    from .model_decision_attestation import canonical_json, verify_signature
except ImportError:  # Direct `python scripts/score_browser_holdout.py` execution.
    from model_decision_attestation import canonical_json, verify_signature


def _valid_model_trace(row, results, manifest_digest, step_records, *, recovery_suite=False):
    trace = row.get("model_calls")
    actions = row.get("actions")
    public_key = results.get("attestation_public_key")
    model = results.get("model")
    model_name = model.get("model_name") if isinstance(model, dict) else None
    model_sha256 = (results.get("model_artifacts", {})
                    .get("d1-Omni-2B-Q8_0.gguf", {}).get("sha256"))
    endpoint = results.get("model_endpoint")
    source_revision = results.get("source_revision")
    if (not isinstance(trace, list) or not isinstance(actions, list) or not trace
            or len(trace) != len(actions) or len(trace) != len(step_records)
            or not isinstance(public_key, str)
            or model_name != "d1-Omni-2B-Q8_0.gguf"
            or not isinstance(model_sha256, str) or len(model_sha256) != 64
            or not isinstance(endpoint, str) or endpoint != "http://127.0.0.1:9932/v1/systemone"
            or not isinstance(source_revision, str) or len(source_revision) != 40):
        return False
    for index, (entry, step_record) in enumerate(zip(trace, step_records)):
        if not isinstance(entry, dict) or not isinstance(step_record, dict):
            return False
        observation_id = entry.get("observation_id")
        action_sha256 = entry.get("action_sha256")
        executed_action_sha256 = entry.get("executed_action_sha256")
        fault_injected = entry.get("fault_injected")
        fault_injection = row.get("fault_injection")
        fault_injection_sha256 = (hashlib.sha256(canonical_json(fault_injection)).hexdigest()
                                  if isinstance(fault_injection, dict) else None)
        response = entry.get("response")
        calls = entry.get("calls")
        attestation = entry.get("attestation")
        if (entry.get("step") != index or not isinstance(observation_id, str) or not observation_id
                or step_record.get("observation_id") != observation_id
                or step_record.get("action_sha256") != action_sha256
                or step_record.get("executed_action_sha256", action_sha256) != executed_action_sha256
                or step_record.get("fault_injected", False) != fault_injected
                or not isinstance(action_sha256, str) or len(action_sha256) != 64
                or not isinstance(executed_action_sha256, str) or len(executed_action_sha256) != 64
                or type(fault_injected) is not bool
                or (not fault_injected and executed_action_sha256 != action_sha256)
                or (fault_injected and not recovery_suite)
                or not isinstance(response, dict) or not response
                or not isinstance(calls, list) or not calls
                or not isinstance(attestation, dict)):
            return False
        if not any(isinstance(call, dict) and call.get("response") == response for call in calls):
            return False
        valid_call = True
        for call in calls:
            if not isinstance(call, dict):
                valid_call = False
                break
            offered = call.get("offered_ids")
            selected = call.get("selected_id")
            raw_response = call.get("response")
            common_invalid = (
                call.get("step") != index
                or call.get("observation_id") != observation_id
                or call.get("endpoint") != endpoint
                or not isinstance(raw_response, dict) or not raw_response
                or not _is_sha256(call.get("request_sha256"))
                or not _is_sha256(call.get("response_sha256"))
                or hashlib.sha256(canonical_json(raw_response)).hexdigest() != call.get("response_sha256")
            )
            if call.get("type") == "browser_request":
                answers = raw_response.get("answers")
                approval = answers.get("browser_request") if isinstance(answers, dict) else None
                if common_invalid or not isinstance(approval, dict):
                    valid_call = False
                    break
                probability = call.get("probability")
                if approval.get("type") == "noul":
                    # Retain support for the earlier binary intent-gate traces.
                    if (approval.get("noul") != probability
                            or not _is_probability(probability)):
                        valid_call = False
                        break
                    continue
                if approval.get("type") != "choice":
                    valid_call = False
                    break
                classification = approval.get("choice")
                allowed_classifications = {
                    "browser_request", "not_browser_request", "unclear",
                }
                probabilities = approval.get("probabilities")
                if not isinstance(probabilities, dict):
                    probabilities = {}
                browser_probability = probabilities.get("browser_request")
                if browser_probability is None:
                    browser_probability = (
                        approval.get("confidence") if classification == "browser_request" else 0.0
                    )
                classification_confidence = approval.get("confidence")
                if classification_confidence is None:
                    classification_confidence = probabilities.get(classification)
                recorded_classification_confidence = call.get("classification_confidence")
                if (
                    classification not in allowed_classifications
                    or call.get("classification") != classification
                    or not _is_probability(probability)
                    or not _is_probability(browser_probability)
                    or not _is_probability(classification_confidence)
                    or not _is_probability(recorded_classification_confidence)
                    or not math.isclose(float(probability), float(browser_probability), abs_tol=1e-9)
                    or not math.isclose(
                        float(recorded_classification_confidence), float(classification_confidence),
                        abs_tol=1e-9,
                    )
                ):
                    valid_call = False
                    break
                if classification != "browser_request" and actions[index] not in {"ignore", "ask_user"}:
                    valid_call = False
                    break
                continue
            if call.get("type") == "action":
                offered = call.get("offered_ids")
                selected = call.get("selected_id")
                answers = raw_response.get("answers")
                if (common_invalid or not isinstance(offered, list) or selected not in offered
                        or not isinstance(answers, dict) or not any(
                            isinstance(answer, dict) and answer.get("choice") == selected
                            for answer in answers.values())):
                    valid_call = False
                    break
                continue
            if (common_invalid or not isinstance(offered, list) or not offered
                    or any(not isinstance(item, str) or not item for item in offered)
                    or selected not in offered):
                valid_call = False
                break
            answers = raw_response.get("answers")
            if not isinstance(answers, dict) or not any(
                isinstance(answer, dict)
                and (answer.get("type") == "choice" or call.get("type") == "action")
                and answer.get("choice") == selected
                for answer in answers.values()
            ):
                valid_call = False
                break
        payload = attestation.get("payload")
        signature = attestation.get("signature")
        expected_payload = {
            "schema": "lightbrowse.model-decision-envelope.v1",
            "manifest_sha256": manifest_digest,
            "source_revision": source_revision,
            "model_name": model_name,
            "model_sha256": model_sha256,
            "endpoint": endpoint,
            "step": index,
            "observation_id": observation_id,
            "action_sha256": action_sha256,
            "fault_injected": fault_injected,
            "executed_action_sha256": executed_action_sha256,
            "fault_injection_sha256": fault_injection_sha256,
            "response_sha256": hashlib.sha256(canonical_json(response)).hexdigest(),
            "calls_sha256": hashlib.sha256(canonical_json(calls)).hexdigest(),
        }
        if (fault_injected and (
                index != 0 or not step_record.get("fault_injected")
                or not step_record.get("observation_after_id")
                or step_record.get("observation_after_id") == observation_id
                or step_record.get("succeeded") is not True
                or step_record.get("fault_kind") != "wrong-link")):
            return False
        if (fault_injected or step_record.get("model_selected_wrong_link")) and (
                type(step_record.get("model_selected_wrong_link")) is not bool
                or (fault_injected and step_record["model_selected_wrong_link"])
                or (fault_injected and entry.get("executed_action_sha256") == action_sha256)
                or (step_record["model_selected_wrong_link"]
                    and entry.get("executed_action_sha256") != action_sha256)):
            return False
        if fault_injected and (not isinstance(step_record.get("injected_wrong_target"), str)
                               or not step_record["injected_wrong_target"].startswith("/wrong")):
            return False
        if (not valid_call or payload != expected_payload or not isinstance(signature, str)
                or not verify_signature(payload, signature, public_key)):
            return False
    return row.get("fallback_used") is False


def _is_sha256(value):
    return isinstance(value, str) and len(value) == 64 and all(char in "0123456789abcdef" for char in value)


def _is_probability(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and 0.0 <= value <= 1.0)


def score(manifest: dict, results: dict, manifest_digest: str) -> dict:
    cases = manifest["cases"]
    rows = results["results"]
    if manifest.get("split") not in {"held-out", "fresh-held-out"} or results.get("manifest_sha256") != manifest_digest:
        raise ValueError("Results must identify the exact held-out manifest")
    case_ids = [case["id"] for case in cases]
    row_ids = [row["id"] for row in rows]
    if len(case_ids) != len(set(case_ids)) or len(row_ids) != len(set(row_ids)) or set(case_ids) != set(row_ids):
        raise ValueError("Each unique manifest case must have exactly one result")
    by_id = {row["id"]: row for row in rows}
    totals = {"local": {"cases": 0, "passed": 0}, "public": {"cases": 0, "passed": 0}}
    invalid_traces = invalid_result_records = false_completions = unattempted_cases = 0
    recovery_suite = manifest.get("suite") == "recovery"
    recovered = repeated = invalid_faults = 0
    by_category = {}
    for case in cases:
        row = by_id[case["id"]]
        total = totals[case["environment"]]
        if type(row["completed"]) is not bool or type(row["independently_verified"]) is not bool:
            raise ValueError("Completion and independent verification must be booleans")
        status = row.get("status")
        status_claims_completion = status == "completed"
        result_record_valid = (
            isinstance(status, str)
            and status in {"completed", "needs_user", "ignored", "budget_exhausted", "cancelled", "error"}
            and status_claims_completion is row["completed"]
        )
        invalid_result_records += not result_record_valid
        actions = row["actions"]
        trace = row.get("model_calls", [])
        traced = _valid_model_trace(
            row, results, manifest_digest, row.get("steps", []), recovery_suite=recovery_suite
        )
        if trace:
            invalid_traces += not traced
        else:
            # A setup/preflight failure before the first D1 request is not a
            # malformed model trace, but it still cannot count as a pass.
            unattempted_cases += 1
        completion_claimed = row["completed"] or status_claims_completion
        false_completions += completion_claimed and not row["independently_verified"]
        total["cases"] += 1
        case_passed = bool(
            traced and result_record_valid and row["completed"] and row["independently_verified"]
        )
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
            injection = row.get("fault_injection")
            manifest_fault = next((case.get("fault") for case in cases if case["id"] == row["id"]), None)
            valid_fault = bool(
                traced_steps and fault == 0 and steps and isinstance(injection, dict)
                and manifest_fault and manifest_fault.get("kind") == "wrong-link"
                and injection.get("kind") == "wrong-link"
                and injection.get("target_path") == manifest_fault.get("target_path")
                and injection.get("succeeded") is True
                and isinstance(injection.get("source_observation_id"), str)
                and isinstance(injection.get("observation_after_id"), str)
                and injection.get("source_observation_id") != injection.get("observation_after_id")
                and _is_sha256(injection.get("injected_action_sha256"))
                and urlsplit(injection.get("source_url", "")).path == case.get("start_path")
                and urlsplit(injection.get("observation_after_url", "")).path == manifest_fault.get("target_path")
                and urlsplit(steps[0].get("observation_before_url", "")).path == manifest_fault.get("target_path")
                and steps[0].get("fault_injected") is False
                and trace[0].get("attestation", {}).get("payload", {}).get("fault_injection_sha256")
                    == hashlib.sha256(canonical_json(injection)).hexdigest()
            )
            invalid_faults += not valid_fault
            executions = [(step["observation_id"], step["action_sha256"]) for step in steps if step.get("executed")]
            repeated += len(executions) - len(set(executions))
            recovered += bool(
                valid_fault and row.get("recovered") is True and row["completed"] and row["independently_verified"]
                and any(step.get("succeeded") is True for step in steps)
            )
    if recovery_suite:
        passed = (len(cases) >= 30 and recovered * 100 >= len(cases) * 80 and repeated == 0
                  and invalid_faults == 0 and invalid_traces == 0
                  and invalid_result_records == 0 and false_completions == 0
                  and unattempted_cases == 0)
        return {"cases": len(cases), "recovered": recovered, "invalid_faults": invalid_faults,
                "identical_repeats_on_same_observation": repeated, "invalid_model_traces": invalid_traces,
                "invalid_result_records": invalid_result_records,
                "unattempted_cases": unattempted_cases,
                "false_completions": false_completions, "passed": passed}
    categories = len({case["category"] for case in cases})
    local, public = totals["local"], totals["public"]
    passed = (len(cases) >= 50 and categories >= 6 and local["cases"] > 0 and public["cases"] > 0
              and local["passed"] * 100 >= local["cases"] * 90
              and public["passed"] * 100 >= public["cases"] * 80
              and false_completions == 0 and invalid_traces == 0
              and invalid_result_records == 0 and unattempted_cases == 0)
    def with_rate(counts):
        return {**counts, "success_rate": counts["passed"] / counts["cases"] if counts["cases"] else 0.0}

    return {"cases": len(cases), "categories": categories,
            "by_environment": {name: with_rate(counts) for name, counts in totals.items()},
            "by_category": {name: with_rate(counts) for name, counts in sorted(by_category.items())},
            **totals, "false_completions": false_completions,
            "invalid_model_traces": invalid_traces,
            "invalid_result_records": invalid_result_records,
            "unattempted_cases": unattempted_cases, "passed": passed}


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
