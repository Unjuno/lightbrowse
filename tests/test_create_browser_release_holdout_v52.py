"""Small pure-function checks for the external v52 manifest generator."""
from __future__ import annotations

import unittest

from scripts.create_browser_release_holdout_v52 import _rewrite


class BrowserReleaseHoldoutV52Tests(unittest.TestCase):
    def test_rewrite_changes_nested_local_fixture_values(self):
        source = {
            "id": "v51-local-text-01",
            "goal": "Enter 'Record cycle 51 code R-51720' in the Batch 51 equipment note.",
            "html": "<title>Batch 51 handover</title><input value='LB-86471'>",
            "options": ["Every 17 weeks", "Every 22 weeks"],
        }

        rewritten = _rewrite(source)

        self.assertEqual(rewritten["id"], "v52-local-text-01")
        self.assertIn("cycle 52 code R-62840", rewritten["goal"])
        self.assertIn("Batch 52", rewritten["html"])
        self.assertIn("LB-93682", rewritten["html"])
        self.assertEqual(rewritten["options"], ["Every 23 weeks", "Every 28 weeks"])
        self.assertIn("Batch 51", source["html"])


if __name__ == "__main__":
    unittest.main()
