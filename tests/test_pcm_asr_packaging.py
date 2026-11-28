import ast
import importlib.util
import unittest
from pathlib import Path

from scripts.prepare_pcm_asr import patch_audio_module


class PcmAsrPackagingTests(unittest.TestCase):
    def test_pinned_source_loads_without_importing_pyav(self):
        package = Path(importlib.util.find_spec("faster_whisper").origin).parent
        source = (package / "audio.py").read_text(encoding="utf-8")
        patched = patch_audio_module(source)
        tree = ast.parse(patched)
        self.assertFalse(any(
            isinstance(node, ast.Import) and any(name.name == "av" for name in node.names)
            for node in tree.body
        ))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in {
                "decode_audio", "_ignore_invalid_frames", "_group_frames"
            }:
                self.assertTrue(any(
                    isinstance(child, ast.Import) and child.names[0].name == "av"
                    for child in node.body
                ), node.name)

    def test_already_lazy_import_layout_is_accepted_unchanged(self):
        source = (
            "def decode_audio():\n    import av\n"
            "def _ignore_invalid_frames():\n    import av\n"
            "def _group_frames():\n    import av\n"
        )
        self.assertEqual(patch_audio_module(source), source)

    def test_legacy_top_level_import_is_moved_into_helpers(self):
        source = (
            '"""module"""\n\nimport av\n'
            "def decode_audio():\n    resampler = av.audio.resampler.AudioResampler()\n"
            "def _ignore_invalid_frames(frames):\n    return av.error.InvalidDataError\n"
            "def _group_frames(frames, num_samples=None):\n    return av.audio.fifo.AudioFifo()\n"
        )
        patched = patch_audio_module(source)
        tree = ast.parse(patched)
        self.assertFalse(any(
            isinstance(node, ast.Import) and any(name.name == "av" for name in node.names)
            for node in tree.body
        ))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                self.assertTrue(any(
                    isinstance(child, ast.Import) and child.names[0].name == "av"
                    for child in node.body
                ), node.name)

    def test_rejects_source_that_does_not_match_pinned_layout(self):
        with self.assertRaises(ValueError):
            patch_audio_module("import av\n")
