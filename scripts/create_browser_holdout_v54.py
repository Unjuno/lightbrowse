"""Freeze a disjoint 50-case browser acceptance set after search parsing changes."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote_plus


def revise(value):
    if isinstance(value, str):
        value = value.replace("v53", "v54").replace("Lot 53", "Lot 54").replace("lot 53", "lot 54")
        value = value.replace("cycle 53", "cycle 54").replace("1957", "2843")
        value = value.replace("Harborview", "Pinehaven").replace("North campus", "East campus")
        value = value.replace("Silver Lake", "Copperfield")
        value = re.sub(r"E-6083(\d)", r"E-1942\1", value)
        value = re.sub(r"Every (6[1-6]) weeks", lambda m: f"Every {int(m.group(1)) + 10} weeks", value)
        return value
    if isinstance(value, list):
        return [revise(item) for item in value]
    if isinstance(value, dict):
        return {key: revise(item) for key, item in value.items()}
    return value


def freeze(source: Path, output: Path, repository: Path) -> str:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {output}")
    manifest = revise(json.loads(source.read_text(encoding="utf-8-sig")))
    cases = {case["id"]: case for case in manifest["cases"]}

    navigation = (
        "https://docs.python.org/3/library/enum.html",
        "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/some",
        "https://docs.python.org/3/library/functools.html",
    )
    for index, url in enumerate(navigation, 1):
        cases[f"v54-public-navigation-{index:02d}"].update(
            goal=f"Open this exact page in the browser address bar and stop: {url}",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    links = (
        ("collections", "https://docs.python.org/3/library/collections.html"),
        ("itertools", "https://docs.python.org/3/library/itertools.html"),
    )
    for index, (label, url) in enumerate(links, 1):
        cases[f"v54-public-link-{index:02d}"].update(
            goal=f"From the Python standard library contents, open the '{label}' documentation section.",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    for index, page in enumerate(("enum", "functools", "re"), 1):
        url = f"https://docs.python.org/3/library/{page}.html"
        cases[f"v54-public-scroll-{index:02d}"].update(
            start_url=url,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            goal=f"Scroll to the bottom of the Python {page} documentation.",
        )

    for index, color in enumerate(("violet", "copper", "teal"), 1):
        value = f"Lot 54 unsent sandbox draft {color} 2843{index}"
        case = cases[f"v54-public-form-{index:02d}"]
        case["goal"] = f"Put '{value}' in the Wikipedia sandbox source editor and leave it unsent."
        case["allowed_form_entry"]["text"] = value
        case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]

    queries = (
        "how coral reefs recover after bleaching marine science",
        "quiet train journeys through the Swiss Alps scenic route",
    )
    for index, query in enumerate(queries, 1):
        url = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        cases[f"v54-public-search-{index:02d}"].update(
            goal=f"Search the web for '{query}' on YouTube.",
            allowed_search_query=query,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    media_query = "Big Buck Bunny Blender Foundation open movie"
    cases["v54-public-media-01"].update(
        goal=f"Search YouTube for '{media_query}' and play a matching video.",
        allowed_search_query=media_query,
        checks=[
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Big Buck Bunny"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    )

    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repository, capture_output=True, text=True, check=True,
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=repository, capture_output=True, text=True, check=True,
    ).stdout
    if status.strip():
        raise RuntimeError("Freeze the acceptance set only from a clean committed source tree")

    manifest.update(
        version=54,
        created="2026-12-05",
        split="fresh-held-out",
        source_revision=revision,
        policy=(
            "Fresh 50-case browser acceptance holdout v54 frozen from the clean committed source before model execution. "
            "Twelve categories cover local text, selection, scroll, navigation, history and keyboard plus public "
            "navigation, links, scroll, unsent form entry, search and media. Public search cases exercise the explicit "
            "'Search the web for … on YouTube' phrase. Task values, public targets, and queries differ from v53. "
            "Independent page-state checks determine completion; public forms are never submitted."
        ),
    )
    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v54 must contain 50 cases across twelve categories")
    if len({case["id"] for case in manifest["cases"]}) != 50 or len(set(goals)) != 50:
        raise AssertionError("v54 contains duplicate IDs or goals")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Frozen v53 manifest")
    parser.add_argument("output", type=Path)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(f"Froze 50 cases; SHA-256 {freeze(args.source, args.output, args.repository)}")


if __name__ == "__main__":
    main()
