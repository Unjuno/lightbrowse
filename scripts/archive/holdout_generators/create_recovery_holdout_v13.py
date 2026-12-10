"""Freeze 30 fresh wrong-page recovery tasks before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

TASKS = [
    ("Arbor Point turbine bearing log", "Record the vibration after the third bearing rotation."),
    ("Bracken Bay tide-gauge calibration", "Compare the morning reading with the reference mark."),
    ("Cedar Ridge relay cabinet checklist", "Verify the spare fuse is in the upper compartment."),
    ("Dunlin Marsh water-level survey", "Note the east-bank gauge value after the rain stops."),
    ("Eastfield museum climate report", "Record the humidity before opening the storage room."),
    ("Foxglove station solar inverter test", "Check the output after reconnecting the second string."),
    ("Gannet Point harbor-light service log", "Confirm the backup lamp illuminates during the battery test."),
    ("Hawthorn orchard irrigation record", "Write down the pressure at the northern valve."),
    ("Ironwood tunnel fan inspection", "Compare airflow before and after the filter change."),
    ("Juniper Vale weather mast audit", "Check the anemometer reading after tightening the mount."),
    ("Kestrel Creek archive temperature sheet", "Record the cabinet value after the door is sealed."),
    ("Larchwood ferry-ramp hinge review", "Inspect the starboard hinge after the second lowering cycle."),
    ("Mica Falls pump station checklist", "Verify the intake screen is clear before restarting the pump."),
    ("Narrowgate greenhouse misting survey", "Confirm the west row is dry after the nozzle adjustment."),
    ("Oriole Park observatory mirror record", "Note the alignment after the cooling fans stop."),
    ("Pinehaven rail-crossing signal test", "Confirm the warning light resets after the trolley passes."),
    ("Quarry Road lift safety inspection", "Record the floor reached during the emergency-stop test."),
    ("Redcliff desalination filter ledger", "Write down the pressure difference after the flush."),
    ("Silverleaf campus air-handler review", "Check the filter reading before the fan restarts."),
    ("Thistle Moor reservoir gate report", "Record the upstream level when the gate reaches its stop."),
    ("Umber Coast radio antenna survey", "Verify the signal strength from the western mast."),
    ("Valley Forge cold-room door audit", "Confirm the latch holds after the loading cycle."),
    ("Willowbend clinic oxygen-cylinder check", "Note the seal code and pressure on the spare cylinder."),
    ("Xanthic Point lighthouse lens note", "Inspect the drive belt before the rotation test."),
    ("Yarrowfield depot charger review", "Confirm the output returns to normal after disconnecting the pack."),
    ("Zephyr Lake bridge sensor reading", "Compare the expansion-joint value with the baseline."),
    ("Amberline library lift service card", "Record the landing reached during the stop test."),
    ("Bluehaven runway edge-light checklist", "Inspect the third lamp after resetting the breaker."),
    ("Copperwood canal-level gauge report", "Compare the downstream sensor with the staff gauge."),
    ("Driftwood solar-array inspection", "Check the backup-cell voltage before reconnecting the array."),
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
            "/start":f"<meta charset='utf-8'><title>Operations directory 13-{index}</title><h1>Operations directory</h1><a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>",
            "/wrong":f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1><p>This notice is superseded. Check the current record.</p><a href='/goal'>{target}</a>",
            "/goal":f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><p>{evidence}</p>",
        }
        cases.append({"environment":"local","id":f"v13-recovery-route-{index:02d}",
            "category":"wrong_page_recovery","goal":PROMPTS[(index-1)%len(PROMPTS)].format(target=target),
            "start_path":"/start","routes":routes,
            "checks":[{"field":"title","equals":target},{"field":"page_text","contains":evidence}],
            "fault":{"kind":"wrong-link","action":"click","mode":"first-link","target_path":"/wrong","target_label":f"link {wrong}"}})
    manifest={"split":"fresh-held-out","suite":"recovery","version":13,"created":"2026-12-04",
      "policy":"Fresh 30-case recovery holdout frozen before model execution. Each task injects a wrong-page link, requires a fresh observation and a model-selected corrective action, then independently verifies unique destination title and page detail. No task submits or mutates external data. Gate: at least 24/30 recovery, with zero invalid faults, repeated same-state actions, invalid traces, or false completions.","cases":cases}
    path=Path(__file__).resolve().parents[3]/"docs/evaluation/data/recovery-held-out-v13.json"
    if path.exists(): raise FileExistsError(f"Refusing to overwrite frozen manifest: {path}")
    raw=(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"Froze {len(cases)} recovery cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")

if __name__=="__main__": main()
