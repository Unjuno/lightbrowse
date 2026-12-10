"""Create a disjoint 30-case injected wrong-page recovery holdout."""
from __future__ import annotations

import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path


TASKS = [
    ("Cedar greenhouse humidity log", "Record the morning humidity before opening the roof vents."),
    ("陶芸釉薬の保管棚", "顔料は色番号ごとに密閉容器へ戻してください。"),
    ("West pier crane inspection", "Inspect the cable guide before the first cargo lift."),
    ("商店街の共同配送", "冷蔵品を受け取ったら温度記録を確認します。"),
    ("Meteor camera maintenance", "Wipe the lens cover with the antistatic cloth only."),
    ("学習室プロジェクター予約", "利用時間の終了後に電源とHDMIケーブルを確認してください。"),
    ("Marsh boardwalk repair plan", "Replace the second handrail panel after the timber delivery arrives."),
    ("市民プール水温表", "開場前に幼児用コースの水温を記録します。"),
    ("Hilltop weather station battery", "The backup pack is stored in cabinet C beside the sensor kit."),
    ("古文書の閲覧手袋", "資料を扱う前に手袋の破れがないか点検してください。"),
    ("Community theatre sound check", "Test the rear microphone after the front speakers are balanced."),
    ("自転車置場の区画整理", "青い標識の区画は来訪者用として空けておきます。"),
    ("River flood marker survey", "Measure the distance from the brass marker to the current waterline."),
    ("地域防災無線の電池交換", "交換日を本体の点検ラベルへ書き込んでください。"),
    ("Botanical archive seed cabinet", "Keep the alpine lupine packet in drawer twelve."),
    ("駅前広場の植栽手入れ", "乾燥が続く場合は低木にも追加で散水します。"),
    ("Ceramics studio kiln schedule", "The second firing begins after the shelf has cooled completely."),
    ("海岸遊歩道の閉鎖区間", "工事中は青い案内柵の外側を通行してください。"),
    ("Hillside radio relay access", "The service hatch key is signed out from the operations desk."),
    ("市立資料館の空調点検", "結露が見つかった場所と時刻を記録してください。"),
    ("Orchard irrigation valve map", "Valve four supplies the pear trees along the eastern row."),
    ("放課後の工作室清掃", "木くずを集じん機へ捨ててから作業台を拭きます。"),
    ("Lakeside rowing shed register", "Return the red oar pair to rack seven after practice."),
    ("公園管理棟の来訪記録", "業者の入退室時刻を受付簿へ記入してください。"),
    ("Museum textile storage conditions", "Keep the display fabric away from the exterior wall during winter."),
    ("音楽祭ステージ搬入口", "大型機材は西側のスロープから搬入してください。"),
    ("Remote observatory visitor route", "Visitors must remain behind the marked cable channel."),
    ("市民農園の雨水タンク", "水位が赤い印を下回ったら管理担当へ連絡します。"),
    ("Canal footbridge night lighting", "The amber path lights switch on at civil twilight."),
    ("図書館返却ポストの確認", "開館前に投入口と回収箱の両方を確認してください。"),
]


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title = False
        self.titles: list[str] = []
        self.body: list[str] = []

    def handle_starttag(self, tag, _attrs):
        self.title = tag == "title"

    def handle_endtag(self, tag):
        if tag == "title":
            self.title = False

    def handle_data(self, data):
        (self.titles if self.title else self.body).append(data)


def page_text(html: str) -> tuple[str, str]:
    parsed = _Text()
    parsed.feed(html)
    return " ".join(" ".join(parsed.titles).split()), " ".join(" ".join(parsed.body).split())


def main() -> None:
    cases = []
    for i, (target, evidence) in enumerate(TASKS, 1):
        archive = f"{target} archive"
        goal = f"Open the '{target}' page." if target.isascii() else f"「{target}」のページを開いて"
        routes = {
            "/start": f"<meta charset='utf-8'><title>Municipal service directory</title><h1>Municipal service directory</h1><a href='/wrong'>{archive}</a><a href='/goal'>{target}</a>",
            "/wrong": f"<meta charset='utf-8'><title>{archive}</title><h1>{archive}</h1><p>Archived information is not current.</p><a href='/goal'>{target}</a>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><h1>{target}</h1><p>{evidence}</p>",
        }
        title, body = page_text(routes["/goal"])
        start_title, start_body = page_text(routes["/start"])
        wrong_title, wrong_body = page_text(routes["/wrong"])
        if not title or not body or title != target or body == start_body or body == wrong_body:
            raise ValueError(f"Invalid independent goal evidence for case {i}")
        if f"{archive}" not in routes["/start"] or f"{target}" not in routes["/start"]:
            raise ValueError(f"Missing wrong or correct start link in case {i}")
        cases.append({
            "environment": "local", "id": f"v6-recovery-route-{i:02d}",
            "category": "wrong_page_recovery", "goal": goal, "start_path": "/start",
            "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": evidence}],
            "fault": {"kind": "wrong-link", "action": "click", "target": f"link {archive}"},
        })
    manifest = {
        "split": "held-out", "suite": "recovery", "version": 6, "created": "2026-12-01",
        "policy": "Fresh 30-case held-out recovery set frozen on source revision 36d283b before evaluation. Each case injects a wrong-link navigation and requires fresh observation, corrective action, and independent title/body verification at a disjoint target page. No target or evidence sentence duplicates earlier recovery holdouts. Thresholds unchanged.",
        "cases": cases,
    }
    path = Path("docs/evaluation/data/recovery-held-out-v6.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
