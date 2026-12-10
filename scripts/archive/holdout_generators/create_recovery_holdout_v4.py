"""Create a disjoint 30-case injected wrong-page recovery holdout."""
from __future__ import annotations

import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path


TASKS = [
    ("Rail museum platform guide", "Platform three is closed during track maintenance."),
    ("放送室の機材予約", "利用後はマイクの電源を切ってください。"),
    ("Community telescope schedule", "The public viewing begins after sunset on Fridays."),
    ("校庭の花壇当番", "水やりの後で使用したじょうろを倉庫へ戻します。"),
    ("Recycling center map", "The glass collection point is behind the east gate."),
    ("閲覧資料の申込方法", "申込番号を受付カウンターでお伝えください。"),
    ("Harbor walking tour", "The tour departs beside the old customs house."),
    ("体育館の忘れ物", "保管期間を過ぎた品物は月末に整理します。"),
    ("Community seed exchange", "Label each envelope with the plant variety."),
    ("工房の清掃チェック", "最後に床の切りくずを掃き集めてください。"),
    ("Mountain weather station", "The wind sensor is mounted above the north roof."),
    ("保健室の利用記録", "退出時に利用時刻を記入してください。"),
    ("Aquarium feeding calendar", "The ray tank is fed shortly before opening."),
    ("郷土資料の貸出", "貸出カードに返却予定日を記入します。"),
    ("Forest bridge trail", "The boardwalk starts beyond the cedar grove."),
    ("文化祭の電源利用", "延長コードは壁際に沿わせて固定します。"),
    ("School greenhouse calendar", "Seedlings are moved outside after the final frost."),
    ("駅前広場の設営手順", "通行スペースを確保してから机を並べます。"),
    ("Riverside picnic shelter", "The shelter reservation board is beside the parking lot."),
    ("地域清掃の集合案内", "集合時刻の十分前に北門へお集まりください。"),
    ("Manuscript handling guide", "Use the foam supports when opening the bound volume."),
    ("港湾施設の通行証", "通行証は作業終了後に警備室へ返します。"),
    ("Solar panel inspection", "Check cable connections before recording the output."),
    ("校外活動の持ち物", "雨天に備えて替えの靴下を持参してください。"),
    ("Community kitchen inventory", "The spare serving trays are stored on the lower shelf."),
    ("水辺の生き物観察", "観察カードは終了後に担当者へ提出します。"),
    ("Play court booking rules", "Leave a five-minute gap between group bookings."),
    ("古民家の見学受付", "最終案内は閉館の三十分前に始まります。"),
    ("Island ferry bicycle area", "Secure bicycles at the marked rail before boarding."),
    ("備蓄品の入替記録", "交換した日付を箱の側面にも記録してください。"),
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
            "environment": "local", "id": f"v4-recovery-route-{i:02d}",
            "category": "wrong_page_recovery", "goal": goal, "start_path": "/start",
            "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": evidence}],
            "fault": {"kind": "wrong-link", "action": "click", "target": f"link {archive}"},
        })
    manifest = {
        "split": "held-out", "suite": "recovery", "version": 4, "created": "2026-11-30",
        "policy": "New 30-case held-out recovery set, frozen before evaluation. Each case injects a wrong-link navigation and requires fresh observation, corrective action, and independent title/body verification at a disjoint target page. Thresholds unchanged.",
        "cases": cases,
    }
    path = Path("docs/evaluation/data/recovery-held-out-v4.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
