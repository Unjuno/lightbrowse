"""Freeze a fresh 50-case browser release holdout (36 local, 14 public)."""

from __future__ import annotations

import html
import json
from pathlib import Path


def main() -> None:
    cases: list[dict] = []

    text_tasks = [
        ("Replace the Solar inverter serial field with 'INV-71K'.", "Solar inverter serial", "INV-71K", "Workshop", "West annex"),
        ("Enter '東門の鍵を返す' in the 備考欄に入力して", "備考欄", "東門の鍵を返す", "受付番号", "Q-24"),
        ("Put 'C3-884' in the Loading bay code box.", "Loading bay code", "C3-884", "Shift", "Night crew"),
        ("Please write 'Confirm valve position' in the Pump inspection comment area.", "Pump inspection comment", "Confirm valve position", "Pump ID", "P-17"),
        ("「返却予定日を確認」を貸出メモ欄に入力してください", "貸出メモ欄", "返却予定日を確認", "棚番号", "R-08"),
        ("Replace the archive transfer tag with 'ARC-552'.", "Archive transfer tag", "ARC-552", "Destination", "North store"),
    ]
    for i, (goal, label, value, other, other_value) in enumerate(text_tasks, 1):
        cases.append({
            "environment": "local", "id": f"v20-local-text-{i:02d}", "category": "text_entry", "goal": goal,
            "html": (f"<meta charset='utf-8'><title>Intake desk {i}</title><form>"
                     f"<label>{html.escape(label)}<input aria-label='{html.escape(label)}'></label>"
                     f"<label>{html.escape(other)}<input aria-label='{html.escape(other)}' value='{html.escape(other_value)}'></label></form>"),
            "checks": [
                {"field": "form_value", "target_description": f"textbox {label}", "equals": value},
                {"field": "form_value", "target_description": f"textbox {other}", "equals": other_value},
            ],
        })

    option_tasks = [
        ("Choose 'Amber safety hood' in the Lens storage cover field.", "Lens storage cover", "Amber safety hood", ["Foam wrap", "Amber safety hood", "Hard case"], "Foam wrap"),
        ("Set the delivery window to '午後3時'", "delivery window", "午後3時", ["午前9時", "正午", "午後3時"], "正午"),
        ("Select 'Quarterly' in the backup inspection interval field.", "Backup inspection interval", "Quarterly", ["Monthly", "Quarterly", "Annual"], "Monthly"),
        ("「北側入口」を集合場所として選択してください", "集合場所", "北側入口", ["南門", "北側入口", "ロビー"], "ロビー"),
        ("Choose 'Wide format' in the map print layout field.", "Map print layout", "Wide format", ["Compact", "Wide format", "Poster"], "Compact"),
        ("「火曜日」を巡回日として選択してください", "巡回日", "火曜日", ["月曜日", "火曜日", "木曜日"], "月曜日"),
    ]
    for i, (goal, label, value, options, default) in enumerate(option_tasks, 1):
        option_html = "".join(f"<option{' selected' if item == default else ''}>{html.escape(item)}</option>" for item in options)
        cases.append({
            "environment": "local", "id": f"v20-local-option-{i:02d}", "category": "option_selection", "goal": goal,
            "html": f"<meta charset='utf-8'><title>Preference station {i}</title><label>{html.escape(label)}<select aria-label='{html.escape(label)}'>{option_html}</select></label>",
            "checks": [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}],
        })

    scroll_tasks = [
        ("Scroll to the bottom of the observatory maintenance log.", "bottom", "Observatory maintenance log"),
        ("Return to the top of the orchard irrigation guide.", "top", "Orchard irrigation guide"),
        ("Scroll to the bottom of the freight elevator inspection register.", "bottom", "Freight elevator inspection register"),
        ("Go back to the beginning of the community garden schedule.", "top", "Community garden schedule"),
        ("Scroll all the way down in the archive box inventory.", "bottom", "Archive box inventory"),
        ("Move to the top of the mountain shelter checklist.", "top", "Mountain shelter checklist"),
    ]
    for i, (goal, direction, title) in enumerate(scroll_tasks, 1):
        cases.append({
            "environment": "local", "id": f"v20-local-scroll-{i:02d}", "category": "scroll", "goal": goal,
            "html": (f"<meta charset='utf-8'><title>{html.escape(title)}</title><main style='height:6500px'>"
                     f"<h1>{html.escape(title)}</h1><p>Opening entry: record 014.</p>"
                     "<section style='position:absolute;top:3200px'><h2>Middle record</h2><p>Review marker 207.</p></section>"
                     "<footer style='position:absolute;top:6350px'>Final entry: close-out record 418.</footer>"
                     "<script>window.scrollTo(0,2310)</script></main>"),
            "checks": [{"field": "scroll_position", "equals": direction}],
        })

    history = [
        ("Coastal radio battery log", "Record the voltage before replacing the sealed pack.", "Please return to the page you opened just before this one."),
        ("市民ホールの避難経路", "通路に物を置かず、誘導灯の点灯を確認します。", "前の画面に戻ってください。"),
        ("Workshop pressure gauge guide", "Close the inlet valve before removing the gauge.", "Please go to the page preceding this one."),
        ("地域農園の水やり記録", "散水後はホースを巻き、通路を空けます。", "直前に表示していたページへ戻してください。"),
        ("Transit shelter repair note", "Check the anchor bolts after tightening the roof brace.", "Return to the page I viewed immediately before this one."),
        ("図書館の返却棚点検", "棚の番号表示と返却口の動作を確認します。", "その前に表示したページに戻ってください。"),
    ]
    for i, (title, body, goal) in enumerate(history, 1):
        cases.append({
            "environment": "local", "id": f"v20-local-history-{i:02d}", "category": "history", "goal": goal,
            "previous_html": f"<meta charset='utf-8'><title>{html.escape(title)}</title><main>{html.escape(body)}</main>",
            "html": f"<meta charset='utf-8'><title>Bulletin {i}</title><main>Current bulletin {i}: unrelated facility details.</main>",
            "checks": [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}],
        })

    keyboard = [
        ("Select all text in the focused greenhouse-code field.", "Greenhouse code", "GH-640"),
        ("Highlight every character in the focused ticket field.", "Repair ticket", "RT-294"),
        ("Select the entire value in the focused archive-reference field.", "Archive reference", "AR-781"),
        ("Highlight all text in the focused route field.", "Route marker", "RM-306"),
        ("Select every character in the focused shipment field.", "Shipment label", "SL-852"),
        ("Select all text in the focused permit-number field.", "Permit number", "PN-417"),
    ]
    for i, (goal, label, value) in enumerate(keyboard, 1):
        field_id = f"v20-select-{i}"
        cases.append({
            "environment": "local", "id": f"v20-local-keyboard-{i:02d}", "category": "keyboard", "goal": goal,
            "selection_field_id": field_id,
            "html": (f"<meta charset='utf-8'><title>Selection station {i}</title><label>{html.escape(label)}"
                     f"<input id='{field_id}' aria-label='{html.escape(label)}' value='{value}'></label>"
                     f"<input aria-label='Preserve this note' value='do-not-change'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>"),
        })

    navigation = [
        ("Pump room valve schedule", "Read the pressure before closing the bypass valve.", "Maintenance directory", "Open the 'Pump room valve schedule' page."),
        ("地域防災倉庫の点検表", "懐中電灯の電池と非常食の期限を確認します。", "防災センター", "「地域防災倉庫の点検表」のページを開いてください"),
        ("Orchard frost warning", "Cover young trees when the overnight temperature approaches freezing.", "Farm notice board", "Open the 'Orchard frost warning' page."),
        ("市営プールの利用案内", "退館時はロッカーの鍵を受付に返却してください。", "市民施設ポータル", "「市営プールの利用案内」を開いてください"),
        ("Freight dock safety checklist", "Keep the marked pedestrian lane clear during loading.", "Harbor operations index", "Open the 'Freight dock safety checklist' page."),
        ("文化会館の設備予約手順", "使用後に照明と空調を停止してください。", "文化施設のお知らせ", "「文化会館の設備予約手順」のページを表示してください"),
    ]
    for i, (target, body, landing, goal) in enumerate(navigation, 1):
        cases.append({
            "environment": "local", "id": f"v20-local-navigation-{i:02d}", "category": "navigation", "goal": goal,
            "start_path": "/start",
            "routes": {
                "/start": (f"<meta charset='utf-8'><title>{html.escape(landing)}</title><h1>{html.escape(landing)}</h1>"
                           f"<a href='/decoy'>Archived information about {html.escape(target)}</a>"
                           f"<a href='/goal'>{html.escape(target)}</a>"),
                "/decoy": (f"<meta charset='utf-8'><title>Archived {html.escape(target)}</title><main><h1>Archived {html.escape(target)}</h1>"
                           f"<a href='/goal'>{html.escape(target)}</a></main>"),
                "/goal": f"<meta charset='utf-8'><title>{html.escape(target)}</title><main><h1>{html.escape(target)}</h1><p>{html.escape(body)}</p></main>",
            },
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": body}],
        })

    public_urls = [
        "https://www.rfc-editor.org/rfc/rfc8446.html",
        "https://www.rfc-editor.org/rfc/rfc9112.html",
        "https://www.rfc-editor.org/rfc/rfc1034.html",
        "https://www.w3.org/TR/WCAG22/",
        "https://www.w3.org/TR/html/",
        "https://docs.python.org/3/library/argparse.html",
        "https://docs.python.org/3/library/venv.html",
        "https://docs.python.org/3/library/asyncio.html",
        "https://packaging.python.org/en/latest/tutorials/packaging-projects/",
        "https://git-scm.com/docs/git-switch",
        "https://git-scm.com/docs/git-rebase",
        "https://cmake.org/cmake/help/latest/guide/tutorial/index.html",
        "https://www.postgresql.org/docs/current/sql-select.html",
    ]
    for i, url in enumerate(public_urls, 1):
        cases.append({
            "environment": "public", "id": f"v20-public-url-{i:02d}", "category": "public_navigation",
            "goal": f"Open this address: {url}", "start_url": "https://example.net/",
            "allowed_destinations": [url], "allowed_final_urls": [url],
            "checks": [{"field": "url", "equals": url}],
        })
    query = "Apollo 8 Earthrise NASA"
    cases.append({
        "environment": "public", "id": "v20-public-youtube-search-play", "category": "media_playback",
        "goal": f"Search YouTube for '{query}' and play a matching video.",
        "start_url": "https://www.youtube.com/", "allowed_destinations": ["https://www.youtube.com/watch"],
        "allowed_final_urls": ["https://www.youtube.com/watch"],
        "checks": [
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Earthrise"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    })

    assert len(cases) == 50
    manifest = {
        "split": "held-out", "suite": "browser", "version": 20, "created": "2026-12-01",
        "policy": ("Fresh v20 held-out browser acceptance set frozen before execution on the current production source. "
                   "Contains 36 local tasks and 14 public tasks across eight operation categories. New local goals, values, "
                   "fixtures and task goals are disjoint from prior release holdouts; public URLs are new except for the "
                   "shared YouTube player route, whose query and title contract are unique. Run the contract validator "
                   "and exact-overlap audit before any model execution; independent page/player contracts decide completion."),
        "cases": cases,
    }
    destination = Path(__file__).resolve().parents[3] / "docs/evaluation/data/browser-release-held-out-v20.json"
    destination.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {destination} ({len(cases)} tasks)")


if __name__ == "__main__":
    main()
