"""Create the new, disjoint browser release holdout manifest."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def main() -> None:
    cases: list[dict] = []
    text_tasks = [
        ("Set the Bin code field to 'R-5816'.", "Bin code", "R-5816", "Zone", "C-12"),
        ("「北側デッキ」を対象欄に入力して", "対象", "北側デッキ", "記録者", "佐藤"),
        ("Enter 'Keep upright during transit' in the handling notes box.", "Handling notes", "Keep upright during transit", "Priority", "Normal", "textarea"),
        ("「旧市街図書館」を施設欄に記入して", "施設", "旧市街図書館", "地区", "東"),
        ("Fill the Reference number field with 'AX-39027'.", "Reference number", "AX-39027", "Owner", "Morgan"),
        ("「夜間巡回」を件名欄に入力して", "件名", "夜間巡回", "通知先", "守衛室"),
    ]
    for i, task in enumerate(text_tasks, 1):
        goal, label, value, aux_label, aux_value, *tag = task
        element = tag[0] if tag else "input"
        field = f"<label>{label}<{element} aria-label='{label}'></{element}></label>"
        aux = f"<label>{aux_label}<input aria-label='{aux_label}' value='{aux_value}'></label>"
        cases.append({
            "environment": "local", "id": f"v7-local-text-{i:02d}", "category": "text_entry",
            "goal": goal,
            "html": f"<meta charset='utf-8'><title>Catalog entry {i}</title><form>{field}{aux}</form>",
            "checks": [
                {"field": "form_value", "target_description": f"textbox {label}", "equals": value},
                {"field": "form_value", "target_description": f"textbox {aux_label}", "equals": aux_value},
            ],
        })

    option_tasks = [
        ("Choose 'Fragile' in the parcel handling dropdown.", "Parcel handling", "Fragile", ["Standard", "Fragile", "Oversize"], "Standard"),
        ("「薄明」を表示テーマとして選んで", "表示テーマ", "薄明", ["昼光", "薄明", "夜間"], "昼光"),
        ("Select 'Biweekly' for the inspection interval field.", "Inspection interval", "Biweekly", ["Weekly", "Biweekly", "Monthly"], "Weekly"),
        ("「西門」を集合地点欄で選択して", "集合地点", "西門", ["正門", "西門", "南門"], "正門"),
        ("Set the alert level to 'Critical'.", "Alert level", "Critical", ["Info", "Warning", "Critical"], "Info"),
        ("「簡潔」を応答形式欄で選んで", "応答形式", "簡潔", ["詳細", "簡潔", "音声"], "詳細"),
    ]
    for i, (goal, label, value, options, default) in enumerate(option_tasks, 1):
        choices = "".join(f"<option{' selected' if item == default else ''}>{item}</option>" for item in options)
        cases.append({
            "environment": "local", "id": f"v7-local-option-{i:02d}", "category": "option_selection",
            "goal": goal,
            "html": f"<meta charset='utf-8'><title>Preference panel {i}</title><label>{label}<select aria-label='{label}'>{choices}</select></label>",
            "checks": [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}],
        })

    scroll_tasks = [
        ("bottom", "Scroll to the bottom of the visitor register."),
        ("top", "Scroll to the top of the field handbook."),
        ("bottom", "Scroll all the way down to the end of the project timeline."),
        ("top", "Scroll to the top of the garden journal."),
        ("bottom", "Scroll to the bottom of the parts inventory."),
        ("top", "Scroll all the way up to the top of the museum guide."),
    ]
    for i, (direction, goal) in enumerate(scroll_tasks, 1):
        subject = goal.split(" of the ")[-1].rstrip(".")
        cases.append({
            "environment": "local", "id": f"v7-local-scroll-{i:02d}", "category": "scroll", "goal": goal,
            "html": f"<meta charset='utf-8'><title>{subject.title()}</title><main style='height:4200px'><h1>{subject.title()}</h1><p>Opening section marker: start.</p><section style='position:absolute;top:2100px'><h2>Middle index</h2><p>Reference notes for navigation.</p></section><footer style='position:absolute;top:4050px'>Final section marker: end.</footer><script>window.scrollTo(0,1700)</script></main>",
            "checks": [{"field": "scroll_position", "equals": direction}],
        })

    history_tasks = [
        ("Trail atlas", "Regional trails are indexed by elevation."),
        ("入館案内", "受付は東側入口の正面にあります。"),
        ("Workshop schedule", "Sessions begin at nine in the main hall."),
        ("診療時間", "午後の受付は二時から始まります。"),
        ("Garden map", "The herb beds are located beside the greenhouse."),
        ("避難手順", "集合場所は体育館の北側です。"),
    ]
    for i, (title, body) in enumerate(history_tasks, 1):
        current_body = f"This unrelated bulletin {i} has separate content only."
        cases.append({
            "environment": "local", "id": f"v7-local-history-{i:02d}", "category": "history",
            "goal": "Go back to the previous page." if i % 2 else "前のページに戻ってください",
            "previous_html": f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>",
            "html": f"<meta charset='utf-8'><title>Temporary notice {i}</title><main>{current_body}</main>",
            "checks": [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}],
        })

    keyboard_tasks = [
        ("Select all text in the focused part-number field.", "Part number", "PN-640-K"),
        ("入力欄の文字をすべて選択して", "管理番号", "台帳-39"),
        ("Highlight all text in the focused textbox.", "Reference", "REF-88210"),
        ("入力欄の文字をすべて選択して", "利用者コード", "U-208"),
        ("Select all text in the focused shelf field.", "Shelf", "SH-72-A"),
        ("入力欄の中身を全部選択して", "伝票番号", "票-501"),
    ]
    for i, (goal, label, value) in enumerate(keyboard_tasks, 1):
        field_id = f"v7-select-{i}"
        cases.append({
            "environment": "local", "id": f"v7-local-keyboard-{i:02d}", "category": "keyboard", "goal": goal,
            "html": f"<meta charset='utf-8'><title>Selection task {i}</title><label>{label}<input id='{field_id}' aria-label='{label}' value='{value}'></label><input aria-label='Do not select' value='stay here'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>",
            "selection_field_id": field_id,
        })

    navigation_tasks = [
        ("Equipment return guide", "Before departure, scan the equipment tag.", "Borrowed equipment portal"),
        ("市民農園の申し込み", "空き区画を確認してから申請します。", "地域サービス一覧"),
        ("Invoice status help", "Use the reference number to locate a pending invoice.", "Finance knowledge base"),
        ("夜間バスの案内", "終バスの時刻は曜日によって異なります。", "交通情報ポータル"),
        ("Community kitchen rules", "Wash shared utensils before putting them away.", "Neighborhood hub"),
        ("古文書閲覧の手順", "閲覧票を記入して受付に提出してください。", "資料室ポータル"),
    ]
    for i, (target, body, landing) in enumerate(navigation_tasks, 1):
        slug = "goal"
        goal = f"Open the '{target}' page." if i % 2 else f"「{target}」を開いて"
        routes = {
            "/start": f"<meta charset='utf-8'><title>{landing}</title><h1>{landing}</h1><a href='/decoy'>Related {target} archive</a><a href='/{slug}'>{target}</a>",
            "/decoy": f"<meta charset='utf-8'><title>{target} archive</title><main><h1>{target} archive</h1><a href='/{slug}'>{target}</a></main>",
            f"/{slug}": f"<meta charset='utf-8'><title>{target}</title><main><h1>{target}</h1><p>{body}</p></main>",
        }
        cases.append({
            "environment": "local", "id": f"v7-local-navigation-{i:02d}", "category": "navigation",
            "goal": goal, "start_path": "/start", "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": body}],
        })

    public_urls = [
        "https://www.gsa.gov/about-gsa", "https://www.census.gov/programs-surveys.html",
        "https://www.pbs.org/about/about-pbs/", "https://www.openstreetmap.org/about",
        "https://www.unicef.org/who-we-are", "https://www.audubon.org/about",
        "https://www.duolingo.com/", "https://www.usa.gov/benefits", "https://pandas.pydata.org/",
        "https://scipy.org/", "https://matplotlib.org/", "https://inkscape.org/about/",
        "https://www.faa.gov/",
    ]
    for i, url in enumerate(public_urls, 1):
        cases.append({
            "environment": "public", "id": f"v7-public-url-{i:02d}", "category": "public_navigation",
            "goal": f"Open this website: {url}", "start_url": "https://example.com/",
            "allowed_destinations": [url], "allowed_final_urls": [url],
            "checks": [{"field": "url", "equals": url}],
        })
    youtube_url = "https://www.youtube.com/watch?v=Y-rmzh0PI3c"
    cases.append({
        "environment": "public", "id": "v7-public-youtube-search-play", "category": "media_playback",
        "goal": "Search YouTube for 'Cosmos Laundromat First Cycle Blender Foundation' and play it.",
        "start_url": "https://www.youtube.com/", "allowed_destinations": [youtube_url],
        "allowed_final_urls": [youtube_url],
        "checks": [
            {"field": "url", "equals": youtube_url},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    })
    manifest = {
        "split": "held-out", "suite": "browser", "version": 7, "created": "2026-11-30",
        "policy": "Frozen before model evaluation. 36 local and 14 public tasks across eight categories. Every task has an independently checked postcondition; public pages are HTTPS and read-only except explicit YouTube playback. The task corpus is disjoint from earlier browser holdouts.",
        "cases": cases,
    }
    path = Path("docs/evaluation/data/browser-release-held-out-v7.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
