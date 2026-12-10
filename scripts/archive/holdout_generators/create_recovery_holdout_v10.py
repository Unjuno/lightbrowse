"""Freeze 30 new wrong-page recovery tasks before any D1 execution."""
from __future__ import annotations

import json
from pathlib import Path


TASKS = [
    ("Granite tunnel relay log", "Record the insulation reading after the backup relay changes state."),
    ("山岳観測所の雪量計点検", "電源を戻したあと表示値が基準点と一致するか記録してください。"),
    ("Orchard frost alarm review", "Compare the overnight minimum with the north-gate sensor."),
    ("港湾倉庫の防火扉記録", "閉鎖試験のあと扉番号と確認時刻を台帳に記入します。"),
    ("Desert solar inverter checklist", "Verify the isolation switch before checking the output meter."),
    ("市立工房の集じん機清掃", "清掃後に差圧計の針が緑色の範囲へ戻ったことを確認してください。"),
    ("Hilltop radio mast battery test", "Note the standby voltage after the charger is disconnected."),
    ("地下資料庫の湿度記録", "扉を閉じて十分後に湿度と測定時刻を記録します。"),
    ("Aquarium pump rotation check", "Confirm the return flow is steady before replacing the filter tray."),
    ("河川ゲートの油圧点検", "操作後の圧力値を基準表と照合してください。"),
    ("Rail signal heater inspection", "Measure the casing temperature before restoring the supply."),
    ("大学温室の遮光幕調整", "調整後に西側の葉へ直射日光が当たらないことを確認します。"),
    ("Canyon weather station service", "Photograph the wind vane after the mast is secured."),
    ("市民プールの残留塩素表", "採水時刻と測定値を当日の欄へ記録してください。"),
    ("Cold-room door seal survey", "Mark each section where the paper strip pulls free without resistance."),
    ("図書館地下の排水ポンプ記録", "作動後に警報灯が消えていることを確認し時刻を記入します。"),
    ("Wind farm nacelle inspection", "Check the service latch indicator before leaving the platform."),
    ("市営市場の冷蔵台帳", "搬入後の庫内温度と担当区画を記録してください。"),
    ("Limestone archive vent check", "Compare the duct airflow with the posted seasonal range."),
    ("運動公園の夜間照明点検", "消灯時刻と点検した支柱番号を巡回票へ記入します。"),
    ("Wetland boardwalk anchor review", "Check the third anchor after the spring-tide inspection."),
    ("地域診療所の酸素ボンベ表", "残量を読み取り交換予定日と一緒に記録してください。"),
    ("Foundry quench tank sensor check", "Wait for the level alarm to clear before logging the water temperature."),
    ("山間分校の非常発電機記録", "試運転のあと燃料計と運転時間を確認します。"),
    ("Museum gallery humidity adjustment", "Keep the reading within the conservation range after the door closes."),
    ("海辺の遊歩道案内灯点検", "点灯確認後に故障した灯具の位置を地図へ記入してください。"),
    ("Compost shed temperature survey", "Record the center probe after turning the pile once."),
    ("市役所書庫の耐震棚確認", "固定金具の番号と緩みの有無を点検記録へ記入します。"),
    ("Reservoir intake screen cleaning", "Measure the pressure difference after the screen is rinsed."),
    ("駅構内の案内放送試験", "試験放送のあと音量と対象ホームを記録してください。"),
]


def main() -> None:
    cases = []
    for i, (target, evidence) in enumerate(TASKS, 1):
        wrong = f"{target} superseded notice"
        goal = f"Open the current page for {target}, then verify its unique record text."
        routes = {
            "/start": (f"<meta charset='utf-8'><title>Service index {i}</title><h1>Service index {i}</h1>"
                       f"<a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>"),
            "/wrong": (f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1>"
                       f"<p>This notice is out of date; check the current record.</p><a href='/goal'>{target}</a>"),
            "/goal": f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><p>{evidence}</p>",
        }
        cases.append({
            "environment": "local", "id": f"v10-recovery-route-{i:02d}",
            "category": "wrong_page_recovery", "goal": goal, "start_path": "/start", "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": evidence}],
            "fault": {"kind": "wrong-link", "action": "click", "mode": "first-link", "target_path": "/wrong",
                      "target_label": f"link {wrong}"},
        })
    manifest = {
        "split": "held-out", "suite": "recovery", "version": 10, "created": "2026-12-01",
        "policy": ("Fresh recovery holdout frozen before model execution against the current production source. Thirty "
                   "new local wrong-page tasks require injected navigation to an obsolete notice, a fresh state observation, "
                   "a corrective action, and independent destination title/body evidence. The record targets and evidence "
                   "are disjoint from all earlier recovery manifests. Threshold: at least 24/30 recovered and zero invalid "
                   "faults, repeated same-state actions, invalid model traces, or false completions."),
        "cases": cases,
    }
    path = Path(__file__).resolve().parents[3] / "docs/evaluation/data/recovery-held-out-v10.json"
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {path}")
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path} ({len(cases)} cases)")


if __name__ == "__main__":
    main()
