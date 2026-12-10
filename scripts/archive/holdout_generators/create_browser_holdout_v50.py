"""Freeze a new browser release holdout by diversifying frozen v49."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import quote_plus


def revise(value):
    if isinstance(value, str):
        value = value.replace("v49", "v50").replace("Batch 49", "Batch 50").replace("batch 49", "batch 50")
        value = value.replace("cycle 47", "cycle 50").replace("7318", "8426")
        return re.sub(r"E-8647(\d)", r"E-9847\1", value)
    if isinstance(value, list):
        return [revise(item) for item in value]
    if isinstance(value, dict):
        return {key: revise(item) for key, item in value.items()}
    return value


def freeze(source: Path, output: Path) -> str:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {output}")
    manifest = revise(json.loads(source.read_text(encoding="utf-8-sig")))
    cases = {case["id"]: case for case in manifest["cases"]}

    navigation = (
        ("https://docs.python.org/3/library/pathlib.html", "https://docs.python.org/3/library/pathlib.html"),
        ("https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Grid_layout", "https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Grid_layout"),
        ("https://docs.python.org/3/library/asyncio.html", "https://docs.python.org/3/library/asyncio.html"),
    )
    for index, (requested, canonical) in enumerate(navigation, 1):
        cases[f"v50-public-navigation-{index:02d}"].update(
            goal=f"Open this exact page in the browser address bar and stop: {requested}",
            allowed_destinations=[requested],
            allowed_final_urls=[canonical],
            checks=[{"field": "url", "equals": canonical}],
        )

    links = (
        ("Decimal fixed point and floating point arithmetic", "https://docs.python.org/3/library/decimal.html"),
        ("Graphical User Interfaces with Tk", "https://docs.python.org/3/library/tk.html"),
    )
    for index, (label, url) in enumerate(links, 1):
        cases[f"v50-public-link-{index:02d}"].update(
            goal=f"From the Python standard library contents, open the '{label}' section.",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    for index, (page, label) in enumerate(
        (("collections", "collections"), ("typing", "typing"), ("logging", "logging")), 1
    ):
        url = f"https://docs.python.org/3/library/{page}.html"
        cases[f"v50-public-scroll-{index:02d}"].update(
            start_url=url,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            goal=f"Scroll to the bottom of the Python {label} documentation.",
        )

    for index, color in enumerate(("plum", "citrine", "azure"), 1):
        value = f"Batch 50 unsent sandbox memo {color} 8426{index}"
        case = cases[f"v50-public-form-{index:02d}"]
        case["goal"] = f"Put '{value}' in the Wikipedia sandbox source editor and leave it unsent."
        case["allowed_form_entry"]["text"] = value
        case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]

    queries = (
        "how volcanoes form educational geology documentary",
        "Japanese railway scenery mountain route travel video",
    )
    for index, query in enumerate(queries, 1):
        url = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        cases[f"v50-public-search-{index:02d}"].update(
            goal=f"Search YouTube for '{query}'.",
            allowed_search_query=query,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    media_query = "Tears of Steel Blender Foundation open movie"
    cases["v50-public-media-01"].update(
        goal=f"Search YouTube for '{media_query}' and play a matching video.",
        allowed_search_query=media_query,
        checks=[
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Tears of Steel"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    )

    manifest.update(
        version=50,
        created="2026-12-05",
        split="fresh-held-out",
        policy=(
            "Fresh browser acceptance holdout v50 frozen before D1 execution on the exact committed candidate. "
            "Contains 50 cases across 12 categories (36 local and 14 public). Local values, requested destinations, "
            "documentation links, scroll pages, natural-language search topics, and unsent draft values differ from v49. "
            "Canonical redirects are explicit. Independent page-state checks determine completion; public tasks do not submit or publish."
        ),
    )
    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v50 must contain 50 cases across twelve categories")
    if len({case["id"] for case in manifest["cases"]}) != 50 or len(set(goals)) != 50:
        raise AssertionError("v50 contains duplicate IDs or goals")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(f"Froze 50 cases; SHA-256 {freeze(args.source, args.output)}")


if __name__ == "__main__":
    main()
