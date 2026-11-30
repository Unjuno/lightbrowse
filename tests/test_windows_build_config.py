from configparser import ConfigParser
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WindowsBuildConfigurationTests(unittest.TestCase):
    def test_deploy_spec_matches_locked_nuitka_and_sherpa_package_layout(self):
        config = ConfigParser()
        config.read(ROOT / "pysidedeploy.spec", encoding="utf-8")

        self.assertEqual(config["python"]["packages"], "Nuitka==4.4")
        args = config["nuitka"]["extra_args"].split()
        self.assertIn("--include-package=sherpa_onnx", args)
        self.assertIn("--include-package-data=sherpa_onnx", args)
        self.assertNotIn("--include-package=sherpa_onnx_core", args)

    def test_qt_webengine_sdk_stage_uses_7zip_for_the_sdk_archive(self):
        script = (ROOT / "scripts" / "stage_windows_webengine_sdk.ps1").read_text(encoding="utf-8")

        self.assertIn("Get-Command 7z.exe", script)
        self.assertIn("& $sevenZipPath x -y", script)
        self.assertNotIn("tar.exe -xf $archivePath", script)
        self.assertIn("SHA-256: 82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3", script)
        self.assertIn("CORRESPONDING-SOURCE.txt", script)


if __name__ == "__main__":
    unittest.main()
