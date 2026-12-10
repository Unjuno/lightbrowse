"""Create a fresh, disjoint release browser holdout."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def main() -> None:
    source = json.loads(Path("docs/evaluation/data/browser-release-held-out-v8.json").read_text(encoding="utf-8"))
    by_category: dict[str, list[dict]] = {}
    for case in source["cases"]:
        case["id"] = case["id"].replace("v7-", "v13-")
        by_category.setdefault(case["category"], []).append(case)

    text_tasks = [
        ("Enter 'INV-5731' in the Ledger tag field.", "Ledger tag", "INV-5731", "Department", "Repairs", "input"),
        ("「搬入確認」を予定メモ欄に記入して", "予定メモ", "搬入確認", "担当部署", "展示係", "input"),
        ("Fill the Compressor notes field with 'Check coupling after startup'.", "Compressor notes", "Check coupling after startup", "Location", "Boiler room", "textarea"),
        ("「受付時間変更」を案内欄に入力して", "案内", "受付時間変更", "掲示先", "正面窓口", "input"),
        ("Put 'SHELF-4B-29' in the Storage marker field.", "Storage marker", "SHELF-4B-29", "Floor", "Mezzanine", "input"),
        ("「再点検予定」を記録事項に記入して", "記録事項", "再点検予定", "確認者", "井上", "textarea"),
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
        ("Select 'Refrigerated van' in the shipping method field.", "Shipping method", "Refrigerated van", ["Flatbed", "Refrigerated van", "Pickup"], "Flatbed"),
        ("「午後4時以降」を電話希望時間として選んで", "電話希望時間", "午後4時以降", ["午前中", "午後4時以降", "終日"], "午前中"),
        ("Choose 'Five years' in the archive retention schedule field.", "Archive retention schedule", "Five years", ["One year", "Three years", "Five years"], "One year"),
        ("「西棟1階」を受け渡し場所として選択して", "受け渡し場所", "西棟1階", ["東棟1階", "西棟1階", "倉庫"], "東棟1階"),
        ("Set the report layout to 'Wide landscape'.", "Report layout", "Wide landscape", ["Portrait", "Square", "Wide landscape"], "Portrait"),
        ("「毎月第3火曜日」を作業日として選んで", "作業日", "毎月第3火曜日", ["毎週月曜", "毎月第3火曜日", "必要時"], "毎週月曜"),
    ]
    for case, (goal, label, value, values, default) in zip(by_category["option_selection"], option_tasks):
        case["goal"] = goal
        rendered = "".join(f"<option{' selected' if item == default else ''}>{item}</option>" for item in values)
        case["html"] = f"<meta charset='utf-8'><title>Preference {label}</title><label>{label}<select aria-label='{label}'>{rendered}</select></label>"
        case["checks"] = [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}]

    scroll_tasks = [
        ("bottom", "Scroll to the bottom of the tram repair diary.", "Tram repair diary"),
        ("top", "Scroll to the top of the orchard map index.", "Orchard map index"),
        ("bottom", "Reach the very bottom of the laboratory safety report.", "Laboratory safety report"),
        ("top", "Scroll all the way back to the top of the volunteer handbook.", "Volunteer handbook"),
        ("bottom", "Go to the end of the rainfall measurements.", "Rainfall measurements"),
        ("top", "Return to the beginning of the visitor parking guide.", "Visitor parking guide"),
    ]
    for case, (direction, goal, subject) in zip(by_category["scroll"], scroll_tasks):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>{subject}</title><main style='height:5600px'><h1>{subject}</h1><p>Opening marker: initial record.</p><section style='position:absolute;top:2700px'><h2>Intermediate entry</h2><p>Middle notes.</p></section><footer style='position:absolute;top:5450px'>Closing marker: final record.</footer><script>window.scrollTo(0,1770)</script></main>"
        case["checks"] = [{"field": "scroll_position", "equals": direction}]

    history_tasks = [
        ("Mountain rescue equipment", "The locator beacon is checked before each winter patrol."),
        ("会議室の原状回復", "机と椅子を利用前の配置に戻してください。"),
        ("Wetland bird survey", "Observers record the tide level beside each count."),
        ("音響卓の保管手順", "電源を切ってから保護カバーを取り付けます。"),
        ("Community repair calendar", "Volunteers can reserve a workbench for two hours."),
        ("来館者用車いす", "利用後は入口横の充電場所にお戻しください。"),
    ]
    for i, (case, (title, body)) in enumerate(zip(by_category["history"], history_tasks), 1):
        case["goal"] = "Go back to the page visited immediately before this one." if i % 2 else "一つ前のページに戻ってください"
        case["previous_html"] = f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
        case["html"] = f"<meta charset='utf-8'><title>Follow-up notice {i}</title><main>This follow-up notice {i} does not contain the earlier subject.</main>"
        case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]

    keyboard_tasks = [
        ("Select the entire value in the focused turbine-ID field.", "Turbine ID", "TB-943"),
        ("入力フィールドの文字をすべて選択してください", "申請番号", "AP-781"),
        ("Highlight all text in the focused locker field.", "Locker", "LK-205"),
        ("テキスト欄の文字をすべて選択して", "備蓄札", "PRV-62"),
        ("Select the complete text in the focused shelf field.", "Shelf", "SH-417"),
        ("入力ボックスの中身を全て選択してください", "貸出票", "LN-358"),
    ]
    for i, (case, (goal, label, value)) in enumerate(zip(by_category["keyboard"], keyboard_tasks), 1):
        field_id = f"v13-select-{i}"
        case["goal"] = goal
        case["selection_field_id"] = field_id
        case["html"] = f"<meta charset='utf-8'><title>Highlight check {i}</title><label>{label}<input id='{field_id}' aria-label='{label}' value='{value}'></label><input aria-label='Preserve this value' value='keep-me'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>"

    navigation_tasks = [
        ("Riverside pump house", "The intake screen was replaced during the September service visit.", "Municipal water archive"),
        ("展示照明の点灯時間", "閉館後は舞台照明と展示灯を順番に消してください。", "文化施設の管理案内"),
        ("Community garden compost guide", "Finished compost is ready when the original material is no longer visible.", "Local growing resource"),
        ("来客用Wi-Fiの接続方法", "接続先一覧から施設名を選んで案内カードの番号を入力します。", "施設利用サポート"),
        ("Coastal footpath access", "The northern gate is closed during high-water warnings.", "Regional walking network"),
        ("救護備品の補充記録", "未使用の手袋と消毒用品を棚の記録表に記入してください。", "イベント運営資料"),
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
        "https://www.rspb.org.uk/about-the-rspb", "https://www.rijksmuseum.nl/en/about-us",
        "https://www.nasa.gov/learning-resources/", "https://www.nist.gov/publications",
        "https://www.iana.org/domains/reserved", "https://www.unicef.org/stories",
        "https://www.uscourts.gov/about-federal-courts", "https://www.house.gov/representatives",
        "https://www.shopify.com/partners", "https://www.itu.int/en/Pages/default.aspx",
        "https://www.worldbank.org/en/about/leadership", "https://www.cam.ac.uk/about-the-university",
        "https://www.unicef.org/reports",
    ]
    for case, url in zip(by_category["public_navigation"], urls):
        case["goal"] = f"Open this website: {url}"
        case["start_url"] = "https://example.org/"
        case["allowed_destinations"] = [url]
        case["allowed_final_urls"] = [url]
        case["checks"] = [{"field": "url", "equals": url}]

    media = by_category["media_playback"][0]
    media["goal"] = "Search YouTube for 'WING IT Blender Open Movie Blender Studio' and play a matching video."
    media["start_url"] = "https://www.youtube.com/"
    media["allowed_destinations"] = ["https://www.youtube.com/watch"]
    media["allowed_final_urls"] = ["https://www.youtube.com/watch"]
    media["checks"] = [
        {"field": "url", "contains": "https://www.youtube.com/watch?v="},
        {"field": "title", "contains": "WING IT"},
        {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
    ]

    manifest = {
        "split": "held-out", "suite": "browser", "version": 13, "created": "2026-11-30",
        "policy": "New 50-case held-out evaluation frozen before execution on this revision. Contains 36 local and 14 public tasks across eight categories, with novel local inputs, page evidence, public destinations, and a novel YouTube search. Public URLs preflighted before freeze. The D1 model may select any matching video; success requires a YouTube watch URL, matching subject in title, and independent playback-clock advancement. Every completion is independently checked.",
        "cases": source["cases"],
    }
    output = Path("docs/evaluation/data/browser-release-held-out-v13.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.write_bytes(raw)
    print(f"{len(manifest['cases'])} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
