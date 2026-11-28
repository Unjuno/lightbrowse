import unittest
from unittest.mock import Mock

from lightbrowse.translation import translate_goal_for_d1


class TranslationRoutingTests(unittest.TestCase):
    def test_english_goal_is_passed_to_d1_without_translation(self):
        translator = Mock()

        result = translate_goal_for_d1("  Open the Downloads page  ", translator)

        self.assertEqual(result, "Open the Downloads page")
        translator.translate.assert_not_called()

    def test_japanese_goal_uses_local_translation(self):
        translator = Mock()
        translator.translate.return_value = "Open Downloads"

        result = translate_goal_for_d1("ダウンロードページを開いて", translator)

        self.assertEqual(result, "Open Downloads")
        translator.translate.assert_called_once_with("ダウンロードページを開いて")

    def test_empty_goal_does_not_load_translator(self):
        translator = Mock()

        self.assertEqual(translate_goal_for_d1("  ", translator), "")
        translator.translate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
