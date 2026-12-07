"""Create a disjoint 30-case injected wrong-page recovery holdout."""
from __future__ import annotations

import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path


TASKS = [
    ("Tidal gauge maintenance notes", "The lower sensor is rinsed after each storm surge."),
    ("資料室の照度確認", "展示資料に直射日光が当たらないか確認します。"),
    ("Community pottery kiln slots", "The evening firing cycle starts after the safety check."),
    ("駅舎の案内板交換", "新しい路線図を改札横の枠に取り付けてください。"),
    ("Pollinator garden map", "The native flower beds are beside the southern fence."),
    ("公民館の鍵返却", "利用後は鍵を事務室の返却箱に入れてください。"),
    ("Lighthouse visitor hours", "The lantern room closes during strong wind warnings."),
    ("図書修復の作業台", "糊が乾くまで資料を重しの下に置いておきます。"),
    ("Community compost delivery", "Finished soil is unloaded beside the tool shed."),
    ("音楽室の譜面台整理", "使い終わった譜面台を壁際の棚に並べます。"),
    ("Alpine stream sample station", "Bottles are labeled before water temperature is measured."),
    ("展示車両の保管手順", "点検後は車止めを前輪の位置に戻してください。"),
    ("City archive opening calendar", "The reading room is closed on the first Monday."),
    ("港の救命浮環点検", "破損があれば管理室へすぐに知らせます。"),
    ("Desert research footpath", "Stay on the marked track near the fragile crust."),
    ("講堂の椅子収納方法", "脚を折りたたんで奥の収納ラックに入れます。"),
    ("Urban tree watering roster", "Young maples receive water twice during dry weeks."),
    ("旧校舎の窓開閉点検", "退室前に北側の窓をすべて閉めてください。"),
    ("Ferry terminal cycle shelter", "The covered bicycle racks are behind platform B."),
    ("地域資料の複写申請", "複写したい箇所に付箋を付けて提出してください。"),
    ("Cave survey equipment list", "The spare headlamps are kept in the blue case."),
    ("舞台袖の通路確保", "搬入作業中も避難通路を塞がないでください。"),
    ("Reservoir spillway readings", "Record the upstream level before opening the gate."),
    ("野外学習の集合場所", "参加者は管理棟前に集合してください。"),
    ("Neighborhood repair cafe tools", "Return each screwdriver to its numbered slot."),
    ("水族館の水質記録", "採取した試料に水槽番号と時刻を記入します。"),
    ("Indoor court lighting schedule", "The western bank switches off ten minutes later."),
    ("工芸展示の搬出順", "最後に大型作品を保護布で包んで運び出します。"),
    ("Island weather beacon access", "The service ladder is locked outside inspection hours."),
    ("備品点検の記録帳", "交換部品の型番を記入して担当印を押してください。"),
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
            "environment": "local", "id": f"v5-recovery-route-{i:02d}",
            "category": "wrong_page_recovery", "goal": goal, "start_path": "/start",
            "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": evidence}],
            "fault": {"kind": "wrong-link", "action": "click", "target": f"link {archive}"},
        })
    manifest = {
        "split": "held-out", "suite": "recovery", "version": 5, "created": "2026-11-30",
        "policy": "New 30-case held-out recovery set, frozen on the final browser-code revision before evaluation. Each case injects a wrong-link navigation and requires fresh observation, corrective action, and independent title/body verification at a disjoint target page. No task title, evidence sentence, or goal duplicates the earlier recovery holdouts. Thresholds unchanged.",
        "cases": cases,
    }
    path = Path("docs/evaluation/data/recovery-held-out-v5.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
