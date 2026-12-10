"""Freeze a new disjoint wrong-page recovery suite before D1 execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "docs/evaluation/data/recovery-held-out-v22.json"
UNITS = (
    "Amber Creek flood gauge", "Birchfield orchard cooler", "Copper Ridge radio mast",
    "Dovetail airport baggage belt", "Eastbank clinic vaccine cabinet", "Fernhill theater curtain motor",
    "Gull Point lighthouse foghorn", "Highland library archive lift", "Ironwood campus boiler",
    "Jasper Lake water turbine", "Kestrel farm grain dryer", "Linden Park pool pump",
    "Moorland rescue beacon", "Northgate museum humidity case", "Oakview bridge sensor",
    "Pebble Beach harbor crane", "Quartz Valley solar inverter", "Redwood station relay",
    "Silverton greenhouse valve", "Thistle Downs fire panel", "Umber Bay ferry ramp",
    "Violet Hill tunnel fan", "Westhaven school generator", "Yellowstone trail camera",
    "Zephyr Point weather mast", "Acorn Street bakery freezer", "Brookside rail crossing",
    "Canyon Road water filter", "Driftwood marina battery", "Evergreen hospital oxygen alarm",
)
DETAILS = (
    "Log pressure code FC-882 after the first morning reading.",
    "Record cooler temperature 2.9 after the compressor test.",
    "Confirm backup channel 154.725 after the noon call.",
    "Check belt sensor B-27 after clearing the orange case.",
    "Verify refrigerator lot QX-581 remains at 4 degrees.",
    "Record motor limit 8 after the stage inspection.",
    "Confirm foghorn test sequence 3 after sunset.",
    "Note lift status L-16 after the archive transfer.",
    "Measure boiler return temperature 61 after restart.",
    "Log turbine reading 44 after the east valve check.",
    "Record dryer humidity 12 after the second cycle.",
    "Verify pump pressure 37 after the backwash.",
    "Check beacon identifier RB-309 after the weekly drill.",
    "Record humidity value 48 after the display reset.",
    "Confirm sensor joint 5 is steady after the test cart.",
    "Log crane brake code HC-620 after unloading crate 19.",
    "Record inverter output 231 after the shade check.",
    "Verify relay cabinet D-08 after the signal sweep.",
    "Confirm valve 11 is closed after the irrigation cycle.",
    "Record panel inspection mark FP-773 after the drill.",
    "Check ramp sensor 4 before the afternoon departure.",
    "Note fan airflow 56 after the west-side restart.",
    "Confirm generator fuel level 68 after the load run.",
    "Record camera storage 73 after one sample capture.",
    "Log wind direction at 09:40 after calibration.",
    "Verify freezer temperature minus 18 after door seal repair.",
    "Confirm crossing signal delay 14 after the morning train.",
    "Record filter flow 29 after replacing cartridge 6.",
    "Check battery rack slot E-12 after the radio test.",
    "Note oxygen alarm reading 95 after cylinder inspection.",
)


def build_manifest() -> dict:
    cases = []
    for index, (unit, detail) in enumerate(zip(UNITS, DETAILS, strict=True), 1):
        target = f"V22 {unit} current record"
        detail = f"Inspection cycle 22-{index:02d}: {detail}"
        wrong = f"{target} archived duplicate"
        routes = {
            "/start": f"<meta charset='utf-8'><title>Operations index 22-{index:02d}</title><h1>Current records</h1><a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>",
            "/wrong": f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1><p>This archived duplicate is obsolete.</p><a href='/goal'>{target}</a>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><main><p>{detail}</p></main>",
        }
        cases.append({
            "environment": "local",
            "id": f"v22-recovery-route-{index:02d}",
            "category": "wrong_page_recovery",
            "goal": f"Open the current {target}, not its archived duplicate, and verify this detail: {detail}",
            "start_path": "/start",
            "routes": routes,
            "checks": [
                {"field": "title", "equals": target},
                {"field": "page_text", "contains": detail},
            ],
            "fault": {
                "kind": "wrong-link", "action": "click", "mode": "first-link",
                "target_path": "/wrong", "target_label": f"link {wrong}",
            },
        })
    manifest = {
        "split": "fresh-held-out",
        "suite": "recovery",
        "version": 22,
        "created": "2026-12-04",
        "policy": (
            "Fresh recovery holdout v22 frozen before D1 execution on the current source. "
            "Thirty new fixtures inject one wrong-link navigation, require a fresh observation and model-selected recovery, "
            "and independently verify destination title and detail. No external data changes. Gate: at least 24/30 recovered, "
            "with zero invalid faults, identical same-observation repeats, invalid traces, or false completions."
        ),
        "cases": cases,
    }
    prior = set()
    for path in (ROOT / "docs/evaluation/data").glob("recovery-held-out-v*.json"):
        if "-results" in path.stem:
            continue
        try:
            rows = json.loads(path.read_text(encoding="utf-8")).get("cases", [])
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(rows, list):
            continue
        prior.update((row.get("goal"), row.get("routes", {}).get("/goal")) for row in rows if isinstance(row, dict))
    current = [(case["goal"], case["routes"]["/goal"]) for case in cases]
    if len(cases) != 30 or len(set(current)) != 30 or any(item in prior for item in current):
        raise AssertionError("Recovery v22 overlaps prior tasks or is incomplete")
    return manifest


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze 30 cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
