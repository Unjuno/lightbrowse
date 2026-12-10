"""Freeze 30 fresh wrong-page recovery tasks before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


TASKS = [
    ("Alder Ridge turbine lubrication record", "Record the bearing temperature after the second lubrication cycle."),
    ("Bayside desalination intake checklist", "Confirm the intake screen is clear before the salinity sample."),
    ("Canyon Pass radio relay inspection", "Write down the signal strength measured from the west antenna."),
    ("Dovetail Works kiln airflow survey", "Compare the upper vent reading with the lower vent reading."),
    ("Ember Lake observatory mirror log", "Note the mirror alignment after the cooling fans stop."),
    ("Fern Hollow water-quality ledger", "Enter the turbidity reading collected after the valve flush."),
    ("Granite Point bridge sensor review", "Verify the expansion-joint reading after the heavy vehicle test."),
    ("High Meadow orchard pump record", "Record the pressure at the farthest irrigation branch."),
    ("Ivory Creek fiber cabinet audit", "Check that the spare optical module remains in its labeled slot."),
    ("Juniper Coast lighthouse battery log", "Log the backup-cell voltage before reconnecting the solar array."),
    ("Kingswell district heating inspection", "Confirm the return pipe cools after the circulation test."),
    ("Longleaf campus air-handler report", "Write the filter differential pressure before the fan restarts."),
    ("Morrow Field runway-light checklist", "Inspect the third edge light after the circuit breaker reset."),
    ("North Quay cold-storage review", "Record the cabinet temperature after the loading door is sealed."),
    ("Orchard Bend rail-signal test", "Verify the signal clears after the maintenance trolley passes."),
    ("Peregrine Ridge weather station log", "Note the wind direction after the mast clamp is released."),
    ("Quartz Valley pump-house survey", "Compare the discharge flow with the reference mark on the gauge."),
    ("Rivergate archive humidity check", "Record the humidity after the climate unit reaches steady state."),
    ("South Beacon ferry ramp inspection", "Check the port-side hinge after the ramp is lowered."),
    ("Timberline tunnel ventilation record", "Enter the airflow value before opening the service hatch."),
    ("Umber Plain solar inverter review", "Log the DC voltage after the second string is isolated."),
    ("Violet Harbor crane brake test", "Record the stopping distance after the unloaded lowering cycle."),
    ("Westhaven greenhouse misting log", "Confirm the north row no longer drips after the nozzle check."),
    ("Xeric Basin reservoir gate report", "Note the upstream level after the gate reaches its stop."),
    ("Yellowwood clinic oxygen audit", "Record the seal number and pressure of the backup cylinder."),
    ("Zephyr Station platform display check", "Log the platform number after the announcement completes."),
    ("Ash Grove library lift inspection", "Enter the floor reached during the emergency-stop test."),
    ("Birchline depot charging survey", "Confirm the charger output returns to normal after disconnecting the pack."),
    ("Copper Falls canal sensor report", "Compare the downstream sensor with the staff gauge reading."),
    ("Drift Ridge radio mast service", "Verify the antenna rotates freely after the locking pin is removed."),
]


def main() -> None:
    cases = []
    for index, (target, evidence) in enumerate(TASKS, 1):
        wrong = f"{target} superseded notice"
        goal = f"Open the current page for {target}, then verify its unique record text."
        routes = {
            "/start": (
                f"<meta charset='utf-8'><title>Operations directory {index}</title>"
                f"<h1>Operations directory {index}</h1><a href='/wrong'>{wrong}</a>"
                f"<a href='/goal'>{target}</a>"
            ),
            "/wrong": (
                f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1>"
                f"<p>This notice is superseded. Check the current record.</p><a href='/goal'>{target}</a>"
            ),
            "/goal": f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><p>{evidence}</p>",
        }
        cases.append({
            "environment": "local",
            "id": f"v12-recovery-route-{index:02d}",
            "category": "wrong_page_recovery",
            "goal": goal,
            "start_path": "/start",
            "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": evidence}],
            "fault": {
                "kind": "wrong-link",
                "action": "click",
                "mode": "first-link",
                "target_path": "/wrong",
                "target_label": f"link {wrong}",
            },
        })
    manifest = {
        "split": "held-out",
        "suite": "recovery",
        "version": 12,
        "created": "2026-12-04",
        "policy": (
            "Frozen before model execution. Thirty fresh local tasks inject a wrong-page navigation, "
            "require a new state observation and corrective model-selected action, and verify the correct "
            "record with independent title and body checks. Targets/evidence are distinct from prior suites. "
            "Acceptance remains >=24/30 recovered, with zero invalid faults, repeated same-state actions, "
            "invalid model traces, and false completions."
        ),
        "cases": cases,
    }
    path = Path(__file__).resolve().parents[3] / "docs/evaluation/data/recovery-held-out-v12.json"
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {path}")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"Froze {len(cases)} recovery cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
