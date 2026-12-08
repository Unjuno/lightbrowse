from pathlib import Path
import re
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
            ROOT / "docs" / "packaging" / "corresponding-source-and-relinking.md",
            ROOT / "docs" / "packaging" / "license-review.md",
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
