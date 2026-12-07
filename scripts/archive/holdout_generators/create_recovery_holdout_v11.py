"""Freeze 30 fresh wrong-page recovery tasks before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


TASKS = [
    ("Copperfield canal lock inspection", "Record the downstream water level after the gate closes."),
    ("Northstar observatory dome service", "Check that the west shutter stops at its marked limit."),
    ("Juniper valley repeater battery log", "Note the backup voltage after the charger is removed."),
    ("Cedar grove irrigation valve record", "Confirm the pressure returns to its normal range after shutdown."),
    ("Silverlake ferry ramp checklist", "Inspect the hinge pin after the ramp is raised."),
    ("Redstone quarry conveyor review", "Record the belt tracking result after the empty-run test."),
    ("Willow marsh sensor maintenance", "Compare the new reading with the reference post."),
    ("Eastbank archive cooling survey", "Write down the return-air temperature after the filter change."),
    ("Bluebell school generator check", "Log the oil pressure while the backup generator is running."),
    ("Tern island beacon service", "Verify the lamp status after the battery connection is restored."),
    ("Maple junction pump inspection", "Record the flow meter value after the second pump starts."),
    ("Stonebridge tunnel fan report", "Check the airflow reading before reopening the service door."),
    ("Larkspur clinic oxygen cabinet audit", "Record the cylinder seal number and remaining pressure."),
    ("Pinecrest greenhouse shade review", "Confirm the east bench remains shaded at midday."),
    ("Westmoor library lift log", "Enter the stop-floor result after the lift completes its test cycle."),
    ("Foxglove harbor alarm test", "Note the panel indicator after the silent test ends."),
    ("Ashdown depot brake check", "Record the pressure difference between the two gauges."),
    ("Mistral ridge weather mast survey", "Confirm the vane points freely after the clamp is released."),
    ("Saffron market freezer record", "Log the cabinet temperature after the delivery door closes."),
    ("Kestrel park lighting inspection", "Write down the pole number for each lamp that failed to turn on."),
    ("Driftwood pier anchor survey", "Check the fourth anchor after the high-water inspection."),
    ("Amberfield community kiln report", "Record the final temperature before the kiln is opened."),
    ("Cobalt works coolant sensor log", "Compare the reservoir reading with the marked operating band."),
    ("Moorhen station crossing test", "Verify the warning signal clears after the barrier is raised."),
    ("Lavender court sprinkler review", "Check that the north-zone valve closes without dripping."),
    ("Redfern museum case humidity check", "Record the humidity five minutes after the case is sealed."),
    ("Cloudberry water tower level survey", "Note the float reading after the inlet pump stops."),
    ("Ironwood workshop extractor service", "Confirm the airflow indicator returns to green after cleaning."),
    ("Seabright marina shore-power test", "Record the outlet voltage before connecting a vessel."),
    ("Goldenrod transit platform display check", "Log the platform number shown after the announcement test."),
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
            "id": f"v11-recovery-route-{index:02d}",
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
        "version": 11,
        "created": "2026-12-02",
        "policy": (
            "Frozen before model execution. Thirty fresh local tasks inject a wrong-page navigation, "
            "require a new state observation and corrective model-selected action, and verify the correct "
            "record with independent title and body checks. Targets/evidence are distinct from v10. "
            "Acceptance remains >=24/30 recovered, with zero invalid faults, repeated same-state actions, "
            "invalid model traces, and false completions."
        ),
        "cases": cases,
    }
    path = Path(__file__).resolve().parents[3] / "docs/evaluation/data/recovery-held-out-v11.json"
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {path}")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"Froze {len(cases)} recovery cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
