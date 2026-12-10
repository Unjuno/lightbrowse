import unittest
import base64
import hashlib
import json

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from scripts.score_browser_holdout import score
from scripts.model_decision_attestation import canonical_json


class BrowserHoldoutScoringTests(unittest.TestCase):
    def test_scores_a_fresh_held_out_split_without_requiring_legacy_name(self):
        private_key = Ed25519PrivateKey.generate()
        public_key = base64.b64encode(
            private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).decode("ascii")
        manifest = {"split": "fresh-held-out", "suite": "browser", "cases": [
            {"id": "a", "environment": "local", "category": "navigation"},
        ]}
        results = self._result_header(public_key) | {
            "manifest_sha256": "frozen", "results": [self._row("a", True, private_key)],
        }

        report = score(manifest, results, "frozen")

        self.assertEqual(report["local"], {"cases": 1, "passed": 1})
        self.assertEqual(report["false_completions"], 0)

    def test_reports_success_by_environment_and_task_category(self):
        manifest = {
            "split": "held-out",
            "suite": "browser",
            "cases": [
                {"id": "a", "environment": "local", "category": "search"},
                {"id": "b", "environment": "local", "category": "search"},
                {"id": "c", "environment": "public", "category": "form"},
            ],
        }
        private_key = Ed25519PrivateKey.generate()
        public_key = base64.b64encode(
            private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).decode("ascii")
        results = self._result_header(public_key) | {"manifest_sha256": "frozen", "results": [
            self._row("a", True, private_key), self._row("b", False, private_key),
            self._row("c", True, private_key),
        ]}

        report = score(manifest, results, "frozen")

        self.assertEqual(report["by_category"], {
            "form": {"cases": 1, "passed": 1, "success_rate": 1.0},
            "search": {"cases": 2, "passed": 1, "success_rate": 0.5},
        })
        self.assertEqual(report["by_environment"], {
            "local": {"cases": 2, "passed": 1, "success_rate": 0.5},
            "public": {"cases": 1, "passed": 1, "success_rate": 1.0},
        })

    def test_rejects_unsigned_or_modified_d1_trace(self):
        private_key = Ed25519PrivateKey.generate()
        public_key = base64.b64encode(
            private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).decode("ascii")
        row = self._row("a", True, private_key)
        row["model_calls"][0]["attestation"]["payload"]["calls_sha256"] = "f" * 64
        manifest = {"split": "held-out", "suite": "browser", "cases": [
            {"id": "a", "environment": "local", "category": "search"},
        ]}
        results = self._result_header(public_key) | {"manifest_sha256": "frozen", "results": [row]}

        report = score(manifest, results, "frozen")

        self.assertEqual(report["invalid_model_traces"], 1)
        self.assertFalse(report["passed"])

    def test_reports_setup_failure_without_mislabeling_it_as_a_model_trace(self):
        private_key = Ed25519PrivateKey.generate()
        public_key = base64.b64encode(
            private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).decode("ascii")
        row = self._row("a", False, private_key)
        row.update({"status": "error", "actions": [], "model_calls": [], "steps": []})
        manifest = {"split": "fresh-held-out", "suite": "browser", "cases": [
            {"id": "a", "environment": "public", "category": "navigation"},
        ]}
        results = self._result_header(public_key) | {"manifest_sha256": "frozen", "results": [row]}

        report = score(manifest, results, "frozen")

        self.assertEqual(report["invalid_model_traces"], 0)
        self.assertEqual(report["unattempted_cases"], 1)
        self.assertFalse(report["passed"])

    def test_counts_status_completion_claim_even_when_boolean_flag_is_false(self):
        private_key = Ed25519PrivateKey.generate()
        public_key = base64.b64encode(
            private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).decode("ascii")
        row = self._row("a", False, private_key)
        row["status"] = "completed"
        manifest = {"split": "held-out", "suite": "browser", "cases": [
            {"id": "a", "environment": "local", "category": "form"},
        ]}
        results = self._result_header(public_key) | {"manifest_sha256": "frozen", "results": [row]}

        report = score(manifest, results, "frozen")

        self.assertEqual(report["false_completions"], 1)
        self.assertEqual(report["invalid_result_records"], 1)
        self.assertFalse(report["passed"])

    def test_rejects_wrong_public_key_for_valid_signature(self):
        private_key = Ed25519PrivateKey.generate()
        attacker_key = Ed25519PrivateKey.generate()
        public_key = base64.b64encode(
            attacker_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).decode("ascii")
        row = self._row("a", True, private_key)
        manifest = {"split": "held-out", "suite": "browser", "cases": [
            {"id": "a", "environment": "local", "category": "search"},
        ]}
        results = self._result_header(public_key) | {"manifest_sha256": "frozen", "results": [row]}

        report = score(manifest, results, "frozen")

        self.assertEqual(report["invalid_model_traces"], 1)

    def test_accepts_attested_three_way_browser_intent_choice(self):
        private_key = Ed25519PrivateKey.generate()
        public_key = base64.b64encode(
            private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).decode("ascii")
        manifest = {"split": "held-out", "suite": "browser", "cases": [
            {"id": "a", "environment": "local", "category": "search"},
        ]}
        row = self._row_with_choice_intent("a", True, private_key)
        results = self._result_header(public_key) | {"manifest_sha256": "frozen", "results": [row]}

        report = score(manifest, results, "frozen")

        self.assertEqual(report["invalid_model_traces"], 0)
        self.assertEqual(report["local"], {"cases": 1, "passed": 1})

    def test_rejects_executed_browser_action_after_negative_intent_choice(self):
        private_key = Ed25519PrivateKey.generate()
        public_key = base64.b64encode(
            private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).decode("ascii")
        manifest = {"split": "held-out", "suite": "browser", "cases": [
            {"id": "a", "environment": "local", "category": "search"},
        ]}
        row = self._row_with_choice_intent(
            "a", True, private_key, classification="not_browser_request"
        )
        results = self._result_header(public_key) | {"manifest_sha256": "frozen", "results": [row]}

        report = score(manifest, results, "frozen")

        self.assertEqual(report["invalid_model_traces"], 1)
        self.assertEqual(report["local"]["passed"], 0)
        self.assertFalse(report["passed"])


    @staticmethod
    def _result_header(public_key):
        return {
            "attestation_public_key": public_key,
            "source_revision": "1" * 40,
            "model_endpoint": "http://127.0.0.1:9932/v1/systemone",
            "model": {"model_name": "d1-Omni-2B-Q8_0.gguf"},
            "model_artifacts": {"d1-Omni-2B-Q8_0.gguf": {"sha256": "2" * 64}},
        }

    @staticmethod
    def _row(case_id, verified, private_key):
        response = {"answers": {"next_action": {"type": "choice", "choice": "a1"}}}
        actual_call = {
            "step": 0,
            "observation_id": "obs-1",
            "endpoint": "http://127.0.0.1:9932/v1/systemone",
            "phase": "exact-action",
            "offered_ids": ["a1", "a2"],
            "selected_id": "a1",
            "response": response,
            "request_sha256": "0" * 64,
            "response_sha256": hashlib.sha256(canonical_json(response)).hexdigest(),
        }
        actual_call["type"] = "action"
        actual_call["response"] = {"answers": {"next_action": {"choice": "a1"}}}
        actual_call["response_sha256"] = hashlib.sha256(canonical_json(actual_call["response"])).hexdigest()
        action_sha256 = "3" * 64
        calls_sha256 = hashlib.sha256(canonical_json([actual_call])).hexdigest()
        response = actual_call["response"]
        payload = {
            "schema": "lightbrowse.model-decision-envelope.v1",
            "manifest_sha256": "frozen",
            "source_revision": "1" * 40,
            "model_name": "d1-Omni-2B-Q8_0.gguf",
            "model_sha256": "2" * 64,
            "endpoint": "http://127.0.0.1:9932/v1/systemone",
            "step": 0,
            "observation_id": "obs-1",
            "action_sha256": action_sha256,
            "fault_injected": False,
            "executed_action_sha256": action_sha256,
            "fault_injection_sha256": None,
            "response_sha256": hashlib.sha256(canonical_json(response)).hexdigest(),
            "calls_sha256": calls_sha256,
        }
        signature = base64.b64encode(private_key.sign(canonical_json(payload))).decode("ascii")
        return {
            "id": case_id,
            "status": "completed" if verified else "needs_user",
            "completed": verified,
            "independently_verified": verified,
            "fallback_used": False,
            "model_calls": [{
                "step": 0,
                "observation_id": "obs-1",
                "response": response,
                "calls": [actual_call],
                "action_sha256": action_sha256,
                "fault_injected": False,
                "executed_action_sha256": action_sha256,
                "fault_injection_sha256": None,
                "attestation": {"payload": payload, "signature": signature},
            }],
            "actions": ["click"],
            "steps": [{"observation_id": "obs-1", "action_sha256": action_sha256,
                       "observation_before_url": "https://example.com/",
                       "fault_injected": False, "fault_kind": None,
                       "injected_wrong_target": None,
                       "model_selected_wrong_link": False,
                       "executed_action_sha256": action_sha256}],
        }

    @classmethod
    def _row_with_choice_intent(cls, case_id, verified, private_key, *, classification="browser_request"):
        row = cls._row(case_id, verified, private_key)
        entry = row["model_calls"][0]
        probabilities = {
            "browser_request": 0.95,
            "not_browser_request": 0.03,
            "unclear": 0.02,
        }
        if classification != "browser_request":
            probabilities = {
                "browser_request": 0.03,
                "not_browser_request": 0.95,
                "unclear": 0.02,
            }
        confidence = probabilities[classification]
        call = {
            "type": "browser_request",
            "step": 0,
            "observation_id": "obs-1",
            "endpoint": "http://127.0.0.1:9932/v1/systemone",
            "response": {"answers": {"browser_request": {
                "type": "choice",
                "choice": classification,
                "probabilities": probabilities,
                "confidence": confidence,
            }}},
            "request_sha256": "4" * 64,
        }
        call["response_sha256"] = hashlib.sha256(canonical_json(call["response"])).hexdigest()
        call.update({
            "probability": probabilities["browser_request"],
            "classification": classification,
            "classification_confidence": confidence,
        })
        entry["calls"].insert(0, call)
        payload = entry["attestation"]["payload"]
        payload["calls_sha256"] = hashlib.sha256(canonical_json(entry["calls"])).hexdigest()
        entry["attestation"]["signature"] = base64.b64encode(
            private_key.sign(canonical_json(payload))
        ).decode("ascii")
        return row


if __name__ == "__main__":
    unittest.main()
