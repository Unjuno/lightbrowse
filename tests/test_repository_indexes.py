import csv
import hashlib
import os
from pathlib import Path
import re
import subprocess
import unittest
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]


def _table_entry_names(readme: str, suffixes: tuple[str, ...]) -> set[str]:
    names: set[str] = set()
    for line in readme.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        for token in re.findall(r"`([^`]+)`", line):
            path = Path(token.replace("\\", "/"))
            if path.suffix in suffixes:
                names.add(path.name)
    return names


class RepositoryIndexTests(unittest.TestCase):
    def test_gitignore_excludes_private_audio_models_and_preserves_synthetic_fixture(self):
        git_environment = os.environ.copy()
        for name in tuple(git_environment):
            if re.fullmatch(r"GIT_CONFIG_(?:COUNT|KEY_\d+|VALUE_\d+|PARAMETERS)", name):
                git_environment.pop(name)
        protected_paths = (
            ".models/test.gguf",
            "artifacts/test.safetensors",
            "nested/participant-recordings/sample.wav",
            "consent-records/receipt.txt",
            "private-evaluation/results.json",
            "full-traces/trace.json",
            "temporary/sample.mp3",
        )
        for relative in protected_paths:
            with self.subTest(path=relative):
                result = subprocess.run(
                    ["git", "check-ignore", "--no-index", "--quiet", relative],
                    cwd=ROOT,
                    env=git_environment,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, f"Expected Git to ignore {relative}")

        fixture = subprocess.run(
            ["git", "check-ignore", "--no-index", "--quiet", "tests/assets/voice-fixture.webm"],
            cwd=ROOT,
            env=git_environment,
            check=False,
        )
        self.assertEqual(fixture.returncode, 1, "Synthetic WebM test fixture must remain addable")

    def test_scripts_readme_indexes_every_top_level_entry_point(self):
        index = (ROOT / "scripts" / "README.md").read_text(encoding="utf-8")
        entry_points = sorted(
            path.name
            for path in (ROOT / "scripts").iterdir()
            if path.is_file() and path.name != "README.md"
        )
        indexed = _table_entry_names(index, (".py", ".ps1", ".psm1"))

        missing = sorted(set(entry_points) - indexed)
        stale = sorted(indexed - set(entry_points))
        self.assertFalse(
            missing or stale,
            f"Script index drift; missing={missing}, stale={stale}",
        )

    def test_tests_readme_indexes_every_test_module(self):
        index = (ROOT / "tests" / "README.md").read_text(encoding="utf-8")
        test_modules = sorted(path.name for path in (ROOT / "tests").glob("test_*.py"))
        indexed = _table_entry_names(index, (".py",))

        missing = sorted(set(test_modules) - indexed)
        stale = sorted(indexed - set(test_modules))
        self.assertFalse(missing or stale, f"Test index drift; missing={missing}, stale={stale}")

    def test_standalone_windows_test_harness_is_indexed(self):
        harness = ROOT / "tests" / "test_privacy_audit_process_tree.ps1"
        index = (ROOT / "tests" / "README.md").read_text(encoding="utf-8")

        self.assertTrue(harness.is_file())
        self.assertIn(f"`{harness.name}`", index)

    def test_package_crosswalk_snapshots_are_hash_bound_and_unreviewed(self):
        snapshots = (
            (
                "native-component-crosswalk-48156255430.csv",
                "8e72cf0dc0f702de8a141e018fe4666df2c729ece93ca67ccd31dabad7597182",
                "27935cf07241fd4e360257e7959e23da92d45e4b5e5a174567dfc70e557e6c48",
            ),
            (
                "native-component-crosswalk-48184760753.csv",
                "a33f28180bcc32ee0e0ab6c6a495bf12a4a909d893d8e2fe711900ce298a5ae9",
                "ad13eae900af375bfc3756e52caeabe90da0add70bebf6fb5a4e73bc40a8b2e5",
            ),
            (
                "native-component-crosswalk-48190516486.csv",
                "08e7cc53c5e65b6bab22b11d7cdeb3cff2c84ff6c8c0b248e4fa97f84e7bb460",
                "1b7a2a641eb7075824c56661e95d9a0a191d2a40e88b23b80b44533691e02d52",
            ),
            (
                "native-component-crosswalk-48190570417.csv",
                "9cf66e915145910554610167ea7fd228165448222efa136209f2ba8a4f8a77c5",
                "09b3992660fc3331ba4f949c2bbe98c5999e7d348cb73e0997129ffd9a202c29",
            ),
            (
                "native-component-crosswalk-48611191877.csv",
                "40af14282ad9ea70d147cdb99644709eb8f315623bca602471b871cf42040589",
                "17ea84752bae8a555b4ab1466d0efda5b9a0d77188dea8bb145b4d7da5798d0e",
            ),
        )
        index = (ROOT / "docs" / "packaging" / "data" / "README.md").read_text(encoding="utf-8")

        for filename, inventory_sha256, crosswalk_sha256 in snapshots:
            with self.subTest(snapshot=filename):
                crosswalk_path = ROOT / "docs" / "packaging" / "data" / filename
                self.assertTrue(crosswalk_path.is_file())
                self.assertEqual(hashlib.sha256(crosswalk_path.read_bytes()).hexdigest(), crosswalk_sha256)
                with crosswalk_path.open("r", encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                self.assertEqual(len(rows), 115)
                paths = [row["path"].casefold() for row in rows]
                self.assertEqual(len(paths), len(set(paths)), "Crosswalk contains duplicate package paths")
                self.assertTrue(all(row["review_status"].startswith("UNREVIEWED") for row in rows))
                self.assertIn(crosswalk_sha256, index)
                self.assertIn(inventory_sha256, index)
                self.assertIn("115", index)
                self.assertIn("UNREVIEWED", index)

    def test_packaging_data_index_lists_every_crosswalk_snapshot(self):
        data_dir = ROOT / "docs" / "packaging" / "data"
        index = (data_dir / "README.md").read_text(encoding="utf-8")
        snapshots = {path.name for path in data_dir.glob("native-component-crosswalk-*.csv")}
        indexed = _table_entry_names(index, (".csv",))

        missing = sorted(snapshots - indexed)
        stale = sorted(indexed - snapshots)
        self.assertFalse(
            missing or stale,
            f"Packaging evidence index drift; missing={missing}, stale={stale}",
        )

    def test_repository_navigation_markdown_links_resolve(self):
        navigation_files = [
            ROOT / "README.md",
            ROOT / "CONTRIBUTING.md",
            ROOT / "docs" / "README.md",
            ROOT / "docs" / "evaluation" / "README.md",
            ROOT / "docs" / "evaluation" / "current-status.md",
            ROOT / "docs" / "evaluation" / "voice-dataset-review.md",
            ROOT / "docs" / "evaluation" / "data" / "README.md",
            ROOT / "docs" / "packaging" / "README.md",
            ROOT / "docs" / "packaging" / "data" / "README.md",
            ROOT / "docs" / "packaging" / "corresponding-source-and-relinking.md",
            ROOT / "docs" / "packaging" / "license-review.md",
            ROOT / "docs" / "packaging" / "license-review-history.md",
            ROOT / "docs" / "packaging" / "native-review-queue.md",
            ROOT / "scripts" / "README.md",
            ROOT / "scripts" / "archive" / "README.md",
            ROOT / "scripts" / "archive" / "holdout_generators" / "README.md",
            ROOT / "tests" / "README.md",
            ROOT / "licenses" / "README.md",
        ]
        broken: list[str] = []

        for source in navigation_files:
            markdown = source.read_text(encoding="utf-8")
            for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", markdown):
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                relative_path = unquote(target.split("#", 1)[0])
                if relative_path and not (source.parent / relative_path).exists():
                    broken.append(f"{source.relative_to(ROOT)} -> {target}")

        self.assertFalse(broken, "Broken repository navigation links: " + "; ".join(broken))

    def test_all_repository_markdown_relative_links_resolve(self):
        excluded = {".git", ".venv", ".models", ".pytest_cache", ".ruff_cache"}
        markdown_files = [
            path for path in ROOT.rglob("*.md")
            if not any(part in excluded for part in path.relative_to(ROOT).parts)
        ]
        broken: list[str] = []

        for source in markdown_files:
            markdown = source.read_text(encoding="utf-8")
            for target in re.findall(r"(?<!!)\[[^\]]*\]\(([^)]+)\)", markdown):
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                relative_path = unquote(target.split("#", 1)[0].split("?", 1)[0])
                if relative_path and not (source.parent / relative_path).exists():
                    broken.append(f"{source.relative_to(ROOT)} -> {target}")

        self.assertFalse(
            broken,
            f"Broken relative Markdown links across {len(markdown_files)} files: " + "; ".join(broken),
        )

    def test_literal_gitattributes_paths_resolve(self):
        attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        missing: list[str] = []

        for line in attributes.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            pattern = stripped.split(maxsplit=1)[0]
            if any(character in pattern for character in "*?[]{}"):
                continue
            if not (ROOT / pattern).exists():
                missing.append(pattern)

        self.assertFalse(missing, "Stale literal .gitattributes paths: " + "; ".join(missing))
