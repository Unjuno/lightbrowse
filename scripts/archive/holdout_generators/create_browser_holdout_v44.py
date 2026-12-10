"""Freeze a disjoint release browser holdout v44 before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v43.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v44.json"


def replace_batch(value):
    if isinstance(value, str):
        return value.replace("v43-", "v44-").replace("Batch 43", "Batch 44").replace("43", "44")
    if isinstance(value, list):
        return [replace_batch(item) for item in value]
    if isinstance(value, dict):
        return {key: replace_batch(item) for key, item in value.items()}
    return value


def build_manifest() -> dict:
    manifest = replace_batch(json.loads(BASE.read_text(encoding="utf-8")))
    cases = {case["id"]: case for case in manifest["cases"]}

    # Keep the same independently checkable categories while changing public
    # phrasing, queries, and destinations before any model is run.
    for index, case in enumerate(
        (cases[f"v44-public-navigation-{i:02d}"] for i in range(1, 4)), 1
    ):
        target = case["allowed_destinations"][0]
        case["goal"] = f"Use the address bar to visit this exact HTTPS page and stop there: {target}"

    link_labels = (
        ("Text Processing Services", "https://docs.python.org/3/library/text.html"),
        ("string — Common string operations", "https://docs.python.org/3/library/string.html"),
    )
    for index, (label, target) in enumerate(link_labels, 1):
        cases[f"v44-public-link-{index:02d}"].update(
            goal=f"On the Python library index, open the entry labeled '{label}'.",
            allowed_destinations=[target],
            allowed_final_urls=[target],
            checks=[{"field": "url", "equals": target}],
        )

    scroll_goals = (
        "Please scroll all the way down to the bottom of the open weakref documentation.",
        "Scroll down to the bottom of the open uuid reference.",
        "Move all the way down to the bottom of the open functools documentation.",
    )
    for index, goal in enumerate(scroll_goals, 1):
        cases[f"v44-public-scroll-{index:02d}"]["goal"] = goal

    for index, query in enumerate((
        "Snow leopard habitat conservation field research documentary",
        "Coral reef restoration marine biology research film",
    ), 1):
        target = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        cases[f"v44-public-search-{index:02d}"].update(
            goal=f"Search YouTube for '{query}'.",
            allowed_search_query=query,
            allowed_destinations=[target],
            allowed_final_urls=[target],
            checks=[{"field": "url", "equals": target}],
        )

    media_query = "Big Buck Bunny Blender open movie short animation"
    media = cases["v44-public-media-01"]
    media.update(
        goal=f"Search YouTube for '{media_query}' and play a matching video.",
        allowed_search_query=media_query,
    )

    manifest.update(
        version=44,
        created="2026-12-04",
        split="fresh-held-out",
        policy=(
            "Fresh 50-case browser holdout v44 frozen before D1 execution. Local fixture values, public search queries, and task phrasings are disjoint from prior manifests. "
            "Twelve categories include text entry, option selection, scroll, navigation, history, keyboard selection, public navigation, public link navigation, public scroll, unsent public form entry, YouTube search, and media playback. "
            "There are 36 local and 14 read-only public cases. Outcomes are independently checked; public forms are never submitted."
        ),
    )

    previous_goals: set[str] = set()
    for path in (ROOT / "docs/evaluation/data").glob("browser-release-held-out-v*.json"):
        if path == OUTPUT:
            continue
        try:
            rows = json.loads(path.read_text(encoding="utf-8")).get("cases", [])
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(rows, list):
            previous_goals.update(row.get("goal", "") for row in rows if isinstance(row, dict))

    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(goals) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v44 requires exactly 50 cases across twelve categories")
    duplicates = [case["id"] for case in manifest["cases"] if not case.get("goal") or case["goal"] in previous_goals]
    if duplicates or len(set(goals)) != 50:
        raise AssertionError(f"v44 contains a missing, duplicate, or previously used goal: {duplicates}")
    return manifest


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze 50 cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
