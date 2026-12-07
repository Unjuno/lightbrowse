import io
import threading
import time
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lightbrowse.provisioning import (
    SETUP_SCRIPTS,
    ProvisioningCancelled,
    provision_local_assets,
    run_cancellable_process,
)


class CancellableProvisioningTests(unittest.TestCase):
    def test_cancelling_running_child_terminates_it_and_reports_cancellation(self):
        cancel = threading.Event()
        started = threading.Event()
        progress = []

        class FakeProcess:
            pid = 1234
            stdout = io.StringIO("Downloading pinned runtime\n")
            returncode = None
            terminated = False

            def poll(self):
                return -1 if self.terminated else None

            def wait(self, timeout=None):
                if not self.terminated:
                    raise TimeoutError
                self.returncode = -1
                return self.returncode

        process = FakeProcess()

        def start_process(*_args, **_kwargs):
            started.set()
            return process

        def request_cancel():
            self.assertTrue(started.wait(timeout=2))
            time.sleep(0.05)
            cancel.set()

        canceller = threading.Thread(target=request_cancel)
        canceller.start()
        with (
            patch("lightbrowse.provisioning.subprocess.Popen", side_effect=start_process),
            patch("lightbrowse.provisioning._terminate_process_tree", side_effect=lambda child: setattr(child, "terminated", True)) as terminate,
        ):
            with self.assertRaises(ProvisioningCancelled):
                run_cancellable_process(
                    ["fake-provisioner"], cancellation=cancel, progress=progress.append
                )
        canceller.join(timeout=2)

        self.assertFalse(canceller.is_alive())
        terminate.assert_called_once_with(process)
        self.assertIn("Downloading pinned runtime", progress)

    def test_pre_cancelled_setup_does_not_start_a_child(self):
        cancel = threading.Event()
        cancel.set()
        with patch("lightbrowse.provisioning.subprocess.Popen") as start_process:
            with self.assertRaises(ProvisioningCancelled):
                run_cancellable_process(
                    ["fake-provisioner"], cancellation=cancel, progress=lambda _text: None
                )
        start_process.assert_not_called()

    def test_cancelled_provisioning_removes_only_its_setup_staging_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scripts = root / "scripts"
            scripts.mkdir()
            for name in SETUP_SCRIPTS:
                (scripts / name).write_text("pass\n", encoding="utf-8")
            model_dir = root / "models"
            model_dir.mkdir()
            resumable_cache = model_dir / "hf-cache.partial"
            resumable_cache.write_text("keep", encoding="utf-8")
            seen = {}

            def cancel_child(command, **kwargs):
                seen["staging"] = Path(kwargs["env"]["LIGHTBROWSE_SETUP_STAGING_DIR"])
                self.assertTrue(seen["staging"].is_dir())
                raise ProvisioningCancelled("cancelled")

            with patch("lightbrowse.provisioning.run_cancellable_process", side_effect=cancel_child):
                with self.assertRaises(ProvisioningCancelled):
                    provision_local_assets(model_dir, root=root)

            self.assertFalse(seen["staging"].exists())
            self.assertFalse((model_dir / ".lightbrowse-setup-staging").exists())
            self.assertEqual(resumable_cache.read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
