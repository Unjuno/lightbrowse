import unittest

from lightbrowse.transcript_simulation import make_simulated_asr_result, transcript_summary


class TranscriptSimulationTests(unittest.TestCase):
    def test_simulated_transcript_has_quality_metadata_but_no_audio(self):
        result = make_simulated_asr_result("Pythonのダウンロードを開いて", "ja")

        self.assertEqual(result.text, "Pythonのダウンロードを開いて")
        self.assertEqual(result.language, "ja")
        self.assertGreaterEqual(result.language_probability, 0.5)
        self.assertIsNone(result.audio_wav)

    def test_simulated_transcript_summary_does_not_include_text(self):
        result = make_simulated_asr_result("private fixture phrase", "en")

        summary = transcript_summary(result)

        self.assertEqual(summary["characters"], len(result.text))
        self.assertEqual(len(summary["sha256"]), 64)
        self.assertNotIn(result.text, str(summary))
        self.assertFalse(summary["asr_validated"])
        self.assertFalse(summary["microphone_validated"])

    def test_simulation_rejects_unsupported_languages_and_blank_text(self):
        for text, language in (("", "en"), ("hello", "fr")):
            with self.subTest(text=text, language=language):
                with self.assertRaises(ValueError):
                    make_simulated_asr_result(text, language)

    def test_simulation_bounds_command_size(self):
        with self.assertRaises(ValueError):
            make_simulated_asr_result("x" * 4097, "en")


if __name__ == "__main__":
    unittest.main()
