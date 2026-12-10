"""Freeze a fresh, disjoint 50-task browser acceptance set."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path


def main() -> None:
    previous = json.loads(
        Path("docs/evaluation/data/browser-release-held-out-v14.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(previous["cases"])
    by_category: dict[str, list[dict]] = {}
    for case in cases:
        case["id"] = case["id"].replace("v14-", "v15-")
        by_category.setdefault(case["category"], []).append(case)

    text_tasks = [
        ("Enter 'RACK-219' in the Equipment tag field.", "Equipment tag", "RACK-219", "Storage room", "Level 3", "input"),
        ("Enter '報知器の作動確認済み' in the 引継ぎメモ field.", "引継ぎメモ", "報知器の作動確認済み", "担当班", "東棟", "contenteditable"),
        ("Fill the Pump inspection notes field with 'Replace gasket before restart'.", "Pump inspection notes", "Replace gasket before restart", "Work order", "WO-582", "textarea"),
        ("Enter '字幕修正の確認待ち' in the レビュー欄 field.", "レビュー欄", "字幕修正の確認待ち", "公開状態", "下書き", "input"),
        ("Write 'Archive the signed agreement' in the closing checklist editor.", "Closing checklist editor", "Archive the signed agreement", "Project", "Lighthouse", "contenteditable"),
        ("Put 'CABINET-44B' in the inventory marker field.", "Inventory marker", "CABINET-44B", "Building", "West annex", "input"),
    ]
    for case, (goal, label, value, other_label, other_value, tag) in zip(by_category["text_entry"], text_tasks):
        case["goal"] = goal
        if tag == "contenteditable":
            editor = f"<div contenteditable='true' role='textbox' aria-label='{label}'></div>"
            role = "contenteditable"
        else:
            editor = f"<{tag} aria-label='{label}'></{tag}>"
            role = "textarea" if tag == "textarea" else "textbox"
        case["html"] = (
            f"<meta charset='utf-8'><title>Entry {label}</title><form>"
            f"<label>{label}{editor}</label>"
            f"<label>{other_label}<input aria-label='{other_label}' value='{other_value}'></label></form>"
        )
        case["checks"] = [
            {"field": "form_value", "target_description": f"{role} {label}", "equals": value},
            {"field": "form_value", "target_description": f"textbox {other_label}", "equals": other_value},
        ]

    option_tasks = [
        ("Set the sample carrier to 'Blue insulated case'.", "Sample carrier", "Blue insulated case", ["Foam sleeve", "Blue insulated case", "Metal tray"], "Foam sleeve"),
        ("「第3会議室」を打合せ場所として選択して", "打合せ場所", "第3会議室", ["第1会議室", "第3会議室", "オンライン"], "第1会議室"),
        ("Choose 'Biweekly' in the Report schedule field.", "Report schedule", "Biweekly", ["Daily", "Weekly", "Biweekly"], "Weekly"),
        ("「西側入口」を搬入経路として選択してください", "搬入経路", "西側入口", ["正面玄関", "西側入口", "地下通路"], "正面玄関"),
        ("Choose 'Plain text UTF-8' in the Export format field.", "Export format", "Plain text UTF-8", ["Rich text", "Plain text UTF-8", "PDF"], "Rich text"),
        ("「午後4時半」を受取時間として選択して", "受取時間", "午後4時半", ["午後3時", "午後4時半", "午後6時"], "午後3時"),
    ]
    for case, (goal, label, value, values, default) in zip(by_category["option_selection"], option_tasks):
        case["goal"] = goal
        rendered = "".join(f"<option{' selected' if item == default else ''}>{item}</option>" for item in values)
        case["html"] = f"<meta charset='utf-8'><title>Preference {label}</title><label>{label}<select aria-label='{label}'>{rendered}</select></label>"
        case["checks"] = [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}]

    scroll_tasks = [
        ("bottom", "Scroll to the bottom of the aircraft maintenance ledger.", "Aircraft maintenance ledger"),
        ("top", "Return to the beginning of the alpine weather archive.", "Alpine weather archive"),
        ("bottom", "Reach the end of the community garden planting journal.", "Community garden planting journal"),
        ("top", "Go back to the top of the lighthouse safety handbook.", "Lighthouse safety handbook"),
        ("bottom", "Scroll all the way down to the final entry in the water quality log.", "Water quality log"),
        ("top", "Scroll to the top of the theatre equipment register.", "Theatre equipment register"),
    ]
    for case, (direction, goal, subject) in zip(by_category["scroll"], scroll_tasks):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>{subject}</title><main style='height:6500px'><h1>{subject}</h1><p>Opening entry: intake record 001.</p><section style='position:absolute;top:3200px'><h2>Midpoint entry</h2><p>Maintenance record 164.</p></section><footer style='position:absolute;top:6350px'>Final entry: close-out record 329.</footer><script>window.scrollTo(0,2310)</script></main>"
        case["checks"] = [{"field": "scroll_position", "equals": direction}]

    history_tasks = [
        ("Water tower inspection", "The north ladder was secured after the annual inspection.", "Please go back to the page visited immediately before this one."),
        ("収蔵品の梱包手順", "緩衝材を作品の角に合わせ、箱の中で動かないよう固定します。", "ひとつ前に見ていたページに戻ってください。"),
        ("Regional trail closures", "The footbridge remains closed until the handrail repair is finished.", "Please go back to the immediately preceding page."),
        ("市民講座の申込案内", "受付票に氏名と希望する講座名を記入してください。", "Please navigate back to the previous page."),
        ("Solar array service notes", "Isolate the inverter before replacing the inspection cover.", "Return to the previously visited page."),
        ("貸出工具の返却場所", "電動ドリルは充電器と一緒に工具庫へ戻してください。", "Please go back to the previously visited page."),
    ]
    for index, (case, (title, body, goal)) in enumerate(zip(by_category["history"], history_tasks), 1):
        case["goal"] = goal
        case["previous_html"] = f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
        case["html"] = f"<meta charset='utf-8'><title>Service notice {index}</title><main>This notice {index} contains a different subject and instruction.</main>"
        case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]

    keyboard_tasks = [
        ("Select the entire value in the focused calibration-code field.", "Calibration code", "CAL-853"),
        ("入力欄の文字をすべて選択してください", "受付番号", "RC-391"),
        ("Highlight the complete text in the focused specimen field", "Specimen", "SP-704"),
        ("Select all the text in the focused asset-tag field.", "Asset tag", "BI-625"),
        ("Please highlight all text in the focused turbine field.", "Turbine", "TB-918"),
        ("Select all text in the focused archive field.", "Archive code", "ST-437"),
    ]
    for index, (case, (goal, label, value)) in enumerate(zip(by_category["keyboard"], keyboard_tasks), 1):
        field_id = f"v15-select-{index}"
        case["goal"] = goal
        case["selection_field_id"] = field_id
        case["html"] = f"<meta charset='utf-8'><title>Selection check {index}</title><label>{label}<input id='{field_id}' aria-label='{label}' value='{value}'></label><input aria-label='Preserve this value' value='leave-unchanged'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>"

    navigation_tasks = [
        ("Wetland bird count", "The volunteers recorded twelve herons at the south inlet.", "Nature reserve field notes"),
        ("音響機材の保管", "使用後はマイクとケーブルを番号順にケースへ戻してください。", "文化施設運営マニュアル"),
        ("Mountain rescue supplies", "Replace the foil blankets after each training exercise.", "Outdoor safety resources"),
        ("防災倉庫の点検", "消火器の封印と懐中電灯の電池を確認してください。", "地区防災のお知らせ"),
        ("Canal footpath update", "The eastern path is open while the west ramp is repaired.", "Regional waterways guide"),
        ("図書室の返却方法", "閉館後は本を返却ポストに入れてください。", "学習センター利用案内"),
    ]
    for case, (target, body, landing) in zip(by_category["navigation"], navigation_tasks):
        case["goal"] = f"Open the '{target}' page." if target.isascii() else f"「{target}」のページを開いてください"
        case["start_path"] = "/start"
        case["routes"] = {
            "/start": f"<meta charset='utf-8'><title>{landing}</title><h1>{landing}</h1><a href='/decoy'>Archived reference about {target}</a><a href='/goal'>{target}</a>",
            "/decoy": f"<meta charset='utf-8'><title>Archived {target}</title><main><h1>Archived {target}</h1><a href='/goal'>{target}</a></main>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><main><h1>{target}</h1><p>{body}</p></main>",
        }
        case["checks"] = [{"field": "title", "equals": target}, {"field": "page_text", "contains": body}]

    urls = [
        "https://docs.python.org/3/tutorial/index.html",
        "https://developer.mozilla.org/en-US/docs/Web/API/Intersection_Observer_API",
        "https://www.rust-lang.org/tools/install",
        "https://go.dev/doc/tutorial/getting-started",
        "https://developer.mozilla.org/en-US/docs/Web/HTML/Element/form",
        "https://www.w3.org/WAI/fundamentals/accessibility-intro/",
        "https://www.typescriptlang.org/docs/",
        "https://docs.djangoproject.com/en/stable/intro/tutorial01/",
        "https://fastapi.tiangolo.com/tutorial/",
        "https://www.python.org/community/",
        "https://www.gnu.org/philosophy/free-sw.html",
        "https://www.kernel.org/doc/html/latest/",
        "https://www.rfc-editor.org/about/",
    ]
    canonical_urls = {
        "https://www.rust-lang.org/tools/install": "https://rust-lang.org/tools/install/",
        "https://developer.mozilla.org/en-US/docs/Web/HTML/Element/form": "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form",
        "https://docs.djangoproject.com/en/stable/intro/tutorial01/": "https://docs.djangoproject.com/en/6.1/intro/tutorial01/",
        "https://www.rfc-editor.org/about/": "https://www.rfc-editor.org/about/rfc-editor/",
    }
    for case, url in zip(by_category["public_navigation"], urls):
        case["goal"] = f"Open this website: {url}"
        case["start_url"] = "https://example.org/"
        case["allowed_destinations"] = [url]
        final_url = canonical_urls.get(url, url)
        case["allowed_final_urls"] = [final_url]
        case["checks"] = [{"field": "url", "equals": final_url}]

    media = by_category["media_playback"][0]
    media["goal"] = "Search YouTube for 'Tears of Steel Blender Foundation' and play a matching video."
    media["start_url"] = "https://www.youtube.com/"
    media["allowed_destinations"] = ["https://www.youtube.com/watch"]
    media["allowed_final_urls"] = ["https://www.youtube.com/watch"]
    media["checks"] = [
        {"field": "url", "contains": "https://www.youtube.com/watch?v="},
        {"field": "title", "contains": "Tears of Steel"},
        {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
    ]

    manifest = {
        "split": "held-out",
        "suite": "browser",
        "version": 15,
        "created": "2026-12-01",
        "policy": (
            "Fresh 50-task held-out browser acceptance set frozen before execution. "
            "Contains 36 local and 14 public tasks across eight categories, with new exact goals, "
            "form values, fixture content, public destinations, and YouTube media query relative to v14. "
            "Every result is independently checked against page or player state; D1 completion claims do not count."
        ),
        "cases": cases,
    }
    output = Path("docs/evaluation/data/browser-release-held-out-v15.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
