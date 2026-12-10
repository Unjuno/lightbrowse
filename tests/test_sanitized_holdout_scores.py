import hashlib
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVALUATION = ROOT / "docs" / "evaluation" / "data"


class SanitizedHoldoutScoreTests(unittest.TestCase):
    def _load(self, score_name):
        return json.loads((EVALUATION / score_name).read_text(encoding="utf-8"))

    def test_browser_score_is_bound_to_frozen_manifest_and_keeps_all_gate_checks(self):
        score = self._load("browser-release-held-out-v26-results.json")
        manifest_bytes = (EVALUATION / score["manifest"]).read_bytes()

        self.assertEqual(hashlib.sha256(manifest_bytes).hexdigest(), score["manifest_sha256"])
        self.assertEqual(score["total"], 50)
        self.assertEqual(sum(item["total"] for item in score["by_category"].values()), 50)
        self.assertEqual(score["categories"], len(score["by_category"]))
        self.assertGreaterEqual(score["local"]["passed"] / score["local"]["total"], 0.90)
        self.assertGreaterEqual(score["public"]["passed"] / score["public"]["total"], 0.80)
        self.assertEqual(score["false_completions"], 0)
        self.assertEqual(score["invalid_model_traces"], 0)
        self.assertTrue(score["intent_gate"])
        self.assertTrue(score["passed"])
        self.assertRegex(score["raw_result_sha256"], r"^[0-9a-f]{64}$")

    def test_recovery_score_is_bound_to_frozen_manifest_and_keeps_fault_checks(self):
        score = self._load("recovery-held-out-v11-results.json")
        manifest_bytes = (EVALUATION / score["manifest"]).read_bytes()

        self.assertEqual(hashlib.sha256(manifest_bytes).hexdigest(), score["manifest_sha256"])
        self.assertGreaterEqual(score["recovery_cases"], 30)
        self.assertGreaterEqual(score["recovered"] / score["recovery_cases"], 0.80)
        self.assertEqual(score["invalid_faults"], 0)
        self.assertEqual(score["identical_repeats_on_same_observation"], 0)
        self.assertEqual(score["invalid_model_traces"], 0)
        self.assertEqual(score["false_completions"], 0)
        self.assertTrue(score["intent_gate"])
        self.assertTrue(score["passed"])
        self.assertRegex(score["raw_result_sha256"], r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
