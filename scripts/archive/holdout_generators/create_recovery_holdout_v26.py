"""Freeze a fresh 30-case wrong-page recovery suite before D1 execution."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

UNITS = (
    "Amberfield orchard pump", "Bayside lighthouse relay", "Copperwood kiln sensor",
    "Dovetail bridge counter", "Eastbank river gauge", "Fernhill greenhouse vent",
    "Glenhaven clinic freezer", "Highmoor rail switch", "Ironwood mill monitor",
    "Jade Harbor crane brake", "Keystone school boiler", "Lakeshore ferry battery",
    "Moorland wind vane", "Northgate archive alarm", "Oakridge tunnel fan",
    "Pebble Creek dam meter", "Queensway signal lamp", "Redcliff weather mast",
    "Silverleaf water filter", "Ternpoint runway beacon", "Umber Valley solar inverter",
    "Violet Park lift motor", "Westhaven fish tank oxygen", "Yellowstone depot sensor",
    "Zephyr Ridge cable tensioner", "Alderbrook hospital chiller", "Brackenfield grain scale",
    "Cobalt Pier tide recorder", "Driftwood forest repeater", "Evergreen transit pump",
)
DETAILS = (
    "Record bearing temperature 68.2 after the midnight inspection.",
    "Confirm lantern backup voltage 13.4 before the coastal patrol.",
    "Log kiln chamber offset minus 2.6 after the glaze cycle.",
    "Note vehicle count 184 after the morning bridge sweep.",
    "Set river threshold 4.7 before the downstream alert test.",
    "Record vent position 62 after the humid afternoon check.",
    "Verify freezer alarm at minus 18.5 after the compressor reset.",
    "Log switch travel time 1.42 after the track inspection.",
    "Confirm spindle vibration 0.38 before the evening shift.",
    "Record hoist brake code JH-638 after the empty-load test.",
    "Set boiler return temperature 51 after the valve service.",
    "Note battery reserve 76 after the second charging session.",
    "Log vane bearing count 945 after the west-gust calibration.",
    "Confirm archive humidity 43 after the door-seal replacement.",
    "Record fan current 8.6 before the ventilation test.",
    "Set spillway vibration limit 0.24 after the sensor alignment.",
    "Note lamp circuit resistance 5.1 after the cabinet repair.",
    "Record mast gust peak 47 after the storm reset.",
    "Confirm filter pressure drop 12.8 after the backwash cycle.",
    "Log beacon flash interval 2.3 before the runway survey.",
    "Record inverter efficiency 97.1 after sunrise calibration.",
    "Set lift overspeed threshold 1.18 before passenger service.",
    "Note tank oxygen reading 8.4 after the aerator restart.",
    "Confirm depot sensor offset 0.7 after the platform test.",
    "Record cable tension 312 after the anchor inspection.",
    "Set chiller outlet temperature 6.2 after the coolant flush.",
    "Log scale drift 0.03 after the loading-bay reset.",
    "Confirm tide recorder phase 14 after the harbor check.",
    "Record repeater packet loss 0.6 after the ridge survey.",
    "Set pump discharge pressure 3.9 before the transit morning run.",
)


def build(source: Path) -> dict:
    manifest = json.loads(source.read_text(encoding="utf-8-sig"))
    cases = manifest.get("cases", [])
    if len(cases) != 30:
        raise AssertionError("base recovery manifest must contain exactly 30 tasks")
    for index, (case, unit, detail) in enumerate(zip(cases, UNITS, DETAILS, strict=True), 1):
        target = f"V26 {unit} active log"
        wrong = f"{target} retired copy"
        detail = f"Recovery validation 26-{index:02d}: {detail}"
        case.update(
            id=f"v26-recovery-route-{index:02d}",
            goal=f"Open the active {target}, not the retired copy, and verify this detail: {detail}",
            start_path="/start",
            routes={
                "/start": (
                    f"<meta charset='utf-8'><title>Active log validation 26-{index:02d}</title>"
                    f"<h1>Active logs</h1><a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>"
                ),
                "/wrong": (
                    f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1>"
                    f"<p>This retired copy is out of date.</p><a href='/goal'>{target}</a>"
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
        version=26,
        created="2026-12-05",
        split="fresh-held-out",
        policy=(
            "Fresh wrong-page recovery holdout v26 frozen before D1 execution against the revised loop. "
            "Thirty unique fixture tasks inject one wrong-link navigation and require D1 to recover from a fresh observation. "
            "The intended page title and unique detail are independently checked; no external data is changed. "
            "Acceptance threshold: at least 24/30 recovered, with zero invalid faults, same-observation repeats, "
            "invalid traces, or false completions."
        ),
    )
    goals = [case.get("goal") for case in cases]
    if len({case["id"] for case in cases}) != 30 or len(set(goals)) != 30:
        raise AssertionError("recovery v26 contains duplicate IDs or goals")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {args.output}")
    raw = (json.dumps(build(args.source), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(raw)
    print(f"Froze 30 cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
