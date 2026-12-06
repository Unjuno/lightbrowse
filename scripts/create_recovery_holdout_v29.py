"""Freeze a disjoint 30-case wrong-page recovery set before model execution."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


RENAMES = {
    "Ravenstone": "Maple Ridge", "Windward": "Cliffside", "Blackpine": "Cedarfield",
    "Highspan": "Meadowbrook", "Willowbend": "Harborview", "Sunvale": "Kingsford",
    "Northvale": "Larkspur", "Redfern": "Millstone", "Ashgrove": "Newhaven",
    "Goldcrest": "Orchard Bay", "Mapleford": "Parkside", "Bluewater": "Quarry Hill",
    "Westmoor": "Riverbend", "Stonebridge": "Summit Point", "Pinecrest": "Timberlake",
    "Silverbrook": "Union Grove", "Fairview": "Valley Forge", "Southpoint": "Woodland",
    "Clearwater": "Yorkfield", "Skylark": "Briarcliff", "Brightwater": "Crestview",
    "Grandview": "Elmhurst", "Seabrook": "Fox Hollow", "Westfield": "Glenwood",
    "Highridge": "Hawthorne", "Brookside": "Juniper Bay", "Hilltop": "Kirkwood",
    "Grayhaven": "Longmeadow", "Pinewood": "Morningside", "Greenfield": "Northridge",
}


def revise(value):
    if isinstance(value, str):
        value = value.replace("v28", "v29").replace("V28", "V29")
        value = value.replace("28-", "29-").replace("version 28", "version 29")
        for old, new in RENAMES.items():
            value = value.replace(old, new)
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
    cases = manifest.get("cases", [])
    if len(cases) != 30 or len({case.get("id") for case in cases}) != 30:
        raise AssertionError("recovery v29 must contain 30 uniquely identified cases")
    if len({case["goal"] for case in cases}) != 30:
        raise AssertionError("recovery v29 contains duplicate goals")
    previous = json.loads(source.read_text(encoding="utf-8-sig"))
    if {case["goal"] for case in cases} & {case["goal"] for case in previous["cases"]}:
        raise AssertionError("recovery v29 goals must be disjoint from v28")
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repository, capture_output=True, text=True, check=True
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=repository, capture_output=True, text=True, check=True,
    ).stdout
    if status.strip():
        raise RuntimeError("Freeze recovery acceptance data only from a clean committed source tree")
    manifest.update(
        version=29,
        created="2026-12-05",
        source_revision=revision,
        split="fresh-held-out",
        policy=(
            "Fresh 30-case wrong-page recovery holdout v29 frozen before model execution on a clean committed source. "
            "Every case injects a wrong-link navigation, requires a fresh observation and model-selected recovery, "
            "then independently verifies destination title and page detail. Goals, labels and details are disjoint "
            "from v28. No external data is changed. Acceptance requires 24/30 recovered with zero invalid faults, "
            "same-observation repeats, invalid model traces or false completions."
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
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(f"Froze recovery v29; SHA-256 {freeze(args.source, args.output, args.repository)}")


if __name__ == "__main__":
    main()
