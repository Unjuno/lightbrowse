"""Freeze a disjoint 50-case browser acceptance set after search parsing changes."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote_plus


def revise(value, version: int):
    if isinstance(value, str):
        for prior in range(53, 66):
            value = value.replace(f"v{prior}", f"v{version}")
            value = value.replace(f"Lot {prior}", f"Lot {version}").replace(f"lot {prior}", f"lot {version}")
            value = value.replace(f"cycle {prior}", f"cycle {version}")
        if version == 57:
            value = value.replace("6382", "7401").replace("8356", "9167")
            value = value.replace("Cedarport", "Stonebridge").replace("South campus", "Central campus")
            value = value.replace("Amberfield", "Maple Crossing")
        elif version == 58:
            value = value.replace("7401", "2846").replace("9167", "2846")
            value = value.replace("Stonebridge", "Newlands").replace("Central campus", "Coast campus")
            value = value.replace("Maple Crossing", "Oak River")
        elif version == 59:
            value = value.replace("2846", "6389")
            value = value.replace("Newlands", "Meadowtown").replace("Coast campus", "Island campus")
            value = value.replace("Oak River", "Pine River")
        elif version == 63:
            value = re.sub(r"Record cycle 63 code E-5724(\d)", r"Record cycle 63 marker F-7319\1", value)
            value = re.sub(r"Every 9([0-5]) weeks", lambda m: f"Every {120 + int(m.group(1))} weeks", value)
        elif version == 64:
            value = re.sub(r"Record cycle 64 marker F-7319(\d)", r"Record cycle 64 marker G-8427\1", value)
            value = re.sub(r"Every 12([0-5]) weeks", lambda m: f"Every {130 + int(m.group(1))} weeks", value)
        elif version == 65:
            value = re.sub(r"Record cycle 65 marker G-8427(\d)", r"Record cycle 65 marker H-9538\1", value)
            value = re.sub(r"Every 13([0-5]) weeks", lambda m: f"Every {140 + int(m.group(1))} weeks", value)
        elif version == 66:
            value = re.sub(r"Record cycle 66 code E-5724(\d)", r"Record cycle 66 marker J-1642\1", value)
            value = re.sub(r"Every 9([0-5]) weeks", lambda m: f"Every {150 + int(m.group(1))} weeks", value)
            value = value.replace("LB-86471", "LB-19102")
        if version == 54:
            value = value.replace("1957", "2843")
            value = value.replace("Harborview", "Pinehaven").replace("North campus", "East campus")
            value = value.replace("Silver Lake", "Copperfield")
            value = re.sub(r"E-6083(\d)", r"E-1942\1", value)
            value = re.sub(r"Every (6[1-6]) weeks", lambda m: f"Every {int(m.group(1)) + 10} weeks", value)
        elif version == 55:
            value = value.replace("1957", "4931")
            value = value.replace("Harborview", "Brookfield").replace("North campus", "West campus")
            value = value.replace("Silver Lake", "Redwood")
            value = re.sub(r"E-6083(\d)", r"E-7249\1", value)
            value = re.sub(r"Every (6[1-6]) weeks", lambda m: f"Every {int(m.group(1)) + 19} weeks", value)
        elif version == 56:
            value = value.replace("1957", "6382")
            value = value.replace("Harborview", "Cedarport").replace("North campus", "South campus")
            value = value.replace("Silver Lake", "Amberfield")
            value = re.sub(r"E-6083(\d)", r"E-8356\1", value)
            value = re.sub(r"Every (6[1-6]) weeks", lambda m: f"Every {int(m.group(1)) + 29} weeks", value)
        else:
            value = value.replace("1957", "7401")
            value = value.replace("Harborview", "Stonebridge").replace("North campus", "Central campus")
            value = value.replace("Silver Lake", "Maple Crossing")
            value = re.sub(r"E-6083(\d)", r"E-9167\1", value)
            value = re.sub(r"Every (6[1-6]) weeks", lambda m: f"Every {int(m.group(1)) + 39} weeks", value)
        return value
    if isinstance(value, list):
        return [revise(item, version) for item in value]
    if isinstance(value, dict):
        return {key: revise(item, version) for key, item in value.items()}
    return value


def freeze(source: Path, output: Path, repository: Path, version: int) -> str:
    if version not in {54, 55, 56, 57, 58, 59, 63, 64, 65, 66}:
        raise ValueError("Only unreleased evaluation generations v54 through v59 and v63 through v66 are supported")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {output}")
    manifest = revise(json.loads(source.read_text(encoding="utf-8-sig")), version)
    cases = {case["id"]: case for case in manifest["cases"]}

    navigation = (
        (
            "https://docs.python.org/3/library/enum.html",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/some",
            "https://docs.python.org/3/library/functools.html",
        ) if version == 54 else (
            "https://docs.python.org/3/library/pathlib.html",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/filter",
            "https://docs.python.org/3/library/statistics.html",
        ) if version == 55 else (
            "https://docs.python.org/3/library/heapq.html",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/entries",
            "https://docs.python.org/3/library/operator.html",
        ) if version == 56 else (
            "https://docs.python.org/3/library/queue.html",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String/includes",
            "https://docs.python.org/3/library/decimal.html",
        ) if version == 57 else (
            "https://docs.python.org/3/library/uuid.html",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Map/has",
            "https://docs.python.org/3/library/datetime.html",
        ) if version == 58 else (
            "https://docs.python.org/3/library/abc.html",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/flatMap",
            "https://docs.python.org/3/library/tempfile.html",
        ) if version <= 59 else (
            "https://docs.python.org/3/library/contextvars.html",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/findLast",
            "https://docs.python.org/3/library/concurrent.futures.html",
        ) if version == 63 else (
            "https://docs.python.org/3/library/cmath.html",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String/endsWith",
            "https://docs.python.org/3/library/smtplib.html",
        ) if version == 64 else (
            "https://docs.python.org/3/library/secrets.html",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String/includes",
            "https://docs.python.org/3/library/logging.handlers.html",
        ) if version == 65 else (
            "https://docs.python.org/3/library/array.html",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/every",
            "https://docs.python.org/3/library/difflib.html",
        )
    )
    for index, url in enumerate(navigation, 1):
        cases[f"v{version}-public-navigation-{index:02d}"].update(
            goal=f"Open this exact page in the browser address bar and stop: {url}",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    links = (
        (
            ("collections", "https://docs.python.org/3/library/collections.html"),
            ("itertools", "https://docs.python.org/3/library/itertools.html"),
        ) if version == 54 else (
            ("pathlib", "https://docs.python.org/3/library/pathlib.html"),
            ("logging", "https://docs.python.org/3/library/logging.html"),
        ) if version == 55 else (
            ("graphlib", "https://docs.python.org/3/library/graphlib.html"),
            ("zoneinfo", "https://docs.python.org/3/library/zoneinfo.html"),
        ) if version == 56 else (
            ("queue", "https://docs.python.org/3/library/queue.html"),
            ("decimal", "https://docs.python.org/3/library/decimal.html"),
        ) if version == 57 else (
            ("uuid", "https://docs.python.org/3/library/uuid.html"),
            ("datetime", "https://docs.python.org/3/library/datetime.html"),
        ) if version == 58 else (
            ("abc", "https://docs.python.org/3/library/abc.html"),
            ("tempfile", "https://docs.python.org/3/library/tempfile.html"),
        ) if version <= 59 else (
            ("contextvars", "https://docs.python.org/3/library/contextvars.html"),
            ("concurrent.futures", "https://docs.python.org/3/library/concurrent.futures.html"),
        ) if version == 63 else (
            ("cmath", "https://docs.python.org/3/library/cmath.html"),
            ("multiprocessing", "https://docs.python.org/3/library/multiprocessing.html"),
        ) if version == 64 else (
            ("secrets", "https://docs.python.org/3/library/secrets.html"),
            ("logging.handlers", "https://docs.python.org/3/library/logging.handlers.html"),
        ) if version == 65 else (
            ("array", "https://docs.python.org/3/library/array.html"),
            ("difflib", "https://docs.python.org/3/library/difflib.html"),
        )
    )
    for index, (label, url) in enumerate(links, 1):
        cases[f"v{version}-public-link-{index:02d}"].update(
            goal=f"From the Python standard library contents, open the '{label}' documentation section.",
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    scroll_pages = (
        ("enum", "functools", "re") if version == 54 else
        ("pathlib", "logging", "statistics") if version == 55 else
        ("graphlib", "zoneinfo", "operator") if version == 56 else
        ("queue", "decimal", "calendar") if version == 57 else
        ("wave", "bisect", "fnmatch") if version == 58 else
        ("pydoc", "json", "csv") if version <= 59 else
        ("contextvars", "weakref", "ast") if version == 63 else
        ("gettext", "shlex", "linecache") if version == 64 else
        ("inspect", "tokenize", "traceback") if version == 65 else
        ("pprint", "shutil", "unicodedata")
    )
    for index, page in enumerate(scroll_pages, 1):
        url = f"https://docs.python.org/3/library/{page}.html"
        cases[f"v{version}-public-scroll-{index:02d}"].update(
            start_url=url,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            goal=f"Scroll to the bottom of the Python {page} documentation.",
        )

    colors, marker = (
        (("violet", "copper", "teal"), "2843") if version == 54 else
        (("indigo", "silver", "coral"), "4931") if version == 55 else
        (("maroon", "mint", "ochre"), "6382") if version == 56 else
        (("amber", "navy", "plum"), "7401") if version == 57 else
        (("lime", "indigo", "sand"), "2846") if version == 58 else
        (("peach", "charcoal", "jade"), "6389") if version <= 59 else
        (("cobalt", "moss", "plum"), "7319") if version == 63 else
        (("saffron", "azure", "umber"), "8427") if version == 64 else
        (("citrine", "indigo", "pewter"), "9538") if version == 65 else
        (("orchid", "cobalt", "mustard"), "1642")
    )
    for index, color in enumerate(colors, 1):
        value = f"Lot {version} unsent sandbox draft {color} {marker}{index}"
        case = cases[f"v{version}-public-form-{index:02d}"]
        case["goal"] = f"Put '{value}' in the Wikipedia sandbox source editor and leave it unsent."
        case["allowed_form_entry"]["text"] = value
        case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]

    queries = (
        (
            "how coral reefs recover after bleaching marine science",
            "quiet train journeys through the Swiss Alps scenic route",
        ) if version == 54 else (
            "how urban trees reduce heat during summer city planning",
            "wildlife photography in the Scottish Highlands field guide",
        ) if version == 55 else (
            "how city parks improve summer air quality urban planning",
            "beginner guide to Japanese tea ceremony history and utensils",
        ) if version == 56 else (
            "how wetlands reduce flood risk in coastal communities ecology",
            "beginner guide to astronomy observing meteor showers night sky",
        ) if version == 57 else (
            "how coral reefs protect coastlines during storms ocean research",
            "beginner guide to bonsai pruning seasonal care horticulture",
        ) if version == 58 else (
            "how mangrove forests protect shorelines from erosion field research",
            "beginner guide to restoring vintage mechanical watches horology",
        ) if version <= 59 else (
            "how seagrass meadows support coastal biodiversity marine ecology study",
            "beginner guide to traditional paper marbling tools and techniques craft history",
        ) if version == 63 else (
            "how urban creeks restore salmon habitat through daylighting city ecology study",
            "beginner guide to historic observatory instruments and star mapping astronomy",
        ) if version == 64 else (
            "how alpine wetlands store spring meltwater mountain hydrology research",
            "beginner guide to antique navigation instruments and celestial surveying history",
        ) if version == 65 else (
            "how volcanic caves preserve ancient climate records geology field survey",
            "beginner guide to acoustics and room resonance for home recording spaces",
        )
    )
    for index, query in enumerate(queries, 1):
        url = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        cases[f"v{version}-public-search-{index:02d}"].update(
            goal=f"Search the web for '{query}' on YouTube.",
            allowed_search_query=query,
            allowed_destinations=[url],
            allowed_final_urls=[url],
            checks=[{"field": "url", "equals": url}],
        )

    media_title = (
        "Big Buck Bunny" if version == 54 else "Sintel" if version == 55
        else "Cosmos Laundromat" if version == 56 else "Tears of Steel" if version == 57
        else "Glass Half" if version == 58 else "Coffee Run" if version <= 59 else "Sprite Fright" if version == 63 else "Singularity" if version == 64 else "Dynamo Dream" if version == 65 else "Spring"
    )
    media_query = (
        "Glass Half Blender Studio open movie" if version == 58
        else "Coffee Run Blender Open Movie animated short film" if version == 59
        else "Sprite Fright Blender Studio open movie animated short film" if version == 63
        else "Singularity 2026 Blender Studio open movie animated short film" if version == 64
        else "Dynamo Dream Ian Hubert Blender animated short film" if version == 65
        else "Spring Blender Studio open movie animated short film" if version == 66
        else f"{media_title} Blender Foundation open movie"
    )
    cases[f"v{version}-public-media-01"].update(
        goal=f"Search YouTube for '{media_query}' and play a matching video.",
        allowed_search_query=media_query,
        checks=[
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": media_title},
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
        version=version,
        created="2026-12-06",
        split="fresh-held-out",
        source_revision=revision,
        policy=(
            f"Fresh 50-case browser acceptance holdout v{version} frozen from the clean committed source before model execution. "
            "Twelve categories cover local text, selection, scroll, navigation, history and keyboard plus public "
            "navigation, links, scroll, unsent form entry, search and media. Public search cases exercise the explicit "
        "'Search the web for … on YouTube' phrase. Task values, public targets, and queries differ from the source generation. "
            "Independent page-state checks determine completion; public forms are never submitted."
        ),
    )
    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError(f"v{version} must contain 50 cases across twelve categories")
    if len({case["id"] for case in manifest["cases"]}) != 50 or len(set(goals)) != 50:
        raise AssertionError(f"v{version} contains duplicate IDs or goals")
    source_goals = {case.get("goal", "") for case in json.loads(source.read_text(encoding="utf-8-sig"))["cases"]}
    if set(goals) & source_goals:
        raise AssertionError(f"v{version} contains goals reused from its source generation")
    manifest_name = re.compile(r"^browser-release-held-out-v\d+\.json$")
    prior_paths = {
        path for path in source.parent.glob("browser-release-held-out-v*.json")
        if manifest_name.fullmatch(path.name)
    }
    prior_paths.update(
        path for path in (repository / "docs/evaluation").glob("browser-release-held-out-v*.json")
        if manifest_name.fullmatch(path.name)
    )
    for prior_path in prior_paths:
        if prior_path.resolve() in {source.resolve(), output.resolve()}:
            continue
        prior = json.loads(prior_path.read_text(encoding="utf-8-sig"))
        prior_goals = {case.get("goal", "") for case in prior.get("cases", [])}
        overlap = set(goals) & prior_goals
        if overlap:
            raise AssertionError(
                f"v{version} reuses {len(overlap)} goal(s) from {prior_path.name}: {sorted(overlap)[:2]}"
            )
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Previously frozen 50-case manifest")
    parser.add_argument("output", type=Path)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--version", type=int, choices=(54, 55, 56, 57, 58, 59, 63, 64, 65, 66), default=66)
    args = parser.parse_args()
    print(f"Froze v{args.version} 50-case manifest; SHA-256 {freeze(args.source, args.output, args.repository, args.version)}")


if __name__ == "__main__":
    main()
