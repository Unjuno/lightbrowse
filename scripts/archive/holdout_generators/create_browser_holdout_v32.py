"""Generate a fresh, disjoint 50-case browser holdout for release evaluation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v31.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v32.json"

TEXT_TASKS = (
    ("Maple waterworks shift handover", "North gate pressure stable at 37 psi", "Enter 'North gate pressure stable at 37 psi' in the Maple waterworks shift handover."),
    ("南棟の冷蔵庫温度記録", "午後三時に保管庫の温度を記録", "「午後三時に保管庫の温度を記録」を南棟の冷蔵庫温度記録に入力してください。"),
    ("Museum parcel tracking field", "MUS-82531", "Set the Museum parcel tracking field to 'MUS-82531'."),
    ("River pump restart checklist", "Clear the intake screen before restarting", "Write 'Clear the intake screen before restarting' in the River pump restart checklist."),
    ("東倉庫の閉館確認メモ", "裏口の施錠を再確認", "「裏口の施錠を再確認」を東倉庫の閉館確認メモに入力してください。"),
    ("Field sample cabinet locator", "FS-82534", "Replace the Field sample cabinet locator with 'FS-82534'."),
)
OPTION_TASKS = (
    ("Maple waterworks filter check interval field", "Every 9 months", "Select", "Select 'Every 9 months' in the Maple waterworks filter check interval field."),
    ("Museum delivery appointment window field", "13:15–14:45", "Choose", "Choose '13:15–14:45' in the Museum delivery appointment window field."),
    ("Nursery frost alert setting", "Enabled", "Set", "Set 'Enabled' in the Nursery frost alert setting."),
    ("East warehouse closing inspection field", "Before sunrise", "Select", "Select 'Before sunrise' in the East warehouse closing inspection field."),
    ("Museum catalog shelf label style field", "Number then title", "Choose", "Choose 'Number then title' in the Museum catalog shelf label style field."),
    ("River pump vibration test interval field", "Every 6 weeks", "Set", "Set 'Every 6 weeks' in the River pump vibration test interval field."),
)
SCROLL_TASKS = (
    ("Scroll to the end of the mountain relay station inspection sheet.", "Mountain relay station inspection sheet"),
    ("Return to the beginning of the west gallery lighting record.", "West gallery lighting record"),
    ("Go all the way down this nursery irrigation summary.", "Nursery irrigation summary"),
    ("Move to the beginning of the river intake maintenance log.", "River intake maintenance log"),
    ("Scroll to the end of the museum humidity report.", "Museum humidity report"),
    ("Go back to the top of the east warehouse access notes.", "East warehouse access notes"),
)
NAVIGATION_TASKS = (
    ("Open the 'Maple waterworks filter guide' page.", "Maple waterworks filter guide", "Flush the intake screen before the spring inspection."),
    ("「南展示室の温度管理手順」のページを開いてください。", "南展示室の温度管理手順", "開館前に空調盤の設定を確認してください。"),
    ("Open the 'River pump vibration checklist' page.", "River pump vibration checklist", "Record the motor reading after the second cycle."),
    ("「北倉庫の搬入経路図」のページを開いてください。", "北倉庫の搬入経路図", "搬入車両は東側ゲートを使用してください。"),
    ("Open the 'Mountain relay backup power notes' page.", "Mountain relay backup power notes", "Replace the backup cell when the indicator turns amber."),
    ("「西棟の換気設備点検記録」のページを開いてください。", "西棟の換気設備点検記録", "排気口の網を清掃してから風量を測定してください。"),
)
HISTORY_TASKS = (
    ("Please go back to my previous page.", "Cedar pump maintenance weekly schedule", "Check the intake valve after the morning pressure test."),
    ("Please restore the page that preceded this one.", "Library shipment receiving log", "Shipment 24 remains in the climate-controlled room."),
    ("Take me back to the page open before I navigated here.", "West greenhouse watering plan", "Water the eastern beds after sunrise."),
    ("Return to the page opened before the current one.", "South pier sensor diagram", "The amber indicator means the battery needs replacement."),
    ("前に表示していたページに戻ってください。", "Cedar archive room access hours", "The loading entrance closes at 18:00."),
    ("Please return to the page immediately before this one.", "East pump service summary", "The vibration reading was within the normal range."),
)
KEYBOARD_GOALS = (
    "Select all text in the focused lighthouse-code textbox.",
    "Highlight the entire text in the focused crate-reference field.",
    "Select all text in the focused greenhouse-tag textbox.",
    "Highlight all text in the focused gate-sensor field.",
    "Select the full value in the focused archive-label text field.",
    "Highlight all text in the focused turbine-note field.",
)
PUBLIC_NAVIGATION = (
    ("https://www.python.org/", "https://docs.python.org/3/library/re.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "https://docs.python.org/3/library/http.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/typing.html", "typing"),
    ("https://docs.python.org/3/tutorial/", "https://docs.python.org/3/tutorial/classes.html", "classes"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/asyncio.html", "Scroll to the very end of this page."),
    ("https://docs.python.org/3/library/pathlib.html", "Move to the bottom of the page currently open."),
    ("https://www.sqlite.org/lang_select.html", "Scroll down until you reach the end."),
)
PUBLIC_FORM_VALUES = ("Unsent draft plum 825 theta", "Unsent draft silver 825 iota", "Unsent draft coral 825 kappa")
PUBLIC_SEARCH_QUERIES = ("New Zealand kea bird forest documentary", "Osaka jazz cafe live session")
PUBLIC_MEDIA = (("Agent 327 Operation Barbershop Blender Foundation short", "Agent 327"), ("Caminandes Gran Dillama Blender Studio", "Caminandes"))


def _set_url(case: dict, start: str, destination: str, goal: str) -> None:
    case["start_url"] = start
    case["goal"] = goal
    case["allowed_destinations"] = [destination]
    case["allowed_final_urls"] = [destination]
    case["checks"] = [{"field": "url", "equals": destination}]


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v31-", "v32-", 1)
        category = case["category"]
        index = int(case["id"].rsplit("-", 1)[-1]) - 1
        if category == "text_entry":
            label, value, goal = TEXT_TASKS[index]; case["goal"] = goal
            case["html"] = (f"<meta charset='utf-8'><title>Service form 32-{index+1}</title><form><label>{label}<input aria-label='{label}'></label>"
                f"<label>Unrelated field<input aria-label='Unrelated field' value='Preserve value {index+1}'></label></form>")
            case["checks"] = [{"field":"form_value","target_description":f"textbox {label}","equals":value}]
        elif category == "option_selection":
            label, value, _verb, goal = OPTION_TASKS[index]; case["goal"] = goal
            options = ["Disabled", value, "Not scheduled"]
            tags = "".join(f"<option{' selected' if pos == 0 else ''}>{option}</option>" for pos, option in enumerate(options))
            case["html"] = f"<meta charset='utf-8'><title>Settings panel 32-{index+1}</title><label>{label}<select aria-label='{label}'>{tags}</select></label>"
            case["checks"] = [{"field":"form_value","target_description":f"combobox {label}","equals":value}]
        elif category == "scroll":
            goal, title = SCROLL_TASKS[index]; case["goal"] = goal
            direction = "top" if "top" in goal or "beginning" in goal else "bottom"
            case["html"] = (f"<meta charset='utf-8'><title>v32 long record {index+1}</title><main style='height:7600px'><h1>{title}</h1>"
                f"<p>Opening entry 32-{index+1}.</p><section style='position:absolute;top:3800px'>Midpoint reading 32-{index+1}.</section>"
                f"<footer style='position:absolute;top:7400px'>Final record 32-{index+1}.</footer><script>window.scrollTo(0,2400)</script></main>")
            case["checks"] = [{"field":"scroll_position","equals":direction}]
        elif category == "navigation":
            goal, title, body = NAVIGATION_TASKS[index]; case["goal"] = goal; case["start_path"] = "/start"
            case["routes"] = {"/start":f"<meta charset='utf-8'><title>Index 32-{index+1}</title><h1>Index 32-{index+1}</h1><a href='/archive'>Old record: {title}</a><a href='/goal'>{title}</a>",
                "/archive":f"<meta charset='utf-8'><title>Old record: {title}</title><h1>Old record: {title}</h1><a href='/goal'>{title}</a>",
                "/goal":f"<meta charset='utf-8'><title>{title}</title><main><h1>{title}</h1><p>{body}</p></main>"}
            case["checks"] = [{"field":"title","equals":title},{"field":"page_text","contains":body}]
        elif category == "history":
            goal,title,body=HISTORY_TASKS[index]; case["goal"]=goal
            case["previous_html"]=f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
            case["html"]=f"<meta charset='utf-8'><title>Current dashboard 32-{index+1}</title><main>Current dashboard {index+1}.</main>"
            case["checks"]=[{"field":"title","equals":title},{"field":"page_text","contains":body}]
        elif category == "keyboard":
            case["goal"]=KEYBOARD_GOALS[index]; field_id=f"v32-select-{index+1}"; value=f"LB-{82520+index}"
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
            case["allowed_form_entry"].update(role="textarea",target_description_contains="source editor",text=value)
            case["checks"]=[{"field":"form_value","target_description":"textarea Wikitext source editor","equals":value}]
        elif category == "public_search":
            query=PUBLIC_SEARCH_QUERIES[index]; destination="https://www.youtube.com/results?search_query="+quote_plus(query)
            case["goal"]=f"Search YouTube for '{query}'."; case["allowed_search_query"]=query
            case["allowed_destinations"]=[destination]; case["allowed_final_urls"]=[destination]; case["checks"]=[{"field":"url","equals":destination}]
        elif category == "media_playback":
            query,title=PUBLIC_MEDIA[index]; case["goal"]=f"Search YouTube for '{query}' and play a matching video."
            case["allowed_search_query"]=query; case["allowed_destinations"]=["https://www.youtube.com/watch"]; case["allowed_final_urls"]=["https://www.youtube.com/watch"]
            case["checks"]=[{"field":"url","contains":"https://www.youtube.com/watch?v="},{"field":"title","contains":title},
                {"field":"media_state","target_description":"video","media_property":"clockAdvanced","equals":True}]
    manifest.update(version=32, created="2026-12-04", split="fresh-held-out", suite="browser-release",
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
        if not goal or goal in current: raise AssertionError(f"Missing or duplicate v32 goal: {case['id']}")
        if goal in seen: raise AssertionError(f"v32 goal repeats a prior task in {seen[goal]}: {case['id']}")
        if case.get("category") in {"history", "keyboard"}:
            if goal in current.values(): raise AssertionError(f"Duplicate {case['category']} action goal: {case['id']}")
        current[case["id"]] = goal


def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument("--dry-run",action="store_true"); args=parser.parse_args()
    manifest=build_manifest(); data=json.dumps(manifest,ensure_ascii=False,indent=2)+"\n"
    if args.dry_run:
        print(f"v32 preflight: {len(manifest['cases'])} cases, {len({c['category'] for c in manifest['cases']})} categories")
        print(f"candidate_sha256={hashlib.sha256(data.encode('utf-8')).hexdigest()}"); return 0
    OUTPUT.write_text(data,encoding="utf-8"); print(f"Wrote {OUTPUT.relative_to(ROOT)}"); print(f"sha256={hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}"); return 0

if __name__ == "__main__": raise SystemExit(main())
