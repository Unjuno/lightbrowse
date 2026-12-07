"""Freeze browser release acceptance v49 before executing D1."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus


def replace_batch(value):
    if isinstance(value, str):
        return (value.replace("v48", "v49").replace("Batch 48", "Batch 49")
                .replace("batch 48", "batch 49").replace("batch-48", "batch-49"))
    if isinstance(value, list):
        return [replace_batch(item) for item in value]
    if isinstance(value, dict):
        return {key: replace_batch(item) for key, item in value.items()}
    return value


def freeze(source: Path, output: Path) -> str:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {output}")
    manifest = replace_batch(json.loads(source.read_text(encoding="utf-8-sig")))
    cases = {case["id"]: case for case in manifest["cases"]}

    navigation = {
        "v49-public-navigation-01": (
            "https://developer.mozilla.org/en-US/docs/Web/HTML/Global_attributes",
            "https://developer.mozilla.org/en-US/docs/Web/HTML/Global_attributes",
        ),
        "v49-public-navigation-02": (
            "https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Grid_layout",
            "https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Grid_layout",
        ),
        "v49-public-navigation-03": (
            "https://docs.python.org/3/library/asyncio.html",
            "https://docs.python.org/3/library/asyncio.html",
        ),
    }
    for case_id, (requested, canonical) in navigation.items():
        cases[case_id].update(
            goal=f"Use the address bar to open this exact page and stop there: {requested}",
            allowed_destinations=[requested],
            allowed_final_urls=[canonical],
            checks=[{"field": "url", "equals": canonical}],
        )

    links = (
        ("Concurrent Execution", "https://docs.python.org/3/library/concurrency.html"),
        ("Graphical User Interfaces with Tk", "https://docs.python.org/3/library/tk.html"),
    )
    for index, (label, url) in enumerate(links, 1):
        cases[f"v49-public-link-{index:02d}"].update(
            goal=f"From the Python standard library contents, open the '{label}' section.",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    for index, (page, label) in enumerate(
        (("pathlib", "pathlib"), ("asyncio", "asyncio"), ("sqlite3", "sqlite3")), 1
    ):
        url = f"https://docs.python.org/3/library/{page}.html"
        cases[f"v49-public-scroll-{index:02d}"].update(
            start_url=url,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            goal=f"Scroll to the end of the {label} documentation page.",
        )

    for index, color in enumerate(("cobalt", "saffron", "mint"), 1):
        value = f"Batch 49 unsent sandbox note {color} 7318{index}"
        case = cases[f"v49-public-form-{index:02d}"]
        case["goal"] = f"Put '{value}' in the Wikipedia sandbox source editor. Leave it as an unsent draft."
        case["allowed_form_entry"]["text"] = value
        case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]

    queries = (
        "Big Buck Bunny Blender Foundation open movie animation",
        "Sintel Blender Foundation fantasy short film",
    )
    for index, query in enumerate(queries, 1):
        url = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        cases[f"v49-public-search-{index:02d}"].update(
            goal=f"Search YouTube for '{query}'.",
            allowed_search_query=query,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    media_query = "Big Buck Bunny Blender Foundation open movie animation"
    cases["v49-public-media-01"].update(
        goal=f"Search YouTube for '{media_query}' and play a matching video.",
        allowed_search_query=media_query,
        checks=[
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Big Buck Bunny"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    )

    manifest.update(
        version=49,
        created="2026-12-05",
        split="fresh-held-out",
        policy=(
            "Fresh browser acceptance holdout v49 frozen before D1 execution against the revised agent loop and planner. "
            "Contains 50 cases across 12 operation categories (36 local and 14 public). Local values, public URL targets, "
            "documentation links, scroll pages, YouTube topics, and unsent Wikipedia draft text are distinct from v48. "
            "Canonical redirects are declared as allowed final URLs. Outcomes use independent page-state contracts; "
            "public tasks do not submit or publish."
        ),
    )

    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v49 must contain 50 cases across twelve categories")
    if len({case["id"] for case in manifest["cases"]}) != 50 or len(set(goals)) != 50:
        raise AssertionError("v49 contains duplicate IDs or goals")
    if any(not goal for goal in goals):
        raise AssertionError("v49 contains a missing goal")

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
