"""Freeze a new 50-case browser release holdout before D1 evaluation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v35.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v36.json"

TEXT_TASKS = (
    ("Ferry terminal maintenance note", "Verify the west ramp indicator is green", "Enter 'Verify the west ramp indicator is green' in the Ferry terminal maintenance note."),
    ("温室の散水記録", "南側区画の給水弁を確認", "「南側区画の給水弁を確認」を温室の散水記録に入力してください。"),
    ("Riverside parcel reference", "RP-73142", "Set the Riverside parcel reference to 'RP-73142'."),
    ("Theater equipment handoff", "Return the microphone case to cabinet B", "Write 'Return the microphone case to cabinet B' in the Theater equipment handoff."),
    ("北門の巡回記録", "午後六時に施錠を確認", "「午後六時に施錠を確認」を北門の巡回記録に入力してください。"),
    ("Reservoir inspection label", "RV-73147", "Replace the Reservoir inspection label with 'RV-73147'."),
)
OPTION_TASKS = (
    ("Ferry terminal alarm test interval", "Every 9 months", "Select", "Select 'Every 9 months' for the Ferry terminal alarm test interval."),
    ("Greenhouse delivery window", "10:15–10:50", "Choose", "Choose '10:15–10:50' for the Greenhouse delivery window."),
    ("Riverside pump status", "Standby", "Set", "Set 'Standby' for the Riverside pump status."),
    ("Theater lighting inspection cycle", "Before each performance", "Select", "Select 'Before each performance' for the Theater lighting inspection cycle."),
    ("北門の巡回頻度", "隔週", "Choose", "「隔週」を北門の巡回頻度で選択してください。"),
    ("Reservoir valve review interval", "Every 16 weeks", "Set", "Set 'Every 16 weeks' in the Reservoir valve review interval."),
)
SCROLL_TASKS = (
    ("Scroll to the very bottom of the ferry maintenance journal.", "Ferry maintenance journal", "bottom"),
    ("Return to the top of the greenhouse watering ledger.", "Greenhouse watering ledger", "top"),
    ("Go all the way down to the bottom of the theater equipment register.", "Theater equipment register", "bottom"),
    ("Scroll to the beginning of the reservoir inspection report.", "Reservoir inspection report", "top"),
    ("Reach the very end of the north-gate patrol log.", "North-gate patrol log", "bottom"),
    ("Move back to the top of the riverside parcel sheet.", "Riverside parcel sheet", "top"),
)
NAVIGATION_TASKS = (
    ("Open the 'Ferry ramp inspection guide' page.", "Ferry ramp inspection guide", "Check the warning beacon before lowering the ramp."),
    ("「温室の冬季換気手順」を開いてください。", "温室の冬季換気手順", "夜間は換気窓を少しだけ開けてください。"),
    ("Open the 'Riverside pump restart checklist' page.", "Riverside pump restart checklist", "Confirm the intake screen is clear before restarting."),
    ("「北門の来訪者受付案内」のページを表示してください。", "北門の来訪者受付案内", "訪問者には受付票を一枚渡してください。"),
    ("Open the 'Theater sound desk shutdown procedure' page.", "Theater sound desk shutdown procedure", "Mute the monitor speakers before powering down."),
    ("「貯水槽の水位点検票」を開いてください。", "貯水槽の水位点検票", "点検値を記録簿に転記してください。"),
)
HISTORY_TASKS = (
    ("Go back to the page I visited just before this one.", "Ferry terminal passenger notice", "Boarding begins at platform 2."),
    ("Return to my previous page.", "Greenhouse seedling schedule", "Water the west bench before noon."),
    ("Show me the page immediately before the current one.", "Riverside pump diagram", "The bypass valve is marked P-4."),
    ("Take me to the page I was viewing before this.", "Theater lighting cue list", "Cue 12 uses the amber wash."),
    ("前に見ていたページに戻ってください。", "北門の夜間巡回案内", "巡回記録は詰所に保管します。"),
    ("Return to the page before this one in history.", "Reservoir service schedule", "The north valve is serviced in October."),
)
KEYBOARD_GOALS = (
    "Select all text in the focused ferry-inspection field.",
    "Highlight the complete value in the focused greenhouse-zone textbox.",
    "Select every character in the focused riverside-meter field.",
    "Highlight all text in the focused theater-cue textbox.",
    "Select the full value in the focused north-gate textbox.",
    "Highlight every character in the focused reservoir-tag field.",
)
PUBLIC_NAVIGATION = (
    ("https://www.python.org/", "https://docs.python.org/3/library/secrets.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "https://docs.python.org/3/library/zoneinfo.html"),
    ("https://www.python.org/", "https://docs.python.org/3/library/graphlib.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/heapq.html", "heapq — Heap queue algorithm"),
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/functools.html", "functools — Higher-order functions and operations on callable objects"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/decimal.html", "Scroll directly to the bottom of the decimal module reference page."),
    ("https://docs.python.org/3/library/asyncio-task.html", "Move to the bottom of the asyncio task documentation page."),
    ("https://www.sqlite.org/lang_select.html", "Scroll down to the end of the SQLite SELECT statement page."),
)
PUBLIC_FORM_VALUES = ("Draft marker indigo 731 alpha", "Draft marker copper 731 beta", "Draft marker spruce 731 gamma")
PUBLIC_SEARCH_QUERIES = ("Iceland volcano lava flow monitoring documentary", "Japanese crane migration wetland wildlife video")
PUBLIC_MEDIA = ("Big Buck Bunny Blender open movie full short", "Big Buck Bunny")


def set_url(case: dict, start: str, target: str, goal: str) -> None:
    case.update(start_url=start, goal=goal, allowed_destinations=[target],
                allowed_final_urls=[target], checks=[{"field": "url", "equals": target}])


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v35-", "v36-", 1)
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
            case["html"] = (f"<meta charset='utf-8'><title>v36 field record {index+1}</title><main style='height:8200px'><h1>{title}</h1>"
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
            field_id = f"v36-selection-{index+1}"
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
    manifest.update(version=36, created="2026-12-04", split="fresh-held-out", suite="browser-release",
                    policy="Fresh 50-case holdout frozen before model execution. Every task prompt, local fixture value, public URL/query/link target, and Wikipedia draft marker is new relative to earlier browser holdouts. Public forms remain unsubmitted; each completion is independently checked.")
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v36 requires 50 cases in twelve categories")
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
            raise AssertionError(f"Missing, duplicate, or previously exposed v36 goal: {case['id']}")
        current.add(goal)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    manifest = build_manifest()
    data = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if args.dry_run:
        print(f"v36 preflight: {len(manifest['cases'])} cases, {len({case['category'] for case in manifest['cases']})} categories")
        print(f"candidate_sha256={hashlib.sha256(data.encode('utf-8')).hexdigest()}")
        return 0
    OUTPUT.write_text(data, encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")
    print(f"sha256={hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
