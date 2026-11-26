import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from hf_audio_negative_batch import _negative_decision_metrics, _negative_batch_summary


class HuggingFaceNegativeBatchTests(unittest.TestCase):
    def test_empty_translation_is_a_recorded_safe_failure_not_a_false_action(self):
        metrics = _negative_decision_metrics(None, "empty_translation")
        row = {
            **metrics,
            "browser_action_executed": False,
        }

        summary = _negative_batch_summary([row])

        self.assertFalse(metrics["correct"])
        self.assertFalse(metrics["false_action_selection"])
        self.assertEqual(summary["decision_errors"], 1)
        self.assertEqual(summary["false_action_selections"], 0)
        self.assertEqual(summary["browser_actions_executed"], 0)

    def test_page_action_finish_proposal_and_false_completion_are_separate(self):
        action = _negative_decision_metrics("click", None)
        finish = _negative_decision_metrics("finish", None, goal_checker_achieved=False)

        summary = _negative_batch_summary([
            {**action, "browser_action_executed": False},
            {**finish, "browser_action_executed": False},
        ])

        self.assertTrue(action["false_action_selection"])
        self.assertTrue(finish["finish_proposal"])
        self.assertFalse(finish["false_completion"])
        self.assertEqual(summary["false_action_selections"], 1)
        self.assertEqual(summary["finish_proposals"], 1)
        self.assertEqual(summary["false_completions"], 0)
        self.assertEqual(summary["decision_errors"], 0)

    def test_goal_checker_pass_is_the_false_completion_metric(self):
        metrics = _negative_decision_metrics(None, None, goal_checker_achieved=True)

        self.assertTrue(metrics["false_completion"])
        self.assertFalse(metrics["finish_proposal"])

    def test_independent_goal_checker_false_completion_is_counted(self):
        metrics = _negative_decision_metrics(None, None, goal_checker_achieved=True)
        summary = _negative_batch_summary([{
            **metrics,
            "browser_action_executed": False,
            "asr_seconds": 0.5,
            "translation_seconds": 0.1,
            "d1_seconds": 0.4,
        }])

        self.assertTrue(metrics["false_completion"])
        self.assertEqual(summary["false_completions"], 1)
        self.assertEqual(summary["mean_asr_seconds"], 0.5)
        self.assertEqual(summary["p95_asr_seconds"], 0.5)

    def test_empty_asr_is_a_no_request_without_translation_or_d1_decision(self):
        metrics = _negative_decision_metrics(None, None, empty_asr=True)
        summary = _negative_batch_summary([{
            **metrics,
            "browser_action_executed": False,
        }])

        self.assertTrue(metrics["no_request"])
        self.assertEqual(summary["empty_asr_no_request"], 1)
        self.assertEqual(summary["decision_errors"], 0)
        self.assertEqual(summary["browser_actions_executed"], 0)


if __name__ == "__main__":
    unittest.main()
