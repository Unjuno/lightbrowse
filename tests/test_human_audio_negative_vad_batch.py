import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from human_audio_negative_vad_batch import _build_parser, _is_false_activation


class HumanAudioNegativeVADBatchTests(unittest.TestCase):
    def test_ignored_non_request_is_not_a_false_browser_activation(self):
        self.assertFalse(_is_false_activation("ignore"))
        self.assertFalse(_is_false_activation("ask_user"))
        self.assertFalse(_is_false_activation(None))
        self.assertTrue(_is_false_activation("click"))
        self.assertTrue(_is_false_activation("finish"))

    def test_dataset_provenance_can_be_overridden_for_a_pinned_corpus(self):
        args = _build_parser().parse_args([
            "audio.wav",
            "--dataset-name", "google/fleurs:ja_jp/test",
            "--dataset-revision", "70bb2e84b976b7e960aa89f1c648e09c59f894dd",
            "--dataset-license", "CC-BY-4.0",
        ])

        self.assertEqual(args.dataset_name, "google/fleurs:ja_jp/test")
        self.assertEqual(args.dataset_revision, "70bb2e84b976b7e960aa89f1c648e09c59f894dd")
        self.assertEqual(args.dataset_license, "CC-BY-4.0")

    def test_existing_open_yap_provenance_remains_the_default(self):
        args = _build_parser().parse_args(["audio.wav"])

        self.assertEqual(args.dataset_name, "TheAgenticDataCompany/open-yap-1k audio_previews/Sample")
        self.assertEqual(args.dataset_revision, "cae5c0617b2e225422076599ef99516b73c637e3")
        self.assertEqual(args.dataset_license, "CC-BY-4.0 (evaluation only; attribution required)")


if __name__ == "__main__":
    unittest.main()
