"""Generate a fresh, disjoint 50-case browser holdout for release evaluation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v31.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v33.json"

TEXT_TASKS = (
    ("West observatory night shift note", "Dome motor temperature reached 28 C", "Enter 'Dome motor temperature reached 28 C' in the West observatory night shift note."),
    ("東棟の給水設備点検票", "予備ポンプの圧力を記録", "「予備ポンプの圧力を記録」を東棟の給水設備点検票に入力してください。"),
    ("Botanical garden shipment tag", "BG-93642", "Set the Botanical garden shipment tag to 'BG-93642'."),
    ("Hill station generator checklist", "Inspect the exhaust vent before startup", "Write 'Inspect the exhaust vent before startup' in the Hill station generator checklist."),
    ("西館の展示準備メモ", "入口の案内板を確認", "「入口の案内板を確認」を西館の展示準備メモに入力してください。"),
    ("Wetland sample drawer locator", "WS-93645", "Replace the Wetland sample drawer locator with 'WS-93645'."),
)
OPTION_TASKS = (
    ("West observatory lens cleaning interval field", "Every 11 months", "Select", "Select 'Every 11 months' in the West observatory lens cleaning interval field."),
    ("Botanical garden delivery slot field", "09:45–11:15", "Choose", "Choose '09:45–11:15' in the Botanical garden delivery slot field."),
    ("Wetland flood alert setting", "Enabled", "Set", "Set 'Enabled' in the Wetland flood alert setting."),
    ("Hill station generator inspection field", "After the evening run", "Select", "Select 'After the evening run' in the Hill station generator inspection field."),
    ("West gallery label layout field", "Title above accession number", "Choose", "Choose 'Title above accession number' in the West gallery label layout field."),
    ("East waterworks pump test interval field", "Every 8 weeks", "Set", "Set 'Every 8 weeks' in the East waterworks pump test interval field."),
)
SCROLL_TASKS = (
    ("Go to the bottom of the hill station generator inspection sheet.", "Hill station generator inspection sheet"),
    ("Return to the top of the east gallery visitor log.", "East gallery visitor log"),
    ("Scroll all the way to the bottom of the wetland water-level summary.", "Wetland water-level summary"),
    ("Return to the beginning of the west observatory maintenance notes.", "West observatory maintenance notes"),
    ("Go down to the final entry in the botanical garden delivery report.", "Botanical garden delivery report"),
    ("Return to the beginning of the eastern pump service record.", "Eastern pump service record"),
)
NAVIGATION_TASKS = (
    ("Open the 'West observatory dome operating guide' page.", "West observatory dome operating guide", "Check the manual brake before enabling tracking mode."),
    ("「北別館の空調点検手順」のページを開いてください。", "北別館の空調点検手順", "吸気フィルターを清掃してから風量を測ってください。"),
    ("Open the 'Wetland field station water sampling plan' page.", "Wetland field station water sampling plan", "Collect the upstream sample before the midday reading."),
    ("「東棟の来館者受付案内」のページを開いてください。", "東棟の来館者受付案内", "団体受付は一階の案内カウンターで行います。"),
    ("Open the 'Hill station backup generator card' page.", "Hill station backup generator card", "Run the transfer test after checking the fuel level."),
    ("「西倉庫の冷蔵設備点検票」のページを開いてください。", "西倉庫の冷蔵設備点検票", "冷却ファンの異音がないか確認してください。"),
)
HISTORY_TASKS = (
    ("Show the page that was visible directly before the current one.", "West observatory nightly schedule", "Tracking calibration begins at 21:30."),
    ("Return to the page I had open before arriving here.", "Wetland sample collection guide", "Take the upstream vial before the downstream vial."),
    ("Show me the browser page that was active just before I arrived here.", "Botanical garden visitor hours", "The glasshouse closes at 17:00."),
    ("Go to the page preceding this one.", "Hill station generator safety card", "Keep the transfer switch in neutral during inspection."),
    ("Please return to the page that was open before this one.", "西館の展示室案内", "企画展示の入口は二階です。"),
    ("この前に表示したページに戻ってください。", "East waterworks valve reference", "The bypass handle turns clockwise to close."),
)
KEYBOARD_GOALS = (
    "Highlight the complete text in the focused observatory-code textbox.",
    "Select every character in the focused wetland-sample text field.",
    "Highlight every character in the focused garden-tag textbox.",
    "Select all the text in the focused generator-id field.",
    "Select the entire text in the focused exhibit-label text field.",
    "Highlight the full text in the focused water-valve textbox.",
)
PUBLIC_NAVIGATION = (
    ("https://www.python.org/", "https://docs.python.org/3/library/csv.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "https://docs.python.org/3/library/contextlib.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/fnmatch.html", "fnmatch"),
    ("https://docs.python.org/3/tutorial/", "https://docs.python.org/3/tutorial/modules.html", "modules"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/itertools.html", "Scroll to the end of this document."),
    ("https://docs.python.org/3/library/abc.html", "Reach the bottom of this open document."),
    ("https://www.sqlite.org/lang_with.html", "Please scroll all the way to the end."),
)
PUBLIC_FORM_VALUES = ("Unsent draft jade 936 lambda", "Unsent draft bronze 936 mu", "Unsent draft indigo 936 nu")
PUBLIC_SEARCH_QUERIES = ("Norwegian coastal train winter scenery video", "Hokkaido fox wildlife camera night")
PUBLIC_MEDIA = (("Tears of Steel Blender Studio official short film", "Tears of Steel"), ("Sintel Blender Studio official animation", "Sintel"))


def _set_url(case: dict, start: str, destination: str, goal: str) -> None:
    case["start_url"] = start
    case["goal"] = goal
    case["allowed_destinations"] = [destination]
    case["allowed_final_urls"] = [destination]
    case["checks"] = [{"field": "url", "equals": destination}]


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v31-", "v33-", 1)
        category = case["category"]
        index = int(case["id"].rsplit("-", 1)[-1]) - 1
        if category == "text_entry":
            label, value, goal = TEXT_TASKS[index]; case["goal"] = goal
            case["html"] = (f"<meta charset='utf-8'><title>Service form 33-{index+1}</title><form><label>{label}<input aria-label='{label}'></label>"
                f"<label>Unrelated field<input aria-label='Unrelated field' value='Preserve value {index+1}'></label></form>")
            case["checks"] = [{"field":"form_value","target_description":f"textbox {label}","equals":value}]
        elif category == "option_selection":
            label, value, _verb, goal = OPTION_TASKS[index]; case["goal"] = goal
            options = ["Disabled", value, "Not scheduled"]
            tags = "".join(f"<option{' selected' if pos == 0 else ''}>{option}</option>" for pos, option in enumerate(options))
            case["html"] = f"<meta charset='utf-8'><title>Settings panel 33-{index+1}</title><label>{label}<select aria-label='{label}'>{tags}</select></label>"
            case["checks"] = [{"field":"form_value","target_description":f"combobox {label}","equals":value}]
        elif category == "scroll":
            goal, title = SCROLL_TASKS[index]; case["goal"] = goal
            direction = "top" if "top" in goal or "beginning" in goal or "start" in goal else "bottom"
            case["html"] = (f"<meta charset='utf-8'><title>v33 long record {index+1}</title><main style='height:7600px'><h1>{title}</h1>"
                f"<p>Opening entry 33-{index+1}.</p><section style='position:absolute;top:3800px'>Midpoint reading 33-{index+1}.</section>"
                f"<footer style='position:absolute;top:7400px'>Final record 33-{index+1}.</footer><script>window.scrollTo(0,2400)</script></main>")
            case["checks"] = [{"field":"scroll_position","equals":direction}]
        elif category == "navigation":
            goal, title, body = NAVIGATION_TASKS[index]; case["goal"] = goal; case["start_path"] = "/start"
            case["routes"] = {"/start":f"<meta charset='utf-8'><title>Index 33-{index+1}</title><h1>Index 33-{index+1}</h1><a href='/archive'>Old record: {title}</a><a href='/goal'>{title}</a>",
                "/archive":f"<meta charset='utf-8'><title>Old record: {title}</title><h1>Old record: {title}</h1><a href='/goal'>{title}</a>",
                "/goal":f"<meta charset='utf-8'><title>{title}</title><main><h1>{title}</h1><p>{body}</p></main>"}
            case["checks"] = [{"field":"title","equals":title},{"field":"page_text","contains":body}]
        elif category == "history":
            goal,title,body=HISTORY_TASKS[index]; case["goal"]=goal
            case["previous_html"]=f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
            case["html"]=f"<meta charset='utf-8'><title>Current dashboard 33-{index+1}</title><main>Current dashboard {index+1}.</main>"
            case["checks"]=[{"field":"title","equals":title},{"field":"page_text","contains":body}]
        elif category == "keyboard":
            case["goal"]=KEYBOARD_GOALS[index]; field_id=f"v33-select-{index+1}"; value=f"LB-{93620+index}"
            case["selection_field_id"]=field_id
            case["html"]=(f"<meta charset='utf-8'><title>Reference field {index+1}</title><label>Reference code<input id='{field_id}' value='{value}'></label>"
                f"<script>document.getElementById('{field_id}').setSelectionRange(1,1)</script>")
        elif category == "public_navigation":
            start,target=PUBLIC_NAVIGATION[index]; _set_url(case,start,target,f"Open this URL in the browser: {target}")
        elif category == "public_link_navigation":
            start,target,label=PUBLIC_LINKS[index]; _set_url(case,start,target,f"Open the '{label}' section.")
        elif category == "public_scroll":
            start,goal=PUBLIC_SCROLL[index]; case.update(start_url=start,goal=goal,allowed_destinations=[start],allowed_final_urls=[start],checks=[{"field":"scroll_position","equals":"bottom"}])
        elif category == "public_form_entry":
            value=PUBLIC_FORM_VALUES[index]; case["goal"]=f"Put '{value}' in the Wikipedia source editor. Do not submit."
            case["allowed_form_entry"].update(role="textarea",target_description_contains="div",text=value)
            case["checks"]=[{"field":"form_value","target_description":"textbox div","equals":value}]
        elif category == "public_search":
            query=PUBLIC_SEARCH_QUERIES[index]; destination="https://www.youtube.com/results?search_query="+quote_plus(query)
            case["goal"]=f"Search YouTube for '{query}'."; case["allowed_search_query"]=query
            case["allowed_destinations"]=[destination]; case["allowed_final_urls"]=[destination]; case["checks"]=[{"field":"url","equals":destination}]
        elif category == "media_playback":
            query,title=PUBLIC_MEDIA[index]; case["goal"]=f"Search YouTube for '{query}' and play a matching video."
            case["allowed_search_query"]=query; case["allowed_destinations"]=["https://www.youtube.com/watch"]; case["allowed_final_urls"]=["https://www.youtube.com/watch"]
            case["checks"]=[{"field":"url","contains":"https://www.youtube.com/watch?v="},{"field":"title","contains":title},
                {"field":"media_state","target_description":"video","media_property":"clockAdvanced","equals":True}]
    manifest.update(version=33, created="2026-12-04", split="fresh-held-out", suite="browser-release",
        policy="Fresh 50-task holdout frozen before model execution. Goals, local fixture values, public link targets, queries, and draft text are new relative to prior manifests. Public forms remain unsubmitted. Every completion is independently verified.")
    if len(manifest["cases"]) != 50 or len({c["category"] for c in manifest["cases"]}) != 12:
        raise AssertionError("v31 must contain 50 cases across twelve categories")
    _validate_unique_goals(manifest)
    return manifest


def _validate_unique_goals(manifest: dict) -> None:
    seen: dict[str,str] = {}
    for path in (ROOT/"docs/evaluation/data").glob("browser-release-held-out-v*.json"):
        if path.resolve()==OUTPUT.resolve() or path.name.endswith("-results.json"): continue
        try: prior=json.loads(path.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError): continue
        for case in prior.get("cases",[]):
            if case.get("goal") and case.get("category") not in {"history", "keyboard"}:
                seen.setdefault(case["goal"],path.name)
    current: dict[str, str] = {}
    for case in manifest["cases"]:
        goal=case.get("goal","")
        if not goal or goal in current: raise AssertionError(f"Missing or duplicate v33 goal: {case['id']}")
        if goal in seen: raise AssertionError(f"v33 goal repeats a prior task in {seen[goal]}: {case['id']}")
        if case.get("category") in {"history", "keyboard"}:
            if goal in current.values(): raise AssertionError(f"Duplicate {case['category']} action goal: {case['id']}")
        current[case["id"]] = goal


def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument("--dry-run",action="store_true"); args=parser.parse_args()
    manifest=build_manifest(); data=json.dumps(manifest,ensure_ascii=False,indent=2)+"\n"
    if args.dry_run:
        print(f"v33 preflight: {len(manifest['cases'])} cases, {len({c['category'] for c in manifest['cases']})} categories")
        print(f"candidate_sha256={hashlib.sha256(data.encode('utf-8')).hexdigest()}"); return 0
    OUTPUT.write_text(data,encoding="utf-8"); print(f"Wrote {OUTPUT.relative_to(ROOT)}"); print(f"sha256={hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}"); return 0

if __name__ == "__main__": raise SystemExit(main())
