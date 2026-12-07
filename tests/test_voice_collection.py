import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.record_voice_holdout import (
    append_collection_record,
    build_collection_record,
    load_positive_prompts,
    validate_data_root,
)
from scripts.freeze_voice_holdout import freeze_collection
from lightbrowse.voice_fixtures import VOICE_FIXTURE_CONTRACTS_SHA256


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
        self.assertEqual(record["fixture_id"], "jp01")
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

    def test_freeze_rejects_partial_collection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "speech"
            root.mkdir()
            audio = root / "audio" / "one.wav"
            audio.parent.mkdir()
            audio.write_bytes(b"only one sample")
            record = build_collection_record(
                record_id="ja-jp01-spk_a", language="ja", speaker_id="spk_a", kind="positive",
                audio_path="audio/one.wav", audio_bytes=audio.read_bytes(), prompt_id="jp01",
                reference="地図のページを開いて", rights_reference="consent-a-ja",
            )
            collection = root / "collection-manifest.json"
            collection.write_text(json.dumps({"split": "collection", "records": [record]}), encoding="utf-8")
            consents = root / "consent-log.json"
            consents.write_text(json.dumps({"consents": [{"consent_id": "consent-a-ja", "speaker_id": "spk_a", "language_session": "ja", "audio_upload": False, "repository_storage": False}]}), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "coverage"):
                freeze_collection(collection, root, root / "held-out.json")

            self.assertFalse((root / "held-out.json").exists())
            record["transcript"] = "private conversation text"
            collection.write_text(json.dumps({"split": "collection", "records": [record]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "raw transcripts are not allowed"):
                freeze_collection(collection, root, root / "held-out.json")

    def test_freeze_accepts_complete_consented_collection_and_pins_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "speech"
            audio_dir = root / "audio"
            audio_dir.mkdir(parents=True)
            consents = []
            records = []
            for language in ("ja", "en"):
                prompts = load_positive_prompts(language)
                for speaker_number in range(1, 3):
                    speaker_id = f"spk_{language}_{speaker_number}"
                    consent_id = f"consent-{language}-{speaker_number}"
                    consents.append({"consent_id": consent_id, "speaker_id": speaker_id, "language_session": language, "audio_upload": False, "repository_storage": False})
                    for prompt_id, reference in prompts:
                        name = f"{language}-{prompt_id}-{speaker_id}.wav"
                        audio_bytes = f"positive-{name}".encode()
                        (audio_dir / name).write_bytes(audio_bytes)
                        records.append(build_collection_record(
                            record_id=name[:-4], language=language, speaker_id=speaker_id, kind="positive",
                            audio_path=f"audio/{name}", audio_bytes=audio_bytes, prompt_id=prompt_id,
                            reference=reference, rights_reference=consent_id,
                        ))
                for condition in ("conversation", "ambient_noise"):
                    for sample_number in range(25):
                        speaker_number = sample_number % 2 + 1
                        speaker_id = f"spk_{language}_{speaker_number}"
                        consent_id = f"consent-{language}-{speaker_number}"
                        name = f"{language}-{condition}-{sample_number:02d}.wav"
                        audio_bytes = f"negative-{name}".encode()
                        (audio_dir / name).write_bytes(audio_bytes)
                        records.append(build_collection_record(
                            record_id=name[:-4], language=language, speaker_id=speaker_id, kind="negative",
                            audio_path=f"audio/{name}", audio_bytes=audio_bytes,
                            negative_condition=condition, rights_reference=consent_id,
                        ))

            collection = root / "collection-manifest.json"
            collection.write_text(json.dumps({"split": "collection", "records": records}), encoding="utf-8")
            (root / "consent-log.json").write_text(json.dumps({"consents": consents}), encoding="utf-8")
            frozen_path = root / "held-out.json"

            positive = next(record for record in records if record["kind"] == "positive")
            positive["fixture_id"] = "wrong-fixture"
            collection.write_text(json.dumps({"split": "collection", "records": records}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "fixture_id must equal"):
                freeze_collection(collection, root, frozen_path)
            self.assertFalse(frozen_path.exists())
            positive["fixture_id"] = positive["prompt_id"]
            collection.write_text(json.dumps({"split": "collection", "records": records}), encoding="utf-8")

            frozen = freeze_collection(collection, root, frozen_path)

            self.assertEqual(frozen["split"], "held-out")
            self.assertEqual(frozen["fixture_contracts_sha256"], VOICE_FIXTURE_CONTRACTS_SHA256)
            self.assertEqual(len(frozen["records"]), 200)
            self.assertEqual(frozen["source_collection_sha256"], hashlib.sha256(collection.read_bytes()).hexdigest())
            self.assertEqual(json.loads(frozen_path.read_text(encoding="utf-8")), frozen)


if __name__ == "__main__":
    unittest.main()
