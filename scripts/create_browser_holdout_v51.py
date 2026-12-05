"""Freeze a new browser acceptance set with disjoint task values and destinations."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import quote_plus


def revise(value):
    if isinstance(value, str):
        value = value.replace("v50", "v51").replace("Batch 50", "Lot 51").replace("batch 50", "lot 51")
        value = value.replace("cycle 50", "cycle 51").replace("8426", "7391")
        value = value.replace("Hillcrest", "Bayview").replace("East pier", "South campus")
        value = value.replace("Riverside", "Cedar Grove")
        value = re.sub(r"E-9847(\d)", r"E-7526\1", value)
        value = re.sub(r"Every (3[1-6]) weeks", lambda m: f"Every {int(m.group(1)) + 10} weeks", value)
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
        "https://docs.python.org/3/library/itertools.html",
        "https://developer.mozilla.org/en-US/docs/Web/HTML/Element/input",
        "https://docs.python.org/3/library/email.message.html",
    )
    for index, url in enumerate(navigation, 1):
        cases[f"v51-public-navigation-{index:02d}"].update(
            goal=f"Open this exact page in the browser address bar and stop: {url}",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    links = (
        ("File and Directory Access", "https://docs.python.org/3/library/os.html"),
        ("Internet Protocols and Support", "https://docs.python.org/3/library/internet.html"),
    )
    for index, (label, url) in enumerate(links, 1):
        cases[f"v51-public-link-{index:02d}"].update(
            goal=f"From the Python standard library contents, open the '{label}' section.",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    for index, (page, label) in enumerate(
        (("itertools", "itertools"), ("email.message", "email.message"), ("statistics", "statistics")), 1
    ):
        url = f"https://docs.python.org/3/library/{page}.html"
        cases[f"v51-public-scroll-{index:02d}"].update(
            start_url=url,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            goal=f"Scroll to the bottom of the Python {label} documentation.",
        )

    for index, color in enumerate(("indigo", "saffron", "teal"), 1):
        value = f"Lot 51 unsent sandbox draft {color} 7391{index}"
        case = cases[f"v51-public-form-{index:02d}"]
        case["goal"] = f"Put '{value}' in the Wikipedia sandbox source editor and leave it unsent."
        case["allowed_form_entry"]["text"] = value
        case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]

    queries = (
        "how coral reefs form marine biology documentary",
        "Japanese winter night train through snowy mountains travel video",
    )
    for index, query in enumerate(queries, 1):
        url = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        cases[f"v51-public-search-{index:02d}"].update(
            goal=f"Search YouTube for '{query}'.",
            allowed_search_query=query,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    media_query = "Big Buck Bunny Blender Foundation animated short film"
    cases["v51-public-media-01"].update(
        goal=f"Search YouTube for '{media_query}' and play a matching video.",
        allowed_search_query=media_query,
        checks=[
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Big Buck Bunny"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    )

    manifest.update(
        version=51,
        created="2026-12-05",
        split="fresh-held-out",
        policy=(
            "Fresh 50-case browser acceptance holdout v51 frozen before model execution against committed source. "
            "Twelve categories include local text, selection, scroll, navigation, history, keyboard and public "
            "navigation, links, scroll, unsent form entry, search and media playback. All local values, public "
            "destinations, search topics and draft values are disjoint from v50. Independent page-state checks "
            "determine completion; public tasks do not submit or publish."
        ),
    )
    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v51 must contain 50 cases across twelve categories")
    if len({case["id"] for case in manifest["cases"]}) != 50 or len(set(goals)) != 50:
        raise AssertionError("v51 contains duplicate IDs or goals")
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
