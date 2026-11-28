import unittest

from lightbrowse.evaluation_diagnostics import safe_error_summary
from scripts.run_local_browser_evaluation import is_approved_public_final_url, matches_predeclared_final_url


class PublicCanonicalContractTests(unittest.TestCase):
    def test_evaluation_failure_keeps_bounded_actionable_error_text(self):
        summary = safe_error_summary(RuntimeError("request timeout on fixture"))
        self.assertEqual(summary, {"error_type": "RuntimeError", "error": "request timeout on fixture"})

    def test_evaluation_failure_summary_caps_long_error_text(self):
        summary = safe_error_summary(RuntimeError("x" * 500))
        self.assertEqual(len(summary["error"]), 240)
        self.assertTrue(summary["error"].endswith("..."))

    def test_accepts_only_a_frozen_canonical_https_url(self):
        allowed = ["https://www.example.test/", "https://example.test/ja/"]

        self.assertTrue(matches_predeclared_final_url("https://example.test/ja/#top", allowed))
        self.assertFalse(matches_predeclared_final_url("https://example.test.evil.test/ja/", allowed))
        self.assertFalse(matches_predeclared_final_url("http://example.test/ja/", allowed))
        self.assertFalse(matches_predeclared_final_url("https://example.test/other/", allowed))

    def test_ignores_fragment_but_preserves_query_and_path(self):
        allowed = ["https://example.test/search?q=lightbrowse"]

        self.assertTrue(matches_predeclared_final_url("https://example.test/search?q=lightbrowse#results", allowed))
        self.assertFalse(matches_predeclared_final_url("https://example.test/search?q=other", allowed))

    def test_rejects_credentials_in_actual_or_declared_url(self):
        self.assertFalse(matches_predeclared_final_url(
            "https://user:secret@example.test/", ["https://example.test/"]
        ))
        self.assertFalse(matches_predeclared_final_url(
            "https://example.test/", ["https://user:secret@example.test/"]
        ))

    def test_accepts_only_same_site_safe_redirect_when_original_matches_request(self):
        requested = "https://www.rust-lang.org/"
        self.assertTrue(is_approved_public_final_url(
            "https://rust-lang.org/", requested, requested, []
        ))
        self.assertFalse(is_approved_public_final_url(
            "https://rust-lang.org/", requested, "https://example.com/", []
        ))
        self.assertFalse(is_approved_public_final_url(
            "https://rust-lang.org.evil.test/", requested, requested, []
        ))
        self.assertFalse(is_approved_public_final_url(
            "https://www.openssh.org/", "https://www.openssh.com/",
            "https://www.openssh.com/", [],
        ))


if __name__ == "__main__":
    unittest.main()
