"""Freeze a fresh set of wrong-page recovery cases v28 before D1 execution."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


RENAMES = {
    "Amberfield": "Ravenstone",
    "Bayside": "Windward",
    "Copperwood": "Blackpine",
    "Dovetail": "Highspan",
    "Eastbank": "Willowbend",
    "Fernhill": "Sunvale",
    "Glenhaven": "Northvale",
    "Highmoor": "Redfern",
    "Ironwood": "Ashgrove",
    "Jade Harbor": "Goldcrest",
    "Keystone": "Mapleford",
    "Lakeshore": "Bluewater",
    "Moorland": "Westmoor",
    "Northgate": "Stonebridge",
    "Oakridge": "Pinecrest",
    "Pebble Creek": "Silverbrook",
    "Queensway": "Fairview",
    "Redcliff": "Southpoint",
    "Silverleaf": "Clearwater",
    "Ternpoint": "Skylark",
    "Umber Valley": "Brightwater",
    "Violet Park": "Grandview",
    "Westhaven": "Seabrook",
    "Yellowstone": "Westfield",
    "Zephyr Ridge": "Highridge",
    "Alderbrook": "Brookside",
    "Brackenfield": "Hilltop",
    "Cobalt Pier": "Grayhaven",
    "Driftwood": "Pinewood",
    "Evergreen": "Greenfield",
}


def revise(value):
    if isinstance(value, str):
        value = value.replace("v27", "v28").replace("V27", "V28")
        value = value.replace("27-", "28-").replace("version 27", "version 28")
        for old, new in RENAMES.items():
            value = value.replace(old, new)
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
    cases = manifest.get("cases", [])
    if len(cases) != 30 or len({case.get("id") for case in cases}) != 30:
        raise AssertionError("recovery v28 must contain 30 uniquely identified cases")
    goals = [case.get("goal", "") for case in cases]
    destinations = [case.get("checks", [{}])[0].get("equals", "") for case in cases]
    if len(set(goals)) != 30 or len(set(destinations)) != 30:
        raise AssertionError("recovery v28 contains duplicate goals or destination titles")
    manifest.update(
        version=28,
        created="2026-12-05",
        split="fresh-held-out",
        policy=(
            "Fresh 30-case wrong-page recovery holdout v28 frozen before D1 execution against committed source. "
            "Each case injects a wrong-link navigation, requires a fresh observation and a model-selected recovery, "
            "then independently verifies a disjoint destination title and page detail. No external data is changed. "
            "Acceptance requires at least 24/30 recovered and zero invalid faults, repeated no-progress actions, "
            "invalid traces, or false completions."
        ),
    )
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(f"Froze 30 recovery cases; SHA-256 {freeze(args.source, args.output)}")


if __name__ == "__main__":
    main()
