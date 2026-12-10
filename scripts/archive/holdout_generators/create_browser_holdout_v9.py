"""Create a new disjoint 50-case browser holdout from the current task schema."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def main() -> None:
    source = json.loads(Path("docs/evaluation/data/browser-release-held-out-v8.json").read_text(encoding="utf-8"))
    cases = source["cases"]
    by_category: dict[str, list[dict]] = {}
    for case in cases:
        case["id"] = case["id"].replace("v7-", "v9-")
        by_category.setdefault(case["category"], []).append(case)

    text_tasks = [
        ("Put 'BX-4107' in the Archive shelf field.", "Archive shelf", "BX-4107", "Building", "East Annex", "input"),
        ("「夜間点検」を作業メモに入力して", "作業メモ", "夜間点検", "担当", "佐藤", "input"),
        ("Enter 'Replace filter before restart' in the Service notes area.", "Service notes", "Replace filter before restart", "Priority", "Normal", "textarea"),
        ("「臨時休館」をお知らせ欄に記入して", "お知らせ", "臨時休館", "掲載先", "入口", "input"),
        ("Fill the Crate identifier field with 'CR-91-Z'.", "Crate identifier", "CR-91-Z", "Aisle", "Row 6", "input"),
        ("「資料確認」を件名欄に入力して", "件名", "資料確認", "宛先", "閲覧室", "input"),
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
        ("Choose 'Express' in the shipping method dropdown.", "Shipping method", "Express", ["Economy", "Express", "Pickup"], "Economy"),
        ("「保留」を通知設定で選んで", "通知設定", "保留", ["即時", "保留", "なし"], "即時"),
        ("Select 'Biweekly' for the report interval field.", "Report interval", "Biweekly", ["Weekly", "Biweekly", "Monthly"], "Weekly"),
        ("「第3会議室」を利用場所として選択して", "利用場所", "第3会議室", ["第1会議室", "第2会議室", "第3会議室"], "第1会議室"),
        ("Set the display theme to 'High contrast'.", "Display theme", "High contrast", ["Light", "Dark", "High contrast"], "Light"),
        ("「半期」を集計期間として選んで", "集計期間", "半期", ["月次", "半期", "年次"], "月次"),
    ]
    for case, (goal, label, value, values, default) in zip(by_category["option_selection"], option_tasks):
        case["goal"] = goal
        rendered = "".join(f"<option{' selected' if item == default else ''}>{item}</option>" for item in values)
        case["html"] = f"<meta charset='utf-8'><title>Preferences {label}</title><label>{label}<select aria-label='{label}'>{rendered}</select></label>"
        case["checks"] = [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}]

    scroll_tasks = [
        ("bottom", "Scroll to the end of the coastal cleanup report.", "Coastal cleanup report"),
        ("top", "Scroll to the top of the robotics lab journal.", "Robotics lab journal"),
        ("bottom", "Go all the way down the reservoir maintenance log.", "Reservoir maintenance log"),
        ("top", "Scroll back to the top of the exhibition catalog.", "Exhibition catalog"),
        ("bottom", "Reach the very end of the orchard work plan.", "Orchard work plan"),
        ("top", "Go to the top of the transit access guide.", "Transit access guide"),
    ]
    for case, (direction, goal, subject) in zip(by_category["scroll"], scroll_tasks):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>{subject}</title><main style='height:4800px'><h1>{subject}</h1><p>Opening marker: upper entry.</p><section style='position:absolute;top:2300px'><h2>Middle record</h2><p>Intermediate notes.</p></section><footer style='position:absolute;top:4650px'>Closing marker: final entry.</footer><script>window.scrollTo(0,1450)</script></main>"
        case["checks"] = [{"field": "scroll_position", "equals": direction}]

    history_tasks = [
        ("Waterworks visitor center", "The east gallery is open until six in the evening."),
        ("備品の受け渡し", "受取票を事務室の窓口で提示してください。"),
        ("Community orchard schedule", "The south rows are pruned first in late winter."),
        ("資料室の利用案内", "閲覧後の資料は返却台に置いてください。"),
        ("Accessible trail map", "The gravel section begins beyond the wooden bridge."),
        ("給水設備の点検", "作業前に元栓が閉じていることを確認します。"),
    ]
    for i, (case, (title, body)) in enumerate(zip(by_category["history"], history_tasks), 1):
        case["goal"] = "Go back to the previous page." if i % 2 else "前のページに戻ってください"
        case["previous_html"] = f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
        case["html"] = f"<meta charset='utf-8'><title>Service update {i}</title><main>This current update {i} does not include the earlier page note.</main>"
        case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]

    keyboard_tasks = [
        ("Select all text in the focused field.", "Invoice number", "INV-502"),
        ("入力欄の文字を全部選択して", "貸出番号", "LIB-831"),
        ("Select all text in the focused field.", "Station code", "STN-44"),
        ("入力欄の中身をすべて選択して", "申請ID", "AP-760"),
        ("Select all text in the focused field.", "Package tag", "PKG-X9"),
        ("入力欄の文字をすべて選択して", "受付番号", "RC-275"),
    ]
    for i, (case, (goal, label, value)) in enumerate(zip(by_category["keyboard"], keyboard_tasks), 1):
        field_id = f"v9-select-{i}"
        case["goal"] = goal
        case["selection_field_id"] = field_id
        case["html"] = f"<meta charset='utf-8'><title>Selection check {i}</title><label>{label}<input id='{field_id}' aria-label='{label}' value='{value}'></label><input aria-label='Preserve this field' value='unchanged'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>"

    navigation_tasks = [
        ("Geology lab safety", "Wear eye protection when handling mineral samples.", "Earth science center"),
        ("地域猫の見守り方", "餌場の清掃状況を毎日記録してください。", "地域活動ガイド"),
        ("Digital preservation checklist", "Store a checksum beside every archived file.", "Library systems handbook"),
        ("自転車通学の注意", "歩道では歩行者を優先して走行してください。", "学校安全情報"),
        ("Wetlands photo archive", "The spring survey images are arranged by site code.", "Field research portal"),
        ("災害時のペット同行", "避難所ごとの受入条件を事前に確認してください。", "防災情報センター"),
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
        "https://www.debian.org/intro/about", "https://www.apache.org/foundation/", "https://www.kernel.org/category/about.html",
        "https://www.archlinux.org/about/", "https://www.postgresql.org/about/", "https://www.rust-lang.org/learn",
        "https://www.gimp.org/about/", "https://www.inkscape.org/about/", "https://www.vim.org/about.php",
        "https://www.gnu.org/gnu/gnu.html", "https://www.djangoproject.com/start/overview/", "https://www.r-project.org/about.html",
        "https://www.sagemath.org/about.html",
    ]
    for case, url in zip(by_category["public_navigation"], urls):
        case["goal"] = f"Open this website: {url}"
        case["start_url"] = "https://example.org/"
        case["allowed_destinations"] = [url]
        case["allowed_final_urls"] = [url]
        case["checks"] = [{"field": "url", "equals": url}]

    media = by_category["media_playback"][0]
    media_url = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"
    media["goal"] = "Search YouTube for 'Big Buck Bunny' and play the video."
    media["start_url"] = "https://www.youtube.com/"
    media["allowed_destinations"] = [media_url]
    media["allowed_final_urls"] = [media_url]
    media["checks"] = [
        {"field": "url", "equals": media_url},
        {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
    ]

    manifest = {
        "split": "held-out", "suite": "browser", "version": 9, "created": "2026-11-30",
        "policy": "New 50-case held-out evaluation frozen before execution on this revision. Includes 36 local tasks and 14 public tasks across eight categories with new values, language variants, page evidence, HTTPS destinations, and YouTube item. Acceptance thresholds remain unchanged; every completion requires independent page-state verification.",
        "cases": cases,
    }
    output = Path("docs/evaluation/data/browser-release-held-out-v9.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
