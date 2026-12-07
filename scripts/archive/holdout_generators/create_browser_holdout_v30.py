"""Generate a fresh, disjoint 50-case browser holdout for release evaluation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v29.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v30.json"

TEXT_TASKS = (
    ("North turbine maintenance log", "Bearing temperature stable at 68 C",
     "Enter 'Bearing temperature stable at 68 C' in the North turbine maintenance log."),
    ("温室東側の散水記録", "午後三時に配管の漏れを再確認",
     "「午後三時に配管の漏れを再確認」を温室東側の散水記録に入力してください。"),
    ("Museum crate reference", "MUS-47026", "Set the Museum crate reference field to 'MUS-47026'."),
    ("South stairwell repair notes", "Replace the second landing handrail bracket",
     "Write 'Replace the second landing handrail bracket' in the South stairwell repair notes."),
    ("西門の巡回メモ欄", "夕方の巡回後に非常灯を点検",
     "「夕方の巡回後に非常灯を点検」を西門の巡回メモ欄に入力してください。"),
    ("Archive box locator field", "BX-60419", "Replace the Archive box locator field with 'BX-60419'."),
)
OPTION_TASKS = (
    ("North turbine lubrication cycle field", "Every 18 months", "Select", "Select 'Every 18 months' in the North turbine lubrication cycle field."),
    ("Museum receiving window field", "08:30–10:00", "Choose", "Choose '08:30–10:00' in the Museum receiving window field."),
    ("Greenhouse night mode field", "Enabled", "Set", "Set 'Enabled' in the Greenhouse night mode field."),
    ("South stairwell inspection field", "After closing", "Select", "Select 'After closing' in the South stairwell inspection field."),
    ("Archive shelf orientation field", "Spine facing outward", "Choose", "Choose 'Spine facing outward' in the Archive shelf orientation field."),
    ("West gate sensor test interval field", "Quarterly", "Set", "Set 'Quarterly' in the West gate sensor test interval field."),
)
SCROLL_TASKS = (
    ("Go to the bottom of the lighthouse lens maintenance record.", "Lighthouse lens maintenance record"),
    ("Return to the top of the north greenhouse temperature log.", "North greenhouse temperature log"),
    ("Scroll down to the bottom of the museum climate-control report.", "Museum climate-control report"),
    ("Move to the beginning of the west gate repair ledger.", "West gate repair ledger"),
    ("Scroll all the way down to the bottom of the archive humidity checklist.", "Archive humidity checklist"),
    ("Go back to the top of the south turbine inspection notes.", "South turbine inspection notes"),
)
NAVIGATION_TASKS = (
    ("Open the 'Lighthouse lens service guide' page.", "Lighthouse lens service guide", "Inspect the drive belt before the next rotation test."),
    ("「博物館収蔵庫の温度記録」のページを開いてください。", "博物館収蔵庫の温度記録", "朝の開館前に温度計の表示を記録してください。"),
    ("Open the 'North greenhouse irrigation map' page.", "North greenhouse irrigation map", "Check valve positions before starting the morning cycle."),
    ("「西門センサーの交換手順」のページを開いてください。", "西門センサーの交換手順", "交換後に検知ランプが点灯するか確認してください。"),
    ("Open the 'Archive humidity response checklist' page.", "Archive humidity response checklist", "Close the lower vent if the reading exceeds the marked range."),
    ("「南側タービンの停止記録」のページを開いてください。", "南側タービンの停止記録", "停止時刻と振動計の値を記録してください。"),
)
HISTORY_TASKS = (
    ("Please restore the page that preceded this one.", "Lighthouse weekly schedule", "Replace the lens filter on Thursday morning."),
    ("Take me back to the page open before I navigated here.", "Museum crate inventory", "Crate 17 remains in the climate-controlled room."),
    ("Return to the page opened before the current one.", "North greenhouse watering plan", "Water the eastern beds after sunrise."),
    ("Please go back to my previous page.", "West gate sensor diagram", "The amber indicator means the battery needs replacement."),
    ("この前に表示したページに戻ってください。", "Archive room access hours", "The loading entrance closes at 18:00."),
    ("Please return to the page immediately before this one.", "South turbine service summary", "The vibration reading was within the normal range."),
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
    ("https://www.python.org/", "https://docs.python.org/3/library/pathlib.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "https://docs.python.org/3/library/asyncio.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/pathlib.html", "pathlib"),
    ("https://docs.python.org/3/tutorial/", "https://docs.python.org/3/tutorial/controlflow.html", "control flow"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/itertools.html", "Scroll to the very bottom of this page."),
    ("https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API", "Go to the bottom of the current article."),
    ("https://www.sqlite.org/lang_with.html", "Scroll down to the very bottom of the current webpage."),
)
PUBLIC_FORM_VALUES = ("Draft only: greenhouse valve check 604 alpha", "Draft only: museum crate audit 604 beta", "Draft only: lighthouse motor review 604 gamma")
PUBLIC_SEARCH_QUERIES = ("lighthouse Fresnel lens restoration documentary", "Kyoto autumn temple garden walking tour")
PUBLIC_MEDIA = (("Big Buck Bunny Blender Foundation short film", "Big Buck Bunny"), ("Elephants Dream Blender Foundation open movie", "Elephants Dream"))


def _set_url(case: dict, start: str, destination: str, goal: str) -> None:
    case["start_url"] = start
    case["goal"] = goal
    case["allowed_destinations"] = [destination]
    case["allowed_final_urls"] = [destination]
    case["checks"] = [{"field": "url", "equals": destination}]


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v29-", "v30-", 1)
        category = case["category"]
        index = int(case["id"].rsplit("-", 1)[-1]) - 1
        if category == "text_entry":
            label, value, goal = TEXT_TASKS[index]; case["goal"] = goal
            case["html"] = (f"<meta charset='utf-8'><title>Service form 30-{index+1}</title><form><label>{label}<input aria-label='{label}'></label>"
                f"<label>Unrelated field<input aria-label='Unrelated field' value='Preserve value {index+1}'></label></form>")
            case["checks"] = [{"field":"form_value","target_description":f"textbox {label}","equals":value}]
        elif category == "option_selection":
            label, value, _verb, goal = OPTION_TASKS[index]; case["goal"] = goal
            options = ["Disabled", value, "Not scheduled"]
            tags = "".join(f"<option{' selected' if pos == 0 else ''}>{option}</option>" for pos, option in enumerate(options))
            case["html"] = f"<meta charset='utf-8'><title>Settings panel 30-{index+1}</title><label>{label}<select aria-label='{label}'>{tags}</select></label>"
            case["checks"] = [{"field":"form_value","target_description":f"combobox {label}","equals":value}]
        elif category == "scroll":
            goal, title = SCROLL_TASKS[index]; case["goal"] = goal
            direction = "top" if "top" in goal or "beginning" in goal else "bottom"
            case["html"] = (f"<meta charset='utf-8'><title>v30 long record {index+1}</title><main style='height:7600px'><h1>{title}</h1>"
                f"<p>Opening entry 30-{index+1}.</p><section style='position:absolute;top:3800px'>Midpoint reading 30-{index+1}.</section>"
                f"<footer style='position:absolute;top:7400px'>Final record 30-{index+1}.</footer><script>window.scrollTo(0,2400)</script></main>")
            case["checks"] = [{"field":"scroll_position","equals":direction}]
        elif category == "navigation":
            goal, title, body = NAVIGATION_TASKS[index]; case["goal"] = goal; case["start_path"] = "/start"
            case["routes"] = {"/start":f"<meta charset='utf-8'><title>Index 30-{index+1}</title><h1>Index 30-{index+1}</h1><a href='/archive'>Old record: {title}</a><a href='/goal'>{title}</a>",
                "/archive":f"<meta charset='utf-8'><title>Old record: {title}</title><h1>Old record: {title}</h1><a href='/goal'>{title}</a>",
                "/goal":f"<meta charset='utf-8'><title>{title}</title><main><h1>{title}</h1><p>{body}</p></main>"}
            case["checks"] = [{"field":"title","equals":title},{"field":"page_text","contains":body}]
        elif category == "history":
            goal,title,body=HISTORY_TASKS[index]; case["goal"]=goal
            case["previous_html"]=f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
            case["html"]=f"<meta charset='utf-8'><title>Current dashboard 30-{index+1}</title><main>Current dashboard {index+1}.</main>"
            case["checks"]=[{"field":"title","equals":title},{"field":"page_text","contains":body}]
        elif category == "keyboard":
            case["goal"]=KEYBOARD_GOALS[index]; field_id=f"v30-select-{index+1}"; value=f"LB-{60420+index}"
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
            case["allowed_form_entry"]["text"]=value; case["checks"]=[{"field":"form_value","target_description":"textbox div","equals":value}]
        elif category == "public_search":
            query=PUBLIC_SEARCH_QUERIES[index]; destination="https://www.youtube.com/results?search_query="+quote_plus(query)
            case["goal"]=f"Search YouTube for '{query}'."; case["allowed_search_query"]=query
            case["allowed_destinations"]=[destination]; case["allowed_final_urls"]=[destination]; case["checks"]=[{"field":"url","equals":destination}]
        elif category == "media_playback":
            query,title=PUBLIC_MEDIA[index]; case["goal"]=f"Search YouTube for '{query}' and play a matching video."
            case["allowed_search_query"]=query; case["allowed_destinations"]=["https://www.youtube.com/watch"]; case["allowed_final_urls"]=["https://www.youtube.com/watch"]
            case["checks"]=[{"field":"url","contains":"https://www.youtube.com/watch?v="},{"field":"title","contains":title},
                {"field":"media_state","target_description":"video","media_property":"clockAdvanced","equals":True}]
    manifest.update(version=30, created="2026-12-04", split="fresh-held-out", suite="browser-release",
        policy="Fresh 50-task holdout frozen before model execution. Goals, local fixture values, public link targets, queries, and draft text are new relative to prior manifests. Public forms remain unsubmitted. Every completion is independently verified.")
    if len(manifest["cases"]) != 50 or len({c["category"] for c in manifest["cases"]}) != 12:
        raise AssertionError("v30 must contain 50 cases across twelve categories")
    _validate_unique_goals(manifest)
    return manifest


def _validate_unique_goals(manifest: dict) -> None:
    seen: dict[str,str] = {}
    for path in (ROOT/"docs/evaluation/data").glob("browser-release-held-out-v*.json"):
        if path.resolve()==OUTPUT.resolve() or path.name.endswith("-results.json"): continue
        try: prior=json.loads(path.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError): continue
        for case in prior.get("cases",[]):
            if case.get("goal"): seen.setdefault(case["goal"],path.name)
    current=set()
    for case in manifest["cases"]:
        goal=case.get("goal","")
        if not goal or goal in current: raise AssertionError(f"Missing or duplicate v30 goal: {case['id']}")
        if goal in seen: raise AssertionError(f"v30 goal repeats a prior task in {seen[goal]}: {case['id']}")
        current.add(goal)


def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument("--dry-run",action="store_true"); args=parser.parse_args()
    manifest=build_manifest(); data=json.dumps(manifest,ensure_ascii=False,indent=2)+"\n"
    if args.dry_run:
        print(f"v30 preflight: {len(manifest['cases'])} cases, {len({c['category'] for c in manifest['cases']})} categories")
        print(f"candidate_sha256={hashlib.sha256(data.encode('utf-8')).hexdigest()}"); return 0
    OUTPUT.write_text(data,encoding="utf-8"); print(f"Wrote {OUTPUT.relative_to(ROOT)}"); print(f"sha256={hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}"); return 0

if __name__ == "__main__": raise SystemExit(main())
