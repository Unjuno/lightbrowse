import unittest

from scripts.validate_browser_holdout_manifest import _target_matches


class EvaluationManifestValidatorTests(unittest.TestCase):
    def test_textarea_role_does_not_break_matching_a_named_text_field(self):
        self.assertTrue(_target_matches("handling notes box", "textarea Handling notes"))


if __name__ == "__main__":
    unittest.main()
