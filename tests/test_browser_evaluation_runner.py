import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts.run_local_browser_evaluation import main


class BrowserEvaluationRunnerTests(unittest.TestCase):
    def test_runner_rejects_manifest_that_fails_the_independent_contract_validator(self):
        manifest = {
            "cases": [{
                "environment": "public",
                "id": "invalid-media-contract",
                "category": "media_playback",
                "goal": "Search YouTube for 'volcano lightning documentary' and play a matching video.",
                "start_url": "https://www.youtube.com/",
                "allowed_search_query": "volcano lightning documentary",
                "allowed_destinations": ["https://www.youtube.com/watch"],
                "allowed_final_urls": ["https://www.youtube.com/watch"],
                "checks": [
                    {"field": "url", "contains": "https://www.youtube.com/watch?v="},
                    {"field": "title", "contains": "volcanic"},
                    {"field": "media_state", "target_description": "video",
                     "media_property": "clockAdvanced", "equals": True},
                ],
            }],
        }

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest_path = root / "invalid-manifest.json"
            output_path = root / "must-not-be-created.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            stderr = io.StringIO()
            with patch.object(sys, "argv", ["run_local_browser_evaluation.py", str(manifest_path), str(output_path)]):
                with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                    main()

        self.assertEqual(raised.exception.code, 2)
        self.assertIn("Evaluation manifest validation failed", stderr.getvalue())
        self.assertIn("must independently match the result title", stderr.getvalue())
        self.assertFalse(output_path.exists())


if __name__ == "__main__":
    unittest.main()
