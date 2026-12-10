"""Freeze a disjoint v52 browser acceptance set from an external v51 template.

The source and output are intentionally supplied by the caller so that the
frozen acceptance manifest can remain outside the checkout. This preserves
the established separation between public source and private evaluation data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import quote_plus


def _rewrite(value):
    if isinstance(value, str):
        value = value.replace("v51", "v52").replace("Batch 51", "Batch 52")
        value = value.replace("batch 51", "batch 52").replace("cycle 51", "cycle 52")
        value = re.sub(r"R-5172(\d)", r"R-6284\1", value)
        value = value.replace("LB-86471", "LB-93682")
        value = value.replace("Every 17 weeks", "Every 23 weeks")
        value = value.replace("Every 18 weeks", "Every 24 weeks")
        value = value.replace("Every 19 weeks", "Every 25 weeks")
        value = value.replace("Every 20 weeks", "Every 26 weeks")
        value = value.replace("Every 21 weeks", "Every 27 weeks")
        value = value.replace("Every 22 weeks", "Every 28 weeks")
        return value
    if isinstance(value, list):
        return [_rewrite(item) for item in value]
    if isinstance(value, dict):
        return {key: _rewrite(item) for key, item in value.items()}
    return value


def freeze(source: Path, output: Path) -> str:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {output}")
    manifest = _rewrite(json.loads(source.read_text(encoding="utf-8-sig")))
    cases = {case["id"]: case for case in manifest["cases"]}

    public_navigation = (
        "https://docs.python.org/3/library/urllib.error.html",
        "https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/overflow",
        "https://docs.python.org/3/library/enum.html",
    )
    for index, url in enumerate(public_navigation, 1):
        cases[f"v52-public-navigation-{index:02d}"].update(
            goal=f"Open this exact page in the browser address bar and stop: {url}",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    public_links = (
        ("File and Directory Access", "https://docs.python.org/3/library/filesys.html"),
        ("Structured Markup Processing Tools", "https://docs.python.org/3/library/markup.html"),
    )
    for index, (label, url) in enumerate(public_links, 1):
        cases[f"v52-public-link-{index:02d}"].update(
            goal=f"From the Python standard library contents, open the '{label}' section.",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    for index, (module, label) in enumerate(
        (("threading", "threading"), ("email.message", "email.message"), ("itertools", "itertools")), 1
    ):
        url = f"https://docs.python.org/3/library/{module}.html"
        cases[f"v52-public-scroll-{index:02d}"].update(
            start_url=url,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            goal=f"Scroll to the bottom of the Python {label} documentation.",
            checks=[{"field": "scroll_position", "equals": "bottom"}],
        )

    for index, color in enumerate(("saffron", "teal", "violet"), 1):
        value = f"Batch 52 unsent sandbox draft {color} R-6284{index}"
        case = cases[f"v52-public-form-{index:02d}"]
        case["goal"] = f"Put '{value}' in the Wikipedia sandbox source editor and leave it unsent."
        case["allowed_form_entry"]["text"] = value
        case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]

    queries = (
        "how aurora borealis forms science explanation",
        "Japanese coastal train journey scenery travel video",
    )
    for index, query in enumerate(queries, 1):
        url = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        cases[f"v52-public-search-{index:02d}"].update(
            goal=f"Search YouTube for '{query}'.",
            allowed_search_query=query,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    media_query = "Big Buck Bunny Blender Foundation open movie"
    cases["v52-public-media-01"].update(
        goal=f"Search YouTube for '{media_query}' and play a matching video.",
        allowed_search_query=media_query,
        checks=[
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Big Buck Bunny"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    )

    manifest.update(
        version=52,
        created="2026-12-08",
        split="fresh-held-out",
        policy=(
            "Fresh browser acceptance holdout v52, frozen before model execution. It contains 50 cases in 12 categories "
            "(36 local and 14 public). Local labels, values, and keyboard targets are disjoint from v51; public "
            "navigation, links, scroll pages, draft strings, YouTube queries, and media title are also changed. "
            "The MDN task uses its canonical URL. Independent page-state checks determine completion; public drafts "
            "remain unsent and no external forms are submitted."
        ),
    )
    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v52 must contain 50 cases across twelve categories")
    if len({case["id"] for case in manifest["cases"]}) != 50 or len(set(goals)) != 50:
        raise AssertionError("v52 contains duplicate IDs or goals")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="External fresh v51 manifest used as the fixture template")
    parser.add_argument("output", type=Path, help="New, non-existing path outside the Git checkout")
    args = parser.parse_args()
    print(f"Froze 50 cases; SHA-256 {freeze(args.source, args.output)}")


if __name__ == "__main__":
    main()
