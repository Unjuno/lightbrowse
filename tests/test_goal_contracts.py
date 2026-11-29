import unittest

from lightbrowse.agent_loop import Observation
from lightbrowse.goal_contracts import ContractGoalVerifier, GoalCondition, GoalContract


class ContractGoalVerifierTests(unittest.TestCase):
    def test_requires_all_declared_observable_conditions(self):
        verifier = ContractGoalVerifier(GoalContract((
            GoalCondition("title", "Download Python"),
            GoalCondition("page_text", "Python Downloads"),
        )))

        passed = verifier.check("open Downloads", Observation(
            "obs-2", "https://python.org/downloads", title="Download Python",
            dom_summary="Python Downloads page",
        ))
        failed = verifier.check("open Downloads", Observation(
            "obs-3", "https://python.org/", title="Python.org",
            dom_summary="Python programming language",
        ))

        self.assertTrue(passed.achieved)
        self.assertIn("declared contract (all)", passed.evidence)
        self.assertFalse(failed.achieved)

    def test_any_mode_accepts_one_explicit_condition(self):
        verifier = ContractGoalVerifier(GoalContract((
            GoalCondition("url", "#downloads"),
            GoalCondition("title", "Download Python"),
        ), mode="any"))

        self.assertTrue(verifier.check("open Downloads", Observation(
            "obs-1", "https://python.org/#downloads", title="Python.org",
        )).achieved)

    def test_rejects_empty_contract(self):
        with self.assertRaisesRegex(ValueError, "at least one condition"):
            GoalContract(())

    def test_form_value_contract_resolves_a_fresh_id_by_stable_control_description(self):
        verifier = ContractGoalVerifier(GoalContract((
            GoalCondition(
                "form_value",
                target_id="old-observation:e0",
                target_description="textbox Search query",
                equals="solar eclipse",
            ),
        )))

        result = verifier.check("search for solar eclipse", Observation(
            "new-observation",
            "https://example.test/search",
            candidates=("new-observation:e0",),
            candidate_descriptions={"new-observation:e0": "textbox Search query"},
            form_values={"new-observation:e0": "solar eclipse"},
        ))

        self.assertTrue(result.achieved)
        self.assertIn("form_value", result.evidence)

    def test_form_value_contract_fails_closed_when_stable_description_is_ambiguous(self):
        verifier = ContractGoalVerifier(GoalContract((
            GoalCondition("form_value", target_description="textbox Search", equals="cats"),
        )))

        result = verifier.check("search for cats", Observation(
            "ambiguous-form",
            "https://example.test/",
            candidates=("e0", "e1"),
            candidate_descriptions={"e0": "textbox Search", "e1": "textbox Search"},
            form_values={"e0": "cats", "e1": "cats"},
        ))

        self.assertFalse(result.achieved)

    def test_form_value_contract_matches_textarea_by_its_visible_label(self):
        verifier = ContractGoalVerifier(GoalContract((
            GoalCondition(
                "form_value",
                target_description="textbox Handling notes box",
                equals="Keep upright during transit",
            ),
        )))
        result = verifier.check("enter the handling notes", Observation(
            "textarea-observation",
            "https://fixture.lightbrowse.test/",
            candidates=("fresh-textarea",),
            candidate_descriptions={"fresh-textarea": "textarea Handling notes"},
            form_values={"fresh-textarea": "Keep upright during transit"},
        ))
        self.assertTrue(result.achieved)

    def test_media_state_contract_checks_fresh_media_by_stable_description(self):
        verifier = ContractGoalVerifier(GoalContract((
            GoalCondition(
                "media_state",
                target_id="stale-id",
                target_description="video Preview video",
                media_property="muted",
                equals=True,
            ),
        )))

        result = verifier.check("mute the preview", Observation(
            "new-observation",
            "https://example.test/",
            candidates=("new-id",),
            candidate_descriptions={
                "new-id": "video Preview video media_state={'paused': True, 'muted': True}"
            },
            candidate_media_state={"new-id": {"paused": True, "muted": True}},
        ))

        self.assertTrue(result.achieved)
        self.assertIn("media_state", result.evidence)

    def test_media_state_contract_allows_unique_short_role_description(self):
        verifier = ContractGoalVerifier(GoalContract((
            GoalCondition("media_state", target_description="video", media_property="paused", equals=False),
        )))
        result = verifier.check("play the video", Observation(
            "youtube-observation", "https://www.youtube.com/watch?v=example",
            candidates=("video-id",),
            candidate_descriptions={
                "video-id": "video video media_state={'paused': False, 'muted': False}"
            },
            candidate_media_state={"video-id": {"paused": False, "muted": False}},
        ))

        self.assertTrue(result.achieved)

    def test_media_playback_contract_requires_clock_to_advance(self):
        verifier = ContractGoalVerifier(GoalContract((
            GoalCondition("media_state", target_description="video", media_property="clockAdvanced", equals=True),
        )))
        self.assertTrue(verifier.check("find and play this video", Observation(
            "playing", "https://www.youtube.com/watch?v=example",
            candidate_roles={"v": "video"}, candidate_descriptions={"v": "video video"},
            candidate_media_state={"v": {"paused": False, "clockAdvanced": True}},
        )).achieved)
        self.assertFalse(verifier.check("find and play this video", Observation(
            "not-actually-playing", "https://www.youtube.com/watch?v=example",
            candidate_roles={"v": "video"}, candidate_descriptions={"v": "video video"},
            candidate_media_state={"v": {"paused": False, "clockAdvanced": False}},
        )).achieved)

    def test_media_state_contract_fails_when_target_is_ambiguous_or_unmuted(self):
        verifier = ContractGoalVerifier(GoalContract((
            GoalCondition(
                "media_state",
                target_description="video Preview video",
                media_property="muted",
                equals=True,
            ),
        )))

        ambiguous = verifier.check("mute the preview", Observation(
            "ambiguous",
            "https://example.test/",
            candidates=("v1", "v2"),
            candidate_descriptions={"v1": "video Preview video", "v2": "video Preview video"},
            candidate_media_state={"v1": {"muted": True}, "v2": {"muted": True}},
        ))
        unmuted = verifier.check("mute the preview", Observation(
            "unmuted",
            "https://example.test/",
            candidates=("v1",),
            candidate_descriptions={"v1": "video Preview video"},
            candidate_media_state={"v1": {"muted": False}},
        ))

        self.assertFalse(ambiguous.achieved)
        self.assertFalse(unmuted.achieved)

    def test_scroll_position_contract_checks_viewport_boundary_independently(self):
        bottom = ContractGoalVerifier(GoalContract((GoalCondition("scroll_position", equals="bottom"),)))
        top = ContractGoalVerifier(GoalContract((GoalCondition("scroll_position", equals="top"),)))
        observation = Observation(
            "scroll-bottom", "http://127.0.0.1/page",
            viewport_size=(800, 600), scroll_y=1400, scroll_height=2000,
        )

        self.assertTrue(bottom.check("scroll to bottom", observation).achieved)
        self.assertFalse(top.check("scroll to top", observation).achieved)
        self.assertTrue(top.check("scroll to top", Observation(
            "scroll-top", "http://127.0.0.1/page", viewport_size=(800, 600),
            scroll_y=0, scroll_height=2000,
        )).achieved)

    def test_scroll_bottom_fails_closed_without_viewport_measurement(self):
        verifier = ContractGoalVerifier(GoalContract((GoalCondition("scroll_position", equals="bottom"),)))
        self.assertFalse(verifier.check("scroll to bottom", Observation(
            "scroll-unknown", "http://127.0.0.1/page", scroll_y=1400, scroll_height=2000,
        )).achieved)


if __name__ == "__main__":
    unittest.main()
