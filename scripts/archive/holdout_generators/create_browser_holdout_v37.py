"""Freeze a new 50-case browser release holdout before D1 evaluation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v36.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v37.json"

TEXT_TASKS = (
    ("Mountain clinic reception log", "Confirm the east entrance ramp is clear", "Enter 'Confirm the east entrance ramp is clear' in the Mountain clinic reception log."),
    ("図書館の返却記録", "児童書の棚を午後に確認", "「児童書の棚を午後に確認」を図書館の返却記録に入力してください。"),
    ("Harbor parcel tracking note", "HP-84621", "Set the Harbor parcel tracking note to 'HP-84621'."),
    ("Community hall setup memo", "Place the folding chairs beside the west wall", "Write 'Place the folding chairs beside the west wall' in the Community hall setup memo."),
    ("東棟の清掃記録", "午前九時に窓を開ける", "「午前九時に窓を開ける」を東棟の清掃記録に入力してください。"),
    ("Hilltop weather station tag", "WX-84626", "Replace the Hilltop weather station tag with 'WX-84626'."),
)
OPTION_TASKS = (
    ("Clinic emergency-light inspection cadence field", "Every 14 months", "Select", "Select 'Every 14 months' for the Clinic emergency-light inspection cadence field."),
    ("Library book-cart dispatch window field", "13:20–13:55", "Choose", "Choose '13:20–13:55' for the Library book-cart dispatch window field."),
    ("Harbor weather buoy mode", "Calibration", "Set", "Set 'Calibration' for the Harbor weather buoy mode."),
    ("Community hall floor review cycle field", "After every event", "Select", "Select 'After every event' for the Community hall floor review cycle field."),
    ("東棟の換気点検", "四半期ごと", "Choose", "「四半期ごと」を東棟の換気点検で選択してください。"),
    ("Hilltop sensor battery inspection interval field", "Every 20 weeks", "Set", "Set 'Every 20 weeks' in the Hilltop sensor battery inspection interval field."),
)
SCROLL_TASKS = (
    ("Scroll to the end of the clinic shift journal.", "Clinic shift journal", "bottom"),
    ("Return to the beginning of the library stock ledger.", "Library stock ledger", "top"),
    ("Move all the way down to the bottom of the harbor tide record.", "Harbor tide record", "bottom"),
    ("Return the viewport to the top of the community hall checklist.", "Community hall checklist", "top"),
    ("Go to the very end of the east-wing cleaning log.", "East-wing cleaning log", "bottom"),
    ("Scroll back to the beginning of the hilltop weather sheet.", "Hilltop weather sheet", "top"),
)
NAVIGATION_TASKS = (
    ("Open the 'Clinic weekend staffing plan' page.", "Clinic weekend staffing plan", "Keep the triage desk covered during lunch."),
    ("「図書館の新刊受入手順」を開いてください。", "図書館の新刊受入手順", "受入番号を本の裏表紙に記入してください。"),
    ("Open the 'Harbor fog-signal service checklist' page.", "Harbor fog-signal service checklist", "Test the backup lamp after the horn inspection."),
    ("「市民会館の鍵貸出案内」のページを表示してください。", "市民会館の鍵貸出案内", "返却時は貸出台帳に時刻を記録してください。"),
    ("Open the 'East wing window-cleaning procedure' page.", "East wing window-cleaning procedure", "Place the warning sign before wet cleaning."),
    ("「山頂観測所の降雪記録票」を開いてください。", "山頂観測所の降雪記録票", "測定値は日付と一緒に記録します。"),
)
HISTORY_TASKS = (
    ("Return to the page immediately before this one.", "Clinic appointment board", "Use the side entrance after 18:00."),
    ("Go back to the previous page.", "Library floor map", "The local-history shelves are on level two."),
    ("Show the page I visited just before this one.", "Harbor radio channel chart", "Channel 12 is reserved for port notices."),
    ("Return to the previously visited page.", "Community hall booking calendar", "The small meeting room seats eight."),
    ("前のページに戻ってください。", "東棟の窓清掃予定", "雨天時は作業を翌日に延期します。"),
    ("Take me back to the page I was on just before this one.", "Hilltop weather instrument map", "The snow gauge is beside marker H-3."),
)
KEYBOARD_GOALS = (
    "Highlight every character in the focused clinic-record textbox.",
    "Select the entire text in the focused library-shelf field.",
    "Highlight the full value in the focused harbor-marker textbox.",
    "Select all text in the focused community-room field.",
    "Highlight every character in the focused east-wing textbox.",
    "Select the complete value in the focused weather-station field.",
)
PUBLIC_NAVIGATION = (
    ("https://www.python.org/", "https://docs.python.org/3/library/cmd.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "https://docs.python.org/3/library/filecmp.html"),
    ("https://www.python.org/", "https://docs.python.org/3/library/pprint.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/csv.html", "csv — CSV File Reading and Writing"),
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/json.html", "json — JSON encoder and decoder"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/inspect.html", "Scroll down to the end of the inspect module documentation."),
    ("https://docs.python.org/3/library/selectors.html", "Move all the way to the bottom of the selectors module reference."),
    ("https://www.sqlite.org/lang_aggfunc.html", "Scroll to the bottom of the SQLite aggregate functions page."),
)
PUBLIC_FORM_VALUES = ("Draft marker plum 846 delta", "Draft marker silver 846 epsilon", "Draft marker coral 846 zeta")
PUBLIC_SEARCH_QUERIES = ("Patagonia puma conservation camera documentary", "Okinawa sea turtle nesting beach wildlife video")
PUBLIC_MEDIA = ("Tears of Steel Blender open movie science fiction short", "Tears of Steel")


def set_url(case: dict, start: str, target: str, goal: str) -> None:
    case.update(start_url=start, goal=goal, allowed_destinations=[target],
                allowed_final_urls=[target], checks=[{"field": "url", "equals": target}])


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v36-", "v37-", 1)
        category = case["category"]
        index = int(case["id"].rsplit("-", 1)[-1]) - 1
        if category == "text_entry":
            label, value, goal = TEXT_TASKS[index]
            case["goal"] = goal
            case["html"] = (f"<meta charset='utf-8'><title>Dispatch note 36-{index+1}</title><form><label>{label}<input aria-label='{label}'></label>"
                            f"<label>Secondary field<input aria-label='Secondary field' value='Keep reference {index+1}'></label></form>")
            case["checks"] = [{"field": "form_value", "target_description": f"textbox {label}", "equals": value}]
        elif category == "option_selection":
            label, value, _verb, goal = OPTION_TASKS[index]
            case["goal"] = goal
            choices = ["Unavailable", value, "Not reviewed"]
            options = "".join(f"<option{' selected' if pos == 0 else ''}>{choice}</option>" for pos, choice in enumerate(choices))
            case["html"] = f"<meta charset='utf-8'><title>Operations control 36-{index+1}</title><label>{label}<select aria-label='{label}'>{options}</select></label>"
            case["checks"] = [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}]
        elif category == "scroll":
            goal, title, direction = SCROLL_TASKS[index]
            case["goal"] = goal
            case["html"] = (f"<meta charset='utf-8'><title>v37 field record {index+1}</title><main style='height:8200px'><h1>{title}</h1>"
                            f"<p>Opening entry 36-{index+1}.</p><section style='position:absolute;top:4100px'>Midpoint entry 36-{index+1}.</section>"
                            f"<footer style='position:absolute;top:8000px'>Closing entry 36-{index+1}.</footer><script>window.scrollTo(0,2700)</script></main>")
            case["checks"] = [{"field": "scroll_position", "equals": direction}]
        elif category == "navigation":
            goal, title, body = NAVIGATION_TASKS[index]
            case["goal"] = goal
            case["start_path"] = "/start"
            case["routes"] = {
                "/start": f"<meta charset='utf-8'><title>Route index 36-{index+1}</title><h1>Route index 36-{index+1}</h1><a href='/archive'>Earlier note: {title}</a><a href='/goal'>{title}</a>",
                "/archive": f"<meta charset='utf-8'><title>Earlier note: {title}</title><h1>Earlier note: {title}</h1><a href='/goal'>{title}</a>",
                "/goal": f"<meta charset='utf-8'><title>{title}</title><main><h1>{title}</h1><p>{body}</p></main>",
            }
            case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]
        elif category == "history":
            goal, title, body = HISTORY_TASKS[index]
            case["goal"] = goal
            case["previous_html"] = f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
            case["html"] = f"<meta charset='utf-8'><title>Operations board 36-{index+1}</title><main>Current board {index+1}.</main>"
            case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]
        elif category == "keyboard":
            case["goal"] = KEYBOARD_GOALS[index]
            field_id = f"v37-selection-{index+1}"
            value = f"LB-731{index+1}"
            case["selection_field_id"] = field_id
            case["html"] = (f"<meta charset='utf-8'><title>Inventory label 36-{index+1}</title><label>Inventory tag<input id='{field_id}' value='{value}'></label>"
                            f"<script>document.getElementById('{field_id}').setSelectionRange(1,1)</script>")
        elif category == "public_navigation":
            start, target = PUBLIC_NAVIGATION[index]
            set_url(case, start, target, f"Open this URL in the browser: {target}")
        elif category == "public_link_navigation":
            start, target, title = PUBLIC_LINKS[index]
            set_url(case, start, target, f"Open the Python documentation link titled '{title}'.")
        elif category == "public_scroll":
            start, goal = PUBLIC_SCROLL[index]
            case.update(start_url=start, goal=goal, allowed_destinations=[start], allowed_final_urls=[start],
                        checks=[{"field": "scroll_position", "equals": "bottom"}])
        elif category == "public_form_entry":
            value = PUBLIC_FORM_VALUES[index]
            case["goal"] = f"Put '{value}' in the Wikipedia source editor. Do not submit."
            case["allowed_form_entry"].update(role="textarea", target_description_contains="div", text=value)
            case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]
        elif category == "public_search":
            query = PUBLIC_SEARCH_QUERIES[index]
            target = "https://www.youtube.com/results?search_query=" + quote_plus(query)
            case.update(goal=f"Search YouTube for '{query}'.", allowed_search_query=query,
                        allowed_destinations=[target], allowed_final_urls=[target], checks=[{"field": "url", "equals": target}])
        elif category == "media_playback":
            query, title = PUBLIC_MEDIA
            case.update(goal=f"Search YouTube for '{query}' and play a matching video.", allowed_search_query=query,
                        allowed_destinations=["https://www.youtube.com/watch"], allowed_final_urls=["https://www.youtube.com/watch"],
                        checks=[{"field": "url", "contains": "https://www.youtube.com/watch?v="},
                                {"field": "title", "contains": title},
                                {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True}])
    manifest.update(version=37, created="2026-12-04", split="fresh-held-out", suite="browser-release",
                    policy="Fresh 50-case holdout frozen before model execution. Every task prompt, local fixture value, public URL/query/link target, and Wikipedia draft marker is new relative to earlier browser holdouts. Public forms remain unsubmitted; each completion is independently checked.")
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v37 requires 50 cases in twelve categories")
    validate_unique_goals(manifest)
    return manifest


def validate_unique_goals(manifest: dict) -> None:
    seen: dict[str, str] = {}
    for path in (ROOT / "docs/evaluation/data").glob("browser-release-held-out-v*.json"):
        if path.resolve() == OUTPUT.resolve() or path.name.endswith("-results.json"):
            continue
        try:
            prior = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for case in prior.get("cases", []):
            if case.get("goal") and case.get("category") not in {"history", "keyboard"}:
                seen.setdefault(case["goal"], path.name)
    current: set[str] = set()
    for case in manifest["cases"]:
        goal = case.get("goal", "")
        if not goal or goal in current or goal in seen:
            raise AssertionError(f"Missing, duplicate, or previously exposed v37 goal: {case['id']}")
        current.add(goal)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    manifest = build_manifest()
    data = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if args.dry_run:
        print(f"v37 preflight: {len(manifest['cases'])} cases, {len({case['category'] for case in manifest['cases']})} categories")
        print(f"candidate_sha256={hashlib.sha256(data.encode('utf-8')).hexdigest()}")
        return 0
    OUTPUT.write_text(data, encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")
    print(f"sha256={hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
