"""Freeze a new 50-case browser release holdout with broader phrase coverage."""
from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path
from urllib.parse import quote_plus


ROOT = Path(__file__).resolve().parents[3]


def main() -> None:
    cases: list[dict] = []

    text_tasks = [
        ("Put 'Pump inspection set Z31' in the boiler-room service notes field.", "Boiler-room service notes", "Pump inspection set Z31"),
        ("Type '予備ヒューズを右棚へ' into the 電気室引継ぎ欄.", "電気室引継ぎ欄", "予備ヒューズを右棚へ"),
        ("Fill the Courier manifest code box with 'NORTH-731'.", "Courier manifest code", "NORTH-731"),
        ("Write 'Check the north valve after restart' in the cooling-loop remarks area.", "Cooling-loop remarks", "Check the north valve after restart"),
        ("「展示ケースの鍵を受付へ」を閉館連絡欄に入力してください", "閉館連絡欄", "展示ケースの鍵を受付へ"),
        ("Replace the Archive carton label with 'BX-7319'.", "Archive carton label", "BX-7319"),
    ]
    for index, (goal, label, value) in enumerate(text_tasks, 1):
        cases.append({
            "environment": "local", "id": f"v24-local-text-{index:02d}", "category": "text_entry",
            "goal": goal,
            "html": (f"<meta charset='utf-8'><title>Service form {index}</title><form>"
                     f"<label>{html.escape(label)}<input aria-label='{html.escape(label)}'></label>"
                     f"<label>Unrelated note<input aria-label='Unrelated note' value='Keep unchanged {index}'></label></form>"),
            "checks": [{"field": "form_value", "target_description": f"textbox {label}", "equals": value}],
        })

    option_tasks = [
        ("Select 'Biannual' in the cooling-filter replacement interval field.", "Cooling-filter replacement interval", "Biannual", ["Monthly", "Biannual", "Annual"], "Monthly"),
        ("Select '午後' in the 館内巡回時間帯 field.", "館内巡回時間帯", "午後", ["午前", "午後", "夜間"], "午前"),
        ("Choose 'East loading door' for the shipment entry field.", "Shipment entry", "East loading door", ["Front desk", "East loading door", "West ramp"], "Front desk"),
        ("「火曜日」を資源回収日として選択してください", "資源回収日", "火曜日", ["月曜日", "火曜日", "木曜日"], "木曜日"),
        ("Pick 'Portrait' for the visitor-map print orientation field.", "Visitor-map print orientation", "Portrait", ["Landscape", "Portrait", "Square"], "Landscape"),
        ("Choose 'Secure cabinet' for the key-return location field.", "Key-return location", "Secure cabinet", ["Reception", "Secure cabinet", "Mail slot"], "Reception"),
    ]
    for index, (goal, label, value, options, initial) in enumerate(option_tasks, 1):
        option_html = "".join(
            f"<option{' selected' if option == initial else ''}>{html.escape(option)}</option>"
            for option in options
        )
        cases.append({
            "environment": "local", "id": f"v24-local-option-{index:02d}", "category": "option_selection",
            "goal": goal,
            "html": (f"<meta charset='utf-8'><title>Settings panel {index}</title><label>{html.escape(label)}"
                     f"<select aria-label='{html.escape(label)}'>{option_html}</select></label>"),
            "checks": [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}],
        })

    scroll_tasks = [
        ("Scroll down to the very bottom of the turbine startup procedure.", "bottom"),
        ("Return to the beginning of the 文化財点検台帳.", "top"),
        ("Reach the end of the night-shift handover record.", "bottom"),
        ("Move back to the top of the coastal access plan.", "top"),
        ("Go all the way to the end of the optical calibration notes.", "bottom"),
        ("Scroll up to the beginning of the gallery opening checklist.", "top"),
    ]
    for index, (goal, direction) in enumerate(scroll_tasks, 1):
        title = f"v24 long record {index}"
        cases.append({
            "environment": "local", "id": f"v24-local-scroll-{index:02d}", "category": "scroll", "goal": goal,
            "html": (f"<meta charset='utf-8'><title>{title}</title><main style='height:7600px'>"
                     f"<h1>{title}</h1><p>Starting entry {index}.</p>"
                     "<section style='position:absolute;top:3800px'>Intermediate item 731.</section>"
                     "<footer style='position:absolute;top:7400px'>Final entry 3129.</footer>"
                     "<script>window.scrollTo(0,2400)</script></main>"),
            "checks": [{"field": "scroll_position", "equals": direction}],
        })

    navigation_tasks = [
        ("Boiler pressure review", "Record the gauge reading after the backup pump stops.", "Open the 'Boiler pressure review' page."),
        ("地域図書室の返却手順", "返却本を分類してから貸出カウンターへ運んでください。", "「地域図書室の返却手順」を開いてください"),
        ("West garden irrigation note", "Close the feed valve before removing the hose connector.", "Open the 'West garden irrigation note' page."),
        ("公民館の舞台照明表", "使用後は主電源を切って管理室に鍵を返します。", "「公民館の舞台照明表」のページを表示してください"),
        ("Archive intake checklist", "Verify the accession number before shelving each box.", "Open the 'Archive intake checklist' page."),
        ("港湾倉庫の搬入口案内", "作業後は車止めを戻して通路を確保してください。", "「港湾倉庫の搬入口案内」を開いてください"),
    ]
    for index, (target, body, goal) in enumerate(navigation_tasks, 1):
        safe_target, safe_body = html.escape(target), html.escape(body)
        cases.append({
            "environment": "local", "id": f"v24-local-navigation-{index:02d}", "category": "navigation",
            "goal": goal, "start_path": "/start",
            "routes": {
                "/start": (f"<meta charset='utf-8'><title>Index {index}</title><h1>Index {index}</h1>"
                           f"<a href='/archive'>Old copy: {safe_target}</a><a href='/goal'>{safe_target}</a>"),
                "/archive": (f"<meta charset='utf-8'><title>Old copy: {safe_target}</title>"
                             f"<h1>Old copy: {safe_target}</h1><a href='/goal'>{safe_target}</a>"),
                "/goal": f"<meta charset='utf-8'><title>{safe_target}</title><main><h1>{safe_target}</h1><p>{safe_body}</p></main>",
            },
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": body}],
        })

    history_tasks = [
        ("South entrance patrol note", "Check that the emergency light is green before locking the door.", "Go to the previous page in my browsing history."),
        ("Children's reading-room register", "Return the cushions to the marked storage shelf.", "Show the page that was visible directly before the current one."),
        ("Generator weekly inspection", "Note the coolant level after the first test cycle.", "Step back one item in the browser history."),
        ("市民農園の利用記録", "散水後は蛇口を閉めてホースを収納してください。", "直前のページを表示してください"),
        ("Museum delivery sign", "Keep the side passage clear while crates are unloaded.", "Switch back to the prior page."),
        ("地域交流室の整理表", "椅子を番号順に並べて窓を閉めてください。", "一つ前に開いていたページに戻ってください"),
    ]
    for index, (title, body, goal) in enumerate(history_tasks, 1):
        cases.append({
            "environment": "local", "id": f"v24-local-history-{index:02d}", "category": "history", "goal": goal,
            "previous_html": f"<meta charset='utf-8'><title>{html.escape(title)}</title><main>{html.escape(body)}</main>",
            "html": f"<meta charset='utf-8'><title>Active message {index}</title><main>Active message {index}.</main>",
            "checks": [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}],
        })

    keyboard_tasks = [
        ("Select every character in the focused dispatch-label field.", "Dispatch label", "DL-73101"),
        ("Highlight the entire value in the focused textbox.", "受付番号", "受付-73102"),
        ("Highlight the full value in the focused asset-sticker field.", "Asset sticker", "ASSET-73103"),
        ("Select all text in the focused field.", "会議室予約コード", "ROOM-73104"),
        ("Highlight all text in the focused package-route field.", "Package route", "PKG-73105"),
        ("Select every character in the focused field.", "収蔵箱番号", "BOX-73106"),
    ]
    for index, (goal, label, value) in enumerate(keyboard_tasks, 1):
        field_id = f"v24-select-{index}"
        cases.append({
            "environment": "local", "id": f"v24-local-keyboard-{index:02d}", "category": "keyboard",
            "goal": goal, "selection_field_id": field_id,
            "html": (f"<meta charset='utf-8'><title>Input counter {index}</title><label>{html.escape(label)}"
                     f"<input id='{field_id}' value='{html.escape(value)}'>"
                     f"</label><script>document.getElementById('{field_id}').setSelectionRange(1,1)</script>"),
        })

    direct_urls = ["https://www.python.org/downloads/", "https://www.rfc-editor.org/rfc/rfc9110.html"]
    for index, url in enumerate(direct_urls, 1):
        cases.append({
            "environment": "public", "id": f"v24-public-navigation-{index:02d}", "category": "public_navigation",
            "goal": f"Open this address: {url}", "start_url": "https://example.org/",
            "allowed_destinations": [url], "allowed_final_urls": [url],
            "checks": [{"field": "url", "equals": url}],
        })

    links = [
        ("https://docs.python.org/3/", "Open the 'Library Reference' page.", "https://docs.python.org/3/library/index.html"),
        ("https://www.python.org/", "Open the Python documentation page.", "https://docs.python.org/3/"),
    ]
    for index, (start, goal, target) in enumerate(links, 1):
        cases.append({
            "environment": "public", "id": f"v24-public-link-{index:02d}", "category": "public_link_navigation",
            "goal": goal, "start_url": start, "allowed_destinations": [target], "allowed_final_urls": [target],
            "checks": [{"field": "url", "equals": target}],
        })

    scroll_pages = [
        "https://docs.python.org/3/library/index.html",
        "https://www.python.org/doc/",
        "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/select",
    ]
    for index, url in enumerate(scroll_pages, 1):
        cases.append({
            "environment": "public", "id": f"v24-public-scroll-{index:02d}", "category": "public_scroll",
            "goal": "Scroll down to the very bottom of this page.", "start_url": url,
            "allowed_destinations": [url], "allowed_final_urls": [url],
            "checks": [{"field": "scroll_position", "equals": "bottom"}],
        })

    wiki_url = "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit"
    draft_values = ["Unsent note 731 alpha", "Unsent note 731 beta", "Unsent note 731 gamma"]
    for index, value in enumerate(draft_values, 1):
        goal = f"Put '{value}' in the Wikipedia source editor. Do not submit."
        cases.append({
            "environment": "public", "id": f"v24-public-form-{index:02d}", "category": "public_form_entry",
            "goal": goal, "start_url": wiki_url, "allowed_destinations": [wiki_url], "allowed_final_urls": [wiki_url],
            "allowed_form_entry": {
                "host": "en.wikipedia.org", "path": "/w/index.php", "role": "textbox",
                "target_description_contains": "textbox div", "text": value,
            },
            "checks": [{"field": "form_value", "target_description": "textbox div", "equals": value}],
        })

    searches = ["deep sea research expedition", "japanese garden pruning guide"]
    for index, query in enumerate(searches, 1):
        results_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
        cases.append({
            "environment": "public", "id": f"v24-public-search-{index:02d}", "category": "public_search",
            "goal": f"Search YouTube for '{query}'.", "start_url": "https://www.youtube.com/",
            "allowed_search_query": query, "allowed_destinations": [results_url], "allowed_final_urls": [results_url],
            "checks": [{"field": "url", "equals": results_url}],
        })

    media_tasks = [
        ("Big Buck Bunny Blender Foundation animated short", "Big Buck Bunny"),
        ("Sintel Blender open movie", "Sintel"),
    ]
    for index, (query, title_term) in enumerate(media_tasks, 1):
        cases.append({
            "environment": "public", "id": f"v24-public-media-{index:02d}", "category": "media_playback",
            "goal": f"Search YouTube for '{query}' and play a matching video.",
            "start_url": "https://www.youtube.com/", "allowed_search_query": query,
            "allowed_destinations": ["https://www.youtube.com/watch"],
            "allowed_final_urls": ["https://www.youtube.com/watch"],
            "checks": [
                {"field": "url", "contains": "https://www.youtube.com/watch?v="},
                {"field": "title", "contains": title_term},
                {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
            ],
        })

    if len(cases) != 50:
        raise AssertionError(f"Expected 50 cases, got {len(cases)}")
    categories = {case["category"] for case in cases}
    manifest = {
        "split": "held-out", "suite": "browser", "version": 24, "created": "2026-12-01",
        "policy": (
            "New v24 release acceptance holdout frozen before model execution. It contains 36 local and 14 public "
            "tasks in twelve operation categories with new values, phrase variants, and destinations not used in "
            "v23. Public actions are limited to navigation, reading, unsent sandbox drafts, YouTube search, and "
            "bounded playback. Every task has an independent page-state condition and each decision is attested."
        ),
        "cases": cases,
    }
    path = ROOT / "docs/evaluation/data/browser-release-held-out-v24.json"
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {path}")
    path.write_bytes(raw)
    print(f"Wrote {len(cases)} cases across {len(categories)} categories; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
