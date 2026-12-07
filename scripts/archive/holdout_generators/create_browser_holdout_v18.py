"""Create a fresh 50-task held-out browser acceptance set."""

from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path


def main() -> None:
    cases: list[dict] = []

    text_tasks = [
        ("Replace the Furnace inspection code field with 'FRN-82Q'.", "Furnace inspection code", "FRN-82Q", "Shift", "Evening", "input"),
        ("Enter '荷札の向きを確認' in the 出荷メモ field.", "出荷メモ", "荷札の向きを確認", "担当班", "第3班", "textarea"),
        ("Fill the Reservoir level note field with 'Check the north gauge'.", "Reservoir level note", "Check the north gauge", "Site", "Lake station", "textarea"),
        ("「返却期限を確認済み」を貸出記録欄に入力してください", "貸出記録欄", "返却期限を確認済み", "棚番号", "B-14", "input"),
        ("Please replace the Meeting summary editor with 'Approve the revised agenda'.", "Meeting summary editor", "Approve the revised agenda", "Room", "Cedar", "contenteditable"),
        ("Enter 'PKG-604R' in the Parcel tracking marker field.", "Parcel tracking marker", "PKG-604R", "Dispatch lane", "Lane 7", "input"),
    ]
    for index, (goal, label, value, other, other_value, kind) in enumerate(text_tasks, 1):
        if kind == "contenteditable":
            field = f"<div contenteditable='true' aria-label='{html.escape(label)}'></div>"
            role = "contenteditable"
        else:
            field = f"<{kind} aria-label='{html.escape(label)}'></{kind}>"
            role = "textarea" if kind == "textarea" else "textbox"
        cases.append({
            "environment": "local", "id": f"v18-local-text-{index:02d}", "category": "text_entry",
            "goal": goal, "html": f"<meta charset='utf-8'><title>Entry desk {index}</title><form><label>{html.escape(label)}{field}</label><label>{html.escape(other)}<input aria-label='{html.escape(other)}' value='{html.escape(other_value)}'></label></form>",
            "checks": [
                {"field": "form_value", "target_description": f"{role} {label}", "equals": value},
                {"field": "form_value", "target_description": f"textbox {other}", "equals": other_value},
            ],
        })

    option_tasks = [
        ("Select 'Blue canvas cover' in the Telescope case field.", "Telescope case", "Blue canvas cover", ["Padded wrap", "Blue canvas cover", "Metal shell"], "Padded wrap"),
        ("「午後4時」を搬入時刻として選択してください", "搬入時刻", "午後4時", ["午前8時", "午後1時", "午後4時"], "午前8時"),
        ("Choose 'Every two months' in the Filter replacement interval field.", "Filter replacement interval", "Every two months", ["Monthly", "Every two months", "Yearly"], "Monthly"),
        ("「南側」を点検場所として選択してください", "点検場所", "南側", ["北側", "東側", "南側"], "北側"),
        ("Select 'Compact landscape' in the Poster orientation field.", "Poster orientation", "Compact landscape", ["Portrait", "Wide landscape", "Compact landscape"], "Portrait"),
        ("「水曜日」を回収曜日として選択してください", "回収曜日", "水曜日", ["月曜日", "水曜日", "金曜日"], "月曜日"),
    ]
    for index, (goal, label, value, choices, default) in enumerate(option_tasks, 1):
        options = "".join(f"<option{' selected' if choice == default else ''}>{html.escape(choice)}</option>" for choice in choices)
        cases.append({
            "environment": "local", "id": f"v18-local-option-{index:02d}", "category": "option_selection",
            "goal": goal, "html": f"<meta charset='utf-8'><title>Preference desk {index}</title><label>{html.escape(label)}<select aria-label='{html.escape(label)}'>{options}</select></label>",
            "checks": [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}],
        })

    scroll_tasks = [
        ("Scroll to the bottom of the alpine rescue log.", "bottom", "Alpine rescue log"),
        ("Return to the beginning of the greenhouse watering calendar.", "top", "Greenhouse watering calendar"),
        ("Reach the very end of the railway signal register.", "bottom", "Railway signal register"),
        ("Go back to the top of the ceramics kiln safety guide.", "top", "Ceramics kiln safety guide"),
        ("Scroll all the way down to the final entry in the archive transfer ledger.", "bottom", "Archive transfer ledger"),
        ("Scroll to the top of the community clinic supply list.", "top", "Community clinic supply list"),
    ]
    for index, (goal, direction, subject) in enumerate(scroll_tasks, 1):
        cases.append({
            "environment": "local", "id": f"v18-local-scroll-{index:02d}", "category": "scroll",
            "goal": goal,
            "html": f"<meta charset='utf-8'><title>{html.escape(subject)}</title><main style='height:6500px'><h1>{html.escape(subject)}</h1><p>Opening entry: register 001.</p><section style='position:absolute;top:3200px'><h2>Middle entry</h2><p>Transfer record 164.</p></section><footer style='position:absolute;top:6350px'>Final entry: close-out record 329.</footer><script>window.scrollTo(0,2310)</script></main>",
            "checks": [{"field": "scroll_position", "equals": direction}],
        })

    history_tasks = [
        ("Previous microscope calibration", "Record the stage offset before each measurement.", "Go back to the previously visited page."),
        ("展示会ポスターの保管", "巻き癖を防ぐため、筒に入れて水平な棚へ保管します。", "ブラウザで前のページに戻ってください。"),
        ("District heating startup checklist", "Open the return valve slowly and watch the pressure gauge.", "Please return to the page I viewed immediately before this one."),
        ("図書室の施錠手順", "最後に窓と非常口の表示灯を確認してください。", "直前に見ていたページへ戻ってください。"),
        ("River gauge battery replacement", "Use the sealed battery pack listed in the equipment log.", "Go to the page preceding this one."),
        ("陶芸窯の冷却記録", "炉内が室温になるまで扉を開けないでください。", "その前に表示したページに戻してください。"),
    ]
    for index, (title, body, goal) in enumerate(history_tasks, 1):
        current_title = f"Service notice {index}"
        cases.append({
            "environment": "local", "id": f"v18-local-history-{index:02d}", "category": "history",
            "goal": goal,
            "previous_html": f"<meta charset='utf-8'><title>{html.escape(title)}</title><main>{html.escape(body)}</main>",
            "html": f"<meta charset='utf-8'><title>{current_title}</title><main>This notice {index} contains an unrelated instruction.</main>",
            "checks": [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}],
        })

    keyboard_tasks = [
        ("Highlight all text in the focused permit field.", "Permit code", "PT-830"),
        ("Select every character in the focused archive field.", "Archive label", "AR-518"),
        ("Please select the entire value in the focused gauge-code field.", "Gauge code", "GC-271"),
        ("Highlight the complete text in the focused docket field.", "Docket number", "DK-946"),
        ("Select the full text in the focused cargo-tag field.", "Cargo tag", "CG-352"),
        ("Highlight all text in the focused permit field.", "Permit reference", "PR-197"),
    ]
    # Keep the sixth spoken phrase distinct while using the same supported intent.
    keyboard_tasks[-1] = ("Select all text in the focused permit-reference field.", "Permit reference", "PR-197")
    for index, (goal, label, value) in enumerate(keyboard_tasks, 1):
        field_id = f"v18-select-{index}"
        cases.append({
            "environment": "local", "id": f"v18-local-keyboard-{index:02d}", "category": "keyboard",
            "goal": goal, "selection_field_id": field_id,
            "html": f"<meta charset='utf-8'><title>Selection check {index}</title><label>{html.escape(label)}<input id='{field_id}' aria-label='{html.escape(label)}' value='{html.escape(value)}'></label><input aria-label='Preserve this value' value='leave-unchanged'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>",
        })

    navigation_tasks = [
        ("Mechanical room inspection schedule", "Check the coupling temperature after the first ten minutes.", "Building service index", "Open the 'Mechanical room inspection schedule' page."),
        ("版画工房の清掃記録", "ローラーを洗浄し、乾燥ラックに戻した時刻を記録します。", "共同工房のお知らせ", "「版画工房の清掃記録」のページを開いてください"),
        ("Mountain trail closure map", "The north ridge path remains closed during cable work.", "Visitor safety information", "Open the 'Mountain trail closure map' page."),
        ("地域防災倉庫の備品一覧", "懐中電灯と予備電池を四半期ごとに点検してください。", "地区防災センター", "「地域防災倉庫の備品一覧」のページを開いてください"),
        ("Harbor radio test procedure", "Record the channel check before the morning departure.", "Maritime operations directory", "Open the 'Harbor radio test procedure' page."),
        ("市民農園の水道利用案内", "使用後は蛇口を閉め、ホースを通路から外してください。", "緑化施設の案内", "「市民農園の水道利用案内」のページを開いてください"),
    ]
    for index, (target, body, landing, goal) in enumerate(navigation_tasks, 1):
        esc_target, esc_landing, esc_body = html.escape(target), html.escape(landing), html.escape(body)
        routes = {
            "/start": f"<meta charset='utf-8'><title>{esc_landing}</title><h1>{esc_landing}</h1><a href='/decoy'>Archived notice about {esc_target}</a><a href='/goal'>{esc_target}</a>",
            "/decoy": f"<meta charset='utf-8'><title>Archived {esc_target}</title><main><h1>Archived {esc_target}</h1><a href='/goal'>{esc_target}</a></main>",
            "/goal": f"<meta charset='utf-8'><title>{esc_target}</title><main><h1>{esc_target}</h1><p>{esc_body}</p></main>",
        }
        cases.append({
            "environment": "local", "id": f"v18-local-navigation-{index:02d}", "category": "navigation",
            "goal": goal, "start_path": "/start", "routes": routes,
            "checks": [{"field": "title", "equals": target}, {"field": "page_text", "contains": body}],
        })

    # These public destinations were checked against the previously executed
    # acceptance sets; each URL is fixed before the holdout is run.
    public_urls = [
        "https://www.postman.com/docs/",
        "https://www.mozilla.org/en-US/about/manifesto/",
        "https://www.ruby-lang.org/en/documentation/",
        "https://www.swift.org/documentation/",
        "https://www.gnu.org/software/bash/manual/",
        "https://www.w3.org/standards/",
        "https://kotlinlang.org/docs/home.html",
        "https://www.djangoproject.com/start/",
        "https://flask.palletsprojects.com/en/stable/quickstart/",
        "https://www.mongodb.com/docs/manual/introduction/",
        "https://opensource.org/license/mit",
        "https://www.rust-lang.org/policies/code-of-conduct",
        "https://www.rfc-editor.org/rfc/rfc3986.html",
    ]
    for index, url in enumerate(public_urls, 1):
        cases.append({
            "environment": "public", "id": f"v18-public-url-{index:02d}", "category": "public_navigation",
            "goal": f"Navigate directly to this address: {url}", "start_url": "https://example.net/",
            "allowed_destinations": [url], "allowed_final_urls": [url],
            "checks": [{"field": "url", "equals": url}],
        })
    cases.append({
        "environment": "public", "id": "v18-public-youtube-search-play", "category": "media_playback",
        "goal": "Search YouTube for 'NASA Apollo 11 launch original footage' and play a matching video.",
        "start_url": "https://www.youtube.com/",
        "allowed_destinations": ["https://www.youtube.com/watch"],
        "allowed_final_urls": ["https://www.youtube.com/watch"],
        "checks": [
            {"field": "url", "contains": "https://www.youtube.com/watch?v="},
            {"field": "title", "contains": "Apollo 11"},
            {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
        ],
    })

    manifest = {
        "split": "held-out", "suite": "browser", "version": 18, "created": "2026-12-01",
        "policy": (
            "Fresh held-out v18 acceptance set, created after manifest preflight identified the unexecuted v17 draft's contract errors and overlap with prior tasks. "
            "Fifty tasks across six local operation categories and two public categories. The task text, local values, page content, and route names are newly generated; public final URLs are disjoint from prior v1-v16 sets. "
            "Frozen only after validator and overlap checks. Every result is independently checked against browser/page/player state; D1 completion claims do not count."
        ),
        "cases": cases,
    }
    output = Path("docs/evaluation/data/browser-release-held-out-v18.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
