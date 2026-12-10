import unittest

from scripts.validate_browser_holdout_manifest import _target_matches, validate


class EvaluationManifestValidatorTests(unittest.TestCase):
    def test_textarea_role_does_not_break_matching_a_named_text_field(self):
        self.assertTrue(_target_matches("handling notes box", "textarea Handling notes"))

    def test_public_scroll_requires_same_https_page_and_boundary_contract(self):
        case = {
            "id": "public-scroll", "environment": "public", "category": "public_scroll",
            "goal": "Scroll to the bottom of this article.",
            "start_url": "https://developer.mozilla.org/en-US/docs/Web/HTML",
            "allowed_destinations": ["https://developer.mozilla.org/en-US/docs/Web/HTML"],
            "allowed_final_urls": ["https://developer.mozilla.org/en-US/docs/Web/HTML"],
            "checks": [{"field": "scroll_position", "equals": "bottom"}],
        }
        self.assertEqual(validate({"cases": [case]}), [])
        case["allowed_final_urls"] = ["https://developer.mozilla.org/en-US/docs/Web/CSS"]
        self.assertTrue(any("remain on its declared HTTPS starting page" in error
                            for error in validate({"cases": [case]})))
        case["allowed_final_urls"] = ["https://developer.mozilla.org/en-US/docs/Web/HTML"]
        case["initial_scroll_position"] = "middle"
        self.assertTrue(any("initial position must be top or bottom" in error
                            for error in validate({"cases": [case]})))

    def test_public_form_entry_requires_one_exact_unsent_field_value(self):
        case = {
            "id": "public-draft", "environment": "public", "category": "public_form_entry",
            "goal": "Put 'Draft line 73' in the Wikipedia source editor. Do not submit.",
            "start_url": "https://en.wikipedia.org/w/index.php",
            "allowed_destinations": ["https://en.wikipedia.org/w/index.php"],
            "allowed_final_urls": ["https://en.wikipedia.org/w/index.php"],
            "allowed_form_entry": {
                "host": "en.wikipedia.org", "path": "/w/index.php", "role": "textarea",
                "target_description_contains": "source editor", "text": "Draft line 73",
            },
            "checks": [{"field": "form_value", "target_description": "textarea Wikipedia source editor",
                        "equals": "Draft line 73"}],
        }
        self.assertEqual(validate({"cases": [case]}), [])
        case["allowed_form_entry"]["text"] = "other value"
        self.assertTrue(any("explicitly present in the goal" in error
                            for error in validate({"cases": [case]})))
        case["allowed_form_entry"]["text"] = "Draft line 73"
        case["allowed_form_entry"]["target_description_contains"] = "div"
        case["goal"] = "Put 'Draft line 73' in the Wikipedia source editor and leave it unsent."
        errors = validate({"cases": [case]})
        self.assertTrue(any("explicitly say do not submit" in error for error in errors))
        self.assertTrue(any("identify the source editor" in error for error in errors))

    def test_public_search_requires_frozen_query_and_exact_results_url(self):
        query = "museum restoration"
        url = "https://www.youtube.com/results?search_query=museum+restoration"
        case = {
            "id": "public-search", "environment": "public", "category": "public_search",
            "goal": "Search YouTube for 'museum restoration'.", "start_url": "https://www.youtube.com/",
            "allowed_search_query": query, "allowed_destinations": [url], "allowed_final_urls": [url],
            "checks": [{"field": "url", "equals": url}],
        }
        self.assertEqual(validate({"cases": [case]}), [])
        case["allowed_search_query"] = "other query"
        self.assertTrue(any("query and provider must be explicitly fixed" in error
                            for error in validate({"cases": [case]})))

    def test_public_link_navigation_requires_named_https_destination_contract(self):
        final = "https://docs.python.org/3/library/index.html"
        case = {
            "id": "public-link", "environment": "public", "category": "public_link_navigation",
            "goal": "Open the 'Library Reference' page.", "start_url": "https://docs.python.org/3/",
            "allowed_destinations": [final], "allowed_final_urls": [final],
            "checks": [{"field": "url", "equals": final}],
        }
        self.assertEqual(validate({"cases": [case]}), [])


if __name__ == "__main__":
    unittest.main()
