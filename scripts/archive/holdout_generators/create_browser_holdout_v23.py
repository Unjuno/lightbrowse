"""Freeze a diverse 50-case browser holdout with operation coverage on public sites."""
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
        ("Put 'Inspection batch Q22-01' in the Crane inspection notes field.", "Crane inspection notes", "Inspection batch Q22-01"),
        ("Type '灯具番号 L-220' into the 倉庫メモ欄.", "倉庫メモ欄", "灯具番号 L-220"),
        ("Fill the Dispatch reference box with 'Route Delta 22'.", "Dispatch reference", "Route Delta 22"),
        ("Write 'Verify seal after cooling' in the Vessel service notes area.", "Vessel service notes", "Verify seal after cooling"),
        ("「予備鍵を保管」を設備連絡欄に入力してください", "設備連絡欄", "予備鍵を保管"),
        ("Replace the Archive shelf tag with 'AR-2206'.", "Archive shelf tag", "AR-2206"),
    ]
    for index, (goal, label, value) in enumerate(text_tasks, 1):
        cases.append({
            "environment": "local", "id": f"v23-local-text-{index:02d}", "category": "text_entry",
            "goal": goal,
            "html": (f"<meta charset='utf-8'><title>Work card {index}</title><form>"
                     f"<label>{html.escape(label)}<input aria-label='{html.escape(label)}'></label>"
                     f"<label>Reference {index}<input aria-label='Reference {index}' value='Keep {index}'></label></form>"),
            "checks": [{"field": "form_value", "target_description": f"textbox {label}", "equals": value}],
        })

    option_tasks = [
        ("Select 'Quarterly' in the air-filter service interval field.", "Air-filter service interval", "Quarterly", ["Monthly", "Quarterly", "Annual"], "Monthly"),
        ("Select '夜間' in the inspection shift field.", "inspection shift", "夜間", ["昼間", "夕方", "夜間"], "昼間"),
        ("Choose 'North annex' for the delivery entrance field.", "Delivery entrance", "North annex", ["Main gate", "North annex", "Loading bay"], "Main gate"),
        ("「水曜日」を搬出曜日として選択してください", "搬出曜日", "水曜日", ["月曜日", "水曜日", "金曜日"], "金曜日"),
        ("Pick 'Landscape' for the evacuation-map print layout field.", "Evacuation-map print layout", "Landscape", ["Portrait", "Landscape", "Square"], "Portrait"),
        ("Choose 'Cold storage' as the sample destination field.", "Sample destination", "Cold storage", ["Lab bench", "Cold storage", "Archive room"], "Lab bench"),
    ]
    for index, (goal, label, value, options, initial) in enumerate(option_tasks, 1):
        option_html = "".join(
            f"<option{' selected' if option == initial else ''}>{html.escape(option)}</option>"
            for option in options
        )
        cases.append({
            "environment": "local", "id": f"v23-local-option-{index:02d}", "category": "option_selection",
            "goal": goal,
            "html": (f"<meta charset='utf-8'><title>Control panel {index}</title><label>{html.escape(label)}"
                     f"<select aria-label='{html.escape(label)}'>{option_html}</select></label>"),
            "checks": [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}],
        })

    scroll_tasks = [
        ("Scroll to the bottom of the loading-bay procedure.", "bottom"),
        ("Return to the top of the 施設点検一覧.", "top"),
        ("Reach the end of the records-retention schedule.", "bottom"),
        ("Scroll to the beginning of the winter-route plan.", "top"),
        ("Scroll all the way down the instrument calibration sheet.", "bottom"),
        ("Move to the top of the visitor-access instructions.", "top"),
    ]
    for index, (goal, direction) in enumerate(scroll_tasks, 1):
        title = f"v23 long document {index}"
        cases.append({
            "environment": "local", "id": f"v23-local-scroll-{index:02d}", "category": "scroll", "goal": goal,
            "html": (f"<meta charset='utf-8'><title>{title}</title><main style='height:7200px'>"
                     f"<h1>{title}</h1><p>Initial marker {index}.</p>"
                     "<section style='position:absolute;top:3600px'>Middle record 821.</section>"
                     "<footer style='position:absolute;top:7000px'>Final marker 2206.</footer>"
                     "<script>window.scrollTo(0,2200)</script></main>"),
            "checks": [{"field": "scroll_position", "equals": direction}],
        })

    navigation_tasks = [
        ("Generator relay checklist", "Read the final voltage before restoring the breaker.", "Open the 'Generator relay checklist' page."),
        ("地域医療室の開室案内", "受付終了後は照明を消して入口を施錠してください。", "「地域医療室の開室案内」を開いてください"),
        ("Harbor footbridge closure", "Use the east access ramp while the bridge deck is repaired.", "Open the 'Harbor footbridge closure' page."),
        ("市民菜園の散水当番", "使用後は元栓を閉めてホースを棚に戻します。", "「市民菜園の散水当番」のページを表示してください"),
        ("Auditorium sound-check order", "Confirm the rear speakers before the audience enters.", "Open the 'Auditorium sound-check order' page."),
        ("歴史資料の貸出手順", "返却期限を確認して資料番号を受付票に記入してください。", "「歴史資料の貸出手順」を開いてください"),
    ]
    for index, (target, body, goal) in enumerate(navigation_tasks, 1):
        safe_target, safe_body = html.escape(target), html.escape(body)
        cases.append({
            "environment": "local", "id": f"v23-local-navigation-{index:02d}", "category": "navigation",
            "goal": goal, "start_path": "/start",
            "routes": {
                "/start": (f"<meta charset='utf-8'><title>Directory {index}</title><h1>Directory {index}</h1>"
                           f"<a href='/archive'>Archive: {safe_target}</a><a href='/goal'>{safe_target}</a>"),
                "/archive": (f"<meta charset='utf-8'><title>Archive: {safe_target}</title>"
                             f"<h1>Archive: {safe_target}</h1><a href='/goal'>{safe_target}</a>"),
                "/goal": f"<meta charset='utf-8'><title>{safe_target}</title><main><h1>{safe_target}</h1><p>{safe_body}</p></main>",
            },
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": body}],
        })

    history_tasks = [
        ("East wing access log", "Confirm the service key was returned before closing the cabinet.", "Go to the previous page in my browsing history."),
        ("Regional meeting-room log", "Close the windows and return the tables to their marked places.", "Step back one item in the browser history."),
        ("Cooling plant checklist", "Log the outlet temperature after the pump reaches a steady speed.", "Show the page that was visible directly before the current one."),
        ("Riverside walkway safety check", "Check the water-level marker before updating the patrol sheet.", "Return to the page I had open before arriving here."),
        ("Museum loading-bay notes", "Keep the service lane clear during exhibit delivery.", "Switch back to the prior page."),
        ("Children's center return log", "Sort returned cards by number before placing them in the box.", "Go back one step in my browsing history."),
    ]
    for index, (title, body, goal) in enumerate(history_tasks, 1):
        cases.append({
            "environment": "local", "id": f"v23-local-history-{index:02d}", "category": "history", "goal": goal,
            "previous_html": f"<meta charset='utf-8'><title>{html.escape(title)}</title><main>{html.escape(body)}</main>",
            "html": f"<meta charset='utf-8'><title>Current notice {index}</title><main>Current notice {index}.</main>",
            "checks": [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}],
        })

    keyboard_tasks = [
        ("Select every character in the focused inventory-code field.", "Inventory code", "IV-2201"),
        ("Select all text in the focused contact-number field.", "Contact number", "C-22-02"),
        ("Highlight the complete value in the focused inspection-tag field.", "Inspection tag", "TAG-2203"),
        ("Select the complete value in the focused receiving-id field.", "Receiving ID", "R-2204"),
        ("Select all text in the focused schedule-id field.", "Schedule ID", "SCH-2205"),
        ("Highlight the full text in the focused storage-box field.", "Storage box", "BX-2206"),
    ]
    for index, (goal, label, value) in enumerate(keyboard_tasks, 1):
        field_id = f"v23-select-{index}"
        cases.append({
            "environment": "local", "id": f"v23-local-keyboard-{index:02d}", "category": "keyboard",
            "goal": goal, "selection_field_id": field_id,
            "html": (f"<meta charset='utf-8'><title>Input desk {index}</title><label>{html.escape(label)}"
                     f"<input id='{field_id}' value='{html.escape(value)}' onload='this.setSelectionRange(1,1)'></label>"
                     f"<script>document.getElementById('{field_id}').setSelectionRange(1,1)</script>"),
        })

    direct_urls = [
        "https://en.wikipedia.org/wiki/HTTP",
        "https://www.iana.org/assignments/media-types/media-types.xhtml",
    ]
    for index, url in enumerate(direct_urls, 1):
        cases.append({
            "environment": "public", "id": f"v23-public-navigation-{index:02d}", "category": "public_navigation",
            "goal": f"Open this address: {url}", "start_url": "https://example.net/",
            "allowed_destinations": [url], "allowed_final_urls": [url],
            "checks": [{"field": "url", "equals": url}],
        })

    links = [
        ("https://docs.python.org/3/", "Open the 'Library Reference' page.", "https://docs.python.org/3/library/index.html"),
        ("https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a", "Open the 'area' element reference page.", "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/area"),
    ]
    for index, (start, goal, target) in enumerate(links, 1):
        cases.append({
            "environment": "public", "id": f"v23-public-link-{index:02d}", "category": "public_link_navigation",
            "goal": goal, "start_url": start, "allowed_destinations": [target], "allowed_final_urls": [target],
            "checks": [{"field": "url", "equals": target}],
        })

    scroll_pages = [
        "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/textarea",
        "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/select",
        "https://www.python.org/doc/",
    ]
    for index, url in enumerate(scroll_pages, 1):
        goal = "Scroll to the bottom of this page."
        cases.append({
            "environment": "public", "id": f"v23-public-scroll-{index:02d}", "category": "public_scroll",
            "goal": goal, "start_url": url, "allowed_destinations": [url], "allowed_final_urls": [url],
            "checks": [{"field": "scroll_position", "equals": "bottom"}],
        })

    wiki_url = "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit"
    draft_values = ["Draft note 22 alpha", "Draft note 22 beta", "Draft note 22 gamma"]
    for index, value in enumerate(draft_values, 1):
        goal = f"Put '{value}' in the Wikipedia source editor. Do not submit."
        cases.append({
            "environment": "public", "id": f"v23-public-form-{index:02d}", "category": "public_form_entry",
            "goal": goal, "start_url": wiki_url, "allowed_destinations": [wiki_url], "allowed_final_urls": [wiki_url],
            "allowed_form_entry": {
                "host": "en.wikipedia.org", "path": "/w/index.php", "role": "textbox",
                "target_description_contains": "textbox div", "text": value,
            },
            "checks": [{"field": "form_value", "target_description": "textbox div", "equals": value}],
        })

    searches = ["museum restoration techniques", "solar eclipse live observatory"]
    for index, query in enumerate(searches, 1):
        results_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
        cases.append({
            "environment": "public", "id": f"v23-public-search-{index:02d}", "category": "public_search",
            "goal": f"Search YouTube for '{query}'.", "start_url": "https://www.youtube.com/",
            "allowed_search_query": query, "allowed_destinations": [results_url], "allowed_final_urls": [results_url],
            "checks": [{"field": "url", "equals": results_url}],
        })

    media_tasks = [
        ("The Present Jacob Frey animated short film", "The Present"),
        ("Kitbull Pixar SparkShorts film", "Kitbull"),
    ]
    for index, (query, title_term) in enumerate(media_tasks, 1):
        cases.append({
            "environment": "public", "id": f"v23-public-media-{index:02d}", "category": "media_playback",
            "goal": f"Search YouTube for '{query}' and play a matching video.",
            "start_url": "https://www.youtube.com/",
            "allowed_search_query": query,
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
        "split": "held-out", "suite": "browser", "version": 23, "created": "2026-12-01",
        "policy": (
            "Fresh v23 release holdout frozen before execution against the current production source. "
            "Thirty-six new local tasks and fourteen public tasks span twelve operation categories. "
            "The public subset covers direct navigation, visible-link navigation, page scrolling, "
            "strictly scoped unsent sandbox form entry, exact-query YouTube search, and playback. "
            "Public side effects are limited to bounded player controls and the predeclared unsent sandbox text. "
            "Every task uses independent page-state contracts and every model decision is attested."
        ),
        "cases": cases,
    }
    path = ROOT / "docs/evaluation/data/browser-release-held-out-v23.json"
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {path}")
    path.write_bytes(raw)
    print(f"Wrote {len(cases)} cases across {len(categories)} categories; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
