"""Freeze a new disjoint browser release holdout v45 before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v44.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v45.json"


def replace_batch(value):
    if isinstance(value, str):
        return value.replace("v44-", "v45-").replace("Batch 44", "Batch 45").replace("44", "45")
    if isinstance(value, list):
        return [replace_batch(item) for item in value]
    if isinstance(value, dict):
        return {key: replace_batch(item) for key, item in value.items()}
    return value


def build_manifest() -> dict:
    manifest = replace_batch(json.loads(BASE.read_text(encoding="utf-8")))
    cases = {case["id"]: case for case in manifest["cases"]}

    navigation = (
        "https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-label",
        "https://developer.mozilla.org/en-US/docs/Web/API/Document/querySelector",
        "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button",
    )
    for index, target in enumerate(navigation, 1):
        cases[f"v45-public-navigation-{index:02d}"].update(
            goal=f"Use the address bar to open this exact page, then stop: {target}",
            allowed_destinations=[target], allowed_final_urls=[target],
            checks=[{"field": "url", "equals": target}],
        )

    for index, (label, target) in enumerate((
        ("File and Directory Access", "https://docs.python.org/3/library/filesys.html"),
        ("Data Types", "https://docs.python.org/3/library/datatypes.html"),
    ), 1):
        cases[f"v45-public-link-{index:02d}"].update(
            goal=f"On the Python library contents page, open the '{label}' section.",
            allowed_destinations=[target], allowed_final_urls=[target],
            checks=[{"field": "url", "equals": target}],
        )

    for index, (name, goal) in enumerate((
        ("threading", "Scroll to the bottom of the open threading reference."),
        ("pathlib", "Go to the bottom of the pathlib documentation page."),
        ("re", "Scroll to the bottom of the regular expression reference."),
    ), 1):
        case = cases[f"v45-public-scroll-{index:02d}"]
        url = f"https://docs.python.org/3/library/{name}.html"
        case.update(goal=goal, start_url=url, allowed_destinations=[url], allowed_final_urls=[url])

    for index, marker in enumerate(("cobalt 97521", "copper 97522", "silver 97523"), 1):
        value = f"Batch 45 unsent sandbox note {marker}"
        case = cases[f"v45-public-form-{index:02d}"]
        case.update(
            goal=f"Enter '{value}' into the Wikipedia sandbox source editor. Do not publish or submit.",
            allowed_form_entry={
                "host": "en.wikipedia.org", "path": "/w/index.php", "role": "textarea",
                "target_description_contains": "div", "text": value,
            },
            checks=[{"field": "form_value", "target_description": "textbox div", "equals": value}],
        )

    for index, query in enumerate((
        "Arctic fox winter coat adaptation wildlife research video",
        "Coral spawning reef restoration marine science documentary",
    ), 1):
        target = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        cases[f"v45-public-search-{index:02d}"].update(
            goal=f"Search YouTube for '{query}'.", allowed_search_query=query,
            allowed_destinations=[target], allowed_final_urls=[target],
            checks=[{"field": "url", "equals": target}],
        )

    media_query = "Sintel open movie Blender Foundation animation"
    media = cases["v45-public-media-01"]
    media.update(
        goal=f"Search YouTube for '{media_query}' and play a matching video.",
        allowed_search_query=media_query,
        checks=[
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Sintel"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    )

    manifest.update(
        version=45,
        created="2026-12-04",
        split="fresh-held-out",
        policy=(
            "Fresh browser acceptance holdout v45. Frozen before any D1 execution on the current code. "
            "Contains 50 tasks across 12 operation categories (36 local and 14 public), with novel fixture values, "
            "public destinations, search queries, and wording relative to v44. Public forms are unsent and media "
            "actions are limited to opening and playing a named public video. Every outcome uses an independent page-state contract."
        ),
    )

    previous_goals: set[str] = set()
    for path in (ROOT / "docs/evaluation/data").glob("browser-release-held-out-v*.json"):
        try:
            rows = json.loads(path.read_text(encoding="utf-8")).get("cases", [])
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(rows, list):
            previous_goals.update(row.get("goal", "") for row in rows if isinstance(row, dict))
    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(goals) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v45 requires exactly 50 cases across twelve categories")
    duplicates = [case["id"] for case in manifest["cases"] if not case.get("goal") or case["goal"] in previous_goals]
    if duplicates or len(set(goals)) != 50:
        raise AssertionError(f"v45 contains missing, duplicate, or previously used goals: {duplicates}")
    return manifest


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze 50 cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
