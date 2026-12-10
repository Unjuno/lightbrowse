import copy
import hashlib
import json
from types import SimpleNamespace
import tempfile
import unittest
from pathlib import Path
from urllib.request import urlopen
from unittest.mock import patch

from lightbrowse.agent_loop import Observation

from lightbrowse.voice_fixtures import (
    VOICE_FIXTURE_CONTRACTS,
    verify_voice_fixture,
    voice_fixture_contract,
)
from scripts.run_voice_holdout import run_record, validate_holdout
from scripts.voice_fixture_pages import (
    VoiceFixtureServer,
    fixture_evidence_from_observation,
    history_setup_paths,
    initial_path,
)


def evidence_satisfying(contract):
    evidence = {}
    for key, expected in contract.expected.items():
        if isinstance(expected, dict) and "seconds_between" in expected:
            evidence[key] = {"seconds": expected["seconds_between"][0], "at_zero": False}
        else:
            evidence[key] = copy.deepcopy(expected)
    return evidence


class VoiceFixtureContractTests(unittest.TestCase):
    def test_catalog_covers_all_frozen_bilingual_prompt_ids(self):
        self.assertEqual(len(VOICE_FIXTURE_CONTRACTS), 50)
        for language, prefix in (("ja", "jp"), ("en", "en")):
            expected = {f"{prefix}{index:02d}" for index in range(1, 26)}
            actual = {
                fixture_id for fixture_id, contract in VOICE_FIXTURE_CONTRACTS.items()
                if contract.language == language
            }
            self.assertEqual(actual, expected)

    def test_contract_requires_each_independent_observation(self):
        for fixture_id, contract in VOICE_FIXTURE_CONTRACTS.items():
            with self.subTest(fixture_id=fixture_id):
                evidence = evidence_satisfying(contract)
                self.assertTrue(verify_voice_fixture(fixture_id, contract.language, evidence))
                self.assertFalse(verify_voice_fixture(fixture_id, contract.language, {}))

    def test_evidence_that_disagrees_with_contract_fails(self):
        contract = voice_fixture_contract("jp25", "ja")
        evidence = evidence_satisfying(contract)
        evidence["fresh_confirmation"] = False
        self.assertFalse(verify_voice_fixture("jp25", "ja", evidence))

    def test_fixture_id_cannot_be_reused_across_languages(self):
        with self.assertRaisesRegex(ValueError, "record language"):
            voice_fixture_contract("jp01", "en")
        self.assertFalse(verify_voice_fixture("en01", "en", None))

    def test_media_values_are_numeric_finite_and_toleranced(self):
        self.assertTrue(verify_voice_fixture("en20", "en", {"media_volume": 0.355}))
        for invalid in (True, float("nan"), 0.4, "0.35"):
            with self.subTest(invalid=invalid):
                self.assertFalse(verify_voice_fixture("en20", "en", {"media_volume": invalid}))

    def test_every_contract_has_a_local_start_page(self):
        for fixture_id in VOICE_FIXTURE_CONTRACTS:
            with self.subTest(fixture_id=fixture_id):
                self.assertTrue(initial_path(fixture_id).startswith("/"))
                self.assertIsInstance(history_setup_paths(fixture_id), tuple)

    def test_independent_evidence_normalizes_candidate_role_and_confirmation(self):
        focused = Observation(
            "obs", "http://127.0.0.1/form", dom_summary="受付完了 — submission completed at 123",
            candidate_descriptions={"address": "textbox Address", "next": "textbox Next input"},
            focused_candidate="next", form_values={"address": "中央通り"},
        )
        evidence = fixture_evidence_from_observation(focused, "jp25")
        self.assertEqual(evidence["submitted_values"], {"Address": "中央通り"})
        self.assertEqual(evidence["confirmation_text"], "受付完了")
        self.assertTrue(evidence["fresh_confirmation"])
        focus = Observation(
            "obs", "http://127.0.0.1/controls",
            candidate_descriptions={"next": "textbox Next input"}, focused_candidate="next",
        )
        self.assertEqual(fixture_evidence_from_observation(focus, "en12")["focused_field"], "Next input")

    def test_fixture_server_serves_only_local_pages_and_media(self):
        with VoiceFixtureServer("jp01", "ja") as server:
            with urlopen(server.base_url + "/map", timeout=2) as response:
                page = response.read().decode("utf-8")
                self.assertEqual(response.status, 200)
                self.assertIn("地図", page)
            with urlopen(server.base_url + "/voice-fixture.webm", timeout=2) as response:
                self.assertEqual(response.headers.get_content_type(), "video/webm")
                self.assertGreater(int(response.headers["Content-Length"]), 1000)

    def test_manifest_validation_rejects_audio_path_escape_before_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "private-data"
            root.mkdir()
            manifest = {
                "split": "held-out",
                "fixture_contracts_sha256": __import__(
                    "lightbrowse.voice_fixtures", fromlist=["VOICE_FIXTURE_CONTRACTS_SHA256"]
                ).VOICE_FIXTURE_CONTRACTS_SHA256,
                "records": [{
                    "id": "record-1", "language": "ja", "kind": "negative",
                    "audio": "../outside.wav", "audio_sha256": "0" * 64,
                    "reference_sha256": __import__("hashlib").sha256(b"").hexdigest(),
                    "negative_condition": "conversation",
                    "is_human_speech": True, "source_type": "user_recorded",
                    "rights_basis": "speaker_consent", "rights_reference": "consent-1",
                    "speaker_id": "spk_01",
                }],
            }
            with self.assertRaisesRegex(ValueError, "inside"):
                validate_holdout(manifest, root)

    def test_runner_rejects_synthetic_record_even_when_manifest_is_marked_held_out(self):
        from lightbrowse.voice_fixtures import VOICE_FIXTURE_CONTRACTS_SHA256
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "private-data"
            root.mkdir()
            manifest = {
                "split": "held-out", "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256,
                "records": [{
                    "id": "record-1", "language": "ja", "kind": "negative", "speaker_id": "spk_01",
                    "audio": "missing.wav", "audio_sha256": "0" * 64,
                    "reference_sha256": hashlib.sha256(b"").hexdigest(),
                    "negative_condition": "conversation", "is_human_speech": False,
                    "source_type": "synthetic", "rights_basis": "dataset_license",
                    "rights_reference": "license-1",
                }],
            }
            with self.assertRaisesRegex(ValueError, "human origin"):
                validate_holdout(manifest, root)

    def test_runner_persists_only_sanitized_fields_from_voice_process(self):
        record = {
            "id": "opaque-01", "language": "ja", "kind": "positive", "speaker_id": "spk_01",
            "fixture_id": "jp08", "reference": "タイトルに春の便りと入力して",
            "audio_sha256": "1" * 64, "reference_sha256": hashlib.sha256(
                "タイトルに春の便りと入力して".encode("utf-8")
            ).hexdigest(),
        }
        child = {
            "record_id": "opaque-01", "recognized_language": "ja", "asr_seconds": 1.25,
            "end_to_end_seconds": 4.5, "edit_distance": 1, "goal_verified": True,
            "fixture_evidence": {"field_values": {"Title": "春の便り"}}, "action_count": 1,
            "model_trace_count": 1, "d1_decision_count": 2, "clarification": False,
            "held_for_review": False, "passed": True, "transcript": "must never be copied",
        }
        process = SimpleNamespace(stdout="noise\n" + json.dumps(child), returncode=0)
        with patch("scripts.run_voice_holdout.subprocess.run", return_value=process):
            result = run_record(record, Path("clip.wav"))
        self.assertTrue(result["goal_verified"])
        self.assertNotIn("transcript", result)
        self.assertNotIn("reference", result)
        self.assertEqual(result["fixture_evidence"], {"field_values": {"Title": "春の便り"}})


if __name__ == "__main__":
    unittest.main()
