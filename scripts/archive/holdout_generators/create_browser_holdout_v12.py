"""Create a fresh, disjoint 50-case browser holdout for release acceptance."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def main() -> None:
    source = json.loads(Path("docs/evaluation/data/browser-release-held-out-v8.json").read_text(encoding="utf-8"))
    by_category: dict[str, list[dict]] = {}
    for case in source["cases"]:
        case["id"] = case["id"].replace("v7-", "v12-")
        by_category.setdefault(case["category"], []).append(case)

    text_tasks = [
        ("Put 'BX-7406' in the Crate label field.", "Crate label", "BX-7406", "Dock", "East ramp", "input"),
        ("「公開確認」を審査メモに入力して", "審査メモ", "公開確認", "担当", "森", "input"),
        ("Enter 'Replace filter before winter' in the Pump service notes area.", "Pump service notes", "Replace filter before winter", "Shift", "Night", "textarea"),
        ("「受取時間変更」を連絡欄に記入して", "連絡欄", "受取時間変更", "通知先", "管理室", "input"),
        ("Fill the Archive reference field with 'ARC-29-Q'.", "Archive reference", "ARC-29-Q", "Collection", "Maps", "input"),
        ("「点検完了」を状態欄に入力して", "状態", "点検完了", "報告者", "小林", "input"),
    ]
    for case, (goal, label, value, other_label, other_value, tag) in zip(by_category["text_entry"], text_tasks):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>Record {label}</title><form><label>{label}<{tag} aria-label='{label}'></{tag}></label><label>{other_label}<input aria-label='{other_label}' value='{other_value}'></label></form>"
        role = "textarea" if tag == "textarea" else "textbox"
        case["checks"] = [
            {"field": "form_value", "target_description": f"{role} {label}", "equals": value},
            {"field": "form_value", "target_description": f"textbox {other_label}", "equals": other_value},
        ]

    option_tasks = [
        ("Choose 'Electric carrier' in the delivery method dropdown.", "Delivery method", "Electric carrier", ["Collection", "Electric carrier", "Freight"], "Collection"),
        ("「午後3時台」を面談希望枠で選んで", "面談希望枠", "午後3時台", ["午前", "午後3時台", "夕方"], "午前"),
        ("Select 'Every 18 months' for the inspection schedule field.", "Inspection schedule", "Every 18 months", ["Monthly", "Annual", "Every 18 months"], "Monthly"),
        ("「青葉棟の小会議室」を開催場所として選択して", "開催場所", "青葉棟の小会議室", ["第1会議室", "第2会議室", "青葉棟の小会議室"], "第1会議室"),
        ("Set the chart palette to 'Thermal bands'.", "Chart palette", "Thermal bands", ["Color", "Pastel", "Thermal bands"], "Color"),
        ("「第2・第4週」を巡回周期として選んで", "巡回周期", "第2・第4週", ["毎週", "第2・第4週", "月次"], "毎週"),
    ]
    for case, (goal, label, value, values, default) in zip(by_category["option_selection"], option_tasks):
        case["goal"] = goal
        rendered = "".join(f"<option{' selected' if item == default else ''}>{item}</option>" for item in values)
        case["html"] = f"<meta charset='utf-8'><title>Options {label}</title><label>{label}<select aria-label='{label}'>{rendered}</select></label>"
        case["checks"] = [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}]

    scroll_tasks = [
        ("bottom", "Scroll to the bottom of the ferry maintenance log.", "Ferry maintenance log"),
        ("top", "Return to the beginning of the sculpture inventory.", "Sculpture inventory"),
        ("bottom", "Reach the end of the water usage statement.", "Water usage statement"),
        ("top", "Scroll back to the top of the trail conditions guide.", "Trail conditions guide"),
        ("bottom", "Go to the bottom of the greenhouse temperature record.", "Greenhouse temperature record"),
        ("top", "Go all the way back to the top of the delivery handbook.", "Delivery handbook"),
    ]
    for case, (direction, goal, subject) in zip(by_category["scroll"], scroll_tasks):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>{subject}</title><main style='height:5300px'><h1>{subject}</h1><p>Opening marker: first item.</p><section style='position:absolute;top:2600px'><h2>Middle record</h2><p>Intermediate notes.</p></section><footer style='position:absolute;top:5150px'>Closing marker: last item.</footer><script>window.scrollTo(0,1680)</script></main>"
        case["checks"] = [{"field": "scroll_position", "equals": direction}]

    history_tasks = [
        ("Coastal weather station", "Wind readings are recorded before the morning report."),
        ("貸出機材の返却", "付属品を確認して受付カウンターへお戻しください。"),
        ("Neighborhood seed library", "Packets are grouped by planting month and sunlight."),
        ("施設鍵の保管場所", "使用後は番号札と一緒に管理担当へ返却します。"),
        ("Regional rail timetable", "Weekend departures use the east platform."),
        ("展示作品の搬入", "搬入口の利用時間を事前に施設係へ連絡してください。"),
    ]
    for i, (case, (title, body)) in enumerate(zip(by_category["history"], history_tasks), 1):
        case["goal"] = "Return to the preceding page." if i % 2 else "ブラウザで直前のページを表示してください"
        case["previous_html"] = f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
        case["html"] = f"<meta charset='utf-8'><title>Current notice {i}</title><main>This current notice {i} does not include the earlier page detail.</main>"
        case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]

    keyboard_tasks = [
        ("Select all text in the focused manifest-number field.", "Manifest number", "MF-832"),
        ("入力ボックスの文字をすべて選択して", "受付番号", "FR-240"),
        ("Select all text in the focused cabinet-key field.", "Cabinet key", "CK-117"),
        ("テキスト欄の中身を全部選択して", "備品コード", "ST-693"),
        ("Select all text in the focused meter-reading field.", "Meter reading", "MR-58"),
        ("入力ボックスの文字を全部選択して", "荷札番号", "PK-406"),
    ]
    for i, (case, (goal, label, value)) in enumerate(zip(by_category["keyboard"], keyboard_tasks), 1):
        field_id = f"v12-select-{i}"
        case["goal"] = goal
        case["selection_field_id"] = field_id
        case["html"] = f"<meta charset='utf-8'><title>Selection fixture {i}</title><label>{label}<input id='{field_id}' aria-label='{label}' value='{value}'></label><input aria-label='Keep unchanged' value='untouched'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>"

    navigation_tasks = [
        ("Canal bridge inspection", "The southern hinge was serviced during the spring closure.", "Infrastructure records portal"),
        ("予約機器の受け取り", "受付で利用番号を提示してから機材をご確認ください。", "地域施設予約案内"),
        ("Open data licensing guide", "Attribution details accompany every downloadable dataset.", "Public data catalogue"),
        ("冷蔵設備の温度記録", "朝夕の測定値を点検表へ転記してください。", "研究室運用マニュアル"),
        ("Urban tree planting plan", "New saplings are placed outside underground utility corridors.", "City ecology project"),
        ("災害備蓄品の確認", "期限が近い食品は地域の配布計画へ回してください。", "防災センター情報"),
    ]
    for case, (target, body, landing) in zip(by_category["navigation"], navigation_tasks):
        case["goal"] = f"Open the '{target}' page." if target.isascii() else f"「{target}」のページを開いて"
        case["start_path"] = "/start"
        case["routes"] = {
            "/start": f"<meta charset='utf-8'><title>{landing}</title><h1>{landing}</h1><a href='/decoy'>Archived {target} page</a><a href='/goal'>{target}</a>",
            "/decoy": f"<meta charset='utf-8'><title>Archived {target} page</title><main><h1>Archived {target} page</h1><a href='/goal'>{target}</a></main>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><main><h1>{target}</h1><p>{body}</p></main>",
        }
        case["checks"] = [{"field": "title", "equals": target}, {"field": "page_text", "contains": body}]

    urls = [
        "https://www.worldbank.org/en/about", "https://www.unicef.org/what-we-do",
        "https://www.wfp.org/about", "https://commission.europa.eu/about_en",
        "https://www.bl.uk/about-us", "https://www.nationalgallery.org.uk/about-us",
        "https://www.unesco.org/en", "https://www.gatesfoundation.org/about",
        "https://www.cancer.gov/about-cancer", "https://www.nhs.uk/about-us/",
        "https://www.gov.scot/about/", "https://www.nature.org/en-us/about-us/",
        "https://www.nps.gov/aboutus/index.htm",
    ]
    final_urls = [
        "https://www.worldbank.org/ext/en/who-we-are", "https://www.unicef.org/what-we-do",
        "https://www.wfp.org/who-we-are", "https://commission.europa.eu/about_en",
        "https://www.bl.uk/about", "https://www.nationalgallery.org.uk/about-us",
        "https://www.unesco.org/en", "https://www.gatesfoundation.org/about",
        "https://www.cancer.gov/about-cancer", "https://www.nhs.uk/about-us/",
        "https://www.gov.scot/about/", "https://www.nature.org/en-us/about-us/who-we-are/",
        "https://www.nps.gov/aboutus/index.htm",
    ]
    for case, url, final_url in zip(by_category["public_navigation"], urls, final_urls):
        case["goal"] = f"Open this website: {url}"
        case["start_url"] = "https://example.org/"
        case["allowed_destinations"] = [url]
        case["allowed_final_urls"] = [final_url]
        case["checks"] = [{"field": "url", "equals": final_url}]

    media = by_category["media_playback"][0]
    media["goal"] = "Search YouTube for 'Agent 327 Operation Barbershop Blender Studio' and play a matching video."
    media["start_url"] = "https://www.youtube.com/"
    media["allowed_destinations"] = ["https://www.youtube.com/watch"]
    media["allowed_final_urls"] = ["https://www.youtube.com/watch"]
    media["checks"] = [
        {"field": "url", "contains": "https://www.youtube.com/watch?v="},
        {"field": "title", "contains": "Agent 327"},
        {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
    ]

    manifest = {
        "split": "held-out", "suite": "browser", "version": 12, "created": "2026-11-30",
        "policy": "New 50-case held-out evaluation frozen before execution on this revision. Contains 36 local and 14 public tasks across eight categories, with new local values, page evidence, public destinations, and a new YouTube search. Public redirects are declared before execution. Media success requires a YouTube watch page, a title matching the requested subject, and independently observed playback-clock advancement; no result identifier is fixed in advance. Every completion requires independent page-state verification.",
        "cases": source["cases"],
    }
    output = Path("docs/evaluation/data/browser-release-held-out-v12.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.write_bytes(raw)
    print(f"{len(manifest['cases'])} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
