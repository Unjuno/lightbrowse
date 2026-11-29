import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.stage_python_license_materials import stage_python_license_materials


class FakeDistribution:
    def __init__(self, root, name, version, requires=(), files=(), license_value="MIT"):
        self.root = Path(root)
        self.metadata = {"Name": name, "Version": version, "License": license_value}
        self.requires = list(requires)
        self.files = list(files)
        self.version = version

    def locate_file(self, relative):
        return self.root / relative


class StagePythonLicenseMaterialsTests(unittest.TestCase):
    def test_stages_runtime_closure_license_texts_and_flags_missing_material(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            first_license = Path("lightbrowse-0.1.dist-info/LICENSE")
            second_license = Path("dep_a-2.0.dist-info/licenses/LICENSE.txt")
            metadata_helper = Path("dep_a-2.0.dist-info/licenses/AUTHORS.py")
            bytecode_helper = Path("dep_a-2.0.dist-info/licenses/__pycache__/licenses.cpython-314.pyc")
            (root / first_license).parent.mkdir(parents=True)
            (root / first_license).write_text("app license", encoding="utf-8")
            (root / second_license).parent.mkdir(parents=True)
            (root / second_license).write_text("dependency license", encoding="utf-8")
            (root / metadata_helper).write_text("not a license", encoding="utf-8")
            distributions = [
                FakeDistribution(
                    root,
                    "lightbrowse",
                    "0.1",
                    requires=("dep-a>=2", "dev-only>=1; extra == 'dev'"),
                    files=(first_license,),
                    license_value="Apache-2.0",
                ),
                FakeDistribution(
                    root,
                    "dep-a",
                    "2.0",
                    requires=("dep-b>=3",),
                    files=(second_license, metadata_helper, bytecode_helper),
                ),
                FakeDistribution(root, "dep-b", "3.1", files=()),
                FakeDistribution(root, "dev-only", "1.2", files=()),
            ]
            destination = root / "Lightbrowse.dist"

            manifest = stage_python_license_materials(distributions, destination)

            self.assertEqual(
                [component["name"] for component in manifest["components"]],
                ["dep-a", "dep-b", "lightbrowse"],
            )
            self.assertNotIn("dev-only", json.dumps(manifest))
            copied = manifest["components"][0]["license_files"][0]
            copied_path = destination / copied["path"]
            self.assertEqual(copied["sha256"], hashlib.sha256(copied_path.read_bytes()).hexdigest())
            self.assertFalse((destination / "licenses/Python/dep-a-2.0/AUTHORS.py").exists())
            self.assertFalse((destination / "licenses/Python/dep-a-2.0/licenses/__pycache__/licenses.cpython-314.pyc").exists())
            missing = next(item for item in manifest["components"] if item["name"] == "dep-b")
            self.assertTrue(missing["license_material_missing"])
            self.assertTrue((destination / "licenses/Python/README.txt").is_file())


if __name__ == "__main__":
    unittest.main()
