from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile
import unittest

from scripts.freeze_fleurs_idle_manifest import _audio_hashes, _read_transcripts


class FleursIdleManifestTests(unittest.TestCase):
    def test_read_transcripts_keeps_sentence_spaces(self):
        rows = _read_transcripts(
            b"en_us_0000 several words in the sentence\nen_us_0001 another sentence\n"
        )

        self.assertEqual(rows["en_us_0000"], "several words in the sentence")
        self.assertEqual(rows["en_us_0001"], "another sentence")

    def test_read_transcripts_rejects_malformed_or_duplicate_rows(self):
        for payload in (b"broken row\n", b"en_us_0000 first\nen_us_0000 duplicate\n"):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                _read_transcripts(payload)

    def test_audio_hashes_finds_prior_fleurs_manifests(self):
        payload = b"prior FLEURS sample"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            audio_dir = root / ".models" / "fleurs-en-idle-previous"
            audio_dir.mkdir(parents=True)
            (audio_dir / "audio.wav").write_bytes(payload)

            self.assertEqual(_audio_hashes(root), {hashlib.sha256(payload).hexdigest()})


if __name__ == "__main__":
    unittest.main()
