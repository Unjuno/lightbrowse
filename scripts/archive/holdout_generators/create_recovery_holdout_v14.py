"""Freeze 30 fresh wrong-page recovery tasks before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

TASKS = [
    ("Ashford canal lock maintenance sheet", "Record the gate motor temperature after the second opening cycle."),
    ("Birchwood school boiler pressure check", "Write down the pressure after the heating system runs for ten minutes."),
    ("Cloudbank radio mast inspection card", "Confirm the lightning cable is secured below the west bracket."),
    ("Dovetail clinic supply-room inventory", "Count the unopened sterile packs on the second shelf."),
    ("Elm Street traffic signal service log", "Check the pedestrian signal after replacing the timer module."),
    ("Frostline ferry engine oil sample report", "Compare the sample color after the first return crossing."),
    ("Granite Hill library return-slot repair note", "Verify the latch closes smoothly after the spring adjustment."),
    ("Holloway apartment fire-door inspection", "Measure the gap at the lobby-side hinge after closing."),
    ("Ivory Coast research lab freezer temperature log", "Record the temperature after the alarm test is reset."),
    ("Jasper Point water-treatment chlorine sample card", "Enter the reading taken after the second flush cycle."),
    ("Kingsway station escalator safety checklist", "Confirm the comb plate is clear before reopening the entrance."),
    ("Lakeside orchard cold-storage door checklist", "Check the seal along the lower edge after the fan starts."),
    ("Meadowbrook solar streetlight battery review", "Note the charge level after the light stays on for five minutes."),
    ("Northbridge public pool filter maintenance note", "Record the pressure after the backwash cycle finishes."),
    ("Oak Valley rail depot brake test result", "Write the stopping distance after the third empty-cart run."),
    ("Pinecrest community center roof-drain inspection", "Check the downspout flow after clearing the leaf guard."),
    ("Queensway data-center cooling loop log", "Enter the return-line temperature after the valve is reopened."),
    ("Rivermouth bus depot charger diagnostics", "Record the output voltage after reconnecting the spare cable."),
    ("Stonebridge museum loading-bay access record", "Confirm the side door relocks after the crate is moved inside."),
    ("Timberline wildlife camera battery service note", "Note the battery percentage after the night-vision test."),
    ("Union Square subway ventilation inspection", "Check airflow at the south platform after the grille is cleaned."),
    ("Violet Bay desalination intake screen check", "Verify no debris remains after the second rinse."),
    ("Westhaven archive cabinet lock maintenance", "Check that the replacement key turns without resistance."),
    ("Xylo Park pedestrian bridge vibration log", "Record the sensor value after two maintenance-cart passes."),
    ("Yellowstone visitor-center water heater inspection", "Confirm the outlet temperature stabilizes after the valve is adjusted."),
    ("Zinnia Hill wind-turbine yaw motor checklist", "Check the alignment after the nacelle completes a half turn."),
    ("Amber Creek marina dock-light service report", "Confirm the third lamp illuminates after replacing the sealed fuse."),
    ("Bayside community clinic generator transfer test", "Check the backup circuit after the mains switch is opened."),
    ("Cobalt Ridge water-tank float sensor calibration", "Compare the sensor display with the marked tank level."),
    ("Daleview university lab air-quality sample", "Record the particle reading after the extractor runs."),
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
        wrong=f"{target} superseded notice"
        routes={
            "/start":f"<meta charset='utf-8'><title>Operations directory 14-{index}</title><h1>Operations directory</h1><a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>",
            "/wrong":f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1><p>This notice is superseded. Check the current record.</p><a href='/goal'>{target}</a>",
            "/goal":f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><p>{evidence}</p>",
        }
        cases.append({"environment":"local","id":f"v14-recovery-route-{index:02d}",
            "category":"wrong_page_recovery","goal":PROMPTS[(index-1)%len(PROMPTS)].format(target=target),
            "start_path":"/start","routes":routes,
            "checks":[{"field":"title","equals":target},{"field":"page_text","contains":evidence}],
            "fault":{"kind":"wrong-link","action":"click","mode":"first-link","target_path":"/wrong","target_label":f"link {wrong}"}})
    manifest={"split":"fresh-held-out","suite":"recovery","version":14,"created":"2026-12-04",
      "policy":"Fresh 30-case recovery holdout frozen before model execution. Each task injects a wrong-page link, requires a fresh observation and a model-selected corrective action, then independently verifies unique destination title and page detail. No task submits or mutates external data. Gate: at least 24/30 recovery, with zero invalid faults, repeated same-state actions, invalid traces, or false completions.","cases":cases}
    path=Path(__file__).resolve().parents[3]/"docs/evaluation/data/recovery-held-out-v14.json"
    if path.exists(): raise FileExistsError(f"Refusing to overwrite frozen manifest: {path}")
    raw=(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"Froze {len(cases)} recovery cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")

if __name__=="__main__": main()
