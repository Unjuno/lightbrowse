"""Freeze 30 new wrong-page recovery cases before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

TASKS = (
    ("Amber coast foghorn service log", "Record the backup battery voltage after the horn test."),
    ("Birchfield clinic oxygen cabinet audit", "Confirm the spare regulator is on the upper shelf."),
    ("Coppergate library return chute inspection", "Verify the inner flap closes after the final collection."),
    ("Dawn valley weather balloon checklist", "Note the receiver signal after the antenna is raised."),
    ("Eastbank theater fire curtain record", "Check the indicator after the curtain completes one test cycle."),
    ("Fernhill greenhouse misting review", "Record the humidity after the north valve opens."),
    ("Glenwood ferry ramp maintenance note", "Confirm the amber sensor clears after the ramp is lowered."),
    ("Highplain archive humidity survey", "Write down the reading beside cabinet fourteen."),
    ("Ironwood school boiler restart sheet", "Verify the return pipe warms after the circulation pump starts."),
    ("Juniper bay rescue beacon test card", "Check the green light after the spare battery is connected."),
    ("Kingsbridge tunnel ventilation report", "Record the airflow after fan three reaches full speed."),
    ("Larkspur museum case alarm checklist", "Confirm the lower latch indicator is clear after closing."),
    ("Misty ridge solar inverter service log", "Note the output after the east panel reconnects."),
    ("Northpoint harbor crane inspection", "Verify the brake lamp turns green after the unloaded test."),
    ("Oakmere station clock calibration", "Check the minute hand after the reference pulse."),
    ("Pinecrest data room cooling record", "Record the outlet temperature after the vent is adjusted."),
    ("Quartz lake ranger radio check", "Confirm the handset transmits after the antenna is reseated."),
    ("Redcliff waterworks filter review", "Verify the pressure after the backflush valve closes."),
    ("Silverleaf orchard frost sensor note", "Check the alert after the probe returns outdoors."),
    ("Thornfield rail crossing signal test", "Confirm both warning lamps flash after reset."),
    ("Umberhill observatory dome inspection", "Record the status after the west shutter is secured."),
    ("Vale harbor pilot ladder checklist", "Verify the lowest rung clears the pier edge."),
    ("Westmoor community hall first aid audit", "Confirm the burn dressing is in the top compartment."),
    ("Yellowstone park trail camera report", "Note the card capacity after one sample photo."),
    ("Zephyr pass emergency phone test", "Check the call indicator after replacing the handset."),
    ("Ashford market refrigeration card", "Record the display after the door remains shut for three minutes."),
    ("Brookhaven pool pump service entry", "Verify the pressure after the rinse cycle finishes."),
    ("Clearwater bridge flood marker survey", "Note the water line after the sensor refresh."),
    ("Driftwood archive rolling shelf review", "Confirm the aisle lock engages before moving the next shelf."),
    ("Evergreen tram backup light record", "Check the east exit lamp after normal power returns."),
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
            "/start": f"<meta charset='utf-8'><title>Field records 17-{index}</title><h1>Field records</h1><a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>",
            "/wrong": f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1><p>This copy is out of date. Find the current record.</p><a href='/goal'>{target}</a>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><p>{evidence}</p>",
        }
        cases.append({
            "environment": "local", "id": f"v17-recovery-route-{index:02d}",
            "category": "wrong_page_recovery",
            "goal": PROMPTS[(index - 1) % len(PROMPTS)].format(target=target),
            "start_path": "/start", "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": evidence}],
            "fault": {"kind": "wrong-link", "action": "click", "mode": "first-link",
                      "target_path": "/wrong", "target_label": f"link {wrong}"},
        })
    manifest = {
        "split": "fresh-held-out", "suite": "recovery", "version": 17,
        "created": "2026-12-04",
        "policy": "Fresh 30-case wrong-page recovery holdout frozen before D1 evaluation. Each case injects one wrong-link navigation, requires a new observation and model-selected correction, and independently verifies a unique title and record detail. No external data is changed. Gate: at least 24/30 recovery, with zero invalid faults, repeated actions on one observation, invalid traces, or false completions.",
        "cases": cases,
    }
    validate_unique(manifest)
    return manifest


def validate_unique(manifest: dict) -> None:
    root = Path(__file__).resolve().parents[3]
    current_path = root / "docs/evaluation/data/recovery-held-out-v17.json"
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
    path = Path(__file__).resolve().parents[3] / "docs/evaluation/data/recovery-held-out-v17.json"
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {path}")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"Froze {len(manifest['cases'])} recovery cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
