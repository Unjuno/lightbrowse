import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lightbrowse.provisioning import SETUP_SCRIPTS
from lightbrowse.asset_terms import ASSET_TERMS_TEXT, D1_LICENSE_URL, LLAMA_CPU_LICENSE_URL, REAZON_MODEL_URL, WHISPER_MODEL_URL


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "setup_windows_models.py"
SPEC = importlib.util.spec_from_file_location("setup_windows_models", SCRIPT)
setup_windows_models = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup_windows_models)


class WindowsModelSetupConsentTests(unittest.TestCase):
    def test_consent_discloses_all_downloaded_assets_and_pinned_terms(self):
        self.assertIn("LFM Open License v1.0", ASSET_TERMS_TEXT)
        self.assertIn("MIT", ASSET_TERMS_TEXT)
        self.assertIn("Apache License 2.0", ASSET_TERMS_TEXT)
        for url in (D1_LICENSE_URL, WHISPER_MODEL_URL, REAZON_MODEL_URL, LLAMA_CPU_LICENSE_URL):
            self.assertIn(url, ASSET_TERMS_TEXT)

    def test_declining_model_terms_stops_before_any_download(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(
            setup_windows_models.subprocess, "run"
        ) as run:
            result = setup_windows_models.main(
                ["--model-dir", directory], input_fn=lambda _prompt: "no"
            )

        self.assertEqual(result, 2)
        run.assert_not_called()

    def test_exact_acceptance_allows_pinned_setup_sequence(self):
        completed = type("Completed", (), {"returncode": 0})()
        with tempfile.TemporaryDirectory() as directory, patch.object(
            setup_windows_models.subprocess, "run", return_value=completed
        ) as run:
            result = setup_windows_models.main(
                ["--model-dir", directory], input_fn=lambda _prompt: "ACCEPT"
            )

        self.assertEqual(result, 0)
        self.assertEqual(run.call_count, 4)
        self.assertEqual(
            [Path(call.args[0][1]).name for call in run.call_args_list],
            list(SETUP_SCRIPTS),
        )
        self.assertTrue(str(run.call_args_list[0].args[0][1]).endswith("download_windows_runtime.py"))
        self.assertTrue(str(run.call_args_list[2].args[0][1]).endswith("download_reazon_asr.py"))
        self.assertTrue(str(run.call_args_list[3].args[0][1]).endswith("download_d1_2b.py"))

    def test_noninteractive_acceptance_requires_explicit_flag(self):
        completed = type("Completed", (), {"returncode": 0})()
        with tempfile.TemporaryDirectory() as directory, patch.object(
            setup_windows_models.subprocess, "run", return_value=completed
        ) as run:
            result = setup_windows_models.main(
                ["--model-dir", directory, "--accept-d1-license"]
            )

        self.assertEqual(result, 0)
        self.assertEqual(run.call_count, 4)

    def test_vulkan_backend_is_forwarded_to_runtime_installer(self):
        completed = type("Completed", (), {"returncode": 0})()
        with tempfile.TemporaryDirectory() as directory, patch.object(
            setup_windows_models.subprocess, "run", return_value=completed
        ) as run:
            result = setup_windows_models.main(
                ["--model-dir", directory, "--backend", "vulkan", "--accept-d1-license"]
            )

        self.assertEqual(result, 0)
        self.assertEqual(run.call_count, 4)
        first_call = run.call_args_list[0].args[0]
        self.assertEqual(first_call[-2:], ["--backend", "vulkan"])


if __name__ == "__main__":
    unittest.main()
