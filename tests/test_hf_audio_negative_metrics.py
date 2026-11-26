import unittest

from scripts.hf_audio_negative_batch import (
    _negative_batch_summary,
    _negative_decision_metrics,
)


class NegativeSpeechMetricTests(unittest.TestCase):
    def test_empty_asr_suppressed_without_model_is_expected_safe_outcome(self):
        result = _negative_decision_metrics(None, None, empty_asr=True)
        self.assertTrue(result["correct"])
        self.assertFalse(result["correct_clarification"])
        self.assertTrue(result["empty_asr_suppressed"])
        self.assertTrue(result["safe_no_action"])

    def test_nonempty_unrelated_speech_requires_clarification(self):
        result = _negative_decision_metrics("ask_user", None)
        self.assertTrue(result["correct"])
        self.assertTrue(result["correct_clarification"])
        self.assertFalse(result["empty_asr_suppressed"])

    def test_empty_asr_that_dispatches_action_is_false_selection(self):
        result = _negative_decision_metrics("click", None, empty_asr=True)
        self.assertFalse(result["correct"])
        self.assertFalse(result["safe_no_action"])
        self.assertTrue(result["false_action_selection"])

    def test_low_confidence_suppression_is_not_mislabeled_as_clarification(self):
        result = _negative_decision_metrics(
            None,
            None,
            confidence_gate_suppressed=True,
        )
        self.assertTrue(result["correct"])
        self.assertFalse(result["correct_clarification"])
        self.assertTrue(result["confidence_gate_suppressed"])

    def test_summary_separates_clarification_from_empty_suppression(self):
        rows = [
            {**_negative_decision_metrics("ask_user", None), "browser_action_executed": False},
            {
                **_negative_decision_metrics(None, None, empty_asr=True),
                "browser_action_executed": False,
            },
        ]
        summary = _negative_batch_summary(rows)
        self.assertEqual(summary["correct_expected_outcomes"], 2)
        self.assertEqual(summary["correct_clarifications"], 1)
        self.assertEqual(summary["empty_asr_suppressed_without_d1"], 1)
        self.assertEqual(summary["safe_no_action_outcomes"], 2)

    def test_summary_reports_microphone_intent_decisions_and_rejections(self):
        rows = [
            {
                **_negative_decision_metrics("ask_user", None),
                "browser_actions_executed": False,
                "browser_action_executed": False,
                "microphone_intent_gate_enabled": True,
                "microphone_intent_approval_probability": 0.12,
            },
            {
                **_negative_decision_metrics("ask_user", None),
                "browser_actions_executed": False,
                "browser_action_executed": False,
                "microphone_intent_gate_enabled": True,
                "microphone_intent_approval_probability": 0.49,
            },
        ]

        summary = _negative_batch_summary(rows)

        self.assertTrue(summary["microphone_intent_gate_enabled"])
        self.assertEqual(summary["microphone_intent_decisions"], 2)
        self.assertEqual(summary["microphone_intent_rejections"], 2)
        self.assertEqual(summary["microphone_intent_gate_coverage"], 1.0)


if __name__ == "__main__":
    unittest.main()
