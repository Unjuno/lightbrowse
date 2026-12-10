"""Freeze 30 new wrong-page recovery cases without running the model."""
from __future__ import annotations

import json
from pathlib import Path


TASKS = [
    ("Tidal gauge relay checklist", "Test the backup signal before recording the morning water level."),
    ("木工室の集じん機点検", "作業開始前にフィルターと排気ホースを確認します。"),
    ("Alpine tram cable inspection", "Log the clamp temperature before the first passenger trip."),
    ("商店街の防犯灯交換", "交換後に点灯時刻と照射方向を記録してください。"),
    ("Wetland bird camera setup", "Point the weather shield away from the prevailing wind."),
    ("児童館の備蓄水管理", "箱の封印と保管期限を月初めに点検します。"),
    ("Foundry ventilation startup", "Open the upper damper before activating the casting exhaust."),
    ("市立体育館の床補修", "乾燥後にラインテープの浮きを確認してください。"),
    ("Remote lighthouse fog signal", "Record the battery voltage before testing the horn."),
    ("古道具資料の梱包手順", "緩衝材を入れ、箱の外側に取扱注意と記します。"),
    ("Community radio antenna tuning", "Measure the standing-wave ratio after tightening the connector."),
    ("駅構内の忘れ物保管", "受け取った時刻と特徴を台帳へ記入します。"),
    ("Glacier station snow sensor", "Brush loose ice from the north-facing sensor plate."),
    ("市民農園の堆肥置場", "投入後はふたを閉じ、温度計の値を記録します。"),
    ("Aquarium quarantine pump", "Check the return flow before moving the new fish."),
    ("公民館の音響機材返却", "マイクとケーブルを番号順にケースへ戻してください。"),
    ("Railway tunnel lamp survey", "Mark each failed fixture before the maintenance crew enters."),
    ("海辺の遊歩道清掃", "回収した漂着物の袋数を入口の記録板に記入します。"),
    ("Canyon weather mast grounding", "Inspect the bonding strap after the seasonal storm."),
    ("小学校の花壇用具整理", "使い終わったじょうろを水切り棚に並べます。"),
    ("Historic mill waterwheel log", "Note the gate opening before measuring the wheel speed."),
    ("地域診療所の発電機試運転", "燃料残量と始動時の電圧を記録してください。"),
    ("City archive humidity cabinet", "Compare the display with the calibrated reference meter."),
    ("港湾作業船の救命浮環確認", "固定具と反射帯の状態を確認します。"),
    ("Solar observatory shutter test", "Confirm the limit switch before opening the roof shutter."),
    ("区民センターの鍵受け渡し", "返却時刻と鍵番号を受付簿に記入してください。"),
    ("Prairie firebreak water tank", "Check the outlet cap before the dry-season patrol."),
    ("図書室の展示ケース清掃", "乾いた布でガラス内側のほこりを拭き取ります。"),
    ("Coastal ferry ramp inspection", "Check the hinge pins after the ramp is raised."),
    ("山小屋の雨水ろ過器", "洗浄後に流量と交換日を記録します。"),
]


def main() -> None:
    cases = []
    for i, (target, evidence) in enumerate(TASKS, 1):
        wrong = f"{target} archived copy"
        goal = f"Open the current page for {target}, then verify its unique record text."
        routes = {
            "/start": (f"<meta charset='utf-8'><title>Service index {i}</title><h1>Service index {i}</h1>"
                       f"<a href='/wrong'>{wrong}</a><a href='/goal'>{target}</a>"),
            "/wrong": (f"<meta charset='utf-8'><title>{wrong}</title><h1>{wrong}</h1>"
                       f"<p>Archived records are not current.</p><a href='/goal'>{target}</a>"),
            "/goal": f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><p>{evidence}</p>",
        }
        if target == wrong or not evidence or evidence in routes["/start"] or evidence in routes["/wrong"]:
            raise ValueError(f"Invalid independent contract for recovery task {i}")
        cases.append({
            "environment": "local", "id": f"v8-recovery-route-{i:02d}",
            "category": "wrong_page_recovery", "goal": goal, "start_path": "/start", "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": evidence}],
            "fault": {"kind": "wrong-link", "action": "click", "mode": "first-link", "target_path": "/wrong",
                      "target_label": f"link {wrong}"},
        })
    manifest = {
        "split": "held-out", "suite": "recovery", "version": 8, "created": "2026-12-01",
        "policy": ("Fresh 30-case recovery holdout frozen before model execution on current production source. Each task "
                   "injects a wrong-link navigation, then requires a new observation, a corrective action, and independent "
                   "title/body verification. New target titles and record evidence are disjoint from earlier recovery sets. "
                   "Acceptance remains at least 24/30 recoveries and zero invalid faults, repeated actions, invalid traces, "
                   "or false completions."),
        "cases": cases,
    }
    path = Path(__file__).resolve().parents[3] / "docs/evaluation/data/recovery-held-out-v8.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path} ({len(cases)} cases)")


if __name__ == "__main__":
    main()
