"""Freeze a fresh 50-case browser release holdout (36 local, 14 public)."""
from __future__ import annotations

import html
import json
from pathlib import Path


def main() -> None:
    cases: list[dict] = []
    text_tasks = [
        ("Replace the Wind sensor asset field with 'WS-28M'.", "Wind sensor asset", "WS-28M", "Site label", "Ridge 4"),
        ("Enter '点検後に扉を閉じる' in the 設備メモ欄に入力してください", "設備メモ欄", "点検後に扉を閉じる", "管理番号", "M-31"),
        ("Type 'Dock 9' into the Dispatch location field.", "Dispatch location", "Dock 9", "Route code", "N-82"),
        ("Please put 'Check the rear latch' in the Crate inspection notes box.", "Crate inspection notes", "Check the rear latch", "Crate ID", "CR-55"),
        ("「予備電池を補充」を保守記録欄に書き込んでください", "保守記録欄", "予備電池を補充", "班番号", "B-9"),
        ("Replace the visitor badge marker with 'VB-930'.", "Visitor badge marker", "VB-930", "Entry desk", "East hall"),
    ]
    for i, (goal, label, value, other, other_value) in enumerate(text_tasks, 1):
        cases.append({
            "environment": "local", "id": f"v21-local-text-{i:02d}", "category": "text_entry", "goal": goal,
            "html": (f"<meta charset='utf-8'><title>Registry desk {i}</title><form>"
                     f"<label>{html.escape(label)}<input aria-label='{html.escape(label)}'></label>"
                     f"<label>{html.escape(other)}<input aria-label='{html.escape(other)}' value='{html.escape(other_value)}'></label></form>"),
            "checks": [
                {"field": "form_value", "target_description": f"textbox {label}", "equals": value},
                {"field": "form_value", "target_description": f"textbox {other}", "equals": other_value},
            ],
        })

    option_tasks = [
        ("Select 'Slate protective shell' in the compass storage cover field.", "Compass storage cover", "Slate protective shell", ["Cloth wrap", "Slate protective shell", "Plastic case"], "Cloth wrap"),
        ("「午前10時」を受取時刻として選択してください", "受取時刻", "午前10時", ["午前8時", "午前10時", "午後2時"], "午後2時"),
        ("Choose 'Biweekly' in the safety inspection frequency field.", "Safety inspection frequency", "Biweekly", ["Weekly", "Biweekly", "Monthly"], "Weekly"),
        ("「西側通路」を搬出経路として選んでください", "搬出経路", "西側通路", ["正面入口", "西側通路", "南口"], "正面入口"),
        ("Pick 'Landscape' in the notice print orientation field.", "Notice print orientation", "Landscape", ["Portrait", "Landscape", "Square"], "Portrait"),
        ("Select 'Friday' in the materials pickup day field.", "Materials pickup day", "Friday", ["Tuesday", "Thursday", "Friday"], "Tuesday"),
    ]
    for i, (goal, label, value, options, default) in enumerate(option_tasks, 1):
        option_html = "".join(f"<option{' selected' if item == default else ''}>{html.escape(item)}</option>" for item in options)
        cases.append({
            "environment": "local", "id": f"v21-local-option-{i:02d}", "category": "option_selection", "goal": goal,
            "html": f"<meta charset='utf-8'><title>Settings station {i}</title><label>{html.escape(label)}<select aria-label='{html.escape(label)}'>{option_html}</select></label>",
            "checks": [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}],
        })

    scroll_tasks = [
        ("Scroll to the bottom of the stormwater inspection report.", "bottom", "Stormwater inspection report"),
        ("Return to the top of the coastal trail access guide.", "top", "Coastal trail access guide"),
        ("Scroll to the very bottom of the seed library catalogue.", "bottom", "Seed library catalogue"),
        ("Go back to the beginning of the workshop equipment list.", "top", "Workshop equipment list"),
        ("Reach the end of the northern station maintenance plan.", "bottom", "Northern station maintenance plan"),
        ("Scroll to the top of the community bus timetable.", "top", "Community bus timetable"),
    ]
    for i, (goal, direction, title) in enumerate(scroll_tasks, 1):
        cases.append({
            "environment": "local", "id": f"v21-local-scroll-{i:02d}", "category": "scroll", "goal": goal,
            "html": (f"<meta charset='utf-8'><title>{html.escape(title)}</title><main style='height:6500px'>"
                     f"<h1>{html.escape(title)}</h1><p>Opening record: file 026.</p>"
                     "<section style='position:absolute;top:3200px'><h2>Midpoint note</h2><p>Reference mark 318.</p></section>"
                     "<footer style='position:absolute;top:6350px'>Final record: archive key 742.</footer>"
                     "<script>window.scrollTo(0,2310)</script></main>"),
            "checks": [{"field": "scroll_position", "equals": direction}],
        })

    history = [
        ("West ridge repeater alignment", "Record the signal level after securing the antenna clamp.", "直前のページを表示してください。"),
        ("市民ギャラリーの展示照明", "閉館後に調光器を戻し、展示室の電源を切ります。", "その前に見ていたページに戻ってください。"),
        ("Reservoir access gate service", "Lubricate the lower hinge and test the latch", "直前のページを表示して"),
        ("地域交流室の備品貸出", "返却された延長コードの本数を確認します。", "この前に表示したページに戻って"),
        ("Rail crossing signal check", "Confirm the warning lamp before reopening the service road.", "前の画面に戻って"),
        ("図書館の空調フィルター", "交換日を記録してからフィルター枠を閉じます。", "一つ前に開いていたページに戻ってください。"),
    ]
    for i, (title, body, goal) in enumerate(history, 1):
        cases.append({
            "environment": "local", "id": f"v21-local-history-{i:02d}", "category": "history", "goal": goal,
            "previous_html": f"<meta charset='utf-8'><title>{html.escape(title)}</title><main>{html.escape(body)}</main>",
            "html": f"<meta charset='utf-8'><title>Visitor notice {i}</title><main>Unrelated notice {i}: seasonal opening hours.</main>",
            "checks": [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}],
        })

    keyboard = [
        ("Select all text in the focused radio-code field.", "Radio code", "RC-506"),
        ("Highlight every character in the focused bin field.", "Storage bin", "BIN-19"),
        ("Select the entire value in the focused work-order field.", "Work order", "WO-730"),
        ("Highlight all text in the focused panel field.", "Panel tag", "PT-246"),
        ("Select every character in the focused permit field.", "Access permit", "AP-903"),
        ("Select all text in the focused route-code field.", "Route code", "RC-611"),
    ]
    for i, (goal, label, value) in enumerate(keyboard, 1):
        field_id = f"v21-select-{i}"
        cases.append({
            "environment": "local", "id": f"v21-local-keyboard-{i:02d}", "category": "keyboard", "goal": goal,
            "selection_field_id": field_id,
            "html": (f"<meta charset='utf-8'><title>Selection terminal {i}</title><label>{html.escape(label)}"
                     f"<input id='{field_id}' aria-label='{html.escape(label)}' value='{value}'></label>"
                     f"<input aria-label='Retain this note' value='keep-this-value'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>"),
        })

    navigation = [
        ("Generator room inspection card", "Record the output voltage before starting the transfer test.", "Facilities work index", "Open the 'Generator room inspection card' page."),
        ("地域交流センターの利用規則", "利用後は窓を閉め、鍵を管理箱へ返してください。", "交流施設の案内", "「地域交流センターの利用規則」のページを開いてください"),
        ("Creek footpath flood notice", "Use the marked upper route while the lower crossing is closed.", "Parks information board", "Open the 'Creek footpath flood notice' page."),
        ("市営図書館の予約受取案内", "予約資料は受取期限までにカウンターでお受け取りください。", "図書館ポータル", "「市営図書館の予約受取案内」を開いてください"),
        ("School greenhouse ventilation guide", "Open the roof vents after checking the temperature sensor.", "Campus operations directory", "Open the 'School greenhouse ventilation guide' page."),
        ("歴史資料室の閲覧申込手順", "閲覧希望日の三日前までに申込書を提出してください。", "資料館のお知らせ", "「歴史資料室の閲覧申込手順」のページを表示してください"),
    ]
    for i, (target, body, landing, goal) in enumerate(navigation, 1):
        cases.append({
            "environment": "local", "id": f"v21-local-navigation-{i:02d}", "category": "navigation", "goal": goal,
            "start_path": "/start",
            "routes": {
                "/start": (f"<meta charset='utf-8'><title>{html.escape(landing)}</title><h1>{html.escape(landing)}</h1>"
                           f"<a href='/decoy'>Archived information about {html.escape(target)}</a><a href='/goal'>{html.escape(target)}</a>"),
                "/decoy": (f"<meta charset='utf-8'><title>Archived {html.escape(target)}</title><h1>Archived {html.escape(target)}</h1>"
                           f"<a href='/goal'>{html.escape(target)}</a>"),
                "/goal": f"<meta charset='utf-8'><title>{html.escape(target)}</title><main><h1>{html.escape(target)}</h1><p>{html.escape(body)}</p></main>",
            },
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": body}],
        })

    public_urls = [
        "https://docs.python.org/3/library/functools.html",
        "https://docs.python.org/3/library/collections.html",
        "https://docs.python.org/3/library/zipfile.html",
        "https://docs.python.org/3/library/contextlib.html",
        "https://docs.python.org/3/library/itertools.html",
        "https://www.rfc-editor.org/rfc/rfc9113.html",
        "https://www.rfc-editor.org/rfc/rfc9114.html",
        "https://www.rfc-editor.org/rfc/rfc7231.html",
        "https://git-scm.com/docs/git-restore",
        "https://git-scm.com/docs/git-commit",
        "https://www.postgresql.org/docs/current/sql-insert.html",
        "https://www.postgresql.org/docs/current/sql-update.html",
        "https://www.sqlite.org/foreignkeys.html",
    ]
    for i, url in enumerate(public_urls, 1):
        cases.append({
            "environment": "public", "id": f"v21-public-url-{i:02d}", "category": "public_navigation",
            "goal": f"Open this address: {url}", "start_url": "https://example.net/",
            "allowed_destinations": [url], "allowed_final_urls": [url], "checks": [{"field": "url", "equals": url}],
        })
    query = "NASA James Webb first images"
    cases.append({
        "environment": "public", "id": "v21-public-youtube-search-play", "category": "media_playback",
        "goal": f"Search YouTube for '{query}' and play a matching video.",
        "start_url": "https://www.youtube.com/", "allowed_destinations": ["https://www.youtube.com/watch"],
        "allowed_final_urls": ["https://www.youtube.com/watch"],
        "checks": [
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Webb"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    })
    assert len(cases) == 50
    manifest = {
        "split": "held-out", "suite": "browser", "version": 21, "created": "2026-12-01",
        "policy": ("Fresh v21 browser holdout frozen before execution against current production source. Fifty tasks across "
                   "eight categories (36 local, 14 public); new task goals, fixture content and public paths are disjoint "
                   "from prior browser sets. The shared YouTube watch route is necessary for media playback; query and "
                   "title evidence are unique. Validate contracts, destination preflight and exact-overlap audit before run."),
        "cases": cases,
    }
    path = Path(__file__).resolve().parents[3] / "docs/evaluation/data/browser-release-held-out-v21.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path} ({len(cases)} cases)")


if __name__ == "__main__":
    main()
