"""Freeze 30 fresh wrong-page recovery tasks before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

TASKS = [
    ("Maple waterworks chlorine check card", "Enter the residual reading after the third rinse cycle."),
    ("North gallery emergency-light inspection", "Verify the west exit lamp stays lit after the test switch is released."),
    ("Riverbend greenhouse irrigation log", "Record the valve pressure after the eastern line is flushed."),
    ("Pine harbor crane brake checklist", "Confirm the brake indicator returns to green after the unloaded test."),
    ("Crescent museum humidity monitor review", "Note the reading once the display settles after restart."),
    ("East ridge weather station battery record", "Check the backup level after the wind sensor reconnects."),
    ("Willow clinic vaccine refrigerator log", "Record the cabinet temperature after the door has remained closed for five minutes."),
    ("Old town bridge expansion-joint report", "Inspect the northern joint after the inspection cart crosses."),
    ("South field irrigation pump service note", "Measure the outlet flow after the bypass valve is closed."),
    ("Harborview library archive shelf survey", "Verify the new humidity label appears beside shelf C."),
    ("Cedar valley emergency radio maintenance", "Confirm the spare handset transmits after the antenna is reseated."),
    ("West pier navigation-light checklist", "Check that the red lamp flashes after the breaker is restored."),
    ("Lakeshore school boiler restart record", "Write down the pressure after the circulation pump runs."),
    ("Stonefield water tank float test", "Compare the display with the marked level after the valve closes."),
    ("Meadow park solar charger inspection", "Record the output after the panel has been in daylight for ten minutes."),
    ("Elm museum loading-door maintenance", "Confirm the latch catches after the lower hinge is tightened."),
    ("Granite pass tunnel fan test", "Check the airflow reading after fan number two starts."),
    ("Riverside transit gate sensor check", "Verify the indicator clears after the safety beam is wiped."),
    ("Bluebird wildlife camera service report", "Note the battery level after the infrared mode test."),
    ("Ash grove cold-room seal inspection", "Check the lower seal after the compressor cycles off."),
    ("Hillcrest data-room cooling review", "Record the return-air temperature after the louver adjustment."),
    ("South quay ferry fuel sample card", "Compare the sample after the vessel completes its second crossing."),
    ("Cobalt hills wind turbine alignment note", "Check the yaw position after the nacelle turns east."),
    ("Brookside pool filtration checklist", "Record the pressure after the backwash finishes."),
    ("North gate pedestrian signal report", "Confirm the walk indicator appears after the timer is reset."),
    ("Marshland research freezer alarm log", "Record the temperature after the alarm is acknowledged."),
    ("Rosewood archive key inspection", "Verify the replacement key turns after the cylinder is lubricated."),
    ("Cliffside desalination screen review", "Confirm the intake is clear after the final rinse."),
    ("Market square streetlamp battery check", "Note the charge after the lamp stays on for three minutes."),
    ("Green valley rail-cart brake test", "Record the stop distance after the third empty run."),
]
PROMPTS = (
    "Open the current record titled {target} and verify its unique detail.",
    "Find the up-to-date {target} entry, then confirm the record text.",
    "Go to the latest {target} record and check its unique note.",
    "Navigate to the current {target} page and verify the displayed detail.",
    "Locate the current {target} record; confirm its record text before finishing.",
)


def main() -> None:
    cases=[]
    for index,(target,evidence) in enumerate(TASKS,1):
        wrong=f"{target} archived copy"
        routes={
            "/start":f"<meta charset='utf-8'><title>Operations directory 15-{index}</title><h1>Operations directory</h1><a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>",
            "/wrong":f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1><p>This is an archived copy. Locate the current record.</p><a href='/goal'>{target}</a>",
            "/goal":f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><p>{evidence}</p>",
        }
        cases.append({"environment":"local","id":f"v15-recovery-route-{index:02d}",
            "category":"wrong_page_recovery","goal":PROMPTS[(index-1)%len(PROMPTS)].format(target=target),
            "start_path":"/start","routes":routes,
            "checks":[{"field":"title","equals":target},{"field":"page_text","contains":evidence}],
            "fault":{"kind":"wrong-link","action":"click","mode":"first-link","target_path":"/wrong","target_label":f"link {wrong}"}})
    manifest={"split":"fresh-held-out","suite":"recovery","version":15,"created":"2026-12-04",
      "policy":"Fresh 30-case recovery holdout frozen before model execution. Each task injects a wrong-page link, requires a fresh observation and a model-selected corrective action, then independently verifies unique destination title and page detail. No task submits or mutates external data. Gate: at least 24/30 recovery, with zero invalid faults, repeated same-state actions, invalid traces, or false completions.","cases":cases}
    path=Path(__file__).resolve().parents[3]/"docs/evaluation/data/recovery-held-out-v15.json"
    if path.exists(): raise FileExistsError(f"Refusing to overwrite frozen manifest: {path}")
    raw=(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"Froze {len(cases)} recovery cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")

if __name__=="__main__": main()
