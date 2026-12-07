"""Freeze browser acceptance v48 before executing the local D1 model."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus


def replace_batch(value):
    if isinstance(value, str):
        return value.replace("v47", "v48").replace("Batch 47", "Batch 48").replace("batch 47", "batch 48")
    if isinstance(value, list):
        return [replace_batch(item) for item in value]
    if isinstance(value, dict):
        return {key: replace_batch(item) for key, item in value.items()}
    return value


def freeze(source: Path, output: Path) -> str:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {output}")
    manifest = replace_batch(json.loads(source.read_text(encoding="utf-8")))
    cases = {case["id"]: case for case in manifest["cases"]}

    navigation = {
        "v48-public-navigation-01": "https://developer.mozilla.org/en-US/docs/Web/HTML/Global_attributes",
        "v48-public-navigation-02": "https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_grid_layout",
        "v48-public-navigation-03": "https://docs.python.org/3/library/json.html",
    }
    for case_id, url in navigation.items():
        cases[case_id].update(
            goal=f"Use the address bar to open this exact page and stop there: {url}",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    links = (
        ("Concurrent Execution", "https://docs.python.org/3/library/concurrent.futures.html"),
        ("Graphical User Interfaces with Tk", "https://docs.python.org/3/library/tk.html"),
    )
    for index, (label, url) in enumerate(links, 1):
        cases[f"v48-public-link-{index:02d}"].update(
            goal=f"From the Python standard library contents, open the '{label}' section.",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    for index, (page, label) in enumerate(
        (("inspect", "inspect"), ("csv", "CSV"), ("statistics", "statistics")), 1
    ):
        url = f"https://docs.python.org/3/library/{page}.html"
        cases[f"v48-public-scroll-{index:02d}"].update(
            start_url=url,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            goal=f"Scroll to the end of the {label} documentation page.",
        )

    for index, color in enumerate(("indigo", "marigold", "teal"), 1):
        value = f"Batch 48 unsent sandbox note {color} 2961{index}"
        case = cases[f"v48-public-form-{index:02d}"]
        case["goal"] = f"Put '{value}' in the Wikipedia sandbox source editor. Leave it as an unsent draft."
        case["allowed_form_entry"]["text"] = value
        case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]

    queries = (
        "Aurora borealis geomagnetic storms space weather documentary",
        "Octopus intelligence problem solving marine biology documentary",
    )
    for index, query in enumerate(queries, 1):
        url = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        cases[f"v48-public-search-{index:02d}"].update(
            goal=f"Search YouTube for '{query}'.",
            allowed_search_query=query,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    media_query = "Elephants Dream Blender Institute open movie animation"
    cases["v48-public-media-01"].update(
        goal=f"Search YouTube for '{media_query}' and play a matching video.",
        allowed_search_query=media_query,
        checks=[
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Elephants Dream"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    )

    manifest.update(
        version=48,
        created="2026-12-05",
        split="fresh-held-out",
        policy=(
            "Fresh browser acceptance holdout v48 frozen before D1 execution against the post-v47 product source. "
            "Contains 50 cases across 12 operation categories (36 local and 14 public). Local values, public URL "
            "targets, documentation links, scroll pages, YouTube search topics, and unsent Wikipedia draft text "
            "are newly assigned. Outcomes use independent page-state contracts; public tasks do not submit or publish."
        ),
    )

    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v48 must contain 50 cases across twelve categories")
    if len({case["id"] for case in manifest["cases"]}) != 50 or len(set(goals)) != 50:
        raise AssertionError("v48 contains duplicate IDs or goals")
    if any(not goal for goal in goals):
        raise AssertionError("v48 contains a missing goal")

    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="previous frozen manifest to diversify")
    parser.add_argument("output", type=Path, help="new immutable manifest path")
    args = parser.parse_args()
    print(f"Froze 50 cases; SHA-256 {freeze(args.source, args.output)}")


if __name__ == "__main__":
    main()
