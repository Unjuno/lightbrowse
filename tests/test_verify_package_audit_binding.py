import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.verify_package_audit_binding import verify_package_audit_binding


class PackageAuditBindingTests(unittest.TestCase):
    def create_artifacts(self, root: Path):
        package = root / "Lightbrowse.dist"
        package.mkdir()
        (package / "main.exe").write_bytes(b"review executable")
        (package / "Qt6Core.dll").write_bytes(b"Qt runtime")
        inventory = root / "inventory.csv"
        rows = []
        for path in sorted(package.rglob("*")):
            if path.is_file():
                data = path.read_bytes()
                rows.append({
                    "path": path.relative_to(package).as_posix(),
                    "bytes": str(len(data)),
                    "sha256": hashlib.sha256(data).hexdigest(),
                })
        with inventory.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=("path", "bytes", "sha256"))
            writer.writeheader()
            writer.writerows(rows)
        executable_hash = hashlib.sha256((package / "main.exe").read_bytes()).hexdigest()
        commit = "a" * 40
        run_id = "123456789"
        summary = root / "summary.txt"
        summary.write_text(
            f"source_commit={commit}\nworkflow_run_id={run_id}\n"
            f"file_count={len(rows)}\ntotal_bytes={sum(int(row['bytes']) for row in rows)}\n"
            f"main_exe_sha256={executable_hash}\n",
            encoding="utf-8",
        )
        report = root / "privacy.json"
        report.write_text(json.dumps({
            "source_commit": commit,
            "run_id": run_id,
            "executable_sha256": executable_hash,
            "package_inventory_sha256": hashlib.sha256(inventory.read_bytes()).hexdigest(),
            "probe_mode": "idle_no_microphone",
            "microphone": "disabled via --no-microphone",
            "transcript_or_audio_recorded": False,
        }), encoding="utf-8")
        return package, inventory, summary, report

    def test_accepts_only_exact_package_and_report_binding(self):
        with tempfile.TemporaryDirectory() as temporary:
            package, inventory, summary, report = self.create_artifacts(Path(temporary))
            result = verify_package_audit_binding(package, inventory, summary, report)
            self.assertTrue(result["binding_verified"])
            self.assertFalse(result["privacy_gate_passed"])
            self.assertEqual(result["file_count"], 2)

    def test_rejects_conflicting_source_commit_even_if_executable_hash_matches(self):
        with tempfile.TemporaryDirectory() as temporary:
            package, inventory, summary, report = self.create_artifacts(Path(temporary))
            data = json.loads(report.read_text(encoding="utf-8"))
            data["source_commit"] = "b" * 40
            report.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "source commit"):
                verify_package_audit_binding(package, inventory, summary, report)

    def test_rejects_missing_package_inventory_binding(self):
        with tempfile.TemporaryDirectory() as temporary:
            package, inventory, summary, report = self.create_artifacts(Path(temporary))
            data = json.loads(report.read_text(encoding="utf-8"))
            del data["package_inventory_sha256"]
            report.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "full-package inventory"):
                verify_package_audit_binding(package, inventory, summary, report)

    def test_rejects_bytes_added_after_inventory_creation(self):
        with tempfile.TemporaryDirectory() as temporary:
            package, inventory, summary, report = self.create_artifacts(Path(temporary))
            (package / "late.dll").write_bytes(b"unreviewed")
            with self.assertRaisesRegex(ValueError, "inventory differs"):
                verify_package_audit_binding(package, inventory, summary, report)

    def test_rejects_audio_or_transcript_retention_flag(self):
        with tempfile.TemporaryDirectory() as temporary:
            package, inventory, summary, report = self.create_artifacts(Path(temporary))
            data = json.loads(report.read_text(encoding="utf-8"))
            data["transcript_or_audio_recorded"] = True
            report.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "audio or transcripts"):
                verify_package_audit_binding(package, inventory, summary, report)

    def test_rejects_idle_report_without_explicit_probe_scope(self):
        with tempfile.TemporaryDirectory() as temporary:
            package, inventory, summary, report = self.create_artifacts(Path(temporary))
            data = json.loads(report.read_text(encoding="utf-8"))
            del data["probe_mode"]
            report.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "probe mode"):
                verify_package_audit_binding(package, inventory, summary, report)

    def test_rejects_active_report_mislabeled_as_idle_probe(self):
        with tempfile.TemporaryDirectory() as temporary:
            package, inventory, summary, report = self.create_artifacts(Path(temporary))
            data = json.loads(report.read_text(encoding="utf-8"))
            data["probe_mode"] = "active_microphone"
            report.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "probe mode"):
                verify_package_audit_binding(package, inventory, summary, report)


if __name__ == "__main__":
    unittest.main()
