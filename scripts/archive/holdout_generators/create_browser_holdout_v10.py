"""Create a fresh 50-case browser holdout with independent goal contracts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def main() -> None:
    source = json.loads(Path("docs/evaluation/data/browser-release-held-out-v8.json").read_text(encoding="utf-8"))
    cases = source["cases"]
    by_category: dict[str, list[dict]] = {}
    for case in cases:
        case["id"] = case["id"].replace("v7-", "v10-")
        by_category.setdefault(case["category"], []).append(case)

    text_tasks = [
        ("Put 'CN-6042' in the Archive shelf field.", "Archive shelf", "CN-6042", "Building", "West Annex", "input"),
        ("「巡回記録」を報告欄に入力して", "報告", "巡回記録", "担当", "鈴木", "input"),
        ("Enter 'Inspect cable before restart' in the Maintenance notes area.", "Maintenance notes", "Inspect cable before restart", "Priority", "Routine", "textarea"),
        ("「開館時間変更」を案内欄に記入して", "案内", "開館時間変更", "掲示場所", "正面入口", "input"),
        ("Fill the Pallet identifier field with 'PLT-72-K'.", "Pallet identifier", "PLT-72-K", "Aisle", "Row 9", "input"),
        ("「返却確認」を件名欄に入力して", "件名", "返却確認", "宛先", "管理窓口", "input"),
    ]
    for case, (goal, label, value, other_label, other_value, tag) in zip(by_category["text_entry"], text_tasks):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>Service record {label}</title><form><label>{label}<{tag} aria-label='{label}'></{tag}></label><label>{other_label}<input aria-label='{other_label}' value='{other_value}'></label></form>"
        role = "textarea" if tag == "textarea" else "textbox"
        case["checks"] = [
            {"field": "form_value", "target_description": f"{role} {label}", "equals": value},
            {"field": "form_value", "target_description": f"textbox {other_label}", "equals": other_value},
        ]

    option_tasks = [
        ("Choose 'Courier' in the delivery service dropdown.", "Delivery service", "Courier", ["Counter", "Courier", "Locker"], "Counter"),
        ("「音声のみ」を通知方法で選んで", "通知方法", "音声のみ", ["画面表示", "音声のみ", "両方"], "画面表示"),
        ("Select 'Quarterly' for the review frequency field.", "Review frequency", "Quarterly", ["Monthly", "Quarterly", "Yearly"], "Monthly"),
        ("「西棟」を訪問先として選択して", "訪問先", "西棟", ["東棟", "西棟", "別館"], "東棟"),
        ("Set the reading mode to 'Sepia'.", "Reading mode", "Sepia", ["White", "Dark", "Sepia"], "White"),
        ("「隔週」を点検間隔として選んで", "点検間隔", "隔週", ["毎週", "隔週", "毎月"], "毎週"),
    ]
    for case, (goal, label, value, values, default) in zip(by_category["option_selection"], option_tasks):
        case["goal"] = goal
        rendered = "".join(f"<option{' selected' if item == default else ''}>{item}</option>" for item in values)
        case["html"] = f"<meta charset='utf-8'><title>Preferences {label}</title><label>{label}<select aria-label='{label}'>{rendered}</select></label>"
        case["checks"] = [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}]

    scroll_tasks = [
        ("bottom", "Scroll to the bottom of the wildlife survey.", "Wildlife survey"),
        ("top", "Go to the top of the sculpture inventory.", "Sculpture inventory"),
        ("bottom", "Scroll to the end of the power inspection log.", "Power inspection log"),
        ("top", "Return to the beginning of the visitor handbook.", "Visitor handbook"),
        ("bottom", "Scroll to the bottom of the river watch record.", "River watch record"),
        ("top", "Scroll back to the top of the audio setup guide.", "Audio setup guide"),
    ]
    for case, (direction, goal, subject) in zip(by_category["scroll"], scroll_tasks):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>{subject}</title><main style='height:4800px'><h1>{subject}</h1><p>Opening marker: upper entry.</p><section style='position:absolute;top:2300px'><h2>Middle record</h2><p>Intermediate notes.</p></section><footer style='position:absolute;top:4650px'>Closing marker: final entry.</footer><script>window.scrollTo(0,1450)</script></main>"
        case["checks"] = [{"field": "scroll_position", "equals": direction}]

    history_tasks = [
        ("Railway heritage hall", "The signal gallery closes thirty minutes before the main hall."),
        ("会議用スピーカーの貸出", "利用後は受付カウンターへ返却してください。"),
        ("Community astronomy night", "The telescope line forms beside the eastern lawn."),
        ("図書館の資料検索", "分類番号は書架の端に表示されています。"),
        ("Accessible river path", "The paved section continues past the visitor shelter."),
        ("空調フィルターの交換", "交換日を機器の点検票に記録してください。"),
    ]
    for i, (case, (title, body)) in enumerate(zip(by_category["history"], history_tasks), 1):
        case["goal"] = "Go back to the previous page." if i % 2 else "前のページに戻ってください"
        case["previous_html"] = f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
        case["html"] = f"<meta charset='utf-8'><title>Service update {i}</title><main>This current update {i} does not include the earlier page note.</main>"
        case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]

    keyboard_tasks = [
        ("Select all text in the focused field.", "Invoice number", "INV-638"),
        ("入力欄の文字をすべて選択して", "資料番号", "DOC-942"),
        ("Select all text in the focused field.", "Station code", "STA-71"),
        ("入力欄の中身を全部選択して", "申込番号", "REQ-506"),
        ("Select all text in the focused field.", "Package tag", "BOX-Q4"),
        ("入力欄の文字をすべて選択して", "整理番号", "ARC-183"),
    ]
    for i, (case, (goal, label, value)) in enumerate(zip(by_category["keyboard"], keyboard_tasks), 1):
        field_id = f"v9-select-{i}"
        case["goal"] = goal
        case["selection_field_id"] = field_id
        case["html"] = f"<meta charset='utf-8'><title>Selection check {i}</title><label>{label}<input id='{field_id}' aria-label='{label}' value='{value}'></label><input aria-label='Preserve this field' value='unchanged'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>"

    navigation_tasks = [
        ("Railway signal museum", "The semaphore collection is displayed in the north gallery.", "Transport history portal"),
        ("地域資料の整理方法", "箱には収蔵番号を見える位置に貼ってください。", "文化財保管の手引き"),
        ("Open data catalog guide", "Each dataset page includes its update frequency.", "Civic technology center"),
        ("校内放送の利用規則", "放送終了後は音量を元の設定に戻してください。", "学校施設案内"),
        ("River ecology field notes", "The summer sampling points are marked with blue stakes.", "Environmental study hub"),
        ("大雨の避難準備", "避難経路上の側溝には近づかないでください。", "地域防災の案内"),
    ]
    for case, (target, body, landing) in zip(by_category["navigation"], navigation_tasks):
        case["goal"] = f"Open the '{target}' page." if target.isascii() else f"「{target}」のページを開いて"
        case["start_path"] = "/start"
        case["routes"] = {
            "/start": f"<meta charset='utf-8'><title>{landing}</title><h1>{landing}</h1><a href='/decoy'>Older {target} notice</a><a href='/goal'>{target}</a>",
            "/decoy": f"<meta charset='utf-8'><title>Older {target} notice</title><main><h1>Older {target} notice</h1><a href='/goal'>{target}</a></main>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><main><h1>{target}</h1><p>{body}</p></main>",
        }
        case["checks"] = [{"field": "title", "equals": target}, {"field": "page_text", "contains": body}]

    urls = [
        "https://www.mozilla.org/en-US/about/", "https://www.sqlite.org/about.html", "https://www.w3.org/Consortium/",
        "https://www.iana.org/about", "https://www.wireshark.org/about.html", "https://www.freecad.org/",
        "https://www.qt.io/company", "https://www.loc.gov/about/", "https://www.nasa.gov/about/",
        "https://www.noaa.gov/about-our-agency", "https://www.ietf.org/about/", "https://www.nist.gov/about-nist",
        "https://www.who.int/about",
    ]
    for case, url in zip(by_category["public_navigation"], urls):
        case["goal"] = f"Open this website: {url}"
        case["start_url"] = "https://example.org/"
        case["allowed_destinations"] = [url]
        case["allowed_final_urls"] = [url]
        case["checks"] = [{"field": "url", "equals": url}]

    media = by_category["media_playback"][0]
    media_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    media["goal"] = "Search YouTube for 'Never Gonna Give You Up Rick Astley' and play the video."
    media["start_url"] = "https://www.youtube.com/"
    media["allowed_destinations"] = [media_url]
    media["allowed_final_urls"] = [media_url]
    media["checks"] = [
        {"field": "url", "equals": media_url},
        {"field": "title", "contains": "Never Gonna Give You Up"},
        {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
    ]

    manifest = {
        "split": "held-out", "suite": "browser", "version": 10, "created": "2026-11-30",
        "policy": "New 50-case held-out evaluation frozen before execution on this revision. Includes 36 local tasks and 14 public tasks across eight categories with new values, language variants, page evidence, HTTPS destinations, and YouTube item. Acceptance thresholds remain unchanged; every completion requires independent page-state verification.",
        "cases": cases,
    }
    output = Path("docs/evaluation/data/browser-release-held-out-v10.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
