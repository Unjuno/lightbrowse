"""Freeze 30 fresh wrong-page recovery cases before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

TASKS = (
    ("Summit clinic oxygen-cylinder inspection", "Record the gauge reading after the spare cylinder is connected."),
    ("Pine library returns-desk closing note", "Confirm the book-drop hatch is locked after the final pickup."),
    ("Harbor lighthouse backup-beacon service", "Verify the amber indicator after switching to the reserve supply."),
    ("Civic auditorium stage-door checklist", "Check that the north stage door latches after the matinee."),
    ("Maple observatory telescope-cover record", "Note whether the cover is secured before the evening session."),
    ("Coastal rescue station radio-battery log", "Write down the charge after the handset completes its test call."),
    ("Juniper school science-lab ventilation check", "Confirm the extraction fan starts when the wall switch is used."),
    ("Granite ferry pier ramp-sensor report", "Record the status light after the ramp is raised once."),
    ("Cedar market refrigeration temperature card", "Check the display after the door has been closed for four minutes."),
    ("Blue lake ranger cabin generator note", "Record the output after the portable generator reaches idle."),
    ("Old mill archive humidity inspection", "Verify the reading beside the west storage cabinet."),
    ("Silver creek footbridge flood-marker survey", "Note the water line after the river-level sensor refreshes."),
    ("Meadow theater projector-lamp replacement", "Confirm the lamp counter resets after the test image appears."),
    ("North valley weather mast wind-vane report", "Record the direction after the mast finishes rotating."),
    ("Rose harbor visitor-center key register", "Confirm key number 18 is returned to the labeled hook."),
    ("Stone garden pump-house intake screen review", "Check that no leaves remain after the rinse cycle."),
    ("West ridge tram emergency-phone test", "Verify the call light turns green after the handset is replaced."),
    ("Lake district museum case-lighting inspection", "Check the lower display after the dimmer is moved to half."),
    ("Elm road railway-crossing signal record", "Confirm both red lamps flash after the test button is released."),
    ("South meadow seed-bank freezer temperature log", "Write down the temperature after the backup alarm clears."),
    ("Crescent harbor pilot-ladder maintenance card", "Verify the lowest rung is clear of the dock edge."),
    ("Aspen park trail-camera memory check", "Note the remaining capacity after one sample image is captured."),
    ("Copper hill water-treatment filter review", "Record the pressure after the backflush valve is closed."),
    ("Orchid community-center first-aid cabinet check", "Confirm the burn dressing is present in the upper tray."),
    ("Rivergate parking-garage exhaust fan report", "Check the airflow indicator after the third fan starts."),
    ("Birch point coastal sensor enclosure survey", "Verify the cable gland is tight after the lid is closed."),
    ("Willow station platform-clock adjustment note", "Confirm the minute hand aligns with the reference signal."),
    ("Redstone tunnel emergency-light test card", "Record the east exit lamp after normal power is restored."),
    ("Frost valley orchard frost-alarm inspection", "Check the alert status after the probe is returned outside."),
    ("Seaport archive rolling-shelf safety checklist", "Verify the aisle lock engages before moving the next shelf."),
)
PROMPTS = (
    "Open the current entry titled {target}, then check its unique detail.",
    "Find the latest {target} record and verify the displayed note.",
    "Navigate to the current {target} page; confirm the specific record text.",
    "Locate the up-to-date {target} entry and check its unique detail.",
    "Show the current {target} record and verify the noted condition.",
)


def build_manifest() -> dict:
    cases = []
    for index, (target, evidence) in enumerate(TASKS, 1):
        wrong = f"{target} archived record"
        routes = {
            "/start": f"<meta charset='utf-8'><title>Service index 16-{index}</title><h1>Service index</h1><a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>",
            "/wrong": f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1><p>This record is superseded. Locate the current entry.</p><a href='/goal'>{target}</a>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><p>{evidence}</p>",
        }
        cases.append({
            "environment": "local", "id": f"v16-recovery-route-{index:02d}",
            "category": "wrong_page_recovery",
            "goal": PROMPTS[(index - 1) % len(PROMPTS)].format(target=target),
            "start_path": "/start", "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": evidence}],
            "fault": {"kind": "wrong-link", "action": "click", "mode": "first-link",
                      "target_path": "/wrong", "target_label": f"link {wrong}"},
        })
    manifest = {
        "split": "fresh-held-out", "suite": "recovery", "version": 16,
        "created": "2026-12-04",
        "policy": "Fresh 30-case wrong-page recovery holdout frozen before D1 evaluation. Each case injects a wrong-link navigation, requires a fresh observation and model-selected correction, and independently verifies a disjoint target title and record detail. No public site is modified. Gate: at least 24/30 recovery, with zero invalid faults, repeated actions on the same observation, invalid traces, or false completions.",
        "cases": cases,
    }
    validate_unique(manifest)
    return manifest


def validate_unique(manifest: dict) -> None:
    root = Path(__file__).resolve().parents[3]
    seen = set()
    current_path = root / "docs/evaluation/data/recovery-held-out-v16.json"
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
    root = Path(__file__).resolve().parents[3]
    path = root / "docs/evaluation/data/recovery-held-out-v16.json"
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {path}")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"Froze {len(manifest['cases'])} recovery cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
