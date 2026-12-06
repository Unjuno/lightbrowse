"""Freeze a globally distinct 30-case wrong-page recovery acceptance set."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


RENAMES = {
    "Ashford": "Briarwood", "Bayside": "Canyon Lake", "Cedar Grove": "Driftwood",
    "Dunwich": "Evergreen", "Eastfield": "Frostburg", "Fairview": "Golden Valley",
    "Grafton": "Hickory Ridge", "Highland Park": "Inverness", "Ivydale": "Jasper Creek",
    "Juniper Heights": "Kettle Falls", "Kingsbridge": "Lakeside", "Lakewood": "Misty Harbor",
    "Merriton": "Northfield", "Norwood": "Oakhurst", "Oak Harbor": "Pebble Beach",
    "Pinecrest": "Quail Run", "Queenswood": "Rosemont", "Riverside": "Stonebrook",
    "Silverton": "Twin Pines", "Thornbury": "Upper Valley", "Upton": "Vista Point",
    "Vernon Hills": "Willow Creek", "Westport": "Xenia", "Yorktown": "Yellowwood",
    "Zephyr Bay": "Alder Point", "Alderbrook": "Bluewater", "Bracken Hill": "Copper Ridge",
    "Creston": "Deerfield", "Dover Point": "Eagle Harbor", "Elmwood": "Fern Hollow",
}


def revise(value):
    if isinstance(value, str):
        value = value.replace("v31", "v32").replace("V31", "V32")
        value = value.replace("31-", "32-").replace("version 31", "version 32")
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
    previous = json.loads(source.read_text(encoding="utf-8-sig"))
    manifest = revise(previous)
    cases = manifest.get("cases", [])
    if len(cases) != 30 or len({case.get("id") for case in cases}) != 30:
        raise AssertionError("recovery v32 must contain 30 uniquely identified cases")
    goals = {case["goal"] for case in cases}
    old_goals = {case["goal"] for case in previous["cases"]}
    if len(goals) != 30 or goals & old_goals:
        raise AssertionError("recovery v32 goals must be unique and disjoint from v31")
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
        version=32,
        created="2026-12-05",
        source_revision=revision,
        split="fresh-held-out",
        policy=(
            "Fresh 30-case wrong-page recovery holdout v32 frozen before model execution on a clean committed source. "
            "Every case injects an unintended visible-link navigation, requires a fresh observation and model-selected "
            "recovery, then independently verifies destination title and page detail. All task versions, locations, "
            "and details differ from v31. No external data is changed. Acceptance requires 24/30 recovered with zero "
            "invalid faults, same-observation repeats, invalid model traces or false completions."
        ),
    )
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Frozen v31 manifest")
    parser.add_argument("output", type=Path)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(f"Froze recovery v32; SHA-256 {freeze(args.source, args.output, args.repository)}")


if __name__ == "__main__":
    main()
