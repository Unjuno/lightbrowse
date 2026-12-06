"""Freeze a disjoint 30-case recovery acceptance set from the v35 source."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


NEW_SITES = [
    "Solstice Valley geothermal array", "Bluefin Bay tide station", "Redfern prairie seed bank",
    "Moonstone Ridge observatory", "Tern Island seabird survey", "Copperleaf arboretum archive",
    "Northwind glacier sensor", "Dovetail Harbor lock monitor", "Larkspur canyon trail register",
    "Golden Reed wetland station", "Starling Park bat detector", "Mistral Point wind array",
    "Juniper Basin water archive", "Cinder Cone forest plot", "Opal Creek salmon counter",
    "Snowcap Pass avalanche gauge", "Saffron Meadow soil survey", "Driftglass Reef buoy",
    "Peregrine Bluff raptor log", "Holloway Marsh bird counter", "Cypress Bend flood marker",
    "Silver Kite migration station", "Rainshadow Valley rainfall archive", "Thistle Brook stream gauge",
    "Quiet Harbor lighthouse register", "Bramble Hill orchard station", "Kestrel Downs nest survey",
    "Willowglass Fen water level log", "Tamarack Point tide archive", "Frostflower Ridge snow station",
]


def revise(value, names: dict[str, str]):
    if isinstance(value, str):
        value = value.replace("v35", "v36").replace("V35", "V36")
        value = value.replace("Recovery validation 35-", "Recovery validation 36-")
        value = value.replace("Active log validation 33-", "Recovery launcher 36-")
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
        match = re.search(r"active V35 (.+?) active log", case.get("goal", ""))
        if not match:
            raise AssertionError(f"Could not identify recovery site in {case.get('id')}")
        if match.group(1) not in old_names:
            old_names.append(match.group(1))
    if len(old_names) != 30:
        raise AssertionError("recovery source must have 30 distinct sites")
    manifest = revise(previous, dict(zip(old_names, NEW_SITES, strict=True)))
    manifest["version"] = 36
    manifest["created"] = "2026-12-06"
    manifest["split"] = "fresh-held-out"
    manifest["policy"] = (
        "Fresh 30-case wrong-page recovery holdout v36 frozen before D1 execution from a clean committed source. "
        "Every task uses a new site name and distinct task marker. Each case injects an unintended visible-link "
        "navigation, requires fresh observation and model-selected recovery, then independently verifies title and "
        "page detail. Acceptance requires 24/30 recovered with zero invalid faults, same-observation repeats, invalid "
        "model traces or false completions."
    )
    goals = [case["goal"] for case in manifest["cases"]]
    if (len(set(goals)) != 30 or len({case["id"] for case in manifest["cases"]}) != 30
            or set(goals) & {case["goal"] for case in cases}):
        raise AssertionError("recovery v36 goals must be unique and disjoint from v35")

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
            raise AssertionError(f"recovery v36 reuses goal(s) from {prior_path.name}")

    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Frozen v35 manifest")
    parser.add_argument("output", type=Path)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(f"Froze recovery v36; SHA-256 {freeze(args.source, args.output, args.repository)}")


if __name__ == "__main__":
    main()
