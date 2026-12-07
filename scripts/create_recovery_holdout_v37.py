"""Freeze a globally distinct 30-case recovery acceptance set from v36."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


NEW_SITES = [
    "Ember Lake meteorology station", "Mallow Creek trout survey", "Juniper Crown owl archive",
    "Red Quartz mine ventilation log", "Blue Heron estuary sensor", "Sundial Mesa solar register",
    "Windlass Harbor buoy archive", "Cloudberry Ridge forest plot", "Foxglove Plain soil station",
    "Pumice Point volcano gauge", "Moonwell Park bat register", "Whitecap Inlet current monitor",
    "Ironwood Pass snow archive", "Lumen Field pollinator survey", "Osprey Reach nesting record",
    "Marigold Flats water level gauge", "Foxfire Hill night-sky archive", "Sandbar Cove turtle log",
    "Boreal Crossing lichen survey", "Plover Bay shorebird register", "Ashen Vale fire-weather station",
    "Windward Knoll rain archive", "Orchid Basin stream counter", "Mica Ridge ice sensor",
    "Wren Hollow migration log", "Dunelight Marsh reed survey", "Coral Bell Harbor tide station",
    "Snowberry Pass avalanche archive", "Sapphire Brook water-quality log", "Mothwing Grove canopy study",
]


def revise(value, names: dict[str, str]):
    if isinstance(value, str):
        value = value.replace("v36", "v37").replace("V36", "V37")
        value = value.replace("Recovery validation 36-", "Recovery validation 37-")
        value = value.replace("Recovery launcher 36-", "Recovery launcher 37-")
        for old, new in names.items():
            value = value.replace(old, new)
        return value
    if isinstance(value, list):
        return [revise(item, names) for item in value]
    if isinstance(value, dict):
        return {key: revise(item, names) for key, item in value.items()}
    return value


def freeze(source: Path, output: Path, repository: Path) -> str:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {output}")
    previous = json.loads(source.read_text(encoding="utf-8-sig"))
    cases = previous.get("cases", [])
    if len(cases) != 30 or len({case.get("id") for case in cases}) != 30:
        raise AssertionError("recovery source must contain 30 uniquely identified cases")
    old_names = []
    for case in cases:
        match = re.search(r"active V36 (.+?) active log", case.get("goal", ""))
        if not match:
            raise AssertionError(f"Could not identify recovery site in {case.get('id')}")
        if match.group(1) not in old_names:
            old_names.append(match.group(1))
    if len(old_names) != 30:
        raise AssertionError("recovery source must have 30 distinct sites")
    manifest = revise(previous, dict(zip(old_names, NEW_SITES, strict=True)))
    manifest["version"] = 37
    manifest["created"] = "2026-12-06"
    manifest["split"] = "fresh-held-out"
    manifest["policy"] = (
        "Fresh 30-case wrong-page recovery holdout v37 frozen before D1 execution from clean committed source. "
        "Every task uses a new site name and unique version marker. Each case injects an unintended visible-link "
        "navigation, requires a fresh observation and model-selected recovery, then independently verifies title and "
        "page detail. Acceptance is at least 24/30 recovered with no false completions."
    )
    goals = [case["goal"] for case in manifest["cases"]]
    if (len(set(goals)) != 30 or len({case["id"] for case in manifest["cases"]}) != 30
            or set(goals) & {case["goal"] for case in cases}):
        raise AssertionError("recovery v37 goals must be unique and disjoint from v36")

    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repository, capture_output=True, text=True, check=True
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=repository, capture_output=True, text=True, check=True,
    ).stdout
    if status.strip():
        raise RuntimeError("Freeze recovery acceptance data only from a clean committed source tree")
    manifest["source_revision"] = revision

    prior_paths = set(source.parent.glob("recovery-held-out-v*.json"))
    prior_paths.update((repository / "docs/evaluation").glob("recovery-held-out-v*.json"))
    for prior_path in prior_paths:
        if prior_path.resolve() in {source.resolve(), output.resolve()} or prior_path.name.endswith("-results.json"):
            continue
        prior = json.loads(prior_path.read_text(encoding="utf-8-sig"))
        overlap = set(goals) & {case.get("goal", "") for case in prior.get("cases", [])}
        if overlap:
            raise AssertionError(f"recovery v37 reuses goal(s) from {prior_path.name}")

    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Frozen v36 manifest")
    parser.add_argument("output", type=Path)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(f"Froze recovery v37; SHA-256 {freeze(args.source, args.output, args.repository)}")


if __name__ == "__main__":
    main()
