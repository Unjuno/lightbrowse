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


if __name__ == "__main__":
    unittest.main()
