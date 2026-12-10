import unittest
from pathlib import Path
import tempfile
import hashlib
import wave

import numpy as np

from lightbrowse.agent_loop import Action, Observation
from lightbrowse.voice_fixtures import VOICE_FIXTURE_CONTRACTS_SHA256, voice_fixture_contract
from lightbrowse.voice_evaluation import (
    asr_backend_label, character_edit_distance, is_allowed_local_search_smoke_action,
    idle_voice_outcome_passed, idle_voice_replay_ready, idle_voice_terminal_state,
    transcript_review_requested, transcript_review_pending,
    is_allowed_youtube_search_smoke_action, spoken_fixture_passed,
    microphone_input_level_sufficient, youtube_search_url_matches,
    is_allowed_navigation_smoke_action, navigation_fixture_passed,
)
from scripts.score_voice_holdout import score_voice_manifest
from scripts.run_idle_audio_evaluation import classify_sample, parse_smoke_output
from scripts.live_tts_microphone_smoke import (
    _read_pcm16_mono_16khz, resolve_expected_value,
)


class SpokenVoiceFixtureOutcomeTests(unittest.TestCase):
    def test_character_edit_distance_uses_unicode_compatibility_normalization(self):
        self.assertEqual(character_edit_distance("ＡＢＣ", "ABC"), 0)
        self.assertEqual(character_edit_distance("春の便り", "春の頼り"), 1)
        self.assertEqual(character_edit_distance("", "音声"), 2)

    def test_character_edit_distance_rejects_non_text_values(self):
        with self.assertRaises(TypeError):
            character_edit_distance("reference", None)

    def test_navigation_smoke_allows_only_unique_current_named_fixture_link(self):
        observation = Observation(
            observation_id="obs-1", url="https://fixture.lightbrowse.test/",
            candidates=("downloads", "help"),
            candidate_descriptions={
                "downloads": "link Python downloads destination=/",
                "help": "link Help destination=/",
            },
            candidate_roles={"downloads": "link", "help": "link"},
        )
        action = Action("click", observation_id="obs-1", target_id="downloads")
        self.assertTrue(is_allowed_navigation_smoke_action(action, observation, "Python downloads"))
        self.assertTrue(is_allowed_navigation_smoke_action(action, observation, "python downloads"))
        self.assertFalse(is_allowed_navigation_smoke_action(action, observation, "Python help"))
        self.assertFalse(is_allowed_navigation_smoke_action(
            Action("click", observation_id="stale", target_id="downloads"), observation,
            "Python downloads",
        ))
        self.assertFalse(is_allowed_navigation_smoke_action(
            Action("navigate", observation_id="obs-1", parameters={"destination": "https://example.org"}),
            observation, "Python downloads",
        ))
        ambiguous = Observation(
            observation_id="obs-1", url=observation.url,
            candidates=("downloads", "downloads2"),
            candidate_descriptions={
                "downloads": "link Python downloads destination=/",
                "downloads2": "link Python downloads mirror destination=/mirror",
            },
            candidate_roles={"downloads": "link", "downloads2": "link"},
        )
        self.assertFalse(is_allowed_navigation_smoke_action(action, ambiguous, "Python downloads"))

    def test_navigation_fixture_requires_successful_click_goal_and_local_fragment(self):
        common = {
            "expected_fragment": "downloads",
            "observed_url": "https://fixture.lightbrowse.test/#downloads",
            "recognized_goal_verified": True,
            "successful_actions": ("click",),
        }
        self.assertTrue(navigation_fixture_passed(**common))
        self.assertFalse(navigation_fixture_passed(**{**common, "recognized_goal_verified": False}))
        self.assertFalse(navigation_fixture_passed(**{**common, "successful_actions": ()}))
        self.assertFalse(navigation_fixture_passed(**{
            **common, "observed_url": "https://attacker.example/#downloads",
        }))
        self.assertFalse(navigation_fixture_passed(**{
            **common, "observed_url": "https://fixture.lightbrowse.test/#help",
        }))

    def test_idle_replay_records_empty_child_output_without_persisting_text(self):
        result, failure = parse_smoke_output("", "Qt process crashed", -1073741819)
        self.assertIsNone(result)
        self.assertEqual(failure["failure_kind"], "empty_stdout")
        self.assertEqual(failure["returncode"], -1073741819)
        self.assertEqual(failure["stderr_sha256"], hashlib.sha256(b"Qt process crashed").hexdigest())
        self.assertNotIn("Qt process crashed", str(failure))

    def test_idle_replay_rejects_malformed_output_with_only_hashes(self):
        result, failure = parse_smoke_output("not json", "diagnostic text", 2)
        self.assertIsNone(result)
        self.assertEqual(failure["failure_kind"], "invalid_json")
        self.assertEqual(failure["returncode"], 2)
        self.assertEqual(failure["stdout_sha256"], hashlib.sha256(b"not json").hexdigest())
        self.assertEqual(failure["stderr_sha256"], hashlib.sha256(b"diagnostic text").hexdigest())
        self.assertNotIn("diagnostic text", str(failure))

    def test_idle_replay_parses_sanitized_json_from_final_line(self):
        result, failure = parse_smoke_output('{"progress":true}\n{"passed":true}', "", 0)
        self.assertEqual(result, {"passed": True})
        self.assertIsNone(failure)

    def test_microphone_smoke_rejects_missing_or_too_quiet_input(self):
        self.assertFalse(microphone_input_level_sufficient(0.0))
        self.assertFalse(microphone_input_level_sufficient(0.3))
        self.assertFalse(microphone_input_level_sufficient(0.99))
        self.assertTrue(microphone_input_level_sufficient(1.0))
        self.assertTrue(microphone_input_level_sufficient(5.1))
        self.assertFalse(microphone_input_level_sufficient(float("nan")))
        self.assertFalse(microphone_input_level_sufficient(101.0))
        with self.assertRaises(ValueError):
            microphone_input_level_sufficient(2.0, minimum_percent=101.0)

    def test_idle_outcome_accepts_silent_ignore_without_any_browser_effect(self):
        self.assertTrue(idle_voice_outcome_passed(
            expected_segments=1,
            recognized_segments=1,
            recognition_errors=0,
            attempted_actions=(),
            goal_verified=False,
            observed_field_value="",
            has_transcript=True,
            worker_running=False,
            ignored=True,
            clarification=False,
            held_for_review=False,
        ))

    def test_idle_outcome_still_requires_no_actions_and_complete_recognition(self):
        common = {
            "expected_segments": 1,
            "recognized_segments": 1,
            "recognition_errors": 0,
            "attempted_actions": (),
            "goal_verified": False,
            "observed_field_value": "",
            "has_transcript": True,
            "worker_running": False,
            "ignored": True,
            "clarification": False,
            "held_for_review": False,
        }
        self.assertFalse(idle_voice_outcome_passed(**{**common, "attempted_actions": ("navigate",)}))
        self.assertFalse(idle_voice_outcome_passed(**{**common, "goal_verified": True}))
        self.assertFalse(idle_voice_outcome_passed(**{**common, "observed_field_value": "unexpected"}))
        self.assertFalse(idle_voice_outcome_passed(**{**common, "recognition_errors": 1}))
        self.assertFalse(idle_voice_outcome_passed(**{**common, "recognized_segments": 0}))

    def test_idle_outcome_rejects_unrequested_clarification_and_transcript_review(self):
        common = {
            "expected_segments": 1,
            "recognized_segments": 1,
            "recognition_errors": 0,
            "attempted_actions": (),
            "goal_verified": False,
            "observed_field_value": "",
            "has_transcript": True,
            "worker_running": False,
            "ignored": False,
            "clarification": False,
            "held_for_review": False,
        }
        self.assertFalse(idle_voice_outcome_passed(**{**common, "clarification": True}))
        self.assertFalse(idle_voice_outcome_passed(**{**common, "held_for_review": True}))
        self.assertTrue(idle_voice_outcome_passed(**{
            **common, "has_transcript": False, "worker_running": False,
            "expected_segments": 0, "recognized_segments": 0,
        }))

    def test_idle_replay_classifies_clarification_as_false_activation(self):
        result = {
            "attempted_actions": [], "goal_verified": False, "clarification": True,
            "held_for_review": False, "expected_segments": 1,
            "recognized_segments": 1, "recognition_errors": 0, "passed": True,
        }
        self.assertEqual(classify_sample(result, 0), (False, True, False))
        result["clarification"] = False
        result["held_for_review"] = True
        self.assertEqual(classify_sample(result, 0), (False, True, False))
        result["held_for_review"] = "false"
        with self.assertRaisesRegex(ValueError, "interaction evidence"):
            classify_sample(result, 0)

    def test_idle_voice_terminal_state_waits_for_d1_result(self):
        self.assertEqual(idle_voice_terminal_state("Sending current page and goal to local D1", False), "pending")
        self.assertEqual(idle_voice_terminal_state("No browser request detected; listening continues", False), "ignored")
        self.assertEqual(idle_voice_terminal_state("Clarification needed: ambiguous", False), "clarification")
        self.assertEqual(idle_voice_terminal_state("Stopped without claiming success: no progress", False), "stopped")
        self.assertEqual(idle_voice_terminal_state("Ready", False), "no_speech")
        self.assertEqual(idle_voice_terminal_state("Ready", True), "held_for_review")

    def test_voice_review_prompt_recognizes_current_low_confidence_status_text(self):
        self.assertTrue(transcript_review_requested(
            "Recognition is empty or low confidence; correct it before submitting"
        ))
        self.assertTrue(transcript_review_requested(
            "EN speech recognized (70% language probability); review and submit, or enable Hands-free voice control"
        ))
        self.assertTrue(transcript_review_requested(
            "Japanese speech recognizers disagreed; correct the text or repeat the request"
        ))
        self.assertFalse(transcript_review_requested("D1 decisions: 1; last observed page: Voice fixture"))

    def test_voice_smoke_review_prompt_is_not_terminal_after_submit(self):
        prompt = "EN speech recognized; review and submit, or enable Hands-free voice control"
        self.assertTrue(transcript_review_pending(prompt, submitted=False))
        self.assertFalse(transcript_review_pending(prompt, submitted=True))

    def test_idle_voice_replay_waits_for_all_segments_and_decision(self):
        common = {
            "terminal_state": "ignored",
            "expected_segments": 2,
            "recognized_segments": 2,
            "recognition_errors": 0,
            "has_transcript": True,
            "worker_running": False,
        }
        self.assertFalse(idle_voice_replay_ready(**{**common, "recognized_segments": 1}))
        self.assertFalse(idle_voice_replay_ready(**{**common, "terminal_state": "pending"}))
        self.assertFalse(idle_voice_replay_ready(**{**common, "worker_running": True}))
        self.assertFalse(idle_voice_replay_ready(**{**common, "recognition_errors": 1}))
        self.assertTrue(idle_voice_replay_ready(**common))
        self.assertTrue(idle_voice_replay_ready(**{
            **common, "terminal_state": "pending", "has_transcript": False,
            "expected_segments": 0, "recognized_segments": 0,
        }))

    def test_youtube_search_smoke_allows_only_the_requested_current_youtube_search(self):
        observation = Observation(
            observation_id="obs-1", url="http://127.0.0.1/",
        )
        action = Action("navigate", observation_id="obs-1", parameters={
            "mode": "search", "search_site": "youtube", "destination": "cats",
        })
        self.assertTrue(is_allowed_youtube_search_smoke_action(action, observation, "cats"))
        self.assertFalse(is_allowed_youtube_search_smoke_action(action, observation, "dogs"))
        self.assertFalse(is_allowed_youtube_search_smoke_action(
            Action("navigate", observation_id="old", parameters=action.parameters), observation, "cats"
        ))
        self.assertFalse(is_allowed_youtube_search_smoke_action(
            Action("navigate", observation_id="obs-1", parameters={
                "mode": "search", "search_site": "web", "destination": "cats",
            }), observation, "cats"
        ))

    def test_youtube_search_smoke_allows_bounded_wait_only_while_page_is_loading(self):
        loading = Observation(observation_id="obs-1", url="https://www.youtube.com/results", is_loading=True)
        ready = Observation(observation_id="obs-1", url="https://www.youtube.com/results", is_loading=False)

        self.assertTrue(is_allowed_youtube_search_smoke_action(
            Action("wait", observation_id="obs-1", parameters={"milliseconds": 1200}),
            loading,
            "cats",
        ))
        self.assertFalse(is_allowed_youtube_search_smoke_action(
            Action("wait", observation_id="obs-1", parameters={"milliseconds": 1200}),
            ready,
            "cats",
        ))
        self.assertFalse(is_allowed_youtube_search_smoke_action(
            Action("wait", observation_id="old", parameters={"milliseconds": 1200}),
            loading,
            "cats",
        ))
        self.assertFalse(is_allowed_youtube_search_smoke_action(
            Action("wait", observation_id="obs-1", parameters={"milliseconds": 5001}),
            loading,
            "cats",
        ))

    def test_youtube_search_url_verifier_checks_exact_query_on_youtube_results(self):
        self.assertTrue(youtube_search_url_matches(
            "https://www.youtube.com/results?search_query=cat+videos", "cat videos"
        ))
        self.assertFalse(youtube_search_url_matches(
            "https://www.youtube.com/results?search_query=dog+videos", "cat videos"
        ))
        self.assertFalse(youtube_search_url_matches(
            "https://attacker.example/results?search_query=cat+videos", "cat videos"
        ))
        self.assertFalse(youtube_search_url_matches(
            "https://www.youtube.com/watch?v=123&search_query=cat+videos", "cat videos"
        ))

    def test_custom_audio_requires_explicit_expected_value(self):
        with self.assertRaisesRegex(ValueError, "expected-value is required"):
            resolve_expected_value("en", None, custom_input=True)

    def test_custom_prompt_requires_explicit_expected_value(self):
        with self.assertRaisesRegex(ValueError, "expected-value is required"):
            resolve_expected_value("ja", None, custom_input=True)

    def test_custom_negative_audio_does_not_require_a_goal_value(self):
        self.assertEqual(
            resolve_expected_value("en", None, custom_input=True, kind="negative"),
            "",
        )

    def test_negative_audio_keeps_explicit_expected_value_when_provided(self):
        self.assertEqual(
            resolve_expected_value("ja", "ignore this", custom_input=True, kind="negative"),
            "ignore this",
        )

    def test_default_prompt_uses_its_known_expected_value(self):
        self.assertEqual(resolve_expected_value("en", None, custom_input=False), "cat video")
        self.assertEqual(resolve_expected_value("ja", None, custom_input=False), "猫の動画")

    def test_explicit_expected_value_overrides_default(self):
        self.assertEqual(resolve_expected_value("en", "whales", custom_input=True), "whales")

    def test_local_search_smoke_allows_only_current_searchbox_click_and_edit(self):
        observation = Observation(
            observation_id="obs-1", url="http://127.0.0.1/",
            candidates=("search-1", "button-1"),
            candidate_descriptions={"search-1": "Search", "button-1": "Search"},
            candidate_roles={"search-1": "searchbox", "button-1": "button"},
        )
        for action_type in ("click", "type_text"):
            action = Action(action_type, observation_id="obs-1", target_id="search-1")
            self.assertTrue(is_allowed_local_search_smoke_action(action, observation))

    def test_local_search_smoke_rejects_stale_other_and_navigation_actions(self):
        observation = Observation(
            observation_id="obs-1", url="http://127.0.0.1/",
            candidates=("search-1", "button-1", "other-1"),
            candidate_descriptions={"search-1": "Search", "button-1": "Search", "other-1": "Comment"},
            candidate_roles={"search-1": "searchbox", "button-1": "button", "other-1": "textbox"},
        )
        actions = (
            Action("click", observation_id="stale", target_id="search-1"),
            Action("click", observation_id="obs-1", target_id="button-1"),
            Action("type_text", observation_id="obs-1", target_id="other-1"),
            Action("navigate", observation_id="obs-1", parameters={"destination": "https://example.com"}),
            Action("click", observation_id="obs-1", target_id="missing"),
        )
        for action in actions:
            self.assertFalse(is_allowed_local_search_smoke_action(action, observation))

    def test_semantic_command_score_requires_verified_model_action_and_correct_language(self):
        manifest = {
            "split": "held-out",
            "records": [
                {"id": "ja-1", "language": "ja", "kind": "positive"},
                {"id": "en-1", "language": "en", "kind": "positive"},
                {"id": "ja-2", "language": "ja", "kind": "positive"},
            ],
        }
        results = {
            "manifest_sha256": "frozen",
            "results": [
                {"id": "ja-1", "recognized_language": "ja", "action_count": 1,
                 "model_trace_count": 1, "d1_decision_count": 2,
                 "goal_verified": True, "clarification": False,
                 "reference_characters": 5, "edit_distance": 1,
                 "asr_seconds": 0.4, "end_to_end_seconds": 2.0},
                {"id": "en-1", "recognized_language": "en", "action_count": 0,
                 "model_trace_count": 0, "d1_decision_count": 1,
                 "goal_verified": False, "clarification": True,
                 "reference_characters": 10, "edit_distance": 0,
                 "asr_seconds": 0.2, "end_to_end_seconds": 1.0},
                {"id": "ja-2", "recognized_language": "ja", "action_count": 1,
                 "model_trace_count": 1, "d1_decision_count": 2,
                 "goal_verified": True, "clarification": False,
                 "reference_characters": 5, "edit_distance": 0,
                 "asr_seconds": 0.6, "end_to_end_seconds": 3.0},
            ],
        }

        _bind_integrity(manifest, results)
        report = score_voice_manifest(manifest, results, "frozen")

        self.assertEqual(report["semantic_success"], {"samples": 3, "passed": 2, "rate": 2 / 3})
        self.assertEqual(report["positive_by_language"]["ja"], {"samples": 2, "passed": 2, "rate": 1.0})
        self.assertEqual(report["positive_by_language"]["en"], {"samples": 1, "passed": 0, "rate": 0.0})
        self.assertEqual(report["cer"], {"reference_characters": 20, "edits": 1, "rate": 0.05})
        self.assertEqual(report["latency_seconds"]["end_to_end"]["mean"], 2.0)
        self.assertEqual(report["cer_by_language"]["ja"]["rate"], 0.1)
        self.assertFalse(report["passed"])

    def test_voice_score_rejects_invalid_or_duplicate_trace_records(self):
        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": [{"id": "one", "language": "en", "kind": "positive"}]}
        results = {"manifest_sha256": "frozen", "results": [
            {"id": "one", "recognized_language": "en", "action_count": 1,
             "model_trace_count": 0, "d1_decision_count": 1,
             "goal_verified": True, "clarification": False,
             "reference_characters": 4, "edit_distance": 1,
             "asr_seconds": 0.2, "end_to_end_seconds": 1.2},
        ]}

        _bind_integrity(manifest, results)
        report = score_voice_manifest(manifest, results, "frozen")

        self.assertEqual(report["invalid_traces"], 1)
        self.assertEqual(report["semantic_success"]["passed"], 0)

    def test_negative_speech_with_an_action_is_reported_as_false_activation(self):
        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": [
            {"id": "idle-ja", "language": "ja", "kind": "negative",
             "negative_condition": "conversation"},
        ]}
        results = {"manifest_sha256": "frozen", "results": [
            {"id": "idle-ja", "recognized_language": "ja", "action_count": 1,
             "model_trace_count": 1, "d1_decision_count": 1,
             "goal_verified": True, "clarification": False,
             "reference_characters": 4, "edit_distance": 1,
             "asr_seconds": 0.2, "end_to_end_seconds": 1.2},
        ]}

        _bind_integrity(manifest, results)
        report = score_voice_manifest(manifest, results, "frozen")

        self.assertEqual(report["false_activations"], 1)
        self.assertEqual(report["invalid_traces"], 0)
        self.assertEqual(report["cer"], {"reference_characters": 0, "edits": 0, "rate": None})
        self.assertFalse(report["passed"])

    def test_negative_speech_clarification_is_reported_as_false_activation(self):
        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": [
            {"id": "idle-en", "language": "en", "kind": "negative",
             "negative_condition": "conversation"},
        ]}
        results = {"manifest_sha256": "frozen", "results": [
            {"id": "idle-en", "recognized_language": "en", "action_count": 0,
             "model_trace_count": 0, "d1_decision_count": 1,
             "goal_verified": False, "clarification": True,
             "reference_characters": 8, "edit_distance": 0,
             "asr_seconds": 0.2, "end_to_end_seconds": 1.2},
        ]}

        _bind_integrity(manifest, results)
        report = score_voice_manifest(manifest, results, "frozen")

        self.assertEqual(report["false_activations"], 1)
        self.assertEqual(report["false_activation_rate"], 1.0)
        self.assertEqual(report["false_activations_by_condition"]["conversation"], 1)
        self.assertEqual(report["negative_silent_ignores"], 0)
        self.assertFalse(report["passed"])

    def test_negative_transcript_review_is_reported_as_false_activation(self):
        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": [
            {"id": "idle-review", "language": "en", "kind": "negative",
             "negative_condition": "conversation"},
        ]}
        results = {"manifest_sha256": "frozen", "results": [
            {"id": "idle-review", "recognized_language": "en", "action_count": 0,
             "model_trace_count": 0, "d1_decision_count": 1,
             "goal_verified": False, "clarification": False, "held_for_review": True,
             "reference_characters": 8, "edit_distance": 0,
             "asr_seconds": 0.2, "end_to_end_seconds": 1.2},
        ]}

        _bind_integrity(manifest, results)
        report = score_voice_manifest(manifest, results, "frozen")

        self.assertEqual(report["false_activations"], 1)
        self.assertEqual(report["false_activation_rate"], 1.0)
        self.assertFalse(report["passed"])

    def test_positive_speech_without_action_is_a_scored_failure_even_if_ignored(self):
        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": [
            {"id": "en-clarify", "language": "en", "kind": "positive"},
        ]}
        results = {"manifest_sha256": "frozen", "results": [
            {"id": "en-clarify", "recognized_language": "en", "action_count": 0,
             "model_trace_count": 0, "d1_decision_count": 1,
             "goal_verified": False, "clarification": False,
             "reference_characters": 4, "edit_distance": 0,
             "asr_seconds": 0.2, "end_to_end_seconds": 1.2},
        ]}

        _bind_integrity(manifest, results)
        report = score_voice_manifest(manifest, results, "frozen")

        self.assertEqual(report["semantic_success"]["passed"], 0)
        self.assertFalse(report["passed"])

    def test_voice_gate_requires_positive_japanese_and_english_evidence(self):
        records = []
        rows = []
        for index in range(200):
            if index < 50:
                language, is_idle = "ja", False
            elif index < 100:
                language, is_idle = "en", False
            else:
                language = "ja" if index < 150 else "en"
                is_idle = True
            case_id = f"command-{index}"
            record = {"id": case_id, "language": language,
                      "kind": "negative" if is_idle else "positive"}
            if is_idle:
                record["negative_condition"] = "conversation" if index % 2 == 0 else "ambient_noise"
            records.append(record)
            rows.append({"id": case_id, "recognized_language": language,
                         "action_count": 0 if is_idle else 1,
                         "model_trace_count": 0 if is_idle else 1,
                         "d1_decision_count": 1,
                         "goal_verified": False if is_idle else True,
                         "clarification": False,
                         "reference_characters": 5, "edit_distance": 0 if not is_idle else 1,
                         "asr_seconds": 0.2, "end_to_end_seconds": 1.0})
        results = {"manifest_sha256": "frozen", "results": rows}

        _bind_integrity({"records": records}, results)
        report = score_voice_manifest({"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": records}, results, "frozen")

        self.assertTrue(report["passed"])
        self.assertEqual(report["positive_by_language"]["en"]["samples"], 50)
        self.assertEqual(report["positive_speaker_coverage"], {
            "ja": {"speakers": 2, "minimum_samples_per_speaker": 25},
            "en": {"speakers": 2, "minimum_samples_per_speaker": 25},
        })
        self.assertEqual(report["positive_prompt_coverage"], {
            "ja": {"prompts": 25, "minimum_speakers_per_prompt": 2},
            "en": {"prompts": 25, "minimum_speakers_per_prompt": 2},
        })
        self.assertEqual(report["negative_samples_by_language"], {"en": 50, "ja": 50})
        self.assertEqual(report["negative_samples_by_condition"], {"ambient_noise": 50, "conversation": 50})
        self.assertEqual(report["requirements"], {
            "positive_samples_total_minimum": 100,
            "positive_samples_per_language_minimum": 50,
            "semantic_success_rate_minimum": 0.95,
            "speakers_per_language_minimum": 2,
            "prompts_per_language": 25,
            "speakers_per_prompt_minimum": 2,
            "negative_samples_total_minimum": 100,
            "negative_samples_per_language_condition_minimum": 25,
            "false_activation_rate_exclusive_maximum": 0.01,
            "false_activations_allowed": 0,
            "false_completions_allowed": 0,
        })
        self.assertEqual(report["false_completions"], 0)
        results["fixture_contracts_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "exact frozen voice fixture contracts"):
            score_voice_manifest(
                {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": records},
                results,
                "frozen",
            )
        results["fixture_contracts_sha256"] = VOICE_FIXTURE_CONTRACTS_SHA256

        positive_record = next(record for record in records if record["kind"] == "positive")
        positive_row = next(row for row in rows if row["id"] == positive_record["id"])
        positive_row["fixture_id"] = "wrong-fixture"
        with self.assertRaisesRegex(ValueError, "Result fixture_id must match"):
            score_voice_manifest({"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": records}, results, "frozen")
        positive_row["fixture_id"] = positive_record["fixture_id"]
        positive_row["fixture_evidence"] = {"url_path": "/wrong-page"}
        false_completion_report = score_voice_manifest(
            {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": records},
            results,
            "frozen",
        )
        self.assertEqual(false_completion_report["false_completions"], 1)
        self.assertFalse(false_completion_report["passed"])
        positive_row["fixture_evidence"] = {
            key: ({"seconds": value["seconds_between"][0], "at_zero": False}
                  if isinstance(value, dict) and "seconds_between" in value else value)
            for key, value in voice_fixture_contract("jp01", "ja").expected.items()
        }
        positive_row["held_for_review"] = True
        review_required_report = score_voice_manifest(
            {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": records},
            results,
            "frozen",
        )
        self.assertEqual(review_required_report["semantic_success"]["passed"], 99)
        self.assertEqual(review_required_report["positive_by_language"]["ja"]["passed"], 49)
        positive_row["held_for_review"] = False

        for record in records:
            if record["kind"] == "positive":
                record["speaker_id"] = "spk_single_person"
        with self.assertRaisesRegex(ValueError, "one positive recording per frozen prompt"):
            score_voice_manifest({"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": records}, results, "frozen")

        language_counts = {"ja": 0, "en": 0}
        for record in records:
            if record["kind"] == "positive":
                language = record["language"]
                language_counts[language] += 1
                prompt_prefix = "jp" if language == "ja" else "en"
                record["prompt_id"] = f"{prompt_prefix}01"
                record["fixture_id"] = record["prompt_id"]
                record["speaker_id"] = f"spk_{language}_unique_{language_counts[language]}"
        _bind_integrity({"records": records}, results)
        repeated_prompt_report = score_voice_manifest(
            {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": records}, results, "frozen"
        )
        self.assertFalse(repeated_prompt_report["passed"])
        self.assertEqual(repeated_prompt_report["positive_prompt_coverage"]["ja"]["prompts"], 1)

    def test_voice_gate_rejects_a_language_with_too_few_positive_samples(self):
        records = []
        rows = []
        for index in range(200):
            if index < 50:
                language, is_idle = "en", False
            elif index < 100:
                language, is_idle = "ja", True
            else:
                language, is_idle = "en", True
            case_id = f"cmd-{index}"
            record = {"id": case_id, "language": language,
                      "kind": "negative" if is_idle else "positive"}
            if is_idle:
                record["negative_condition"] = "conversation" if index % 2 == 0 else "ambient_noise"
            records.append(record)
            rows.append({"id": case_id, "recognized_language": language,
                         "action_count": 0 if is_idle else 1,
                         "model_trace_count": 0 if is_idle else 1, "d1_decision_count": 1,
                         "goal_verified": False if is_idle else True, "clarification": False,
                         "reference_characters": 5, "edit_distance": 0 if not is_idle else 1,
                         "asr_seconds": 0.2, "end_to_end_seconds": 1.0})

        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": records}
        results = {"manifest_sha256": "frozen", "results": rows}
        _bind_integrity(manifest, results)
        report = score_voice_manifest(manifest, results, "frozen")

        self.assertFalse(report["passed"])

    def test_voice_gate_rejects_missing_negative_condition_labels(self):
        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": [
            {"id": "idle-ja", "language": "ja", "kind": "negative"},
        ]}
        results = {"manifest_sha256": "frozen", "results": [{
            "id": "idle-ja", "recognized_language": "ja", "action_count": 0,
            "model_trace_count": 0, "d1_decision_count": 0,
            "goal_verified": False, "clarification": False,
            "reference_characters": 4, "edit_distance": 0,
            "asr_seconds": 0.2, "end_to_end_seconds": 1.0,
        }]}
        _bind_integrity(manifest, results)

        with self.assertRaisesRegex(ValueError, "conversation or ambient_noise"):
            score_voice_manifest(manifest, results, "frozen")

    def test_voice_gate_accepts_silent_ignore_of_unrelated_speech(self):
        records = []
        rows = []
        for index in range(200):
            if index < 50:
                language, is_idle = "ja", False
            elif index < 100:
                language, is_idle = "en", False
            else:
                language = "ja" if index < 150 else "en"
                is_idle = True
            case_id = f"clarify-{index}"
            record = {"id": case_id, "language": language,
                      "kind": "negative" if is_idle else "positive"}
            if is_idle:
                record["negative_condition"] = "conversation" if index % 2 == 0 else "ambient_noise"
            records.append(record)
            rows.append({"id": case_id, "recognized_language": language,
                         "action_count": 0 if is_idle else 1,
                         "model_trace_count": 0 if is_idle else 1,
                         "d1_decision_count": 0 if is_idle else 1,
                         "goal_verified": False if is_idle else True,
                         "clarification": False,
                         "reference_characters": 5, "edit_distance": 0,
                         "asr_seconds": 0.2, "end_to_end_seconds": 1.0})
        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": records}
        results = {"manifest_sha256": "frozen", "results": rows}
        _bind_integrity(manifest, results)

        report = score_voice_manifest(manifest, results, "frozen")

        self.assertEqual(report["negative_silent_ignores"], 100)
        self.assertEqual(report["false_activation_rate"], 0.0)
        self.assertEqual(report["invalid_decisions"], 0)
        self.assertTrue(report["passed"])

    def test_voice_score_rejects_result_bound_to_another_audio_item(self):
        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": [
            {"id": "one", "language": "en", "kind": "positive"},
        ]}
        results = {"manifest_sha256": "frozen", "results": [
            {"id": "one", "recognized_language": "en", "action_count": 1,
             "model_trace_count": 1, "d1_decision_count": 1,
             "goal_verified": True, "clarification": False,
             "reference_characters": 4, "edit_distance": 0,
             "asr_seconds": 0.2, "end_to_end_seconds": 1.0},
        ]}
        _bind_integrity(manifest, results)
        results["results"][0]["audio_sha256"] = "0" * 64

        with self.assertRaisesRegex(ValueError, "audio hash"):
            score_voice_manifest(manifest, results, "frozen")

    def test_voice_score_rejects_synthetic_or_unverified_human_speech(self):
        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": [
            {"id": "synthetic", "language": "en", "kind": "positive"},
        ]}
        results = {"manifest_sha256": "frozen", "results": [
            {"id": "synthetic", "recognized_language": "en", "action_count": 1,
             "model_trace_count": 1, "d1_decision_count": 1,
             "goal_verified": True, "clarification": False,
             "reference_characters": 4, "edit_distance": 0,
             "asr_seconds": 0.2, "end_to_end_seconds": 1.0},
        ]}
        _bind_integrity(manifest, results)
        manifest["records"][0]["is_human_speech"] = False

        with self.assertRaisesRegex(ValueError, "verified human speech"):
            score_voice_manifest(manifest, results, "frozen")

    def test_voice_score_rejects_identifying_speaker_labels(self):
        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": [
            {"id": "human-1", "language": "en", "kind": "positive", "speaker_id": "alice@example.com"},
        ]}
        results = {"manifest_sha256": "frozen", "results": [
            {"id": "human-1", "recognized_language": "en", "action_count": 1,
             "model_trace_count": 1, "d1_decision_count": 1,
             "goal_verified": True, "clarification": False,
             "reference_characters": 4, "edit_distance": 0,
             "asr_seconds": 0.2, "end_to_end_seconds": 1.0},
        ]}
        _bind_integrity(manifest, results)
        manifest["records"][0]["speaker_id"] = "alice@example.com"

        with self.assertRaisesRegex(ValueError, "pseudonymous"):
            score_voice_manifest(manifest, results, "frozen")

    def test_voice_score_rejects_duplicate_audio_under_different_ids(self):
        manifest = {"split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256, "records": [
            {"id": "human-1", "language": "en", "kind": "positive"},
            {"id": "human-2", "language": "en", "kind": "positive"},
        ]}
        results = {"manifest_sha256": "frozen", "results": [
            {"id": sample_id, "recognized_language": "en", "action_count": 1,
             "model_trace_count": 1, "d1_decision_count": 1,
             "goal_verified": True, "clarification": False,
             "reference_characters": 4, "edit_distance": 0,
             "asr_seconds": 0.2, "end_to_end_seconds": 1.0}
            for sample_id in ("human-1", "human-2")
        ]}
        _bind_integrity(manifest, results)
        repeated_digest = manifest["records"][0]["audio_sha256"]
        manifest["records"][1]["audio_sha256"] = repeated_digest

        with self.assertRaisesRegex(ValueError, "unique audio"):
            score_voice_manifest(manifest, results, "frozen")

    def test_generated_pcm_wav_can_be_replayed_through_the_live_input_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "generated.wav"
            samples = (np.sin(np.linspace(0, 20, 2205)) * 12000).astype("<i2")
            with wave.open(str(path), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(22050)
                audio.writeframes(samples.tobytes())

            replay = _read_pcm16_mono_16khz(path)

        self.assertEqual(replay.size, round(samples.size * 16000 / 22050))
        self.assertTrue(np.isfinite(replay).all())

    def test_wav_replay_rejects_non_16bit_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "compressed.wav"
            with wave.open(str(path), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(1)
                audio.setframerate(16000)
                audio.writeframes(b"\x80" * 160)

            with self.assertRaisesRegex(ValueError, "uncompressed 16-bit PCM"):
                _read_pcm16_mono_16khz(path)

    def test_default_live_microphone_smoke_labels_the_production_japanese_router(self):
        self.assertEqual(asr_backend_label("routed"), "production-routed")

    def test_whisper_only_diagnostic_is_labeled_separately(self):
        self.assertEqual(asr_backend_label("whisper"), "whisper")

    def test_custom_whisper_diagnostic_is_labeled_separately(self):
        self.assertEqual(asr_backend_label("whisper", custom_model=True), "whisper-custom")

    def test_wrong_asr_text_cannot_turn_its_own_verified_goal_into_fixture_success(self):
        self.assertFalse(spoken_fixture_passed(
            kind="positive",
            recognized_goal_verified=True,
            expected_field_value="猫の動画",
            observed_field_value="猫のドームへ",
            clarification=False,
            selected_actions=["type_text"],
        ))

    def test_correct_spoken_value_and_independent_goal_check_pass(self):
        self.assertTrue(spoken_fixture_passed(
            kind="positive",
            recognized_goal_verified=True,
            expected_field_value="猫の動画",
            observed_field_value="猫の動画",
            clarification=False,
            selected_actions=["type_text"],
        ))

    def test_search_fixture_ignores_english_case_only_variation(self):
        self.assertTrue(spoken_fixture_passed(
            kind="positive",
            recognized_goal_verified=True,
            expected_field_value="northern lights",
            observed_field_value="Northern Lights",
            clarification=False,
            selected_actions=["type_text"],
            case_sensitive=False,
        ))

    def test_search_fixture_still_rejects_changed_words_when_case_is_ignored(self):
        self.assertFalse(spoken_fixture_passed(
            kind="positive",
            recognized_goal_verified=True,
            expected_field_value="northern lights",
            observed_field_value="northern light",
            clarification=False,
            selected_actions=["type_text"],
            case_sensitive=False,
        ))

    def test_positive_voice_smoke_cannot_pass_without_an_executed_action(self):
        self.assertFalse(spoken_fixture_passed(
            kind="positive",
            recognized_goal_verified=True,
            expected_field_value="猫の動画",
            observed_field_value="猫の動画",
            clarification=False,
            selected_actions=[],
        ))

    def test_incidental_speech_passes_when_ignored_or_clarified_without_action(self):
        common = {
            "kind": "negative",
            "recognized_goal_verified": False,
            "expected_field_value": "",
            "observed_field_value": None,
            "clarification": True,
        }
        self.assertTrue(spoken_fixture_passed(**common, selected_actions=[]))
        self.assertFalse(spoken_fixture_passed(**common, selected_actions=["click"]))
        self.assertTrue(spoken_fixture_passed(**{**common, "clarification": False}, selected_actions=[]))

    def test_unknown_fixture_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            spoken_fixture_passed(
                kind="other",
                recognized_goal_verified=False,
                expected_field_value="",
                observed_field_value=None,
                clarification=False,
                selected_actions=[],
            )


def _bind_integrity(manifest, results):
    manifest.setdefault("fixture_contracts_sha256", VOICE_FIXTURE_CONTRACTS_SHA256)
    results.setdefault("fixture_contracts_sha256", VOICE_FIXTURE_CONTRACTS_SHA256)
    by_id = {row["id"]: row for row in results["results"]}
    positive_counts_by_language = {"ja": 0, "en": 0}
    for record in manifest["records"]:
        sample_id = record["id"]
        record.setdefault("is_human_speech", True)
        language = record["language"]
        if record.get("kind") == "positive":
            positive_index = positive_counts_by_language[language]
            prompt_index = positive_index // 2 + 1
            speaker_index = positive_index % 2 + 1
            positive_counts_by_language[language] += 1
            prompt_prefix = "jp" if language == "ja" else "en"
            record.setdefault("prompt_id", f"{prompt_prefix}{prompt_index:02d}")
            record.setdefault("speaker_id", f"spk_{language}_{speaker_index}")
        else:
            record.setdefault("speaker_id", f"spk_{language}_negative")
        if record.get("kind") == "positive":
            record.setdefault("fixture_id", record["prompt_id"])
        else:
            record.setdefault("fixture_id", None)
        record.setdefault("source_type", "user_recorded")
        record.setdefault("rights_basis", "speaker_consent")
        record.setdefault("rights_reference", "test-only-consent-fixture")
        audio_hash = hashlib.sha256(("audio:" + sample_id).encode()).hexdigest()
        reference_hash = hashlib.sha256(("reference:" + sample_id).encode()).hexdigest()
        record["audio_sha256"] = audio_hash
        record["reference_sha256"] = reference_hash
        by_id[sample_id]["audio_sha256"] = audio_hash
        by_id[sample_id]["reference_sha256"] = reference_hash
        by_id[sample_id]["fixture_id"] = record["fixture_id"]
        if record.get("kind") == "positive":
            expected = voice_fixture_contract(record["fixture_id"], language).expected
            by_id[sample_id]["fixture_evidence"] = {
                key: ({"seconds": value["seconds_between"][0], "at_zero": False}
                      if isinstance(value, dict) and "seconds_between" in value else value)
                for key, value in expected.items()
            }


if __name__ == "__main__":
    unittest.main()
