import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from lightbrowse.translation import LocalJapaneseToEnglish


class FakeSentencePiece:
    def __init__(self, model_file):
        self.model_file = model_file

    def encode(self, text, out_type=str):
        return ["piece", text]

    def decode(self, tokens):
        return "English request"


class FakeTranslator:
    def __init__(self, *_args, **_kwargs):
        self.calls = []

    def translate_batch(self, batch, **kwargs):
        self.calls.append((batch, kwargs))
        return [types.SimpleNamespace(hypotheses=[["english", "</s>"]])]


class TranslationTests(unittest.TestCase):
    def test_marian_source_eos_and_output_bound_are_applied(self):
        with tempfile.TemporaryDirectory() as directory:
            model_dir = Path(directory)
            for name in ("model.bin", "source.spm", "target.spm"):
                (model_dir / name).touch()
            fake_ct2 = types.SimpleNamespace(Translator=FakeTranslator)
            fake_spm = types.SimpleNamespace(SentencePieceProcessor=FakeSentencePiece)
            with patch.dict(sys.modules, {"ctranslate2": fake_ct2, "sentencepiece": fake_spm}):
                bridge = LocalJapaneseToEnglish(model_dir)
                self.assertEqual(bridge.translate("日本語の依頼"), "English request")
                self.assertEqual(bridge.translate("日本語の依頼"), "English request")

            self.assertEqual(bridge._translator.calls, [(
                [["piece", "日本語の依頼", "</s>"]],
                {"beam_size": 4, "max_decoding_length": 96},
            )])

    def test_missing_weights_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            bridge = LocalJapaneseToEnglish(directory)
            with self.assertRaisesRegex(RuntimeError, "model is missing"):
                bridge.translate("open Downloads")


if __name__ == "__main__":
    unittest.main()
