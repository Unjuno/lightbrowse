"""Freeze a fresh browser acceptance set with new values and public targets."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import quote_plus


def revise(value):
    if isinstance(value, str):
        value = value.replace("v52", "v53").replace("Lot 52", "Lot 53").replace("lot 52", "lot 53")
        value = value.replace("cycle 52", "cycle 53").replace("6842", "1957")
        value = value.replace("Bayview", "Harborview").replace("South campus", "North campus")
        value = value.replace("Cedar Grove", "Silver Lake")
        value = re.sub(r"E-3194(\d)", r"E-6083\1", value)
        value = re.sub(r"Every (5[1-6]) weeks", lambda m: f"Every {int(m.group(1)) + 10} weeks", value)
        return value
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
        "https://docs.python.org/3/library/contextlib.html",
        "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/isArray",
        "https://docs.python.org/3/library/dataclasses.html",
    )
    for index, url in enumerate(navigation, 1):
        cases[f"v53-public-navigation-{index:02d}"].update(
            goal=f"Open this exact page in the browser address bar and stop: {url}",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    links = (
        ("Python built-ins reference", "https://docs.python.org/3/builtins/index.html"),
        ("Text Processing Services", "https://docs.python.org/3/library/text.html"),
    )
    for index, (label, url) in enumerate(links, 1):
        cases[f"v53-public-link-{index:02d}"].update(
            goal=f"From the Python standard library contents, open the '{label}' section.",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    for index, (page, label) in enumerate(
        (("contextlib", "contextlib"), ("dataclasses", "dataclasses"), ("text", "text processing")), 1
    ):
        url = f"https://docs.python.org/3/library/{page}.html"
        cases[f"v53-public-scroll-{index:02d}"].update(
            start_url=url,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            goal=f"Scroll to the bottom of the Python {label} documentation.",
        )

    for index, color in enumerate(("maroon", "amber", "mint"), 1):
        value = f"Lot 53 unsent sandbox draft {color} 1957{index}"
        case = cases[f"v53-public-form-{index:02d}"]
        case["goal"] = f"Put '{value}' in the Wikipedia sandbox source editor and leave it unsent."
        case["allowed_form_entry"]["text"] = value
        case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]

    queries = (
        "how glaciers carve valleys geography science documentary",
        "coastal villages in Norway summer walking tour",
    )
    for index, query in enumerate(queries, 1):
        url = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        cases[f"v53-public-search-{index:02d}"].update(
            goal=f"Search YouTube for '{query}'.",
            allowed_search_query=query,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    media_query = "Tears of Steel Blender Foundation open movie"
    cases["v53-public-media-01"].update(
        goal=f"Search YouTube for '{media_query}' and play a matching video.",
        allowed_search_query=media_query,
        checks=[
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Tears of Steel"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    )

    manifest.update(
        version=53,
        created="2026-12-05",
        split="fresh-held-out",
        policy=(
            "Fresh 50-case browser acceptance holdout v53 frozen before model execution against committed source. "
            "Twelve categories cover local text, selection, scroll, navigation, history and keyboard plus public "
            "navigation, links, scroll, unsent form entry, search and media. Task values, public targets and search "
            "topics differ from v52. Independent page-state checks determine completion; public tasks do not submit."
        ),
    )
    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v53 must contain 50 cases across twelve categories")
    if len({case["id"] for case in manifest["cases"]}) != 50 or len(set(goals)) != 50:
        raise AssertionError("v53 contains duplicate IDs or goals")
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
