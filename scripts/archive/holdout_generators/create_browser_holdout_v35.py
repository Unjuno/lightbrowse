"""Generate a fresh, disjoint 50-case browser holdout for release evaluation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v34.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v35.json"

TEXT_TASKS = (
    ("North pier inspection journal", "Confirm the brass latch is secure", "Enter 'Confirm the brass latch is secure' in the North pier inspection journal."),
    ("西棟の設備点検メモ", "予備灯の動作を確認", "「予備灯の動作を確認」を西棟の設備点検メモに入力してください。"),
    ("Orchard shipping reference", "OR-26831", "Set the Orchard shipping reference to 'OR-26831'."),
    ("Museum crate handling note", "Keep the blue crate upright during unloading", "Write 'Keep the blue crate upright during unloading' in the Museum crate handling note."),
    ("北側倉庫の温度記録", "午後三時の室温を記録", "「午後三時の室温を記録」を北側倉庫の温度記録に入力してください。"),
    ("Canal lock maintenance tag", "CL-26836", "Replace the Canal lock maintenance tag with 'CL-26836'."),
)
OPTION_TASKS = (
    ("North pier fire-safety review interval field", "Every 18 months", "Select", "Select 'Every 18 months' for the North pier fire-safety review interval field."),
    ("Orchard cold-room delivery window field", "08:40–09:25", "Choose", "Choose '08:40–09:25' for the Orchard cold-room delivery window field."),
    ("Canal lock flood sensor setting", "Enabled", "Set", "Set 'Enabled' for the Canal lock flood sensor setting."),
    ("Museum crate inspection schedule field", "After each transfer", "Select", "Select 'After each transfer' for the Museum crate inspection schedule field."),
    ("西棟の非常灯の点検頻度", "毎月", "Choose", "「毎月」を西棟の非常灯の点検頻度で選択して。"),
    ("North warehouse ventilation log interval field", "Every 12 weeks", "Set", "Set 'Every 12 weeks' in the North warehouse ventilation log interval field."),
)
SCROLL_TASKS = (
    ("Scroll down to the bottom of the North pier inspection journal.", "North pier inspection journal"),
    ("Scroll back to the beginning of the orchard delivery ledger.", "Orchard delivery ledger"),
    ("Scroll down to the end of the museum crate register.", "Museum crate register"),
    ("Return to the top of the canal lock maintenance record.", "Canal lock maintenance record"),
    ("Go all the way down to the bottom of the west-wing light test log.", "West-wing light test log"),
    ("Move back to the beginning of the north warehouse temperature sheet.", "North warehouse temperature sheet"),
)
NAVIGATION_TASKS = (
    ("Open the 'North pier inspection guide' page.", "North pier inspection guide", "Check the railing bolts before opening the east walkway."),
    ("「西棟の非常灯交換手順」を開いてください。", "西棟の非常灯交換手順", "交換後に非常灯が点灯することを確認してください。"),
    ("Open the 'Orchard cold-room checklist' page.", "Orchard cold-room checklist", "Record the temperature before moving the produce."),
    ("「北側倉庫の換気確認票」のページを表示してください。", "北側倉庫の換気確認票", "給気口の前に荷物がないことを確認してください。"),
    ("Open the 'Canal lock opening procedure' page.", "Canal lock opening procedure", "Confirm the downstream gate is closed before filling the chamber."),
    ("「市立博物館の木箱搬入記録」を開いてください。", "市立博物館の木箱搬入記録", "到着時に木箱の封印番号を記録してください。"),
)
HISTORY_TASKS = (
    ("Return to the page immediately before this one.", "North pier visitor hours", "The east walkway opens at 07:15."),
    ("Take me back to the page I was on just before this one.", "Orchard cold-room procedure", "Check the display before unloading produce."),
    ("Show the page I visited just before this one.", "Canal lock water-level schedule", "The lower gate is inspected each Thursday."),
    ("Return to the previously visited page.", "Museum crate intake map", "The loading bay is beside entrance C."),
    ("前のページに戻ってください。", "西棟の非常灯点検案内", "点灯を確認してから点検済みの印を付けます。"),
    ("Go back to the page visited immediately before this one.", "North warehouse closing record", "Lock the service door after checking the vent."),
)
KEYBOARD_GOALS = (
    "Select all text in the focused pier-inspection textbox.",
    "Highlight every character in the focused orchard-lot field.",
    "Select every character in the focused canal-gate textbox.",
    "Highlight all the text in the focused museum-crate field.",
    "Select the full value in the focused west-wing textbox.",
    "Highlight every character in the focused warehouse-zone textbox.",
)
PUBLIC_NAVIGATION = (
    ("https://www.python.org/", "https://docs.python.org/3/library/math.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "https://docs.python.org/3/library/statistics.html"),
    ("https://www.python.org/", "https://docs.python.org/3/library/urllib.parse.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/string.html", "string — Common string operations"),
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/urllib.parse.html", "urllib.parse — Parse URLs into components"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/time.html", "Scroll down to the bottom of this time module reference page."),
    ("https://docs.python.org/3/library/copy.html", "Move all the way to the bottom of the copy module page."),
    ("https://www.sqlite.org/lang_with.html", "Scroll down to the bottom of the SQLite WITH clause page."),
)
PUBLIC_FORM_VALUES = ("Draft marker cobalt 268 sigma", "Draft marker saffron 268 tau", "Draft marker jade 268 upsilon")
PUBLIC_SEARCH_QUERIES = ("Alaska coastal glacier calving documentary", "Hokkaido red fox winter wildlife footage")
PUBLIC_MEDIA = (("Sintel 2010 open source fantasy short by Blender", "Sintel"), ("unused", "unused"))


def _set_url(case: dict, start: str, destination: str, goal: str) -> None:
    case["start_url"] = start
    case["goal"] = goal
    case["allowed_destinations"] = [destination]
    case["allowed_final_urls"] = [destination]
    case["checks"] = [{"field": "url", "equals": destination}]


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v34-", "v35-", 1)
        category = case["category"]
        index = int(case["id"].rsplit("-", 1)[-1]) - 1
        if category == "media_playback" and index == 1:
            category = "public_navigation"
            case["category"] = category
            case["id"] = "v35-public-navigation-03"
            index = 2
        if category == "text_entry":
            label, value, goal = TEXT_TASKS[index]; case["goal"] = goal
            case["html"] = (f"<meta charset='utf-8'><title>Service form 35-{index+1}</title><form><label>{label}<input aria-label='{label}'></label>"
                f"<label>Unrelated field<input aria-label='Unrelated field' value='Preserve value {index+1}'></label></form>")
            case["checks"] = [{"field":"form_value","target_description":f"textbox {label}","equals":value}]
        elif category == "option_selection":
            label, value, _verb, goal = OPTION_TASKS[index]; case["goal"] = goal
            options = ["Disabled", value, "Not scheduled"]
            tags = "".join(f"<option{' selected' if pos == 0 else ''}>{option}</option>" for pos, option in enumerate(options))
            case["html"] = f"<meta charset='utf-8'><title>Settings panel 35-{index+1}</title><label>{label}<select aria-label='{label}'>{tags}</select></label>"
            case["checks"] = [{"field":"form_value","target_description":f"combobox {label}","equals":value}]
        elif category == "scroll":
            goal, title = SCROLL_TASKS[index]; case["goal"] = goal
            direction = "top" if "top" in goal or "beginning" in goal or "start" in goal else "bottom"
            case["html"] = (f"<meta charset='utf-8'><title>v35 long record {index+1}</title><main style='height:7600px'><h1>{title}</h1>"
                f"<p>Opening entry 35-{index+1}.</p><section style='position:absolute;top:3800px'>Midpoint reading 35-{index+1}.</section>"
                f"<footer style='position:absolute;top:7400px'>Final record 35-{index+1}.</footer><script>window.scrollTo(0,2400)</script></main>")
            case["checks"] = [{"field":"scroll_position","equals":direction}]
        elif category == "navigation":
            goal, title, body = NAVIGATION_TASKS[index]; case["goal"] = goal; case["start_path"] = "/start"
            case["routes"] = {"/start":f"<meta charset='utf-8'><title>Index 34-{index+1}</title><h1>Index 34-{index+1}</h1><a href='/archive'>Old record: {title}</a><a href='/goal'>{title}</a>",
                "/archive":f"<meta charset='utf-8'><title>Old record: {title}</title><h1>Old record: {title}</h1><a href='/goal'>{title}</a>",
                "/goal":f"<meta charset='utf-8'><title>{title}</title><main><h1>{title}</h1><p>{body}</p></main>"}
            case["checks"] = [{"field":"title","equals":title},{"field":"page_text","contains":body}]
        elif category == "history":
            goal,title,body=HISTORY_TASKS[index]; case["goal"]=goal
            case["previous_html"]=f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
            case["html"]=f"<meta charset='utf-8'><title>Current dashboard 34-{index+1}</title><main>Current dashboard {index+1}.</main>"
            case["checks"]=[{"field":"title","equals":title},{"field":"page_text","contains":body}]
        elif category == "keyboard":
            case["goal"]=KEYBOARD_GOALS[index]; field_id=f"v35-select-{index+1}"; value=f"LB-{26820+index}"
            case["selection_field_id"]=field_id
            case["html"]=(f"<meta charset='utf-8'><title>Reference field 35-{index+1}</title><label>Reference code<input id='{field_id}' value='{value}'></label>"
                f"<script>document.getElementById('{field_id}').setSelectionRange(1,1)</script>")
        elif category == "public_navigation":
            start,target=PUBLIC_NAVIGATION[index]; _set_url(case,start,target,f"Open this URL in the browser: {target}")
        elif category == "public_link_navigation":
            start,target,label=PUBLIC_LINKS[index]; _set_url(case,start,target,f"Open the Python documentation link titled '{label}'.")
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
    manifest.update(version=35, created="2026-12-04", split="fresh-held-out", suite="browser-release",
        policy="Fresh 50-task holdout frozen before model execution. Goals, local fixture values, public link targets, queries, and draft text are new relative to prior manifests. Public forms remain unsubmitted. Every completion is independently verified.")
    if len(manifest["cases"]) != 50 or len({c["category"] for c in manifest["cases"]}) != 12:
        raise AssertionError("v35 must contain 50 cases across twelve categories")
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
        if not goal or goal in current: raise AssertionError(f"Missing or duplicate v35 goal: {case['id']}")
        if goal in seen: raise AssertionError(f"v35 goal repeats a prior task in {seen[goal]}: {case['id']}")
        if case.get("category") in {"history", "keyboard"}:
            if goal in current.values(): raise AssertionError(f"Duplicate {case['category']} action goal: {case['id']}")
        current[case["id"]] = goal


def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument("--dry-run",action="store_true"); args=parser.parse_args()
    manifest=build_manifest(); data=json.dumps(manifest,ensure_ascii=False,indent=2)+"\n"
    if args.dry_run:
        print(f"v35 preflight: {len(manifest['cases'])} cases, {len({c['category'] for c in manifest['cases']})} categories")
        print(f"candidate_sha256={hashlib.sha256(data.encode('utf-8')).hexdigest()}"); return 0
    OUTPUT.write_text(data,encoding="utf-8"); print(f"Wrote {OUTPUT.relative_to(ROOT)}"); print(f"sha256={hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}"); return 0

if __name__ == "__main__": raise SystemExit(main())
