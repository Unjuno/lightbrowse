"""Freeze a fresh browser holdout with corrected public link and redirect tasks."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v42.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v43.json"


def replace(value):
    if isinstance(value, str):
        return value.replace("v42-", "v43-").replace("Batch 42", "Batch 43").replace("42", "43")
    if isinstance(value, list):
        return [replace(item) for item in value]
    if isinstance(value, dict):
        return {key: replace(item) for key, item in value.items()}
    return value


def build_manifest() -> dict:
    manifest = replace(json.loads(BASE.read_text(encoding="utf-8")))
    manifest.update(
        version=43,
        created="2026-12-04",
        policy=(
            "Fresh 50-case browser holdout v43 frozen before model execution. Local values and goals are disjoint from prior suites. "
            "Public link tasks name links present in the declared Python library index. The MDN target uses its canonical URL. "
            "All outcomes are independently checked; external forms are never submitted."
        ),
    )
    cases = {case["id"]: case for case in manifest["cases"]}

    for index in range(1, 7):
        navigation = cases[f"v43-local-navigation-{index:02d}"]
        navigation["goal"] = f"Open '{navigation['checks'][0]['equals']}'."
        history = cases[f"v43-local-history-{index:02d}"]
        title = history["checks"][0]["equals"]
        history["goal"] = f"Return to the page titled '{title}'; it was open immediately before this one."

    for index in (1, 2):
        case = cases[f"v43-public-navigation-{index:02d}"]
        target = case["allowed_destinations"][0]
        case["goal"] = f"Open the web page at {target} directly in the address bar."

    # MDN redirects the former /Web/HTML/Element/input URL to this canonical page.
    case = cases["v43-public-navigation-03"]
    canonical = "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input"
    case.update(
        goal=f"Navigate directly to the canonical web page at {canonical}.",
        allowed_destinations=[canonical],
        allowed_final_urls=[canonical],
        checks=[{"field": "url", "equals": canonical}],
    )

    # These labels and destinations were observed in the declared start page's DOM.
    public_link_targets = (
        ("Text Processing Services", "https://docs.python.org/3/library/text.html"),
        ("string — Common string operations", "https://docs.python.org/3/library/string.html"),
    )
    for index, (label, target) in enumerate(public_link_targets, 1):
        case = cases[f"v43-public-link-{index:02d}"]
        case.update(
            goal=f"Follow the link titled '{label}'.",
            allowed_destinations=[target],
            allowed_final_urls=[target],
            checks=[{"field": "url", "equals": target}],
        )

    public_scroll_phrasings = (
        "Please scroll to the bottom of the open weakref documentation.",
        "Scroll all the way down to the bottom of the open uuid reference.",
        "Move the open functools documentation to the bottom of the page.",
    )
    scroll_cases = [case for case in manifest["cases"] if case["id"].startswith("v43-public-scroll-")]
    for case, goal in zip(scroll_cases, public_scroll_phrasings):
        case["goal"] = goal

    search_queries = (
        "Desert fox arctic adaptations wildlife documentary research",
        "Tasmanian devil conservation field study documentary",
    )
    from urllib.parse import quote_plus
    for index, query in enumerate(search_queries, 1):
        target = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        case = cases[f"v43-public-search-{index:02d}"]
        case.update(
            goal=f"Search YouTube for '{query}'.",
            allowed_search_query=query,
            allowed_destinations=[target],
            allowed_final_urls=[target],
            checks=[{"field": "url", "equals": target}],
        )

    case = cases["v43-public-media-01"]
    query = "Big Buck Bunny open source animated short Blender"
    case.update(
        goal=f"Search YouTube for '{query}' and play a matching video.",
        allowed_search_query=query,
    )

    prior_goals: set[str] = set()
    for path in (ROOT / "docs/evaluation/data").glob("browser-release-held-out-v*.json"):
        if path == OUTPUT:
            continue
        try:
            rows = json.loads(path.read_text(encoding="utf-8")).get("cases", [])
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(rows, list):
            prior_goals.update(row.get("goal", "") for row in rows if isinstance(row, dict))
    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(goals) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v43 requires exactly 50 cases across twelve categories")
    duplicates = [case["id"] for case in manifest["cases"] if not case.get("goal") or case["goal"] in prior_goals]
    if duplicates or len(set(goals)) != 50:
        raise AssertionError(f"v43 contains a missing, duplicate, or previously used goal: {duplicates}")
    return manifest


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze 50 cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
