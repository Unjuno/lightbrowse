"""Freeze 30 disjoint wrong-page recovery tasks before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "docs/evaluation/data/recovery-held-out-v21.json"
UNITS = (
    "Alpine clinic vaccine refrigerator", "Beacon Hill trail radio", "Cedar Grove kiln vent",
    "Delta Point harbor winch", "Elm Street school boiler", "Foxglove farm irrigation",
    "Granite Pass avalanche beacon", "Harborview museum case light", "Ivory Lake water sampler",
    "Juniper Ridge weather station", "Kingsmill theater fly rail", "Larkspur airport deicer",
    "Maple Run bridge joint", "Northridge library book lift", "Orchard Lane greenhouse pump",
    "Pinecrest station signal relay", "Quarry Bend conveyor guard", "Rosewood clinic oxygen monitor",
    "Summit Park pool filter", "Timberline radio repeater", "Union Square archive scanner",
    "Valley Forge tunnel fan", "Willowbank ferry ramp", "Xenia field solar tracker",
    "Yorktown depot fire panel", "Zenith Point lighthouse lens", "Ashbrook campus gate",
    "Bluewater reservoir intake", "Clearfield bakery cold room", "Driftway rescue boat battery",
)
DETAILS = (
    "Confirm vial lot JN-731 is held at 4 degrees before opening.",
    "Record channel 162.475 after the evening check.",
    "Verify exhaust gate 6 remains open during firing.",
    "Log the brake pressure after unloading pallet 28.",
    "Check circuit B-19 after the morning restart.",
    "Record valve position 3 after the north row flush.",
    "Note beacon test code AP-508 after the snowfall.",
    "Confirm the display lamp is green on backup power.",
    "Log sample batch 204 after the east dock rinse.",
    "Record wind direction at 07:25 after calibration.",
    "Check lock pin 12 before raising the scenery.",
    "Confirm tank pressure is 41 after the second pass.",
    "Measure joint vibration after truck 63 crosses.",
    "Verify lift stop 2 is clear before closing.",
    "Record greenhouse line flow 17 after dawn watering.",
    "Check relay cabinet C-14 after the signal test.",
    "Confirm guard latch 8 is secure after belt service.",
    "Note monitor reading 96 after cylinder replacement.",
    "Log filter pressure 23 after backwash cycle 4.",
    "Record repeater battery at 12.8 volts after transmission.",
    "Check scan tray 5 after the map inventory.",
    "Verify airflow reaches 52 after the west fan restart.",
    "Confirm ramp sensor 7 reads closed before departure.",
    "Log tracker position 18 after solar noon alignment.",
    "Record panel code FP-402 after the drill.",
    "Check lens heater status after the fog clears.",
    "Verify the north gate timer is set to 06:15.",
    "Record inlet flow 33 after the mesh inspection.",
    "Confirm cooler temperature is 3.7 after compressor reset.",
    "Note battery rack slot D-09 after the radio test.",
)


def build_manifest() -> dict:
    cases = []
    for index, (unit, detail) in enumerate(zip(UNITS, DETAILS, strict=True), 1):
        target = f"V21 {unit} current record"
        detail = f"Maintenance round 21-{index:02d}: {detail}"
        wrong = f"{target} superseded copy"
        routes = {
            "/start": f"<meta charset='utf-8'><title>Service directory 21-{index:02d}</title><h1>Current service directory</h1><a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>",
            "/wrong": f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1><p>This superseded record is not current.</p><a href='/goal'>{target}</a>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><main><p>{detail}</p></main>",
        }
        cases.append({
            "environment": "local",
            "id": f"v21-recovery-route-{index:02d}",
            "category": "wrong_page_recovery",
            "goal": f"Open the current {target}, not its superseded copy, and verify this detail: {detail}",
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
        "version": 21,
        "created": "2026-12-04",
        "policy": (
            "Fresh 30-case recovery holdout frozen before D1 execution. Every case injects one wrong-link navigation, "
            "requires a fresh observation and model-selected recovery, and independently verifies the destination title and detail. "
            "No external data changes. Gate: at least 24/30 recovered, with zero invalid faults, same-observation repeats, "
            "invalid traces, or false completions."
        ),
        "cases": cases,
    }

    previous = set()
    for path in (ROOT / "docs/evaluation/data").glob("recovery-held-out-v*.json"):
        if path == OUTPUT:
            continue
        try:
            rows = json.loads(path.read_text(encoding="utf-8")).get("cases", [])
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(rows, list):
            previous.update((row.get("goal"), row.get("routes", {}).get("/goal"))
                            for row in rows if isinstance(row, dict))
    current = [(case["goal"], case["routes"]["/goal"]) for case in cases]
    if len(cases) != 30 or len(set(current)) != 30 or any(item in previous for item in current):
        raise AssertionError("Recovery v21 overlaps a previous manifest or is incomplete")
    return manifest


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze 30 cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
