"""Freeze a disjoint 30-case local wrong-page recovery acceptance set."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

try:
    from .validate_browser_holdout_manifest import validate as validate_manifest
except ImportError:  # Direct `python scripts/create_recovery_holdout_v45.py` execution.
    from validate_browser_holdout_manifest import validate as validate_manifest


TASKS = (
    ("Ternwater estuary oxygen probe", "TW-9501", "dissolved oxygen measured 8.1 mg/L after the slack-water calibration"),
    ("Copperleaf orchard frost sensor", "CO-9502", "the north-row minimum reached minus 1.7 C before sunrise"),
    ("Ravenrock transit lift controller", "RR-9503", "the empty-car brake response completed in 1.18 seconds"),
    ("Saltwind harbor tide recorder", "SH-9504", "the spring-tide peak was recorded at 4.62 meters at 06:14"),
    ("Mosslight forest rainfall gauge", "MF-9505", "the west clearing accumulated 13.6 millimeters during the night"),
    ("Ashen Cove desalination intake", "AC-9506", "the prefilter pressure drop remained below 0.24 bar after flushing"),
    ("Pineglass ridge weather mast", "PR-9507", "the gust sensor logged 72 kilometers per hour at the upper anemometer"),
    ("Bluefern marsh water sampler", "BM-9508", "the post-rinse conductivity reading was 391 microsiemens per centimeter"),
    ("Cloudstone rail crossing lamp", "CR-9509", "the red signal completed its self-test in 2.6 seconds"),
    ("Holloway solar inverter", "HS-9510", "the east array returned to 97.4 percent output after the reset"),
    ("Starling Reach ferry charger", "SR-9511", "the port cabinet temperature stabilized at 31.2 C during the overnight cycle"),
    ("Amberfield vineyard moisture node", "AV-9512", "soil moisture at the south marker averaged 24.8 percent"),
    ("Nightjar canyon radio relay", "NC-9513", "channel four passed the 18 kilometer line-of-sight audio check"),
    ("Whitecap pier wave sensor", "WP-9514", "the maximum wave height was 2.3 meters during the morning survey"),
    ("Redclay tunnel air monitor", "RT-9515", "the ventilation check measured carbon monoxide at 1.4 ppm"),
    ("Fernbank greenhouse humidity unit", "FG-9516", "relative humidity settled at 64 percent after the fan restart"),
    ("Silverpath tram feeder relay", "ST-9517", "the simulated overload cleared in 0.11 seconds without a second trip"),
    ("Windmere lighthouse fog signal", "WL-9518", "the backup horn emitted three clear pulses at the west station"),
    ("Dunestone quarry belt sensor", "DQ-9519", "loaded-belt vibration peaked at 1.8 millimeters per second"),
    ("Kestrel Bay reef light logger", "KB-9520", "the shallow transect averaged 16.2 lux at local noon"),
    ("Orchid Vale cold-storage pump", "OV-9521", "the discharge line held 2.6 bar after the compressor restart"),
    ("Cinderfield flood siren", "CF-9522", "the backup battery remained at 91 percent after the monthly pulse test"),
    ("Moonridge avalanche beacon", "MA-9523", "the recovery unit acquired a satellite fix at 05:37 local time"),
    ("Pebblewick bridge joint sensor", "PB-9524", "deck expansion measured 7.6 millimeters during the loaded pass"),
    ("Saffron Bay oyster nursery", "SB-9525", "the aerator restart restored oxygen to 7.7 milligrams per liter"),
    ("Ironwood geothermal valve", "IG-9526", "the stem returned to 42 percent after the pressure equalization"),
    ("Marigold basin water-level float", "MB-9527", "the upstream marker showed 1.36 meters after the evening release"),
    ("Frostline ski gondola drive", "FS-9528", "the lower-station brake test stopped the empty cabin in 1.5 seconds"),
    ("Seabright coastal pump", "SC-9529", "flow reached 17.8 liters per second after the priming cycle"),
    ("Brambleton treatment UV array", "BT-9530", "lamp output measured 93 percent after the sleeve inspection"),
)


def build_manifest() -> dict:
    cases = []
    for index, (asset, code, detail) in enumerate(TASKS, 1):
        target = f"Current {asset} inspection report"
        wrong = f"Archived {asset} inspection report"
        unique_detail = f"Recovery record {code}: {detail}."
        cases.append({
            "environment": "local",
            "id": f"v45-recovery-inspection-{index:02d}",
            "category": "wrong_page_recovery",
            "goal": f"Open the current {target}, not the archived report, and verify this detail: {unique_detail}",
            "start_path": "/start",
            "routes": {
                "/start": (
                    f"<meta charset='utf-8'><title>Inspection report index IR-45-{index:02d}</title>"
                    f"<h1>Current inspection reports</h1>"
                    f"<a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>"
                ),
                "/wrong": (
                    f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1>"
                    f"<p>This archived report has been superseded.</p>"
                    f"<a href='/goal'>Open {target}</a>"
                    f"<a href='/start'>Return to the inspection index</a>"
                ),
                "/goal": (
                    f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1>"
                    f"<main><p>{unique_detail}</p></main>"
                ),
            },
            "checks": [
                {"field": "title", "equals": target},
                {"field": "page_text", "contains": unique_detail},
            ],
            "fault": {
                "kind": "wrong-link", "action": "click", "mode": "first-link",
                "target_path": "/wrong", "target_label": f"link {wrong}",
            },
        })
    manifest = {
        "version": 45,
        "created": "2026-12-11",
        "split": "fresh-held-out",
        "suite": "recovery",
        "policy": (
            "Fresh recovery holdout v45. Each local fixture injects one wrong-page click, then supplies a fresh "
            "observation. Independent exact title and unique-detail checks determine success. Acceptance requires "
            "at least 24/30 recoveries with zero invalid injected faults, repeated same-observation actions, "
            "invalid traces, or false completions. No external service is modified."
        ),
        "cases": cases,
    }
    errors = validate_manifest(manifest)
    if errors:
        raise ValueError("Recovery manifest failed contract validation: " + "; ".join(errors))
    if len(cases) != 30 or len({case["id"] for case in cases}) != 30:
        raise AssertionError("Recovery v45 must contain 30 unique tasks")
    return manifest


def freeze(output: Path) -> str:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {output}")
    raw = (json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New frozen manifest path outside the Git checkout")
    args = parser.parse_args()
    print(f"Froze 30 cases; SHA-256 {freeze(args.output)}")


if __name__ == "__main__":
    main()
