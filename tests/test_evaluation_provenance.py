import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.evaluation_provenance import (
    environment_provenance,
    local_model_provenance,
    source_provenance,
)


class _Response:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class _Opener:
    def __init__(self, payload):
        self.payload = payload
        self.requested = []

    def open(self, request, timeout):
        self.requested.append((request.full_url, timeout))
        return _Response(self.payload)


class EvaluationProvenanceTests(unittest.TestCase):
    def test_source_provenance_records_revision_and_dirty_state(self):
        results = [
            subprocess.CompletedProcess([], 0, stdout="abc123\n", stderr=""),
            subprocess.CompletedProcess([], 0, stdout=" M file.py\n", stderr=""),
        ]
        with patch("scripts.evaluation_provenance.subprocess.run", side_effect=results) as run:
            result = source_provenance(Path("C:/repo"))

        self.assertEqual(result, {"source_revision": "abc123", "source_dirty": True})
        self.assertEqual(run.call_count, 2)

    def test_source_provenance_reports_unknown_when_git_is_unavailable(self):
        with patch("scripts.evaluation_provenance.subprocess.run", side_effect=OSError):
            result = source_provenance(Path("C:/not-a-repository"))

        self.assertEqual(result, {"source_revision": None, "source_dirty": None})

    def test_model_provenance_keeps_only_basename_and_dimensions(self):
        opener = _Opener({
            "data": [{
                "id": r"C:\models\d1-Omni-2B-Q8_0.gguf",
                "meta": {"n_ctx": 4096, "n_params": 1728801600, "size": 123456, "ftype": "Q8_0",
                         "host_path": r"C:\private\machine\path"},
            }]
        })
        result = local_model_provenance("http://127.0.0.1:9933/v1/systemone", opener=opener)

        self.assertEqual(result, {
            "model_name": "d1-Omni-2B-Q8_0.gguf",
            "n_ctx": 4096,
            "n_params": 1728801600,
            "size": 123456,
            "ftype": "Q8_0",
        })
        self.assertEqual(opener.requested, [("http://127.0.0.1:9933/v1/models", 3)])

    def test_model_provenance_refuses_non_loopback_endpoints(self):
        opener = _Opener({})
        self.assertIsNone(local_model_provenance("http://example.com:9933/v1/systemone", opener=opener))
        self.assertEqual(opener.requested, [])

    def test_environment_provenance_has_repeatable_runtime_fields(self):
        result = environment_provenance()
        self.assertIn("python_version", result)
        self.assertIn("platform", result)
        self.assertNotIn("user", result)


if __name__ == "__main__":
    unittest.main()
