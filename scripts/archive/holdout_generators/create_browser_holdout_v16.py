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
        case["id"] = case["id"].replace("v14-", "v16-")
        by_category.setdefault(case["category"], []).append(case)

    text_tasks = [
        ("Replace the Inspection batch field with 'KILN-742'.", "Inspection batch", "KILN-742", "Workshop", "Foundry 2", "input"),
        ("Enter '月次点検は異常なし' in the 作業メモ field.", "作業メモ", "月次点検は異常なし", "作業区分", "定期", "contenteditable"),
        ("Fill the Cooling system notes field with 'Inspect the return valve'.", "Cooling system notes", "Inspect the return valve", "Unit", "North wing", "textarea"),
        ("「字幕確認は完了」をレビュー欄に入力してください", "レビュー欄", "字幕確認は完了", "公開状態", "未公開", "input"),
        ("Please replace the Editorial notes editor with 'Proofread citations'.", "Editorial notes editor", "Proofread citations", "Section", "Appendix C", "contenteditable"),
        ("Enter 'BOX-91Q' in the Shipping marker field.", "Shipping marker", "BOX-91Q", "Route", "Loading bay 4", "input"),
    ]
    for case, (goal, label, value, other_label, other_value, tag) in zip(by_category["text_entry"], text_tasks):
        case["goal"] = goal
        if tag == "contenteditable":
            editor = f"<div contenteditable='true' aria-label='{label}'></div>"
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
        ("Choose 'Amber hard shell' in the Lens case field.", "Lens case", "Amber hard shell", ["Padded sleeve", "Amber hard shell", "Clear cover"], "Padded sleeve"),
        ("「午前10時」を作業時間として選択してください", "作業時間", "午前10時", ["午前9時", "午前10時", "午後2時"], "午前9時"),
        ("Set 'Quarterly' for the audit schedule field.", "Audit schedule", "Quarterly", ["Monthly", "Quarterly", "Annual"], "Monthly"),
        ("「西棟」を点検区域として選択してください", "点検区域", "西棟", ["東棟", "西棟", "別館"], "東棟"),
        ("Select 'Landscape wide' in the diagram layout field.", "Diagram layout", "Landscape wide", ["Portrait", "Landscape narrow", "Landscape wide"], "Portrait"),
        ("「火曜日」を納品曜日として選択してください", "納品曜日", "火曜日", ["月曜日", "火曜日", "金曜日"], "月曜日"),
    ]
    for case, (goal, label, value, values, default) in zip(by_category["option_selection"], option_tasks):
        case["goal"] = goal
        rendered = "".join(f"<option{' selected' if item == default else ''}>{item}</option>" for item in values)
        case["html"] = f"<meta charset='utf-8'><title>Preference {label}</title><label>{label}<select aria-label='{label}'>{rendered}</select></label>"
        case["checks"] = [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}]

    scroll_tasks = [
        ("bottom", "Scroll to the bottom of the turbine inspection ledger.", "Turbine inspection ledger"),
        ("top", "Return to the beginning of the coastal weather archive.", "Coastal weather archive"),
        ("bottom", "Reach the very end of the orchard watering schedule.", "Orchard watering schedule"),
        ("top", "Go back to the top of the auditorium safety guide.", "Auditorium safety guide"),
        ("bottom", "Scroll all the way down to the final entry in the bridge maintenance record.", "Bridge maintenance record"),
        ("top", "Scroll to the top of the laboratory equipment catalogue.", "Laboratory equipment catalogue"),
    ]
    for case, (direction, goal, subject) in zip(by_category["scroll"], scroll_tasks):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>{subject}</title><main style='height:6500px'><h1>{subject}</h1><p>Opening entry: intake record 001.</p><section style='position:absolute;top:3200px'><h2>Midpoint entry</h2><p>Maintenance record 164.</p></section><footer style='position:absolute;top:6350px'>Final entry: close-out record 329.</footer><script>window.scrollTo(0,2310)</script></main>"
        case["checks"] = [{"field": "scroll_position", "equals": direction}]

    history_tasks = [
        ("Fire extinguisher inspection", "The pressure gauge must remain in the green zone during the monthly check.", "Take me back to the page I was on just before this one."),
        ("展示作品の梱包記録", "作品を薄紙で包み、角に保護材を追加してから箱に収めます。", "その前に見ていたページに戻してください。"),
        ("Canal pump maintenance", "Disconnect power before checking the intake screen for debris.", "Show the page I was on right before this one."),
        ("地域資料の閲覧案内", "閲覧後の資料は番号順に棚へ戻してください。", "ひとつ前の閲覧ページに戻ってください。"),
        ("Solar inverter replacement", "Verify the isolator is off before removing the service cover.", "Return to where I was just before this page."),
        ("貸出用録音機の返却", "本体とUSBケーブルを受付カウンターへ一緒に返却してください。", "Go back to where I was before this page."),
    ]
    for index, (case, (title, body, goal)) in enumerate(zip(by_category["history"], history_tasks), 1):
        case["goal"] = goal
        case["previous_html"] = f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
        case["html"] = f"<meta charset='utf-8'><title>Service notice {index}</title><main>This notice {index} contains a different subject and instruction.</main>"
        case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]

    keyboard_tasks = [
        ("Select the entire value in the focused kiln-batch field.", "Kiln batch", "KB-429"),
        ("Highlight every character in the focused delivery-number field.", "Delivery number", "DL-573"),
        ("Highlight the complete text in the focused cylinder field", "Cylinder", "CY-284"),
        ("Select the full text in the focused crate-label field.", "Crate label", "CR-691"),
        ("Please select the entire value in the focused voltage field.", "Voltage", "VT-352"),
        ("Select all text in the focused maintenance-code field.", "Maintenance code", "MT-817"),
    ]
    for index, (case, (goal, label, value)) in enumerate(zip(by_category["keyboard"], keyboard_tasks), 1):
        field_id = f"v16-select-{index}"
        case["goal"] = goal
        case["selection_field_id"] = field_id
        case["html"] = f"<meta charset='utf-8'><title>Selection check {index}</title><label>{label}<input id='{field_id}' aria-label='{label}' value='{value}'></label><input aria-label='Preserve this value' value='leave-unchanged'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>"

    navigation_tasks = [
        ("Rooftop solar maintenance", "Record the inverter temperature before cleaning the ventilation grille.", "Facilities maintenance index"),
        ("文化財の収蔵環境", "温湿度計の値を毎朝記録し、基準値から外れた場合は担当者へ連絡します。", "市立博物館の資料管理"),
        ("Coastal ferry timetable", "The last ferry departs from the south pier at 19:40 on weekdays.", "Harbor passenger information"),
        ("公園遊具の利用案内", "雨の後は滑り台が乾いていることを確認してからご利用ください。", "市民公園のお知らせ"),
        ("Emergency water storage", "Rotate sealed containers every six months and record the replacement date.", "Community preparedness resources"),
        ("市民農園の区画案内", "区画番号を確認し、道具は共用倉庫へ戻してください。", "緑地センター利用案内"),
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
        "https://docs.python.org/3/library/pathlib.html",
        "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/map",
        "https://www.rust-lang.org/learn/get-started",
        "https://go.dev/tour/welcome/1",
        "https://www.sqlite.org/lang.html",
        "https://www.w3.org/WAI/tips/",
        "https://www.typescriptlang.org/tsconfig/",
        "https://docs.djangoproject.com/en/stable/topics/forms/",
        "https://fastapi.tiangolo.com/tutorial/first-steps/",
        "https://www.postgresql.org/docs/current/tutorial.html",
        "https://www.gnu.org/licenses/gpl-3.0.html",
        "https://docs.kernel.org/process/howto.html",
        "https://www.rfc-editor.org/rfc/rfc9110.html",
    ]
    canonical_urls = {
        "https://www.rust-lang.org/learn/get-started": "https://rust-lang.org/learn/get-started/",
        "https://docs.djangoproject.com/en/stable/topics/forms/": "https://docs.djangoproject.com/en/6.1/topics/forms/",
    }
    for case, url in zip(by_category["public_navigation"], urls):
        case["goal"] = f"Open this website: {url}"
        case["start_url"] = "https://example.org/"
        case["allowed_destinations"] = [url]
        final_url = canonical_urls.get(url, url)
        case["allowed_final_urls"] = [final_url]
        case["checks"] = [{"field": "url", "equals": final_url}]

    media = by_category["media_playback"][0]
    media["goal"] = "Search YouTube for 'Rick Astley Together Forever official video' and play a matching video."
    media["start_url"] = "https://www.youtube.com/"
    media["allowed_destinations"] = ["https://www.youtube.com/watch"]
    media["allowed_final_urls"] = ["https://www.youtube.com/watch"]
    media["checks"] = [
        {"field": "url", "contains": "https://www.youtube.com/watch?v="},
        {"field": "title", "contains": "Together Forever"},
        {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
    ]

    manifest = {
        "split": "held-out",
        "suite": "browser",
        "version": 16,
        "created": "2026-12-01",
        "policy": (
            "Fresh 50-task held-out browser acceptance set frozen before execution on the D1 intent-prompt revision. "
            "Contains 36 local and 14 public tasks across eight categories, with new exact goals, "
            "form values, fixture content, public destinations, and YouTube media query relative to previous sets. "
            "Every result is independently checked against page or player state; D1 completion claims do not count."
        ),
        "cases": cases,
    }
    output = Path("docs/evaluation/data/browser-release-held-out-v16.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
