import unittest

from scripts.transcript_simulation_smoke import CASES, case_passed


class TranscriptSimulationSmokeScoringTests(unittest.TestCase):
    def test_natural_english_navigation_is_scored_as_verified_goal(self):
        case = next(case for case in CASES if case.name == "natural_navigation_en")
        self.assertEqual(case.transcript, "Please go to the Python downloads page.")
        self.assertTrue(case_passed(case, {
            "status": "completed",
            "goal_verified": True,
            "final_url_is_fixture": True,
            "actions": [{"action": "click"}],
        }))

    def test_positive_request_ignored_by_d1_is_a_failed_simulation(self):
        case = next(case for case in CASES if case.name == "local_navigation_ja")
        outcome = {
            "status": "ignored",
            "goal_verified": False,
            "final_url_is_fixture": True,
            "actions": [],
        }

        self.assertFalse(case_passed(case, outcome))

    def test_positive_request_requires_action_and_independent_goal_verification(self):
        case = next(case for case in CASES if case.name == "form_entry_ja")
        outcome = {
            "status": "completed",
            "goal_verified": True,
            "final_url_is_fixture": True,
            "actions": [{"action": "type_text"}],
        }

        self.assertTrue(case_passed(case, outcome))
        self.assertFalse(case_passed(case, {**outcome, "actions": []}))
        self.assertFalse(case_passed(case, {**outcome, "goal_verified": False}))

    def test_recovery_request_requires_injected_fault_and_retry(self):
        case = next(case for case in CASES if case.name == "form_entry_recovery_ja")
        outcome = {
            "status": "completed",
            "goal_verified": True,
            "final_url_is_fixture": True,
            "actions": [
                {"action": "type_text", "injected_transient_failure": True},
                {"action": "type_text"},
            ],
        }

        self.assertTrue(case_passed(case, outcome))
        self.assertFalse(case_passed(case, {**outcome, "actions": outcome["actions"][:1]}))

    def test_negative_conversation_passes_only_when_silently_ignored(self):
        case = next(case for case in CASES if case.name == "unrelated_speech_ja")
        outcome = {
            "status": "ignored",
            "goal_verified": False,
            "final_url_is_fixture": True,
            "actions": [],
        }

        self.assertTrue(case_passed(case, outcome))
        self.assertFalse(case_passed(case, {**outcome, "actions": [{"action": "click"}]}))
        self.assertFalse(case_passed(case, {**outcome, "goal_verified": True}))

    def test_media_pause_requires_a_media_action_and_independent_verification(self):
        case = next(case for case in CASES if case.name == "pause_media_en")
        outcome = {
            "status": "completed",
            "goal_verified": True,
            "final_url_is_fixture": True,
            "actions": [{"action": "media"}],
        }

        self.assertTrue(case_passed(case, outcome))
        self.assertFalse(case_passed(case, {**outcome, "actions": [{"action": "click"}]}))
        self.assertFalse(case_passed(case, {**outcome, "goal_verified": False}))


if __name__ == "__main__":
    unittest.main()
