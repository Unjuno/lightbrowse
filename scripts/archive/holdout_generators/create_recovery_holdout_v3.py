"""Create a disjoint 30-case injected wrong-page recovery holdout."""
from __future__ import annotations

import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path


TASKS = [
    ("Ferry terminal map", "The west pier serves the island route."),
    ("会議室の鍵の返却", "鍵は一階の管理室へ返却してください。"),
    ("Rain barrel installation", "Place the barrel on a stable level surface."),
    ("避難訓練の集合場所", "集合場所は中央広場の時計台前です。"),
    ("Orchard pruning calendar", "Prune stone fruit trees after the harvest."),
    ("資料の複写申請", "複写範囲を申請用紙に記入してください。"),
    ("Emergency lantern checklist", "Replace batteries before storing each lantern."),
    ("自転車置き場の案内", "夜間は南側の入口から入場してください。"),
    ("Community choir rehearsal", "Bring a printed copy of the second movement."),
    ("温室の水やり当番", "土の表面を確認してから水を与えてください。"),
    ("Harbor tide station", "The gauge is located beside the red beacon."),
    ("給食アレルギー連絡", "変更がある場合は前日までに連絡してください。"),
    ("Museum coat storage", "Oversized bags should be left at the front desk."),
    ("図書返却ポスト", "閉館後は正面入口横の投入口を使えます。"),
    ("Trail bridge maintenance", "The footbridge is closed during inspection."),
    ("陶芸作品の受け取り", "引換券を受付で提示してください。"),
    ("School garden compost", "Add dry leaves between layers of food scraps."),
    ("停電時の連絡手順", "復旧状況は施設管理室へ電話で確認します。"),
    ("Clinic weekend entrance", "Use the east entrance on Saturdays and Sundays."),
    ("地域祭りの出店規則", "通路幅を二メートル以上確保してください。"),
    ("Archive box numbering", "Write the collection code on both short ends."),
    ("港の駐車許可証", "許可証はフロントガラスの内側に掲示します。"),
    ("Weather station calibration", "Compare the sensor against the reference thermometer."),
    ("校外学習の緊急連絡", "当日の連絡先を引率者全員で共有します。"),
    ("Volunteer kitchen cleanup", "Sanitize the cutting boards after the last use."),
    ("公園の野鳥観察会", "双眼鏡は開始前に受付で貸し出します。"),
    ("Playground inspection route", "Check the north gate before examining the slides."),
    ("旧駅舎の見学時間", "最終入場は午後四時三十分です。"),
    ("Lakeside kayak launch", "Carry the vessel to the marked gravel ramp."),
    ("防災倉庫の点検表", "点検日と担当者名を毎回記録してください。"),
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
            "environment": "local", "id": f"v3-recovery-route-{i:02d}",
            "category": "wrong_page_recovery", "goal": goal, "start_path": "/start",
            "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": evidence}],
            "fault": {"kind": "wrong-link", "action": "click", "target": f"link {archive}"},
        })
    manifest = {
        "split": "held-out", "suite": "recovery", "version": 3, "created": "2026-11-30",
        "policy": "Frozen before model evaluation. Every case injects a wrong-link navigation from a directory page and requires a fresh observation, a corrective action, and independent title/body verification at a distinct target page. Goals, targets, and page evidence are disjoint from earlier recovery sets.",
        "cases": cases,
    }
    path = Path("docs/evaluation/data/recovery-held-out-v3.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
