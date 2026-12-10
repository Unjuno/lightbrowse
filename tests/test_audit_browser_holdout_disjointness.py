from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.audit_browser_holdout_disjointness import audit, normalize_url


class BrowserHoldoutDisjointnessTests(unittest.TestCase):
    def test_detects_goal_query_public_destination_and_task_value_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            history = root / "history"
            history.mkdir()
            candidate = root / "candidate.json"
            previous = {
                "cases": [{
                    "id": "old-1",
                    "environment": "public",
                    "goal": "Search YouTube for 'rare ocean current lecture'.",
                    "start_url": "https://www.youtube.com/",
                    "allowed_search_query": "rare ocean current lecture",
                    "allowed_destinations": ["https://www.youtube.com/results?search_query=rare+ocean+current+lecture"],
                    "checks": [{"field": "page_text", "contains": "Rare ocean current lecture archive"}],
                }]
            }
            proposed = {
                "cases": [{
                    "id": "new-1",
                    "environment": "public",
                    "goal": "Search YouTube for 'rare ocean current lecture'.",
                    "start_url": "https://www.youtube.com/",
                    "allowed_search_query": "rare ocean current lecture",
                    "allowed_destinations": ["https://www.youtube.com/results?search_query=rare+ocean+current+lecture"],
                    "checks": [{"field": "page_text", "contains": "Rare ocean current lecture archive"}],
                }]
            }
            (history / "browser-old.json").write_text(json.dumps(previous), encoding="utf-8")
            candidate.write_text(json.dumps(proposed), encoding="utf-8")

            result = audit(candidate, [history], ["https://www.youtube.com/"])

        self.assertFalse(result.passed)
        self.assertEqual(result.overlaps["goal"], 1)
        self.assertEqual(result.overlaps["search_query"], 1)
        self.assertEqual(result.overlaps["public_url"], 1)
        self.assertEqual(result.overlaps["task_value"], 1)

    def test_shared_entry_url_is_exempt_but_specific_scroll_page_is_not(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            history = root / "history"
            history.mkdir()
            candidate = root / "candidate.json"
            previous = {"cases": [{
                "id": "old-1", "environment": "public",
                "goal": "Scroll to the bottom of the Python module documentation.",
                "start_url": "https://docs.python.org/3/library/asyncio.html",
                "checks": [{"field": "scroll_position", "equals": "bottom"}],
            }]}
            proposed = {"cases": [{
                "id": "new-1", "environment": "public",
                "goal": "Reach the end of the Python async module documentation.",
                "start_url": "https://docs.python.org/3/library/asyncio.html",
                "checks": [{"field": "scroll_position", "equals": "bottom"}],
            }]}
            (history / "browser-old.json").write_text(json.dumps(previous), encoding="utf-8")
            candidate.write_text(json.dumps(proposed), encoding="utf-8")

            result = audit(candidate, [history], ["https://docs.python.org/3/library/"])

        self.assertFalse(result.passed)
        self.assertEqual(result.overlaps["public_url"], 1)
        self.assertEqual(result.overlaps["goal"], 0)

    def test_candidate_must_not_repeat_its_own_goals_or_values(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "candidate.json"
            candidate.write_text(json.dumps({"cases": [
                {"id": "new-1", "goal": "Enter unique value 'Batch Kappa-3024'.", "checks": [
                    {"field": "form_value", "equals": "Batch Kappa-3024"}]},
                {"id": "new-2", "goal": "Enter unique value 'Batch Kappa-3024'.", "checks": [
                    {"field": "form_value", "equals": "Batch Kappa-3024"}]},
            ]}), encoding="utf-8")

            result = audit(candidate, [], [])

        self.assertFalse(result.passed)
        self.assertGreater(result.candidate_duplicates["goal"], 0)
        self.assertGreater(result.candidate_duplicates["task_value"], 0)

    def test_url_normalization_ignores_fragment_and_query_order(self):
        self.assertEqual(
            normalize_url("HTTPS://Example.COM/a/?b=2&a=1#section"),
            normalize_url("https://example.com/a?a=1&b=2"),
        )

    def test_youtube_watch_prefix_constraint_is_not_a_concrete_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            history = root / "history"
            history.mkdir()
            candidate = root / "candidate.json"
            previous = {"cases": [{
                "id": "old-1", "environment": "public", "goal": "Play a video about coral reefs.",
                "start_url": "https://www.youtube.com/",
                "allowed_destinations": ["https://www.youtube.com/watch"],
                "checks": [{"field": "url", "contains": "https://www.youtube.com/watch?v="}],
            }]}
            proposed = {"cases": [{
                "id": "new-1", "environment": "public", "goal": "Watch a coral reef ecology video.",
                "start_url": "https://www.youtube.com/",
                "allowed_destinations": ["https://www.youtube.com/watch"],
                "checks": [{"field": "url", "contains": "https://www.youtube.com/watch?v="}],
            }]}
            (history / "browser-old.json").write_text(json.dumps(previous), encoding="utf-8")
            candidate.write_text(json.dumps(proposed), encoding="utf-8")

            result = audit(candidate, [history], ["https://www.youtube.com/"])

        self.assertEqual(result.overlaps["public_url"], 0)

    def test_empty_history_corpus_cannot_pass_as_disjoint(self):
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "candidate.json"
            candidate.write_text(json.dumps({"cases": [{"id": "one", "goal": "A new unique goal."}]}), encoding="utf-8")

            result = audit(candidate, [], [])

        self.assertFalse(result.passed)
        self.assertEqual(result.history_cases, 0)

    def test_malformed_candidate_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "candidate.json"
            candidate.write_text("{not json", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "cannot read JSON manifest"):
                audit(candidate, [], [])

    def test_malformed_history_manifest_is_not_silently_skipped(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            history = root / "history"
            history.mkdir()
            (history / "browser-malformed.json").write_text("{not json", encoding="utf-8")
            candidate = root / "candidate.json"
            candidate.write_text(json.dumps({"cases": [{"id": "one", "goal": "A new unique goal."}]}), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "cannot read history manifest"):
                audit(candidate, [history], [])


if __name__ == "__main__":
    unittest.main()
