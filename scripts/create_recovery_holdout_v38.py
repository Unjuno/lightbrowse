"""Freeze a globally distinct 30-case recovery acceptance set from v38."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


NEW_SITES = [
    'Aster Vale cloud gauge', 'Copper Lantern harbor ledger', 'Woolgrass Fen bird count',
    'Granite Bell quarry sensor', 'Dusk Orchard moth archive', 'Longspur Peak snow stake',
    'Cedar Lantern creek register', 'Blueglass Dune wind station', 'Ternstone Reef nesting log',
    'Foxglove Mesa rain monitor', 'Silver Kettle bog survey', 'Sparrow Gate migration board',
    'Driftwood Knoll tide record', 'Juniper Lantern soil archive', 'Frostflower Ridge ice log',
    'Mosslight Basin frog count', 'Copper Pine trail counter', 'Westwind Shoal buoy record',
    'Bracken Vale stream gauge', 'Saffron Hill bat archive', 'Moonstone Crossing pollen log',
    'Rainlily Meadow water register', 'Hearthstone Pass avalanche gauge', 'Cloudveil Bay shell survey',
    'Thistle Crown canopy monitor', 'Oriole Marsh reed archive', 'White Ash Ridge fire log',
    'Starling Point current gauge', 'Winterberry Hollow frost register', 'Cobalt Brook mineral survey',
]

def revise(value, names: dict[str, str]):
    if isinstance(value, str):
        value = value.replace("v37", "v38").replace("V37", "V38")
        value = value.replace("Recovery validation 37-", "Recovery validation 38-")
        value = value.replace("Recovery launcher 37-", "Recovery launcher 38-")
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
        match = re.search(r"active V37 (.+?) active log", case.get("goal", ""))
        if not match:
            raise AssertionError(f"Could not identify recovery site in {case.get('id')}")
        if match.group(1) not in old_names:
            old_names.append(match.group(1))
    if len(old_names) != 30:
        raise AssertionError("recovery source must have 30 distinct sites")
    manifest = revise(previous, dict(zip(old_names, NEW_SITES, strict=True)))
    manifest["version"] = 38
    manifest["created"] = "2026-12-06"
    manifest["split"] = "fresh-held-out"
    manifest["policy"] = (
        "Fresh 30-case wrong-page recovery holdout v38 frozen before D1 execution from clean committed source. "
        "Every task uses a new site name and unique version marker. Each case injects an unintended visible-link "
        "navigation, requires a fresh observation and model-selected recovery, then independently verifies title and "
        "page detail. Acceptance is at least 24/30 recovered with no false completions."
    )
    goals = [case["goal"] for case in manifest["cases"]]
    if (len(set(goals)) != 30 or len({case["id"] for case in manifest["cases"]}) != 30
            or set(goals) & {case["goal"] for case in cases}):
        raise AssertionError("recovery v38 goals must be unique and disjoint from v37")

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
            raise AssertionError(f"recovery v38 reuses goal(s) from {prior_path.name}")

    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Frozen v37 manifest")
    parser.add_argument("output", type=Path)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(f"Froze recovery v38; SHA-256 {freeze(args.source, args.output, args.repository)}")


if __name__ == "__main__":
    main()
