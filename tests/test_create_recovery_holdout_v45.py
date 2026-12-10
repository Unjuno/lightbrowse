import json
import tempfile
import unittest
from pathlib import Path

from scripts.create_recovery_holdout_v45 import build_manifest, freeze
from scripts.validate_browser_holdout_manifest import validate


class RecoveryHoldoutV45Tests(unittest.TestCase):
    def test_manifest_has_30_unique_locally_verifiable_recovery_tasks(self):
        manifest = build_manifest()

        self.assertEqual(manifest["version"], 45)
        self.assertEqual(manifest["suite"], "recovery")
        self.assertEqual(len(manifest["cases"]), 30)
        self.assertEqual(validate(manifest), [])
        self.assertEqual({case["environment"] for case in manifest["cases"]}, {"local"})
        self.assertEqual({case["category"] for case in manifest["cases"]}, {"wrong_page_recovery"})
        self.assertEqual(len({case["goal"] for case in manifest["cases"]}), 30)
        for case in manifest["cases"]:
            self.assertEqual(case["fault"]["target_path"], "/wrong")
            self.assertEqual(case["checks"][0]["equals"], case["routes"]["/goal"].split("<title>", 1)[1].split("</title>", 1)[0])

    def test_freeze_is_stable_and_refuses_to_replace_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "recovery-v45.json"
            digest = freeze(path)
            frozen = path.read_bytes()
            self.assertEqual(len(digest), 64)
            self.assertEqual(json.loads(frozen), build_manifest())
            with self.assertRaises(FileExistsError):
                freeze(path)
            self.assertEqual(path.read_bytes(), frozen)


if __name__ == "__main__":
    unittest.main()
