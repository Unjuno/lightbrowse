"""Generate an untouched 50-case browser holdout with fresh goals and fixtures."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus


ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v28.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v29.json"

TEXT_TASKS = (
    ("West loading-bay maintenance notes", "Relay inspection note Q29",
     "Put 'Relay inspection note Q29' in the west loading-bay maintenance notes field."),
    ("Greenhouse airflow log", "温室北側の換気口を午前中に確認",
     "Type '温室北側の換気口を午前中に確認' into the Greenhouse airflow log."),
    ("Archive transfer code", "ARC-831",
     "Fill the Archive transfer code box with 'ARC-831'."),
    ("East pond filtration notes", "Inspect the intake grille before powering the backup pump",
     "Write 'Inspect the intake grille before powering the backup pump' in the east pond filtration notes area."),
    ("西側搬入連絡欄", "台車の点検後は倉庫に戻す",
     "「台車の点検後は倉庫に戻す」を西側搬入連絡欄に入力してください。"),
    ("Calibration case tag", "CAL-8317",
     "Replace the Calibration case tag with 'CAL-8317'."),
)

OPTION_TASKS = (
    ("Harbor generator inspection interval", "Every 12 months", "Select",
     "Select 'Every 12 months' in the Harbor generator inspection interval field."),
    ("west gate inspection time", "Before sunset", "Select",
     "Select 'Before sunset' in the west gate inspection time field."),
    ("Receiving dock entrance", "East loading bay", "Choose",
     "Choose 'East loading bay' for the Receiving dock entrance field."),
    ("Greenhouse irrigation review interval", "Fortnightly", "Select",
     "Select 'Fortnightly' for the greenhouse irrigation review interval field."),
    ("Maintenance chart print layout", "Ledger", "Pick",
     "Pick 'Ledger' for the maintenance chart print layout field."),
    ("Delivery claim desk", "Service counter 2", "Choose",
     "Choose 'Service counter 2' for the delivery claim desk field."),
)

SCROLL_TASKS = (
    ("Scroll to the bottom of the geothermal pump service report.", "Geothermal pump service report"),
    ("Scroll to the top of the east archive transfer log.", "East archive transfer log"),
    ("Scroll to the end of the wind-tunnel calibration ledger.", "Wind-tunnel calibration ledger"),
    ("Scroll to the top of the coastal generator restart notes.", "Coastal generator restart notes"),
    ("Scroll to the bottom of the greenhouse water-cycle record.", "Greenhouse water-cycle record"),
    ("Scroll to the beginning of the freight-lift inspection checklist.", "Freight-lift inspection checklist"),
)

NAVIGATION_TASKS = (
    ("Open the 'Harbor generator inspection' page.", "Harbor generator inspection",
     "Confirm the exhaust valve is clear before the morning startup."),
    ("「温室換気設備の点検記録」ページを開いてください。", "温室換気設備の点検記録",
     "北側の排気口を確認して、作業時刻を記録してください。"),
    ("Open the 'East pond filtration checklist' page.", "East pond filtration checklist",
     "Clean the intake grille before starting the circulation pump."),
    ("「西側門の安全確認」のページを表示してください。", "西側門の安全確認",
     "閉門前に照明と南京錠の状態を確認してください。"),
    ("Open the 'Night archive transfer guide' page.", "Night archive transfer guide",
     "Place the sealed transfer case on the marked lower shelf."),
    ("「沿岸ポンプの始業確認」ページを開いてください。", "沿岸ポンプの始業確認",
     "試運転の前に取水口の保護カバーを確認してください。"),
)

HISTORY_TASKS = (
    ("以前のウェブページへ戻ってください。", "Nightly storage inspection",
     "Check that the key cabinet is locked after the inventory."),
    ("この一つ前のページへ戻ってください。", "Greenhouse circulation schedule",
     "Record the first valve check before opening the east vent."),
    ("さっきのページに戻ってください。", "Archive intake summary",
     "Keep the sealed folder on the numbered receiving shelf."),
    ("一つ前のページに戻ってください。", "Coastal pump startup record",
     "Note the pressure reading before switching on the standby unit."),
    ("Show me the browser page that was active just before I arrived here.", "Workshop access checklist",
     "Confirm the side entrance is clear before the evening lock."),
    ("Please take me back to the page I had open immediately before this one.", "West gate lighting plan",
     "Test the two outer lamps after the timer resets."),
)

KEYBOARD_GOALS = (
    "Select all text in the focused parcel-label textbox.",
    "Highlight every character in the focused radio-code field.",
    "Select the entire text in the focused arrival-note text field.",
    "Highlight every character in the focused service-tag field.",
    "Select the full value in the focused delivery-reference text field.",
    "Highlight all text in the focused greenhouse-log textbox.",
)

PUBLIC_NAVIGATION = (
    ("https://www.python.org/", "https://docs.python.org/3/library/heapq.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/API/Document", "https://docs.python.org/3/library/enum.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/heapq.html", "heapq"),
    ("https://docs.python.org/3/tutorial/", "https://docs.python.org/3/tutorial/classes.html", "classes"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/decimal.html", "Scroll all the way down to the bottom of the page."),
    ("https://developer.mozilla.org/en-US/docs/Web/API/WebSocket", "Move to the bottom edge of the current page."),
    ("https://www.sqlite.org/lang_select.html", "Scroll down until you reach the end of the article."),
)
PUBLIC_FORM_VALUES = (
    "Unsent calibration note 843 alpha",
    "Unsent calibration note 843 beta",
    "Unsent calibration note 843 gamma",
)
PUBLIC_SEARCH_QUERIES = (
    "aurora borealis timelapse Iceland 2026",
    "traditional Japanese tea ceremony demonstration",
)
PUBLIC_MEDIA = (
    ("Tears of Steel Blender Foundation open movie", "Tears of Steel"),
    ("Sprite Fright Blender open movie", "Sprite Fright"),
)


def _set_url(case: dict, start: str, destination: str, goal: str) -> None:
    case["start_url"] = start
    case["goal"] = goal
    case["allowed_destinations"] = [destination]
    case["allowed_final_urls"] = [destination]
    case["checks"] = [{"field": "url", "equals": destination}]


def _replace_id(case: dict) -> None:
    case["id"] = case["id"].replace("v28-", "v29-", 1)


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        _replace_id(case)
        category = case["category"]
        index = int(case["id"].rsplit("-", 1)[-1]) - 1

        if category == "text_entry":
            label, value, goal = TEXT_TASKS[index]
            case["goal"] = goal
            case["html"] = (
                f"<meta charset='utf-8'><title>Service form 29-{index + 1}</title><form>"
                f"<label>{label}<input aria-label='{label}'></label>"
                f"<label>Unrelated field<input aria-label='Unrelated field' value='Leave unchanged {index + 1}'></label>"
                "</form>"
            )
            case["checks"] = [{"field": "form_value", "target_description": f"textbox {label}", "equals": value}]
        elif category == "option_selection":
            label, value, verb, goal = OPTION_TASKS[index]
            options = ["Monthly", value, "Annual"]
            if index == 1:
                options = ["午前", value, "翌日"]
            case["goal"] = goal
            option_tags = "".join(
                f"<option{' selected' if position == 0 else ''}>{option}</option>"
                for position, option in enumerate(options)
            )
            case["html"] = (
                f"<meta charset='utf-8'><title>Settings panel 29-{index + 1}</title>"
                f"<label>{label}<select aria-label='{label}'>{option_tags}</select></label>"
            )
            case["checks"] = [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}]
        elif category == "scroll":
            goal, title = SCROLL_TASKS[index]
            direction = "top" if "top" in goal or "beginning" in goal else "bottom"
            case["goal"] = goal
            case["html"] = (
                f"<meta charset='utf-8'><title>v29 long record {index + 1}</title>"
                f"<main style='height:7600px'><h1>{title}</h1><p>Opening entry 29-{index + 1}.</p>"
                f"<section style='position:absolute;top:3800px'>Midpoint reading 29-{index + 1}.</section>"
                f"<footer style='position:absolute;top:7400px'>Final record 29-{index + 1}.</footer>"
                "<script>window.scrollTo(0,2400)</script></main>"
            )
            case["checks"] = [{"field": "scroll_position", "equals": direction}]
        elif category == "navigation":
            goal, title, body = NAVIGATION_TASKS[index]
            case["goal"] = goal
            case["start_path"] = "/start"
            case["routes"] = {
                "/start": (
                    f"<meta charset='utf-8'><title>Index 29-{index + 1}</title><h1>Index 29-{index + 1}</h1>"
                    f"<a href='/archive'>Old copy: {title}</a><a href='/goal'>{title}</a>"
                ),
                "/archive": (
                    f"<meta charset='utf-8'><title>Old copy: {title}</title><h1>Old copy: {title}</h1>"
                    f"<a href='/goal'>{title}</a>"
                ),
                "/goal": f"<meta charset='utf-8'><title>{title}</title><main><h1>{title}</h1><p>{body}</p></main>",
            }
            case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]
        elif category == "history":
            goal, title, body = HISTORY_TASKS[index]
            case["goal"] = goal
            case["previous_html"] = f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
            case["html"] = f"<meta charset='utf-8'><title>Current dashboard 29-{index + 1}</title><main>Current dashboard {index + 1}.</main>"
            case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]
        elif category == "keyboard":
            case["goal"] = KEYBOARD_GOALS[index]
            field_id = f"v29-select-{index + 1}"
            value = f"CAL-{8310 + index}"
            case["selection_field_id"] = field_id
            case["html"] = (
                f"<meta charset='utf-8'><title>Calibration field {index + 1}</title>"
                f"<label>Calibration code<input id='{field_id}' value='{value}'></label>"
                f"<script>document.getElementById('{field_id}').setSelectionRange(1,1)</script>"
            )
        elif category == "public_navigation":
            start, target = PUBLIC_NAVIGATION[index]
            _set_url(case, start, target, f"Open this address: {target}")
        elif category == "public_link_navigation":
            start, target, label = PUBLIC_LINKS[index]
            _set_url(case, start, target, f"Open the '{label}' page.")
        elif category == "public_scroll":
            start, goal = PUBLIC_SCROLL[index]
            case["start_url"] = start
            case["goal"] = goal
            case["allowed_destinations"] = [start]
            case["allowed_final_urls"] = [start]
            case["checks"] = [{"field": "scroll_position", "equals": "bottom"}]
        elif category == "public_form_entry":
            value = PUBLIC_FORM_VALUES[index]
            case["goal"] = f"Put '{value}' in the Wikipedia source editor. Do not submit."
            case["allowed_form_entry"]["text"] = value
            case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]
        elif category == "public_search":
            query = PUBLIC_SEARCH_QUERIES[index]
            destination = "https://www.youtube.com/results?search_query=" + quote_plus(query)
            case["goal"] = f"Search YouTube for '{query}'."
            case["allowed_search_query"] = query
            case["allowed_destinations"] = [destination]
            case["allowed_final_urls"] = [destination]
            case["checks"] = [{"field": "url", "equals": destination}]
        elif category == "media_playback":
            query, expected_title = PUBLIC_MEDIA[index]
            case["goal"] = f"Search YouTube for '{query}' and play a matching video."
            case["allowed_search_query"] = query
            case["allowed_destinations"] = ["https://www.youtube.com/watch"]
            case["allowed_final_urls"] = ["https://www.youtube.com/watch"]
            case["checks"] = [
                {"field": "url", "contains": "https://www.youtube.com/watch?v="},
                {"field": "title", "contains": expected_title},
                {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
            ]

    manifest.update({
        "version": 29,
        "created": "2026-12-04",
        "split": "fresh-held-out",
        "suite": "browser-release",
        "policy": (
            "Frozen before any model execution as a fresh 50-task holdout. The local fixture goals and values, "
            "public URLs, links, search queries, and draft text differ from all prior checked-in browser holdouts. "
            "Local pages are deterministic. Public form tasks type only unsent Wikipedia sandbox drafts. "
            "Every completion is checked independently from the D1 finish choice."
        ),
    })
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v29 must contain 50 cases across twelve categories")
    _validate_unique_goals(manifest)
    return manifest


def _validate_unique_goals(manifest: dict) -> None:
    seen: dict[str, str] = {}
    for path in sorted((ROOT / "docs/evaluation/data").glob("browser-release-held-out-v*.json")):
        if path.resolve() == OUTPUT.resolve():
            continue
        if path.name.endswith("-results.json"):
            continue
        try:
            prior = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for case in prior.get("cases", []):
            if case.get("goal"):
                seen.setdefault(case["goal"], path.name)
    current: set[str] = set()
    for case in manifest["cases"]:
        goal = case.get("goal", "")
        if not goal or goal in current:
            raise AssertionError(f"Missing or duplicate v29 goal: {case['id']}")
        if goal in seen:
            raise AssertionError(f"v29 goal repeats a prior task in {seen[goal]}: {case['id']}")
        current.add(goal)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    manifest = build_manifest()
    data = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if args.dry_run:
        print(f"v29 preflight: {len(manifest['cases'])} cases, {len({c['category'] for c in manifest['cases']})} categories")
        print(f"candidate_sha256={hashlib.sha256(data.encode('utf-8')).hexdigest()}")
        return 0
    OUTPUT.write_text(data, encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")
    print(f"sha256={hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
