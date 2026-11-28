import unittest

from scripts.score_browser_holdout import score


class BrowserHoldoutScoringTests(unittest.TestCase):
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
        results = {"manifest_sha256": "frozen", "results": [
            self._row("a", True), self._row("b", False), self._row("c", True),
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

    @staticmethod
    def _row(case_id, verified):
        return {
            "id": case_id,
            "completed": verified,
            "independently_verified": verified,
            "fallback_used": False,
            "model_calls": [{"step": 0, "observation_id": "obs-1", "response": {"action": "done"}}],
            "actions": [{"action": "done"}],
        }


if __name__ == "__main__":
    unittest.main()
