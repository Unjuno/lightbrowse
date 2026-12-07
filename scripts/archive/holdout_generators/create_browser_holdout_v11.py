"""Create another fresh, disjoint 50-case browser holdout."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def main() -> None:
    source = json.loads(Path("docs/evaluation/data/browser-release-held-out-v8.json").read_text(encoding="utf-8"))
    cases = source["cases"]
    by_category: dict[str, list[dict]] = {}
    for case in cases:
        case["id"] = case["id"].replace("v7-", "v11-")
        by_category.setdefault(case["category"], []).append(case)

    text_tasks = [
        ("Put 'WH-2685' in the Parcel shelf field.", "Parcel shelf", "WH-2685", "Building", "South Wing", "input"),
        ("「展示準備」を作業欄に入力して", "作業", "展示準備", "担当者", "高橋", "input"),
        ("Enter 'Check valve after shutdown' in the Equipment notes area.", "Equipment notes", "Check valve after shutdown", "Urgency", "Standard", "textarea"),
        ("「受付場所変更」を連絡欄に記入して", "連絡", "受付場所変更", "掲載場所", "案内板", "input"),
        ("Fill the Container code field with 'CT-38-M'.", "Container code", "CT-38-M", "Aisle", "Bay 12", "input"),
        ("「点検結果」を件名欄に入力して", "件名", "点検結果", "宛先", "設備担当", "input"),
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
        ("Choose 'Ground freight' in the transport method dropdown.", "Transport method", "Ground freight", ["Air", "Ground freight", "Pickup"], "Air"),
        ("「午前中」を連絡希望時間で選んで", "連絡希望時間", "午前中", ["夕方", "午前中", "指定なし"], "夕方"),
        ("Select 'Annual' for the equipment review interval field.", "Equipment review interval", "Annual", ["Monthly", "Quarterly", "Annual"], "Monthly"),
        ("「北側入口」を集合場所として選択して", "集合場所", "北側入口", ["正面入口", "北側入口", "駐車場"], "正面入口"),
        ("Set the map style to 'Terrain'.", "Map style", "Terrain", ["Road", "Satellite", "Terrain"], "Road"),
        ("「四半期」を報告周期として選んで", "報告周期", "四半期", ["月次", "四半期", "年次"], "月次"),
    ]
    for case, (goal, label, value, values, default) in zip(by_category["option_selection"], option_tasks):
        case["goal"] = goal
        rendered = "".join(f"<option{' selected' if item == default else ''}>{item}</option>" for item in values)
        case["html"] = f"<meta charset='utf-8'><title>Preferences {label}</title><label>{label}<select aria-label='{label}'>{rendered}</select></label>"
        case["checks"] = [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}]

    scroll_tasks = [
        ("bottom", "Scroll to the bottom of the fire drill log.", "Fire drill log"),
        ("top", "Return to the beginning of the music archive index.", "Music archive index"),
        ("bottom", "Scroll to the end of the bridge inspection report.", "Bridge inspection report"),
        ("top", "Scroll back to the top of the visitor map.", "Visitor map"),
        ("bottom", "Go to the bottom of the solar output record.", "Solar output record"),
        ("top", "Go all the way back to the beginning of the storage guide.", "Storage guide"),
    ]
    for case, (direction, goal, subject) in zip(by_category["scroll"], scroll_tasks):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>{subject}</title><main style='height:4800px'><h1>{subject}</h1><p>Opening marker: upper entry.</p><section style='position:absolute;top:2300px'><h2>Middle record</h2><p>Intermediate notes.</p></section><footer style='position:absolute;top:4650px'>Closing marker: final entry.</footer><script>window.scrollTo(0,1450)</script></main>"
        case["checks"] = [{"field": "scroll_position", "equals": direction}]

    history_tasks = [
        ("Harbor engineering gallery", "The navigation instruments are displayed beside the chart room."),
        ("受付端末の予約", "予約時刻の五分前に担当窓口へお越しください。"),
        ("Community print workshop", "The large-format printer is available after the safety briefing."),
        ("学校図書の整理", "返却された本は分類ラベルを確認して棚に戻します。"),
        ("Accessible forest overlook", "The level path ends at the covered observation deck."),
        ("非常灯の動作確認", "点検結果を月ごとの設備記録に記入します。"),
    ]
    for i, (case, (title, body)) in enumerate(zip(by_category["history"], history_tasks), 1):
        case["goal"] = "Return to the preceding page." if i % 2 else "ブラウザで直前のページを表示してください"
        case["previous_html"] = f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
        case["html"] = f"<meta charset='utf-8'><title>Service update {i}</title><main>This current update {i} does not include the earlier page note.</main>"
        case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]

    keyboard_tasks = [
        ("Select all text in the focused permit-code field.", "Permit code", "PR-605"),
        ("入力ボックスの文字をすべて選択して", "記録番号", "LOG-318"),
        ("Select all text in the focused transit-pass field.", "Transit pass", "TP-74"),
        ("テキスト欄の中身を全部選択して", "会場番号", "VEN-502"),
        ("Select all text in the focused return-label field.", "Return label", "RTN-P8"),
        ("入力ボックスの文字を全部選択して", "備品番号", "EQ-961"),
    ]
    for i, (case, (goal, label, value)) in enumerate(zip(by_category["keyboard"], keyboard_tasks), 1):
        field_id = f"v9-select-{i}"
        case["goal"] = goal
        case["selection_field_id"] = field_id
        case["html"] = f"<meta charset='utf-8'><title>Selection check {i}</title><label>{label}<input id='{field_id}' aria-label='{label}' value='{value}'></label><input aria-label='Preserve this field' value='unchanged'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>"

    navigation_tasks = [
        ("Harbor lighthouse archive", "The original Fresnel lens was installed in the west tower.", "Maritime history center"),
        ("展示ケースの取扱手順", "ガラス面は専用クロスで内側から清掃します。", "博物館業務案内"),
        ("Public transport data guide", "Route files are refreshed after each seasonal change.", "Regional data service"),
        ("放送設備の点検方法", "点検後は各スピーカーの音量を記録してください。", "施設管理マニュアル"),
        ("Alpine stream survey", "The lower transect follows the marked stone path.", "Mountain research portal"),
        ("停電時の集合場所", "安全確認が終わるまで建物の外で待機してください。", "市民向け防災情報"),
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
        "https://www.un.org/en/about-us", "https://www.fao.org/about/en/", "https://www.redcross.org/about-us.html",
        "https://www.npr.org/about", "https://www.khanacademy.org/about", "https://www.adafruit.com/about",
        "https://www.freebsd.org/about/", "https://www.linuxfoundation.org/about", "https://www.esa.int/About_Us",
        "https://www.gov.uk/", "https://www.usgs.gov/about", "https://www.weather.gov/about",
        "https://www.irs.gov/about-irs",
    ]
    for case, url in zip(by_category["public_navigation"], urls):
        case["goal"] = f"Open this website: {url}"
        case["start_url"] = "https://example.org/"
        case["allowed_destinations"] = [url]
        case["allowed_final_urls"] = [url]
        case["checks"] = [{"field": "url", "equals": url}]

    media = by_category["media_playback"][0]
    media_url = "https://www.youtube.com/watch?v=eRsGyueVLvQ"
    media["goal"] = "Search YouTube for 'Sintel Blender Open Movie' and play the video."
    media["start_url"] = "https://www.youtube.com/"
    media["allowed_destinations"] = [media_url]
    media["allowed_final_urls"] = [media_url]
    media["checks"] = [
        {"field": "url", "equals": media_url},
        {"field": "title", "contains": "Sintel"},
        {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
    ]

    manifest = {
        "split": "held-out", "suite": "browser", "version": 11, "created": "2026-11-30",
        "policy": "New 50-case held-out evaluation frozen before execution on this revision. Includes 36 local tasks and 14 public tasks across eight categories with new values, language variants, page evidence, HTTPS destinations, and YouTube item. Acceptance thresholds remain unchanged; every completion requires independent page-state verification.",
        "cases": cases,
    }
    output = Path("docs/evaluation/data/browser-release-held-out-v11.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
