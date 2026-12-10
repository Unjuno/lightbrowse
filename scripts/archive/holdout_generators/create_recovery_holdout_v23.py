"""Freeze a disjoint 30-case wrong-page recovery suite before D1 execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/recovery-held-out-v22.json"
OUTPUT = ROOT / "docs/evaluation/data/recovery-held-out-v23.json"
UNITS = (
    "Alder Point tram crossing", "Beacon Hill water sampler", "Cedar Grove kiln controller",
    "Dunlin Bay rescue radio", "Elm Street tunnel pump", "Foxglove Hill weather station",
    "Granite Pass cable car", "Harborview clinic cold room", "Ivory Lake spillway gate",
    "Juniper Ridge solar tracker", "Kingsway depot brake bench", "Lantern Cove tide sensor",
    "Maple Run grain elevator", "Nightingale ward air monitor", "Orchard Lane traffic loop",
    "Pinecrest observatory dome", "Quarry Road dust meter", "Riverbend ferry winch",
    "Stonebridge fire pump", "Timberline ski lift", "Union Square signal cabinet",
    "Valley Forge boiler feed", "Willow Creek hatchery oxygenator", "Xenia Park irrigation valve",
    "Yorkfield archive dehumidifier", "Zinnia Court elevator relay", "Ashford rail platform sensor",
    "Bluewater desalination filter", "Clearview hospital generator", "Drakeshead harbor beacon",
)
DETAILS = (
    "Log vibration score 17 after the late-shift test.",
    "Record sample acidity 7.3 after the north-bank rinse.",
    "Set controller batch CP-411 after the second firing.",
    "Confirm repeater channel 162.4 after the harbor call.",
    "Note pump pressure 26 before the evening cycle.",
    "Record gust maximum 42 after the mast reset.",
    "Verify cabin brake check 6 before the first departure.",
    "Keep medicine tray temperature at 3.8 after the defrost.",
    "Confirm gate position 2 after the upstream reading.",
    "Log tracker offset minus 4 after dawn calibration.",
    "Record bench serial KB-905 after the load test.",
    "Check tide channel 5 before the morning bulletin.",
    "Note grain moisture 13.6 after bin transfer.",
    "Record room CO2 level 684 after filter replacement.",
    "Confirm loop detector delay 11 after the roadworks.",
    "Verify dome encoder position 278 after alignment.",
    "Record particle count 209 after the dry sweep.",
    "Check winch stop code FW-72 before unloading.",
    "Log water output 54 after priming the west line.",
    "Set chair lift wind cutoff 19 before opening.",
    "Record cabinet fuse rating 32 after the relay test.",
    "Confirm feed temperature 64 after the restart.",
    "Log dissolved oxygen 8.1 after the aerator test.",
    "Set valve cycle count 14 after the east-bed flush.",
    "Record archive humidity 46 after the door seal check.",
    "Verify relay contact 3 after replacing the control board.",
    "Note platform edge gap 78 after the inspection train.",
    "Record filter salinity 35 after the brine rinse.",
    "Confirm generator output 123 after transfer switch test.",
    "Log beacon pulse length 1.7 after fog testing.",
)


def replace_cycle(value):
    if isinstance(value, str):
        return value.replace("v22-", "v23-").replace("V22", "V23").replace("22-", "23-").replace("cycle 22", "cycle 23")
    if isinstance(value, list):
        return [replace_cycle(item) for item in value]
    if isinstance(value, dict):
        return {key: replace_cycle(item) for key, item in value.items()}
    return value


def build_manifest() -> dict:
    manifest = replace_cycle(json.loads(BASE.read_text(encoding="utf-8")))
    for index, (case, unit, detail) in enumerate(zip(manifest["cases"], UNITS, DETAILS, strict=True), 1):
        target = f"V23 {unit} current record"
        wrong = f"{target} superseded archive"
        detail = f"Audit cycle 23-{index:02d}: {detail}"
        case.update(
            goal=f"Open the current {target}, not the superseded archive, and verify this detail: {detail}",
            start_path="/start",
            routes={
                "/start": (
                    f"<meta charset='utf-8'><title>Current records audit 23-{index:02d}</title>"
                    f"<h1>Current records</h1><a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>"
                ),
                "/wrong": (
                    f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1>"
                    f"<p>This superseded archive is obsolete.</p><a href='/goal'>{target}</a>"
                ),
                "/goal": (
                    f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1>"
                    f"<main><p>{detail}</p></main>"
                ),
            },
            checks=[{"field": "title", "equals": target}, {"field": "page_text", "contains": detail}],
            fault={
                "kind": "wrong-link", "action": "click", "mode": "first-link",
                "target_path": "/wrong", "target_label": f"link {wrong}",
            },
        )
    manifest.update(
        version=23,
        created="2026-12-05",
        policy=(
            "Fresh wrong-page recovery holdout v23 frozen before D1 execution on source efae527. "
            "Thirty independently checked fixture tasks inject one wrong-link navigation and require a fresh observation "
            "plus a D1-selected recovery; title and detail must match the intended record. No external data is changed. "
            "Gate: at least 24/30 recovered, with zero invalid faults, identical same-observation repeats, invalid traces, "
            "or false completions."
        ),
    )
    previous = set()
    for path in (ROOT / "docs/evaluation/data").glob("recovery-held-out-v*.json"):
        if "-results" in path.stem:
            continue
        try:
            rows = json.loads(path.read_text(encoding="utf-8")).get("cases", [])
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(rows, list):
            previous.update(
                (row.get("goal"), row.get("routes", {}).get("/goal"))
                for row in rows if isinstance(row, dict)
            )
    cases = manifest.get("cases", [])
    current = [
        (case.get("goal"), case.get("routes", {}).get("/goal"))
        for case in cases if isinstance(case, dict)
    ]
    if len(cases) != 30 or len(set(current)) != 30 or any(item in previous for item in current):
        raise AssertionError("Recovery v23 overlaps prior tasks or is incomplete")
    return manifest


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze 30 cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
