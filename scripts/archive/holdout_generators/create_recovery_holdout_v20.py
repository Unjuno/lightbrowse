"""Freeze 30 disjoint wrong-page recovery cases before model execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "docs/evaluation/data/recovery-held-out-v20.json"
UNITS = (
    "Aster ridge pump control", "Birch harbor cargo seal", "Copperfield greenhouse vent",
    "Dawnline station signal cabinet", "Eaglebrook clinic oxygen cart", "Fernhill archive map case",
    "Glasswater ferry life ring", "Highmeadow school alarm panel", "Ironwood observatory lens",
    "Juniper valley radio mast", "Kestrel bay tide sensor", "Lakeside museum exit lamp",
    "Moonstone orchard irrigation gate", "Northwind depot battery rack", "Oakpass tunnel air meter",
    "Pebbleton library key cabinet", "Quartz creek bridge sensor", "Redfern theater curtain motor",
    "Silverpine ranger beacon", "Thistledown lab pressure valve", "Umberfield airport baggage scale",
    "Vantage point weather vane", "Westhaven kitchen freezer", "Yellowstone park water meter",
    "Zephyr coast rescue ladder", "Amberglow solar inverter", "Bluehaven campus entry lock",
    "Clearwater reservoir flow gauge", "Driftwood pier safety chain", "Evergreen clinic cold-storage alarm",
)
DETAILS = (
    "Log the relief pressure after the third pump cycle.", "Record seal code HB-9417 after unloading.",
    "Confirm the upper vent is latched before sunrise.", "Check signal channel 14 after the cabinet reset.",
    "Note the cylinder reading after the cart is returned.", "Verify sheet C is stored behind the blue divider.",
    "Confirm the orange ring is fixed to the aft rail.", "Record panel test result after the evening drill.",
    "Check the focus marker after the lens is cleaned.", "Write down frequency 162.55 after the radio test.",
    "Log the east sensor reading at 06:40.", "Confirm the emergency lamp turns green on backup power.",
    "Record valve position after the north line flush.", "Check rack slot B-12 after the battery count.",
    "Note airflow value 38 after the fan restart.", "Verify key 44 is returned to hook seven.",
    "Record joint vibration after the maintenance cart passes.", "Confirm motor stop indicator is lit after lowering.",
    "Log beacon battery voltage after the morning test.", "Check valve tag PV-208 after the pressure release.",
    "Record scale zero after bag number 16 is weighed.", "Note the vane direction after the rain clears.",
    "Verify freezer setting is minus 19 after closing.", "Record meter reading 0872 after the west tap check.",
    "Confirm rung 5 is secure after the ladder inspection.", "Log inverter status 3B after grid reconnection.",
    "Check lock indicator after the side entrance test.", "Record outlet flow 24 after the filter change.",
    "Verify the lower chain is fastened before public access.", "Note cooler temperature 4.1 after the alarm reset.",
)


def build_manifest() -> dict:
    cases = []
    for index, (unit, detail) in enumerate(zip(UNITS, DETAILS, strict=True), 1):
        target = f"V20 {unit} service record"
        detail = f"Release drill 20-{index:02d}: {detail}"
        wrong = f"{target} archived copy"
        routes = {
            "/start": f"<meta charset='utf-8'><title>Operations map 19-{index:02d}</title><h1>Operations map</h1><a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>",
            "/wrong": f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1><p>This archived copy was replaced. Open the current service record.</p><a href='/goal'>{target}</a>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><main><p>{detail}</p></main>",
        }
        cases.append({
            "environment": "local", "id": f"v20-recovery-route-{index:02d}",
            "category": "wrong_page_recovery",
            "goal": f"Open the active {target} rather than an archived copy, then confirm this record detail: {detail}",
            "start_path": "/start", "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": detail}],
            "fault": {"kind": "wrong-link", "action": "click", "mode": "first-link",
                      "target_path": "/wrong", "target_label": f"link {wrong}"},
        })
    manifest = {
        "split": "fresh-held-out", "suite": "recovery", "version": 20,
        "created": "2026-12-04",
        "policy": "Fresh 30-case wrong-page recovery holdout frozen before D1 execution. Cases use new goals and disjoint fixture labels/details, inject one wrong-link navigation, require a fresh observation and model-selected correction, and independently verify the destination title and detail. No external data is changed. Gate: at least 24/30 recovery and zero invalid faults, identical repeats on the same observation, invalid traces, or false completions.",
        "cases": cases,
    }
    prior = set()
    for path in (ROOT / "docs/evaluation/data").glob("recovery-held-out-v*.json"):
        if path == OUTPUT:
            continue
        try:
            rows = json.loads(path.read_text(encoding="utf-8")).get("cases", [])
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(rows, list):
            prior.update((row.get("goal"), row.get("routes", {}).get("/goal"))
                         for row in rows if isinstance(row, dict))
    current = [(case["goal"], case["routes"]["/goal"]) for case in cases]
    if len(cases) != 30 or len(set(current)) != 30 or any(item in prior for item in current):
        raise AssertionError("Recovery v20 overlaps a previous manifest or is incomplete")
    return manifest


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze 30 cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
