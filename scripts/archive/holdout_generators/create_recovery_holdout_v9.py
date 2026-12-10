"""Freeze 30 fresh wrong-page recovery tasks before any model execution."""
from __future__ import annotations

import json
from pathlib import Path


TASKS = [
    ("Copper mine pump calibration", "Compare the discharge reading with the sealed reference gauge."),
    ("地域食堂の保冷庫記録", "扉を閉めたあと庫内温度が基準に戻ることを確認します。"),
    ("Tundra research mast reset", "Photograph the reset indicator after the wind sensor restarts."),
    ("児童図書室の返却台整理", "返却本を分類してから書架番号ごとの箱へ移します。"),
    ("Lakeshore pump-house access", "Sign the maintenance key back into the control cabinet."),
    ("市営斎場の非常灯点検", "点検後に非常口の表示灯が点灯していることを記録してください。"),
    ("Ceramic kiln exhaust balance", "Measure the draft after the damper reaches its marked position."),
    ("駅前駐輪場の巡回表", "通路に自転車が残っていないか閉場前に確認します。"),
    ("Forest canopy sensor shelter", "Replace the moisture shield without touching the optical window."),
    ("公園池の水質採取", "採取地点と採取時刻をラベルに記入してください。"),
    ("Freight terminal radio handoff", "Verify the backup channel before transferring the watch."),
    ("市民会館の舞台幕操作", "収納後に幕の下端が床へ触れていないか確認します。"),
    ("Volcanic ash sampler service", "Empty the sample cup only after recording its gross weight."),
    ("地域資料館の収蔵箱移動", "運搬先の棚番号を箱の側面に記録してください。"),
    ("Suburban water meter vault", "Clear sediment from the lid before checking the meter seal."),
    ("小学校理科室の薬品台帳", "容器番号と残量を薬品管理票に記入します。"),
    ("Arctic field tent heater test", "Check the exhaust flap before running the heater for five minutes."),
    ("海岸監視所の双眼鏡保管", "レンズを乾拭きしてから防湿ケースに戻してください。"),
    ("Rail depot wheel chock inventory", "Count the spare chocks after the locomotive is secured."),
    ("市民農園の散水栓清掃", "使用後に栓を閉じて泥をブラシで落とします。"),
    ("Basalt quarry fence inspection", "Record each loose post before tightening the wire clips."),
    ("児童館の玩具消毒表", "消毒した時刻と担当者を記録してください。"),
    ("Deep well pressure switch", "Compare the cut-in value with the commissioning sheet."),
    ("地域音楽室の譜面台収納", "高さを下げてから番号順にラックへ並べます。"),
    ("Marshland footbridge load sign", "Replace the faded plate before the seasonal opening."),
    ("市営運動場の石灰庫", "湿気を避けて袋を棚の上段へ保管します。"),
    ("Planetarium projector coolant", "Read the return-line temperature after the fan stabilizes."),
    ("図書館の閲覧席予約札", "利用終了後に札を番号順の箱へ戻してください。"),
    ("Coastal rescue beacon charge", "Test the indicator after connecting the maintenance charger."),
    ("山間集落の除雪機整備", "整備記録に交換したベルトの型番を記入します。"),
]


def main() -> None:
    cases = []
    for i, (target, evidence) in enumerate(TASKS, 1):
        wrong = f"{target} superseded notice"
        goal = f"Open the current page for {target}, then verify its unique record text."
        routes = {
            "/start": (f"<meta charset='utf-8'><title>Operations desk {i}</title><h1>Operations desk {i}</h1>"
                       f"<a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>"),
            "/wrong": (f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1>"
                       f"<p>This superseded notice is no longer current.</p><a href='/goal'>{target}</a>"),
            "/goal": f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><p>{evidence}</p>",
        }
        cases.append({
            "environment": "local", "id": f"v9-recovery-route-{i:02d}",
            "category": "wrong_page_recovery", "goal": goal, "start_path": "/start", "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": evidence}],
            "fault": {"kind": "wrong-link", "action": "click", "mode": "first-link", "target_path": "/wrong",
                      "target_label": f"link {wrong}"},
        })
    manifest = {
        "split": "held-out", "suite": "recovery", "version": 9, "created": "2026-12-01",
        "policy": ("Fresh recovery holdout frozen before model execution against the current production source. Thirty "
                   "new local wrong-page tasks require an injected wrong link, fresh state observation, corrective action, "
                   "and independent destination title/body evidence. Target names and record sentences are disjoint from "
                   "prior recovery manifests. Threshold: at least 24/30 recovered and zero invalid faults, repeated same-state "
                   "actions, invalid model traces, or false completions."),
        "cases": cases,
    }
    path = Path(__file__).resolve().parents[3] / "docs/evaluation/data/recovery-held-out-v9.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path} ({len(cases)} cases)")


if __name__ == "__main__":
    main()
