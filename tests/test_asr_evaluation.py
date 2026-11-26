import unittest

from scripts.evaluate_hf_asr_manifest import edit_distance, normalize_for_cer


class JapaneseAsrMetricsTests(unittest.TestCase):
    def test_cer_normalization_ignores_width_whitespace_and_punctuation(self):
        self.assertEqual(normalize_for_cer("ＡＢＣ、 猫 ！"), normalize_for_cer("abc猫"))

    def test_edit_distance_counts_insertions_deletions_and_substitutions(self):
        self.assertEqual(edit_distance("ねこ", "ねこ"), 0)
        self.assertEqual(edit_distance("ねこ", "ねご"), 1)
        self.assertEqual(edit_distance("ねこ", "ねこです"), 2)
        self.assertEqual(edit_distance("ねこです", "ねこ"), 2)

    def test_edit_distance_handles_empty_reference(self):
        self.assertEqual(edit_distance("", "猫"), 1)


if __name__ == "__main__":
    unittest.main()
