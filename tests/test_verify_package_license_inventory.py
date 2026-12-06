import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.verify_package_license_inventory import verify_package_license_inventory


class VerifyPackageLicenseInventoryTests(unittest.TestCase):
    def _fixture(self, root: Path):
        package = root / "package"
        license_root = package / "licenses"
        python_license = license_root / "Python" / "demo-1.0" / "LICENSE.txt"
        native_license = license_root / "Native" / "openssl" / "LICENSE.txt"
        components = license_root / "Python" / "components.json"
        python_license.parent.mkdir(parents=True)
        native_license.parent.mkdir(parents=True)
        python_license.write_text("demo license\n", encoding="utf-8")
        native_license.write_text("openssl license\n", encoding="utf-8")
        component_data = {
            "components": [
                {
                    "name": "demo",
                    "version": "1.0",
                    "license_expression": "MIT",
                    "license_material_missing": False,
                    "license_files": [
                        {
                            "path": "licenses/Python/demo-1.0/LICENSE.txt",
                            "sha256": hashlib.sha256(python_license.read_bytes()).hexdigest(),
                        }
                    ],
                }
            ]
        }
        components.write_text(json.dumps(component_data), encoding="utf-8")
        package_inventory = root / "package-inventory.csv"
        inventory_rows = []
        for path in (python_license, native_license, components):
            data = path.read_bytes()
            inventory_rows.append(
                {
                    "path": path.relative_to(package).as_posix(),
                    "bytes": str(len(data)),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            )
        with package_inventory.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=("path", "bytes", "sha256"))
            writer.writeheader()
            writer.writerows(inventory_rows)
        license_index = root / "license-index.csv"
        license_rows = []
        for path in (python_license, native_license, components):
            data = path.read_bytes()
            license_rows.append(
                {
                    "path": path.relative_to(license_root).as_posix(),
                    "bytes": str(len(data)),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            )
        with license_index.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=("path", "bytes", "sha256"))
            writer.writeheader()
            writer.writerows(license_rows)
        return package, package_inventory, license_index, python_license, component_data

    def test_accepts_matching_package_and_license_indexes(self):
        with TemporaryDirectory() as directory:
            package, inventory, license_index, _, _ = self._fixture(Path(directory))
            result = verify_package_license_inventory(package, inventory, license_index)
            self.assertEqual(result["license_material_count"], 3)
            self.assertEqual(result["python_component_count"], 1)
            self.assertEqual(result["python_license_reference_count"], 1)

    def test_rejects_package_license_bytes_changed_after_inventory(self):
        with TemporaryDirectory() as directory:
            package, inventory, license_index, license_path, _ = self._fixture(Path(directory))
            license_path.write_text("changed\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "package bytes mismatch"):
                verify_package_license_inventory(package, inventory, license_index)

    def test_rejects_python_manifest_reference_without_package_material(self):
        with TemporaryDirectory() as directory:
            package, inventory, license_index, _, component_data = self._fixture(Path(directory))
            component_data["components"][0]["license_files"][0]["path"] = "licenses/Python/missing.txt"
            components_path = package / "licenses" / "Python" / "components.json"
            components_path.write_text(json.dumps(component_data), encoding="utf-8")
            payload = components_path.read_bytes()
            digest = hashlib.sha256(payload).hexdigest()
            for index_path, relative_key in (
                (inventory, "licenses/Python/components.json"),
                (license_index, "Python/components.json"),
            ):
                with index_path.open("r", encoding="utf-8", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                for row in rows:
                    if row["path"].replace("\\", "/") == relative_key:
                        row["bytes"] = str(len(payload))
                        row["sha256"] = digest
                with index_path.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=("path", "bytes", "sha256"))
                    writer.writeheader()
                    writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, "Python component license reference"):
                verify_package_license_inventory(package, inventory, license_index)


if __name__ == "__main__":
    unittest.main()
