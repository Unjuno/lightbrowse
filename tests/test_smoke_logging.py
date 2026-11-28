import unittest
from types import SimpleNamespace

from lightbrowse.agent_loop import Action, ActionResult, Observation
from scripts.d1_browser_smoke import _public_search_query_verified, _redact_fixture_evidence


class SmokeLoggingTests(unittest.TestCase):
    def test_url_derived_title_is_redacted_from_persistable_smoke_report(self):
        evidence = {
            "title": "https://www.google.com/search?q=private+spoken+request&token=secret",
            "hash": "",
            "body_text_characters": 402,
        }

        safe = _redact_fixture_evidence(evidence)

        self.assertEqual(safe["title"], "<URL-derived page title redacted>")
        self.assertEqual(safe["body_text_characters"], 402)
        self.assertIn("private+spoken+request", evidence["title"])
        self.assertNotIn("private+spoken+request", str(safe))

    def test_normal_page_title_remains_useful(self):
        evidence = {"title": "Python Downloads", "body_text_characters": 120}

        self.assertEqual(_redact_fixture_evidence(evidence), evidence)

    def test_public_media_search_accepts_model_selected_youtube_search_with_results(self):
        observation = Observation(
            observation_id="after-search",
            url="https://www.youtube.com/results?search_query=cat+music",
            title="cat music - YouTube",
            candidate_roles={"result-1": "link"},
        )
        step = SimpleNamespace(
            action=Action("navigate", "before", parameters={
                "mode": "search", "search_site": "youtube", "destination": "cat music",
            }),
            result=ActionResult(True, True),
            observation_after=observation,
        )

        self.assertTrue(_public_search_query_verified(
            enabled=True,
            allow_site_specific_search=True,
            first_step=step,
            requested_query="cat music",
        ))

    def test_generic_public_search_does_not_accept_a_site_specific_action(self):
        observation = Observation(
            observation_id="after-search",
            url="https://www.youtube.com/results?search_query=cat+music",
            title="cat music - YouTube",
            candidate_roles={"result-1": "link"},
        )
        step = SimpleNamespace(
            action=Action("navigate", "before", parameters={
                "mode": "search", "search_site": "youtube", "destination": "cat music",
            }),
            result=ActionResult(True, True),
            observation_after=observation,
        )

        self.assertFalse(_public_search_query_verified(
            enabled=True,
            allow_site_specific_search=False,
            first_step=step,
            requested_query="cat music",
        ))

    def test_public_search_needs_a_matching_query_and_visible_result_link(self):
        observation = Observation(
            observation_id="after-search",
            url="https://www.youtube.com/results?search_query=cat+music",
            title="cat music - YouTube",
            candidate_roles={},
        )
        step = SimpleNamespace(
            action=Action("navigate", "before", parameters={
                "mode": "search", "search_site": "youtube", "destination": "cat music",
            }),
            result=ActionResult(True, True),
            observation_after=observation,
        )

        self.assertFalse(_public_search_query_verified(
            enabled=True,
            allow_site_specific_search=True,
            first_step=step,
            requested_query="different query",
        ))


if __name__ == "__main__":
    unittest.main()
