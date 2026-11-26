import unittest

from scripts.run_local_browser_evaluation import matches_predeclared_final_url


class PublicCanonicalContractTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
