import unittest

from lightbrowse.agent_loop import Action, Observation
from lightbrowse.d1_transcript_values import compare_transcript_value


class TranscriptValueComparisonTests(unittest.TestCase):
    def test_exact_form_value_is_approved(self):
        status = compare_transcript_value(
            'Type "cat videos" in the search box.',
            Observation("form", "https://example.test/"),
            Action("type_text", "form", "search-field", {"text": "cat videos"}),
        )
        self.assertFalse(status.mismatch)
        self.assertTrue(status.approved)

    def test_conflicting_form_value_is_mismatch(self):
        status = compare_transcript_value(
            'Type "cat videos" in the search box.',
            Observation("form", "https://example.test/"),
            Action("type_text", "form", "search-field", {"text": "dog videos"}),
        )
        self.assertTrue(status.mismatch)
        self.assertFalse(status.approved)

    def test_alternative_form_value_is_allowed_but_not_preapproved(self):
        status = compare_transcript_value(
            'Type "cat video" in the search box.',
            Observation(
                "form", "https://example.test/",
                voice_text_alternatives=('Type "cat videos" in the search box.',),
            ),
            Action("type_text", "form", "search-field", {"text": "cat videos"}),
        )
        self.assertFalse(status.mismatch)
        self.assertFalse(status.approved)

    def test_exact_search_query_is_approved(self):
        status = compare_transcript_value(
            "ユーチューブで手話のあいさつを検索して",
            Observation("search", "https://www.youtube.com/"),
            Action("navigate", "search", parameters={
                "destination": "手話のあいさつ", "mode": "search",
            }),
        )
        self.assertFalse(status.mismatch)
        self.assertTrue(status.approved)

    def test_alternative_search_query_is_not_rejected_or_preapproved(self):
        status = compare_transcript_value(
            "youtubeで主話の挨拶を検索して",
            Observation(
                "search", "https://www.youtube.com/",
                voice_text_alternatives=("ユーチューブで手話のあいさつを検索して",),
            ),
            Action("navigate", "search", parameters={
                "destination": "手話のあいさつ", "mode": "search",
            }),
        )
        self.assertFalse(status.mismatch)
        self.assertFalse(status.approved)

    def test_explicit_url_match_and_mismatch(self):
        goal = "Open https://example.com/docs"
        observation = Observation("url", "https://example.test/")
        matching = compare_transcript_value(
            goal, observation,
            Action("navigate", "url", parameters={"destination": "https://example.com/docs"}),
        )
        mismatching = compare_transcript_value(
            goal, observation,
            Action("navigate", "url", parameters={"destination": "https://other.test/"}),
        )
        self.assertEqual((matching.mismatch, matching.approved), (False, True))
        self.assertEqual((mismatching.mismatch, mismatching.approved), (True, False))

    def test_non_value_action_has_no_transcript_value_status(self):
        status = compare_transcript_value(
            "Open the Downloads link",
            Observation("click", "https://example.test/"),
            Action("click", "click", "downloads"),
        )
        self.assertEqual((status.mismatch, status.approved), (False, False))


if __name__ == "__main__":
    unittest.main()
