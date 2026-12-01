import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.record_voice_holdout import (
    append_collection_record,
    build_collection_record,
    load_positive_prompts,
    validate_data_root,
)


class VoiceCollectionTests(unittest.TestCase):
    def test_loads_the_frozen_japanese_and_english_prompt_ids(self):
        ja = load_positive_prompts("ja")
        en = load_positive_prompts("en")

        self.assertEqual(len(ja), 25)
        self.assertEqual(len(en), 25)
        self.assertEqual(ja[0][0], "jp01")
        self.assertEqual(en[-1][0], "en25")
        self.assertIn("地図のページ", ja[0][1])
        self.assertIn("Central Avenue", en[-1][1])

    def test_positive_record_is_pseudonymous_hash_pinned_and_human(self):
        record = build_collection_record(
            record_id="ja-jp01-spk_a",
            language="ja",
            speaker_id="spk_a",
            kind="positive",
            audio_path="audio/ja-jp01-spk_a.wav",
            audio_bytes=b"unique audio",
            prompt_id="jp01",
            reference="地図のページを開いて",
            rights_reference="local-consent-spk_a-2026-12-01",
        )

        self.assertTrue(record["is_human_speech"])
        self.assertEqual(record["source_type"], "user_recorded")
        self.assertEqual(record["rights_basis"], "speaker_consent")
        self.assertEqual(record["audio_sha256"], hashlib.sha256(b"unique audio").hexdigest())
        self.assertEqual(record["reference_sha256"], hashlib.sha256("地図のページを開いて".encode()).hexdigest())

    def test_negative_record_does_not_store_transcript_or_prompt(self):
        record = build_collection_record(
            record_id="en-negative-conversation-01-spk_a",
            language="en",
            speaker_id="spk_a",
            kind="negative",
            audio_path="audio/en-negative-conversation-01-spk_a.wav",
            audio_bytes=b"different audio",
            negative_condition="conversation",
            rights_reference="local-consent-spk_a-2026-12-01",
        )

        self.assertNotIn("reference", record)
        self.assertEqual(record["reference_sha256"], hashlib.sha256(b"").hexdigest())
        self.assertEqual(record["negative_condition"], "conversation")

    def test_collection_rejects_duplicate_ids_audio_and_prompt_speaker_pairs(self):
        base = {
            "split": "collection",
            "records": [],
        }
        first = build_collection_record(
            record_id="ja-jp01-spk_a", language="ja", speaker_id="spk_a", kind="positive",
            audio_path="audio/one.wav", audio_bytes=b"same", prompt_id="jp01",
            reference="地図のページを開いて", rights_reference="consent",
        )
        append_collection_record(base, first)
        duplicate_audio = build_collection_record(
            record_id="ja-jp02-spk_b", language="ja", speaker_id="spk_b", kind="positive",
            audio_path="audio/two.wav", audio_bytes=b"same", prompt_id="jp02",
            reference="別の文", rights_reference="consent",
        )
        with self.assertRaisesRegex(ValueError, "duplicate audio"):
            append_collection_record(base, duplicate_audio)

        duplicate_pair = build_collection_record(
            record_id="ja-jp01-spk_a-again", language="ja", speaker_id="spk_a", kind="positive",
            audio_path="audio/three.wav", audio_bytes=b"third", prompt_id="jp01",
            reference="地図のページを開いて", rights_reference="consent",
        )
        with self.assertRaisesRegex(ValueError, "prompt and speaker"):
            append_collection_record(base, duplicate_pair)

    def test_collection_rejects_unknown_prompt_ids_and_identifying_speaker_ids(self):
        with self.assertRaisesRegex(ValueError, "pseudonymous"):
            build_collection_record(
                record_id="bad", language="ja", speaker_id="alice@example.com", kind="positive",
                audio_path="audio/a.wav", audio_bytes=b"audio", prompt_id="jp01",
                reference="地図のページを開いて", rights_reference="consent",
            )

    def test_collection_rejects_windows_path_traversal(self):
        with self.assertRaisesRegex(ValueError, "relative to the selected data root"):
            build_collection_record(
                record_id="bad-path", language="ja", speaker_id="spk_a", kind="positive",
                audio_path=r"audio\\..\\outside.wav", audio_bytes=b"audio", prompt_id="jp01",
                reference="地図のページを開いて", rights_reference="consent",
            )
        with self.assertRaisesRegex(ValueError, "prompt"):
            build_collection_record(
                record_id="bad", language="ja", speaker_id="spk_a", kind="positive",
                audio_path="audio/a.wav", audio_bytes=b"audio", prompt_id="en01",
                reference="地図のページを開いて", rights_reference="consent",
            )

    def test_audio_root_must_be_outside_the_git_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, "outside the repository"):
                validate_data_root(root / "inside", repository_root=root)
            outside = validate_data_root(root.parent / f"{root.name}-speech", repository_root=root)
            self.assertTrue(outside.is_absolute())


if __name__ == "__main__":
    unittest.main()
