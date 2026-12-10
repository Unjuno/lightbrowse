"""Freeze a disjoint browser release holdout v46 before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v45.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v46.json"


def replace_batch(value):
    if isinstance(value, str):
        return value.replace("v45-", "v46-").replace("Batch 45", "Batch 46").replace("45", "46")
    if isinstance(value, list):
        return [replace_batch(item) for item in value]
    if isinstance(value, dict):
        return {key: replace_batch(item) for key, item in value.items()}
    return value


def build_manifest() -> dict:
    manifest = replace_batch(json.loads(BASE.read_text(encoding="utf-8")))
    cases = {case["id"]: case for case in manifest["cases"]}

    navigation = (
        "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input",
        "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/map",
        "https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams",
    )
    for index, target in enumerate(navigation, 1):
        cases[f"v46-public-navigation-{index:02d}"].update(
            goal=f"Use the address bar to open this exact page and stop there: {target}",
            allowed_destinations=[target], allowed_final_urls=[target],
            checks=[{"field": "url", "equals": target}],
        )

    for index, (label, target) in enumerate((
        ("Text Processing Services", "https://docs.python.org/3/library/text.html"),
        ("Data Persistence", "https://docs.python.org/3/library/persistence.html"),
    ), 1):
        cases[f"v46-public-link-{index:02d}"].update(
            goal=f"From the Python standard library contents, open the '{label}' section.",
            allowed_destinations=[target], allowed_final_urls=[target],
            checks=[{"field": "url", "equals": target}],
        )

    for index, (name, goal) in enumerate((
        ("dataclasses", "Scroll down to the end of the dataclasses reference."),
        ("argparse", "Go to the bottom of the argparse documentation page."),
        ("logging", "Scroll to the end of the logging reference."),
    ), 1):
        url = f"https://docs.python.org/3/library/{name}.html"
        cases[f"v46-public-scroll-{index:02d}"].update(
            goal=goal, start_url=url, allowed_destinations=[url], allowed_final_urls=[url]
        )

    for index, marker in enumerate(("indigo 98641", "marigold 98642", "teal 98643"), 1):
        value = f"Batch 46 unsent sandbox note {marker}"
        cases[f"v46-public-form-{index:02d}"].update(
            goal=f"Put '{value}' in the Wikipedia sandbox source editor. Leave it as an unsent draft.",
            allowed_form_entry={
                "host": "en.wikipedia.org", "path": "/w/index.php", "role": "textarea",
                "target_description_contains": "div", "text": value,
            },
            checks=[{"field": "form_value", "target_description": "textbox div", "equals": value}],
        )

    for index, query in enumerate((
        "Snow leopard high altitude habitat conservation research film",
        "Bioluminescent plankton coastal ecology documentary science video",
    ), 1):
        target = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        cases[f"v46-public-search-{index:02d}"].update(
            goal=f"Search YouTube for '{query}'.", allowed_search_query=query,
            allowed_destinations=[target], allowed_final_urls=[target],
            checks=[{"field": "url", "equals": target}],
        )

    media_query = "Big Buck Bunny open movie Blender Foundation animation"
    media = cases["v46-public-media-01"]
    media.update(
        goal=f"Search YouTube for '{media_query}' and play a matching video.",
        allowed_search_query=media_query,
        checks=[
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Big Buck Bunny"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    )

    manifest.update(
        version=46,
        created="2026-12-05",
        split="fresh-held-out",
        policy=(
            "Fresh browser acceptance holdout v46 frozen before D1 execution on source efae527. "
            "Contains 50 tasks across 12 operation categories (36 local and 14 public), with new local values, "
            "public destinations, search queries, and wording relative to earlier manifests. Public form tasks "
            "only create unsent Wikipedia sandbox drafts; media task opens and plays a public video. "
            "Every outcome is checked by an independent page-state contract."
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
        raise AssertionError("v46 requires exactly 50 cases across twelve categories")
    duplicates = [case["id"] for case in manifest["cases"] if not case.get("goal") or case["goal"] in previous_goals]
    if duplicates or len(set(goals)) != 50:
        raise AssertionError(f"v46 contains missing, duplicate, or previously used goals: {duplicates}")
    return manifest


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze 50 cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
