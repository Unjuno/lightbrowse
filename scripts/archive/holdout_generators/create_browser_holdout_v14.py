"""Create a fresh, disjoint release browser holdout."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def main() -> None:
    source = json.loads(Path("docs/evaluation/data/browser-release-held-out-v8.json").read_text(encoding="utf-8"))
    by_category: dict[str, list[dict]] = {}
    for case in source["cases"]:
        case["id"] = case["id"].replace("v7-", "v14-")
        by_category.setdefault(case["category"], []).append(case)

    text_tasks = [
        ("Enter 'CRATE-804' in the Archive bin field.", "Archive bin", "CRATE-804", "Section", "East wing", "input"),
        ("「窓口移転」を引継ぎメモ欄に記入して", "引継ぎメモ", "窓口移転", "担当", "高橋", "input"),
        ("Fill the Generator notes field with 'Inspect the vent after cooling'.", "Generator notes", "Inspect the vent after cooling", "Room", "Annex 3", "textarea"),
        ("「展示替え」を連絡欄に入力して", "連絡", "展示替え", "掲示場所", "西入口", "input"),
        ("Put 'PALLET-7C-16' in the Dispatch label field.", "Dispatch label", "PALLET-7C-16", "Dock", "North gate", "input"),
        ("「定期点検済み」を申し送り事項に記入して", "申し送り事項", "定期点検済み", "記入者", "森", "textarea"),
    ]
    for case, (goal, label, value, other_label, other_value, tag) in zip(by_category["text_entry"], text_tasks):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>Entry {label}</title><form><label>{label}<{tag} aria-label='{label}'></{tag}></label><label>{other_label}<input aria-label='{other_label}' value='{other_value}'></label></form>"
        role = "textarea" if tag == "textarea" else "textbox"
        case["checks"] = [
            {"field": "form_value", "target_description": f"{role} {label}", "equals": value},
            {"field": "form_value", "target_description": f"textbox {other_label}", "equals": other_value},
        ]

    option_tasks = [
        ("Select 'Electric cargo bike' in the delivery vehicle field.", "Delivery vehicle", "Electric cargo bike", ["Panel van", "Electric cargo bike", "Hand cart"], "Panel van"),
        ("「午前10時」を相談予約時間として選んで", "相談予約時間", "午前10時", ["午前9時", "午前10時", "午後1時"], "午前9時"),
        ("Choose 'Twelve months' in the backup retention field.", "Backup retention", "Twelve months", ["Three months", "Six months", "Twelve months"], "Three months"),
        ("「南側受付」を集合場所として選択して", "集合場所", "南側受付", ["東門", "南側受付", "駐車場"], "東門"),
        ("Set the chart orientation to 'Landscape wide'.", "Chart orientation", "Landscape wide", ["Portrait", "Landscape narrow", "Landscape wide"], "Portrait"),
        ("「隔週金曜日」を巡回日として選んで", "巡回日", "隔週金曜日", ["毎週水曜", "隔週金曜日", "月末"], "毎週水曜"),
    ]
    for case, (goal, label, value, values, default) in zip(by_category["option_selection"], option_tasks):
        case["goal"] = goal
        rendered = "".join(f"<option{' selected' if item == default else ''}>{item}</option>" for item in values)
        case["html"] = f"<meta charset='utf-8'><title>Preference {label}</title><label>{label}<select aria-label='{label}'>{rendered}</select></label>"
        case["checks"] = [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}]

    scroll_tasks = [
        ("bottom", "Scroll to the bottom of the harbor maintenance log.", "Harbor maintenance log"),
        ("top", "Scroll to the top of the greenhouse planting index.", "Greenhouse planting index"),
        ("bottom", "Reach the very bottom of the observatory operations report.", "Observatory operations report"),
        ("top", "Scroll all the way back to the top of the museum access guide.", "Museum access guide"),
        ("bottom", "Go to the end of the reservoir inspection readings.", "Reservoir inspection readings"),
        ("top", "Return to the beginning of the library evacuation plan.", "Library evacuation plan"),
    ]
    for case, (direction, goal, subject) in zip(by_category["scroll"], scroll_tasks):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>{subject}</title><main style='height:5600px'><h1>{subject}</h1><p>Opening marker: initial record.</p><section style='position:absolute;top:2700px'><h2>Intermediate entry</h2><p>Middle notes.</p></section><footer style='position:absolute;top:5450px'>Closing marker: final record.</footer><script>window.scrollTo(0,1770)</script></main>"
        case["checks"] = [{"field": "scroll_position", "equals": direction}]

    history_tasks = [
        ("Fire lookout radio checks", "The handheld radio is charged before each overnight watch.", "Return to the page you opened just before this one."),
        ("展示ケースの清掃方法", "ガラス面は乾いた布で拭き、留め具を確実に戻します。", "ひとつ前に見ていたページに戻ってください"),
        ("Community seed library", "Return unused packets to the labeled drawer after planting.", "Navigate back to the previous page."),
        ("避難経路図の更新", "新しい案内図は各階の掲示板に貼り替えてください。", "直前に見ていたページへ戻ってください"),
        ("Canal lock service calendar", "Technicians reserve the east chamber for monthly checks.", "Go back to the immediately preceding page."),
        ("貸出用プロジェクター", "使用後は本体と電源コードを受付へお戻しください。", "この前に表示したページに戻ってください"),
    ]
    for i, (case, (title, body, goal)) in enumerate(zip(by_category["history"], history_tasks), 1):
        case["goal"] = goal
        case["previous_html"] = f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
        case["html"] = f"<meta charset='utf-8'><title>Follow-up notice {i}</title><main>This follow-up notice {i} does not contain the earlier subject.</main>"
        case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]

    keyboard_tasks = [
        ("Select the entire value in the focused compressor-ID field.", "Compressor ID", "CP-618"),
        ("入力欄の中の文字をすべて選択してください", "点検番号", "IN-526"),
        ("Highlight all text in the focused cabinet field.", "Cabinet", "CB-309"),
        ("テキストフィールドの内容を全部選択して", "備品コード", "EQ-741"),
        ("Select the complete text in the focused valve field.", "Valve", "VL-284"),
        ("入力ボックス内をすべて選択してください", "保管票", "ST-963"),
    ]
    for i, (case, (goal, label, value)) in enumerate(zip(by_category["keyboard"], keyboard_tasks), 1):
        field_id = f"v14-select-{i}"
        case["goal"] = goal
        case["selection_field_id"] = field_id
        case["html"] = f"<meta charset='utf-8'><title>Highlight check {i}</title><label>{label}<input id='{field_id}' aria-label='{label}' value='{value}'></label><input aria-label='Preserve this value' value='keep-me'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>"

    navigation_tasks = [
        ("Cedar bridge inspection", "The western bearing was replaced during the October maintenance visit.", "County infrastructure index"),
        ("収蔵庫の温度管理", "記録表には毎朝の室温と湿度を記入してください。", "歴史資料の保全ガイド"),
        ("Neighborhood tool lending", "Members return the hedge trimmer to the locked cabinet after use.", "Community workshop directory"),
        ("夜間受付の連絡方法", "緊急時は内線番号を確認して当直者へ連絡します。", "文化会館の利用案内"),
        ("Estuary trail conditions", "The western boardwalk is temporarily closed during repairs.", "Regional nature reserve"),
        ("舞台幕の点検記録", "左右のワイヤーに緩みがないか月に一度確認してください。", "劇場設備の管理資料"),
    ]
    for case, (target, body, landing) in zip(by_category["navigation"], navigation_tasks):
        case["goal"] = f"Open the '{target}' page." if target.isascii() else f"「{target}」のページを開いて"
        case["start_path"] = "/start"
        case["routes"] = {
            "/start": f"<meta charset='utf-8'><title>{landing}</title><h1>{landing}</h1><a href='/decoy'>Archived note about {target}</a><a href='/goal'>{target}</a>",
            "/decoy": f"<meta charset='utf-8'><title>Archived {target}</title><main><h1>Archived {target}</h1><a href='/goal'>{target}</a></main>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><main><h1>{target}</h1><p>{body}</p></main>",
        }
        case["checks"] = [{"field": "title", "equals": target}, {"field": "page_text", "contains": body}]

    urls = [
        "https://www.medicare.gov/about-us", "https://www.nimh.nih.gov/about",
        "https://www.archives.gov/founding-docs", "https://www.supremecourt.gov/about/",
        "https://www.federalreserve.gov/aboutthefed.htm", "https://www.sba.gov/about-sba/",
        "https://www.python.org/about/", "https://www.fao.org/about/about-fao/en/",
        "https://www.govinfo.gov/about", "https://www.nationalgeographic.com/impact/",
        "https://www.nasa.gov/technology/", "https://www.nps.gov/findapark/index.htm",
        "https://www.whitehouse.gov/administration/",
    ]
    for case, url in zip(by_category["public_navigation"], urls):
        case["goal"] = f"Open this website: {url}"
        case["start_url"] = "https://example.org/"
        case["allowed_destinations"] = [url]
        case["allowed_final_urls"] = [url]
        case["checks"] = [{"field": "url", "equals": url}]

    media = by_category["media_playback"][0]
    media["goal"] = "Search YouTube for 'Caminandes Llamigos Blender Studio' and play a matching video."
    media["start_url"] = "https://www.youtube.com/"
    media["allowed_destinations"] = ["https://www.youtube.com/watch"]
    media["allowed_final_urls"] = ["https://www.youtube.com/watch"]
    media["checks"] = [
        {"field": "url", "contains": "https://www.youtube.com/watch?v="},
        {"field": "title", "contains": "Caminandes"},
        {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
    ]

    manifest = {
        "split": "held-out", "suite": "browser", "version": 14, "created": "2026-11-30",
        "policy": "New 50-case held-out evaluation frozen before execution on the post-scroll-candidate-pruning revision. Contains 36 local and 14 public tasks across eight categories, with disjoint local inputs, page evidence, and public destinations. Public URLs preflighted before freeze. The D1 model may select any matching video; success requires a YouTube watch URL, matching subject in title, and independent playback-clock advancement. Every completion is independently checked.",
        "cases": source["cases"],
    }
    output = Path("docs/evaluation/data/browser-release-held-out-v14.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.write_bytes(raw)
    print(f"{len(manifest['cases'])} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
