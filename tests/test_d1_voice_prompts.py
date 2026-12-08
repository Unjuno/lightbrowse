import unittest

from lightbrowse.d1_voice_prompts import (
    build_transcript_fidelity_prompt,
    build_voice_intent_prompt,
)


class D1VoicePromptTests(unittest.TestCase):
    def test_english_intent_prompt_covers_commands_and_non_commands(self):
        choices, instructions = build_voice_intent_prompt("en", ())

        self.assertEqual(set(choices), {"browser_request", "not_browser_request", "unclear"})
        self.assertIn("pause the video", choices["browser_request"])
        self.assertIn("silently ignored", instructions)
        self.assertIn("Do not infer a request from the current webpage", instructions)

    def test_japanese_intent_prompt_covers_media_and_ambiguous_speech(self):
        choices, instructions = build_voice_intent_prompt("ja", ())

        self.assertIn("動画を一時停止して", choices["browser_request"])
        self.assertIn("対象や必要な詳細が特定できない場合だけunclear", instructions)

    def test_intent_prompt_limits_alternative_transcripts_to_two(self):
        _choices, instructions = build_voice_intent_prompt(
            "ja", ("候補一", "候補二", "候補三")
        )

        self.assertIn("候補一 | 候補二", instructions)
        self.assertNotIn("候補三", instructions)

    def test_fidelity_prompt_uses_language_specific_choices(self):
        ja_instructions, ja_choices = build_transcript_fidelity_prompt("ja", ())
        en_instructions, en_choices = build_transcript_fidelity_prompt("en", ())

        self.assertEqual(set(ja_choices), {"matches", "mismatch", "uncertain"})
        self.assertIn("元の日本語音声", ja_instructions)
        self.assertIn("original microphone audio", en_instructions)
        self.assertIn("exact values", en_choices["matches"])

    def test_fidelity_prompt_considers_bounded_alternative_transcripts(self):
        instructions, _choices = build_transcript_fidelity_prompt(
            "en", ("primary alt", "second alt", "ignored alt")
        )

        self.assertIn("primary alt | second alt", instructions)
        self.assertNotIn("ignored alt", instructions)


if __name__ == "__main__":
    unittest.main()
