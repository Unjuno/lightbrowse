import os
import subprocess
import sys
import unittest


class PackagePrivacyTests(unittest.TestCase):
    def test_lightbrowse_disables_onnxruntime_telemetry_before_onnx_import(self):
        environment = os.environ.copy()
        environment["ORT_DISABLE_TELEMETRY"] = "0"
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "import os, sys; import lightbrowse; "
                "assert os.environ.get('ORT_DISABLE_TELEMETRY') == '1'; "
                "assert 'onnxruntime' not in sys.modules",
            ],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


if __name__ == "__main__":
    unittest.main()
