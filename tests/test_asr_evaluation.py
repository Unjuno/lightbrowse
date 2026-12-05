import unittest
from pathlib import Path
import json
import tempfile

from scripts.evaluate_hf_asr_manifest import (
    edit_distance,
    model_cache_directory,
    normalize_for_cer,
    resolve_evaluation_model,
)
from scripts.evaluate_routed_asr_manifest import (
    decision_eligibility, load_records, prepare_audio, resolve_audio_path, resolve_whisper_model,
)
from lightbrowse.speech import ASRResult
import numpy as np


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

    def test_small_model_cache_matches_downloader_cache_layout(self):
        self.assertEqual(
            model_cache_directory(Path("workspace"), "small"),
            Path("workspace/.models/asr-small-evaluation/asr"),
        )

    def test_base_model_cache_uses_application_cache(self):
        self.assertEqual(
            model_cache_directory(Path("workspace"), "base"),
            Path("workspace/.models/asr"),
        )

    def test_unknown_model_size_is_rejected(self):
        with self.assertRaises(ValueError):
            model_cache_directory(Path("workspace"), "tiny")

    def test_external_model_path_requires_complete_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "missing required files"):
                resolve_evaluation_model(Path(directory), "base", Path(directory))

    def test_external_model_path_is_used_without_changing_application_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            model = Path(directory) / "snapshot"
            model.mkdir()
            for name in ("model.bin", "config.json", "tokenizer.json", "vocabulary.json"):
                (model / name).touch()

            model_id, cache = resolve_evaluation_model(Path(directory), "base", model)

        self.assertEqual(model_id, str(model.resolve()))
        self.assertEqual(cache, model.parent.resolve())

    def test_external_audio_root_is_resolved_explicitly_by_cli(self):
        # The option is intentionally explicit so local diagnostic datasets can
        # remain outside the repository without weakening path containment.
        from pathlib import Path

        script = Path(__file__).parents[1] / "scripts" / "evaluate_hf_asr_manifest.py"
        self.assertIn("--audio-root", script.read_text(encoding="utf-8"))

    def test_routed_manifest_accepts_list_format_and_keeps_raw_bytes_for_hashing(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            manifest.write_text(json.dumps([{"reference": "ねこ", "audio": "one.wav"}]), encoding="utf-8")

            raw, records = load_records(manifest)

        self.assertEqual(json.loads(raw), [{"reference": "ねこ", "audio": "one.wav"}])
        self.assertEqual(records[0]["reference"], "ねこ")

    def test_routed_manifest_rejects_paths_outside_audio_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "audio"
            root.mkdir()
            outside = Path(directory) / "outside.wav"
            outside.touch()

            with self.assertRaisesRegex(ValueError, "escapes"):
                resolve_audio_path(root, "../outside.wav")

    def test_routed_manifest_resolves_audio_inside_explicit_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "audio"
            root.mkdir()
            wav = root / "one.wav"
            wav.touch()

            self.assertEqual(resolve_audio_path(root, "one.wav"), wav.resolve())

    def test_routed_evaluation_accepts_an_explicit_local_whisper_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            model = Path(directory) / "snapshot"
            model.mkdir()
            for name in ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt"):
                (model / name).touch()

            model_id, cache = resolve_whisper_model(Path(directory), model)

        self.assertEqual(model_id, str(model.resolve()))
        self.assertEqual(cache, model.parent.resolve())

    def test_routed_evaluation_rejects_incomplete_local_whisper_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            model = Path(directory) / "snapshot"
            model.mkdir()
            with self.assertRaisesRegex(ValueError, "missing required files"):
                resolve_whisper_model(Path(directory), model)

    def test_routed_eval_can_apply_the_same_speech_level_normalization_as_live_audio(self):
        quiet = np.full(1600, 0.004, dtype=np.float32)

        raw = prepare_audio(quiet, "none")
        normalized = prepare_audio(quiet, "speech")

        self.assertIs(raw, quiet)
        self.assertGreater(float(np.sqrt(np.mean(normalized * normalized))),
                           float(np.sqrt(np.mean(raw * raw))) * 10)
        with self.assertRaisesRegex(ValueError, "unsupported audio normalization"):
            prepare_audio(quiet, "unknown")

    def test_routed_eval_reports_japanese_review_gate_without_transcript_content(self):
        result = ASRResult(
            "private transcript", "ja", 0.9, 0.2,
            average_log_probability=-0.2, max_no_speech_probability=0.1,
            requires_review=True, alternative_transcript="alternative transcript",
        )

        flags = decision_eligibility(result)

        self.assertTrue(flags["requires_review"])
        self.assertFalse(flags["auto_submit_eligible"])
        self.assertEqual(flags["block_reasons"], ["independent_recognizers_disagree"])


if __name__ == "__main__":
    unittest.main()
