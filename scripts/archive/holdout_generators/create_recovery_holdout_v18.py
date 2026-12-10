"""Freeze 30 new wrong-page recovery cases before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

TASKS = (
    ("Bayside clinic oxygen delivery register", "Record the cylinder seal number after the transfer."),
    ("Clover field irrigation valve review", "Confirm the east valve is closed after the pressure check."),
    ("Dovetail archive map drawer audit", "Verify the blue index card remains in drawer nine."),
    ("Elmstone school auditorium sound check", "Note the left speaker level after the microphone test."),
    ("Foxglove harbor lifebuoy inspection", "Confirm the ring is attached to the orange line."),
    ("Greystone museum skylight checklist", "Check that the north panel is latched after closing."),
    ("Holloway station parcel locker report", "Record the open compartment number after the test delivery."),
    ("Ivory coast weather radar service log", "Verify the display refreshes after the backup circuit starts."),
    ("Jasper valley bus depot wash-bay record", "Confirm the drain is clear after the second rinse."),
    ("Kingswood library study-room reset", "Check the desk lamp is switched off before relocking."),
    ("Longmere solar field inverter check", "Record the amber status after the grid reconnects."),
    ("Millstone theater balcony exit review", "Verify the aisle light works after the breaker test."),
    ("Norwood water tower ladder survey", "Confirm the safety cage is secured above the landing."),
    ("Oriole park ranger shelter log", "Note the radio channel after the morning battery swap."),
    ("Portwell ferry engine-room checklist", "Check the coolant mark after the idle run."),
    ("Quarry road tunnel sensor report", "Record the green reading after the ventilation test."),
    ("Rosebank greenhouse seed-tray note", "Confirm tray four is beneath the west grow light."),
    ("Sable point coastguard door check", "Verify the lower bolt catches when the door closes."),
    ("Timberline clinic vaccine cooler audit", "Record the temperature after the backup alarm clears."),
    ("Upland observatory mount service card", "Check the axis indicator after the tracking test."),
    ("Violet meadow rail platform sweep", "Confirm the yellow tactile strip is clear beside gate two."),
    ("Windward community kitchen freezer log", "Note the display after the door seal is pressed."),
    ("Xeric garden pump intake review", "Verify the mesh is clear after the flush cycle."),
    ("Yarrow district archive key audit", "Confirm key number 27 is on the lower hook."),
    ("Zenith ridge emergency light survey", "Record the west stair lamp after normal power returns."),
    ("Alder creek bridge joint inspection", "Check the expansion gap after the service cart passes."),
    ("Bracken hill weather mast bearing note", "Confirm the vane turns freely after the lock is released."),
    ("Cinder bay aquarium filter check", "Record the flow indicator after the replacement cartridge is fitted."),
    ("Dunlin marsh boardwalk survey", "Verify the third handrail post is stable after tightening."),
    ("Estuary pilot station chart update", "Check the tide marker beside the southern window."),
    ("Frostline orchard alarm test record", "Confirm the red alert clears when the sensor is warmed."),
)
PROMPTS = (
    "Open the current entry titled {target}, then verify its record detail.",
    "Find the latest {target} page and confirm the displayed note.",
    "Navigate to the current {target} record; check its unique detail.",
    "Show the up-to-date {target} entry and verify the record text.",
    "Locate the current {target} page, then confirm its condition.",
)


def build_manifest() -> dict:
    cases = []
    for index, (target, evidence) in enumerate(TASKS, 1):
        wrong = f"{target} superseded copy"
        routes = {
            "/start": f"<meta charset='utf-8'><title>Station index 18-{index}</title><h1>Station index</h1><a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>",
            "/wrong": f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1><p>This copy is out of date. Find the current record.</p><a href='/goal'>{target}</a>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><p>{evidence}</p>",
        }
        cases.append({
            "environment": "local", "id": f"v18-recovery-route-{index:02d}",
            "category": "wrong_page_recovery",
            "goal": PROMPTS[(index - 1) % len(PROMPTS)].format(target=target),
            "start_path": "/start", "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": evidence}],
            "fault": {"kind": "wrong-link", "action": "click", "mode": "first-link",
                      "target_path": "/wrong", "target_label": f"link {wrong}"},
        })
    manifest = {
        "split": "fresh-held-out", "suite": "recovery", "version": 18,
        "created": "2026-12-04",
        "policy": "Fresh 30-case wrong-page recovery holdout frozen before D1 evaluation. Each case injects one wrong-link navigation, requires a new observation and model-selected correction, and independently verifies a unique title and record detail. No external data is changed. Gate: at least 24/30 recovery, with zero invalid faults, repeated actions on one observation, invalid traces, or false completions.",
        "cases": cases,
    }
    validate_unique(manifest)
    return manifest


def validate_unique(manifest: dict) -> None:
    root = Path(__file__).resolve().parents[3]
    current_path = root / "docs/evaluation/data/recovery-held-out-v18.json"
    seen = set()
    for path in (root / "docs/evaluation/data").glob("recovery-held-out-v*.json"):
        if path.resolve() == current_path.resolve():
            continue
        try:
            prior = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        prior_cases = prior.get("cases", [])
        if not isinstance(prior_cases, list):
            continue
        for case in prior_cases:
            seen.add((case.get("goal"), case.get("routes", {}).get("/goal")))
    current = set()
    for case in manifest["cases"]:
        key = (case["goal"], case["routes"]["/goal"])
        if key in current or key in seen:
            raise AssertionError(f"Repeated recovery case: {case['id']}")
        current.add(key)


def main() -> None:
    manifest = build_manifest()
    path = Path(__file__).resolve().parents[3] / "docs/evaluation/data/recovery-held-out-v18.json"
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {path}")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"Froze {len(manifest['cases'])} recovery cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
