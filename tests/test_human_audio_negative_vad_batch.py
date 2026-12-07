import sys
import unittest
from pathlib import Path
import tempfile
import json
import hashlib
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from human_audio_negative_vad_batch import _build_parser, _is_false_activation
import human_audio_negative_vad_batch as batch


class HumanAudioNegativeVADBatchTests(unittest.TestCase):
    def test_clip_summary_uses_source_clip_count_instead_of_vad_segment_count(self):
        summary = batch._summarize_clip_outcomes([
            {"label": "yes", "vad_segments": 1, "false_activation": False, "decision_errors": 0},
            {"label": "no", "vad_segments": 0, "false_activation": False, "decision_errors": 0},
            {"label": "stop", "vad_segments": 2, "false_activation": True, "decision_errors": 0},
        ])

        self.assertEqual(summary["input_clips"], 3)
        self.assertEqual(summary["vad_detected_clips"], 2)
        self.assertEqual(summary["missed_vad_clips"], 1)
        self.assertEqual(summary["vad_speech_segments"], 3)
        self.assertEqual(summary["false_activations"], 1)
        self.assertAlmostEqual(summary["false_activation_rate_over_input_clips"], 1 / 3, places=4)
        self.assertEqual(summary["by_label"]["yes"]["input_clips"], 1)
        self.assertEqual(summary["by_label"]["no"]["missed_vad_clips"], 1)
        self.assertEqual(summary["by_label"]["stop"]["false_activations"], 1)

    def test_clip_manifest_rejects_audio_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "sample.wav").write_bytes(b"sample audio bytes")
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"records": [{
                "id": "clip-1", "wav": "sample.wav", "source_sha256": "0" * 64,
            }]}), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                batch._load_clip_manifest(manifest)

    def test_clip_manifest_rejects_paths_outside_manifest_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"records": [{
                "id": "clip-1", "wav": "../outside.wav", "source_sha256": "0" * 64,
            }]}), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "outside the manifest directory"):
                batch._load_clip_manifest(manifest)

    def test_clip_manifest_resolves_pinned_audio_under_its_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            audio = root / "sample.wav"
            audio.write_bytes(b"sample audio bytes")
            digest = hashlib.sha256(audio.read_bytes()).hexdigest()
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"records": [{
                "id": "clip-1", "label": "stop", "wav": "sample.wav", "source_sha256": digest,
            }]}), encoding="utf-8")

            records = batch._load_clip_manifest(manifest)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["id"], "clip-1")
        self.assertEqual(records[0]["label"], "stop")
        self.assertEqual(records[0]["wav"], audio.resolve())
        self.assertEqual(records[0]["source_sha256"], digest)

    def test_clip_manifest_option_does_not_require_concatenated_audio(self):
        args = _build_parser().parse_args(["--manifest", "clips.json"])

        self.assertIsNone(args.audio)
        self.assertEqual(args.manifest, Path("clips.json"))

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

    def test_clip_evaluator_uses_the_production_language_routed_asr(self):
        with (
            patch.object(batch, "installed_asr_model", return_value="whisper-small") as whisper_asset,
            patch.object(batch, "installed_japanese_asr_model", return_value="reazon-ja") as japanese_asset,
            patch.object(batch, "LocalSpeechRecognizer") as whisper,
            patch.object(batch, "ReazonJapaneseSpeechRecognizer") as reazon,
            patch.object(batch, "LanguageRoutedSpeechRecognizer") as routed,
        ):
            recognizer, assets = batch._build_production_asr(Path("models"))

        whisper_asset.assert_called_once_with(Path("models"))
        japanese_asset.assert_called_once_with(Path("models"))
        whisper.assert_called_once_with(
            model_id="whisper-small", model_cache=Path("models"), local_files_only=True,
        )
        reazon.assert_called_once_with("reazon-ja")
        routed.assert_called_once_with(whisper.return_value, reazon.return_value)
        self.assertIs(recognizer, routed.return_value)
        self.assertEqual(assets, {
            "route": "production_language_router",
            "multilingual_model": "whisper-small",
            "japanese_model": "reazon-ja",
        })

    def test_clip_evaluator_can_override_only_multilingual_router_asset(self):
        with (
            patch.object(batch, "installed_asr_model") as whisper_asset,
            patch.object(batch, "installed_japanese_asr_model", return_value="reazon-ja"),
            patch.object(batch, "LocalSpeechRecognizer"),
            patch.object(batch, "ReazonJapaneseSpeechRecognizer"),
            patch.object(batch, "LanguageRoutedSpeechRecognizer"),
        ):
            _, assets = batch._build_production_asr(Path("models"), "whisper-test")

        whisper_asset.assert_not_called()
        self.assertEqual(assets["multilingual_model"], "whisper-test")


if __name__ == "__main__":
    unittest.main()
