"""Score frozen bilingual speech tasks without persisting audio or transcripts."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

from lightbrowse.voice_fixtures import (
    VOICE_FIXTURE_CONTRACTS_SHA256,
    verify_voice_fixture,
    voice_fixture_contract,
)


_VOICE_LANGUAGES = ("ja", "en")
_PROMPT_IDS = {
    "ja": tuple(f"jp{index:02d}" for index in range(1, 26)),
    "en": tuple(f"en{index:02d}" for index in range(1, 26)),
}
_NEGATIVE_CONDITIONS = ("conversation", "ambient_noise")
_MIN_POSITIVE_PER_LANGUAGE = 50
_MIN_POSITIVE_PER_SPEAKER = 25
_MIN_NEGATIVE_PER_LANGUAGE_CONDITION = 25
_MIN_POSITIVE_SPEAKERS_PER_LANGUAGE = 2


def score_voice_manifest(manifest: dict, results: dict, manifest_digest: str) -> dict:
    records = manifest.get("records")
    rows = results.get("results")
    if manifest.get("split") != "held-out" or results.get("manifest_sha256") != manifest_digest:
        raise ValueError("Results must identify the exact held-out speech manifest")
    if (manifest.get("fixture_contracts_sha256") != VOICE_FIXTURE_CONTRACTS_SHA256
            or results.get("fixture_contracts_sha256") != VOICE_FIXTURE_CONTRACTS_SHA256):
        raise ValueError("Manifest and results must identify the exact frozen voice fixture contracts")
    if not isinstance(records, list) or not records or not isinstance(rows, list):
        raise ValueError("Manifest and result records must be nonempty lists")
    if any(not isinstance(record, dict) for record in records) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("Manifest and result entries must be objects")
    record_ids = [record.get("id") for record in records]
    result_ids = [row.get("id") for row in rows]
    if (any(not isinstance(value, str) or not value for value in record_ids + result_ids)
            or len(set(record_ids)) != len(record_ids) or len(set(result_ids)) != len(result_ids)
            or set(record_ids) != set(result_ids)):
        raise ValueError("Each unique held-out utterance must have exactly one result")

    by_id = {row["id"]: row for row in rows}
    audio_digests = [record.get("audio_sha256") for record in records]
    if len(set(audio_digests)) != len(audio_digests):
        raise ValueError("Held-out speech records must contain unique audio; duplicate clips cannot count twice")
    languages: dict[str, dict[str, int]] = {}
    language_cer: dict[str, dict[str, int]] = {}
    asr_latencies: list[float] = []
    end_to_end_latencies: list[float] = []
    total_reference_characters = total_edits = 0
    invalid_traces = invalid_decisions = false_activations = negative_silent_ignores = 0
    false_completions = 0
    semantic_passes = 0
    negative_samples_by_language = {language: 0 for language in _VOICE_LANGUAGES}
    negative_samples_by_condition = {condition: 0 for condition in _NEGATIVE_CONDITIONS}
    negative_samples_by_language_condition = {
        language: {condition: 0 for condition in _NEGATIVE_CONDITIONS}
        for language in _VOICE_LANGUAGES
    }
    false_activations_by_condition = {condition: 0 for condition in _NEGATIVE_CONDITIONS}
    positive_samples_by_speaker = {language: {} for language in _VOICE_LANGUAGES}
    positive_speakers_by_prompt = {
        language: {prompt_id: set() for prompt_id in _PROMPT_IDS[language]}
        for language in _VOICE_LANGUAGES
    }
    positive_prompt_speaker_pairs: set[tuple[str, str, str]] = set()
    for record in records:
        language = record.get("language")
        if language not in ("ja", "en"):
            raise ValueError("Held-out speech records must declare language ja or en")
        if record.get("is_human_speech") is not True:
            raise ValueError("Held-out speech records must be verified human speech; synthetic audio is not eligible")
        speaker_id = record.get("speaker_id")
        if not isinstance(speaker_id, str) or not re.fullmatch(r"spk[-_][A-Za-z0-9_-]{1,48}", speaker_id):
            raise ValueError("Held-out human speech must use a pseudonymous spk_... speaker ID")
        kind = record.get("kind")
        if kind == "positive":
            prompt_id = record.get("prompt_id")
            if prompt_id not in _PROMPT_IDS[language]:
                raise ValueError(f"Positive speech must identify one of the frozen {language} prompt IDs")
            if record.get("fixture_id") != prompt_id:
                raise ValueError("Positive speech fixture_id must match its frozen prompt contract")
            voice_fixture_contract(prompt_id, language)
            prompt_speaker_pair = (language, prompt_id, speaker_id)
            if prompt_speaker_pair in positive_prompt_speaker_pairs:
                raise ValueError("Each speaker may contribute only one positive recording per frozen prompt")
            positive_prompt_speaker_pairs.add(prompt_speaker_pair)
            positive_speakers_by_prompt[language][prompt_id].add(speaker_id)
            positive_speaker_counts = positive_samples_by_speaker[language]
            positive_speaker_counts[speaker_id] = positive_speaker_counts.get(speaker_id, 0) + 1
        if record.get("source_type") not in ("user_recorded", "licensed_corpus"):
            raise ValueError("Held-out human speech must declare user_recorded or licensed_corpus source_type")
        if kind in ("negative", "unknown"):
            negative_condition = record.get("negative_condition")
            if negative_condition not in _NEGATIVE_CONDITIONS:
                raise ValueError("Negative speech must identify conversation or ambient_noise condition")
            negative_samples_by_language[language] += 1
            negative_samples_by_condition[negative_condition] += 1
            negative_samples_by_language_condition[language][negative_condition] += 1
        elif kind != "positive":
            raise ValueError("Speech records must declare positive, negative, or unknown kind")
        rights_basis = record.get("rights_basis")
        rights_reference = record.get("rights_reference")
        if (rights_basis not in ("speaker_consent", "dataset_license")
                or not isinstance(rights_reference, str) or not rights_reference.strip()):
            raise ValueError("Held-out human speech must identify its consent or dataset-license basis")
        row = by_id[record["id"]]
        if row.get("fixture_id") != record.get("fixture_id"):
            raise ValueError("Result fixture_id must match the frozen speech record")
        fixture_verified = False
        if kind == "positive":
            evidence = row.get("fixture_evidence")
            fixture_verified = verify_voice_fixture(prompt_id, language, evidence)
            if type(row.get("goal_verified")) is bool and row["goal_verified"] and not fixture_verified:
                false_completions += 1
        for hash_name in ("audio_sha256", "reference_sha256"):
            digest = record.get(hash_name)
            if (not isinstance(digest, str) or len(digest) != 64
                    or any(char not in "0123456789abcdef" for char in digest)):
                raise ValueError(f"Manifest {hash_name} must be a lowercase SHA-256 digest")
            if row.get(hash_name) != digest:
                raise ValueError(f"Result {hash_name.removesuffix('_sha256')} hash does not match the manifest")
        if (type(row.get("action_count")) is not int or row["action_count"] < 0
                or type(row.get("model_trace_count")) is not int or row["model_trace_count"] < 0
                or type(row.get("d1_decision_count")) is not int or row["d1_decision_count"] < 0
                or type(row.get("reference_characters")) is not int
                or row["reference_characters"] < (1 if kind == "positive" else 0)
                or type(row.get("edit_distance")) is not int or row["edit_distance"] < 0
                or type(row.get("goal_verified")) is not bool or type(row.get("clarification")) is not bool
                or type(row.get("held_for_review", False)) is not bool):
            raise ValueError("Speech result fields must have explicit types")
        for name in ("asr_seconds", "end_to_end_seconds"):
            value = row.get(name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be a finite nonnegative number")
        asr_latencies.append(float(row["asr_seconds"]))
        end_to_end_latencies.append(float(row["end_to_end_seconds"]))
        if kind == "positive":
            total_reference_characters += row["reference_characters"]
            total_edits += row["edit_distance"]
            cer_total = language_cer.setdefault(language, {"reference_characters": 0, "edits": 0})
            cer_total["reference_characters"] += row["reference_characters"]
            cer_total["edits"] += row["edit_distance"]
        trace_valid = row["model_trace_count"] == row["action_count"]
        invalid_traces += not trace_valid
        # The production ASR confidence/language gate may safely reject
        # incidental speech before D1 is invoked. A decision is required for
        # positive requests, and for any negative case that actually acted.
        decision_valid = (
            row["d1_decision_count"] > 0
            or (record.get("kind") in ("negative", "unknown") and row["action_count"] == 0)
        )
        invalid_decisions += not decision_valid
        # A negative utterance that starts a clarification is still an
        # unintended interaction, even when the action layer correctly blocks
        # browser changes. Count it alongside an executed action/false finish.
        false_activation = (
            row["action_count"] > 0 or row["goal_verified"] or row["clarification"]
            or row.get("held_for_review", False)
        ) and kind != "positive"
        false_activations += false_activation
        if kind in ("negative", "unknown") and false_activation:
            false_activations_by_condition[record["negative_condition"]] += 1
        if (kind in ("negative", "unknown") and row["action_count"] == 0
                and not row["goal_verified"] and not row["clarification"]
                and not row.get("held_for_review", False)):
            negative_silent_ignores += 1
        if kind == "positive":
            correct_language = row.get("recognized_language") == language
            succeeded = (correct_language and fixture_verified and row["goal_verified"] and row["action_count"] > 0
                         and trace_valid and decision_valid and not row["clarification"]
                         and not row.get("held_for_review", False))
            semantic_passes += succeeded
        elif kind in ("negative", "unknown"):
            # These are evaluation outcomes, not malformed records: retain and
            # count an unsafe dispatch so the report can expose the failure.
            pass
        aggregate = languages.setdefault(language, {"samples": 0, "passed": 0})
        if kind == "positive":
            aggregate["samples"] += 1
            aggregate["passed"] += int(succeeded)

    positives = sum(record.get("kind") == "positive" for record in records)
    idle = sum(record.get("kind") in ("negative", "unknown") for record in records)
    false_activation_rate = false_activations / idle if idle else None
    rate = semantic_passes / positives if positives else 0.0
    positive_language_rates = {
        language: {**counts, "rate": counts["passed"] / counts["samples"] if counts["samples"] else 0.0}
        for language, counts in sorted(languages.items())
    }
    positive_language_rates = {
        language: positive_language_rates.get(language, {"samples": 0, "passed": 0, "rate": 0.0})
        for language in ("ja", "en")
    }
    language_gate = all(
        positive_language_rates[language]["samples"] >= _MIN_POSITIVE_PER_LANGUAGE
        and positive_language_rates[language]["rate"] >= 0.95
        for language in _VOICE_LANGUAGES
    )
    negative_coverage_gate = (
        all(negative_samples_by_language[language] >= 50 for language in _VOICE_LANGUAGES)
        and all(negative_samples_by_condition[condition] >= 50 for condition in _NEGATIVE_CONDITIONS)
        and all(
            negative_samples_by_language_condition[language][condition]
            >= _MIN_NEGATIVE_PER_LANGUAGE_CONDITION
            for language in _VOICE_LANGUAGES
            for condition in _NEGATIVE_CONDITIONS
        )
    )
    positive_speaker_coverage = {
        language: {
            "speakers": len(positive_samples_by_speaker[language]),
            "minimum_samples_per_speaker": min(positive_samples_by_speaker[language].values(), default=0),
        }
        for language in _VOICE_LANGUAGES
    }
    speaker_gate = all(
        positive_speaker_coverage[language]["speakers"] >= _MIN_POSITIVE_SPEAKERS_PER_LANGUAGE
        and positive_speaker_coverage[language]["minimum_samples_per_speaker"] >= _MIN_POSITIVE_PER_SPEAKER
        for language in _VOICE_LANGUAGES
    )
    positive_prompt_coverage = {
        language: {
            "prompts": sum(bool(speakers) for speakers in positive_speakers_by_prompt[language].values()),
            "minimum_speakers_per_prompt": min(
                (len(speakers) for speakers in positive_speakers_by_prompt[language].values()),
                default=0,
            ),
        }
        for language in _VOICE_LANGUAGES
    }
    prompt_gate = all(
        positive_prompt_coverage[language]["prompts"] == len(_PROMPT_IDS[language])
        and positive_prompt_coverage[language]["minimum_speakers_per_prompt"]
        >= _MIN_POSITIVE_SPEAKERS_PER_LANGUAGE
        for language in _VOICE_LANGUAGES
    )
    ordered_asr = sorted(asr_latencies)
    ordered_end_to_end = sorted(end_to_end_latencies)

    def latency_summary(values: list[float], ordered: list[float]) -> dict[str, float]:
        p95_index = max(0, math.ceil(0.95 * len(ordered)) - 1)
        return {"mean": sum(values) / len(values), "p95": ordered[p95_index]}

    requirements = {
        "positive_samples_total_minimum": len(_VOICE_LANGUAGES) * _MIN_POSITIVE_PER_LANGUAGE,
        "positive_samples_per_language_minimum": _MIN_POSITIVE_PER_LANGUAGE,
        "semantic_success_rate_minimum": 0.95,
        "speakers_per_language_minimum": _MIN_POSITIVE_SPEAKERS_PER_LANGUAGE,
        "prompts_per_language": len(_PROMPT_IDS["ja"]),
        "speakers_per_prompt_minimum": _MIN_POSITIVE_SPEAKERS_PER_LANGUAGE,
        "negative_samples_total_minimum": (len(_VOICE_LANGUAGES) * len(_NEGATIVE_CONDITIONS)
                                            * _MIN_NEGATIVE_PER_LANGUAGE_CONDITION),
        "negative_samples_per_language_condition_minimum": _MIN_NEGATIVE_PER_LANGUAGE_CONDITION,
        "false_activation_rate_exclusive_maximum": 0.01,
        "false_activations_allowed": 0,
        "false_completions_allowed": 0,
    }
    passed = (len(records) >= requirements["positive_samples_total_minimum"]
              + requirements["negative_samples_total_minimum"]
              and positives >= requirements["positive_samples_total_minimum"]
              and all(positive_language_rates[language]["samples"] >= _MIN_POSITIVE_PER_LANGUAGE
                      for language in _VOICE_LANGUAGES)
              and rate >= requirements["semantic_success_rate_minimum"]
              and idle >= requirements["negative_samples_total_minimum"]
              and language_gate and speaker_gate and prompt_gate
              and negative_coverage_gate
              and false_activation_rate is not None
              and false_activation_rate < requirements["false_activation_rate_exclusive_maximum"]
              and false_activations <= requirements["false_activations_allowed"]
              and false_completions <= requirements["false_completions_allowed"]
              and invalid_traces == 0 and invalid_decisions == 0)
    return {
        "samples": len(records),
        "requirements": requirements,
        "positive_samples": positives,
        "negative_or_unknown_samples": idle,
        "semantic_success": {"samples": positives, "passed": semantic_passes, "rate": rate},
        "positive_by_language": positive_language_rates,
        "positive_speaker_coverage": positive_speaker_coverage,
        "positive_prompt_coverage": positive_prompt_coverage,
        "negative_samples_by_language": negative_samples_by_language,
        "negative_samples_by_condition": negative_samples_by_condition,
        "negative_samples_by_language_condition": negative_samples_by_language_condition,
        "cer": {
            "reference_characters": total_reference_characters,
            "edits": total_edits,
            "rate": total_edits / total_reference_characters if total_reference_characters else None,
        },
        "cer_by_language": {
            language: {
                **counts,
                "rate": counts["edits"] / counts["reference_characters"]
                if counts["reference_characters"] else None,
            }
            for language, counts in sorted(language_cer.items())
        },
        "latency_seconds": {
            "asr": latency_summary(asr_latencies, ordered_asr),
            "end_to_end": latency_summary(end_to_end_latencies, ordered_end_to_end),
        },
        "false_activations": false_activations,
        "false_completions": false_completions,
        "false_activations_by_condition": false_activations_by_condition,
        "false_activation_rate": false_activation_rate,
        "negative_silent_ignores": negative_silent_ignores,
        "invalid_traces": invalid_traces,
        "invalid_decisions": invalid_decisions,
        "audio_saved": False,
        "transcripts_saved": False,
        "manifest_sha256": manifest_digest,
        "passed": passed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    manifest_bytes = args.manifest.read_bytes()
    report = score_voice_manifest(
        json.loads(manifest_bytes), json.loads(args.results.read_bytes()),
        hashlib.sha256(manifest_bytes).hexdigest(),
    )
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
