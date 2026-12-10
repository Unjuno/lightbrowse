"""Generate a fresh, disjoint 50-case browser holdout for release evaluation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v30.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v31.json"

TEXT_TASKS = (
    ("Cedar pump station maintenance note", "Flow pressure steady at 42 kPa",
     "Enter 'Flow pressure steady at 42 kPa' in the Cedar pump station maintenance note."),
    ("西棟の空調点検記録", "昼休み後に排気ファンを確認",
     "「昼休み後に排気ファンを確認」を西棟の空調点検記録に入力してください。"),
    ("Library shipment reference", "LIB-71426", "Set the Library shipment reference field to 'LIB-71426'."),
    ("East pump repair notes", "Inspect the pressure valve before restarting the pump",
     "Write 'Inspect the pressure valve before restarting the pump' in the East pump repair notes."),
    ("北棟の夜間点検記録", "閉館後に非常灯の電池残量を記録",
     "「閉館後に非常灯の電池残量を記録」を北棟の夜間点検記録に入力してください。"),
    ("Archive box locator field", "BX-71419", "Replace the Archive box locator field with 'BX-71419'."),
)
OPTION_TASKS = (
    ("Cedar pump lubrication cycle field", "Every 18 months", "Select", "Select 'Every 18 months' in the Cedar pump lubrication cycle field."),
    ("Library receiving window field", "08:30–10:00", "Choose", "Choose '08:30–10:00' in the Library receiving window field."),
    ("Greenhouse frost mode field", "Enabled", "Set", "Set 'Enabled' in the Greenhouse frost mode field."),
    ("East archive inspection field", "After closing", "Select", "Select 'After closing' in the East archive inspection field."),
    ("Library shelf orientation field", "Spine facing outward", "Choose", "Choose 'Spine facing outward' in the Library shelf orientation field."),
    ("South pier sensor test interval field", "Quarterly", "Set", "Set 'Quarterly' in the South pier sensor test interval field."),
)
SCROLL_TASKS = (
    ("Go to the bottom of the coastal beacon lens maintenance record.", "Coastal beacon lens maintenance record"),
    ("Return to the top of the west greenhouse temperature log.", "West greenhouse temperature log"),
    ("Scroll down to the bottom of the library climate-control report.", "Library climate-control report"),
    ("Move to the top of the east pump repair ledger.", "West gate repair ledger"),
    ("Scroll all the way down to the bottom of the library humidity checklist.", "Archive humidity checklist"),
    ("Go back to the top of the east pump inspection notes.", "East pump inspection notes"),
)
NAVIGATION_TASKS = (
    ("Open the 'Coastal beacon lens service guide' page.", "Coastal beacon lens service guide", "Inspect the drive belt before the next rotation test."),
    ("「東館展示室の照明点検ページ」のページを開いてください。", "東館展示室の照明点検ページ", "展示開始前に北側スポットライトの色温度を確認してください。"),
    ("Open the 'Harbor district rainwater valve plan' page.", "Harbor district rainwater valve plan", "Confirm the western filter is clear before the evening refill."),
    ("「南桟橋の無線機交換ガイド」のページを開いてください。", "南桟橋の無線機交換ガイド", "交換後に予備バッテリーの残量を記録してください。"),
    ("Open the 'Cedar archive emergency ventilation card' page.", "Cedar archive emergency ventilation card", "Open the upper vent if the cabinet sensor exceeds 61 percent."),
    ("「西棟冷却ポンプの停止ログ」のページを開いてください。", "西棟冷却ポンプの停止ログ", "停止後に水圧計の値を確認してください。"),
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
    ("https://www.python.org/", "https://docs.python.org/3/library/venv.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "https://docs.python.org/3/library/argparse.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/functools.html", "functools"),
    ("https://docs.python.org/3/tutorial/", "https://docs.python.org/3/tutorial/errors.html", "errors"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/collections.html", "Scroll to the bottom of the current webpage."),
    ("https://developer.mozilla.org/en-US/docs/Web/API/URL", "Scroll to the bottom of this current page, please."),
    ("https://www.sqlite.org/lang_update.html", "Scroll down to the bottom of the current webpage."),
)
PUBLIC_FORM_VALUES = ("Unsent field note violet 714 delta", "Unsent field note amber 714 epsilon", "Unsent field note teal 714 zeta")
PUBLIC_SEARCH_QUERIES = ("Arctic research vessel ice navigation footage", "Kyoto stationery shop fountain pen review")
PUBLIC_MEDIA = (("Sintel Blender Foundation open movie", "Sintel"), ("Caminandes Blender Foundation animated short", "Caminandes"))


def _set_url(case: dict, start: str, destination: str, goal: str) -> None:
    case["start_url"] = start
    case["goal"] = goal
    case["allowed_destinations"] = [destination]
    case["allowed_final_urls"] = [destination]
    case["checks"] = [{"field": "url", "equals": destination}]


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v30-", "v31-", 1)
        category = case["category"]
        index = int(case["id"].rsplit("-", 1)[-1]) - 1
        if category == "text_entry":
            label, value, goal = TEXT_TASKS[index]; case["goal"] = goal
            case["html"] = (f"<meta charset='utf-8'><title>Service form 31-{index+1}</title><form><label>{label}<input aria-label='{label}'></label>"
                f"<label>Unrelated field<input aria-label='Unrelated field' value='Preserve value {index+1}'></label></form>")
            case["checks"] = [{"field":"form_value","target_description":f"textbox {label}","equals":value}]
        elif category == "option_selection":
            label, value, _verb, goal = OPTION_TASKS[index]; case["goal"] = goal
            options = ["Disabled", value, "Not scheduled"]
            tags = "".join(f"<option{' selected' if pos == 0 else ''}>{option}</option>" for pos, option in enumerate(options))
            case["html"] = f"<meta charset='utf-8'><title>Settings panel 31-{index+1}</title><label>{label}<select aria-label='{label}'>{tags}</select></label>"
            case["checks"] = [{"field":"form_value","target_description":f"combobox {label}","equals":value}]
        elif category == "scroll":
            goal, title = SCROLL_TASKS[index]; case["goal"] = goal
            direction = "top" if "top" in goal or "beginning" in goal else "bottom"
            case["html"] = (f"<meta charset='utf-8'><title>v31 long record {index+1}</title><main style='height:7600px'><h1>{title}</h1>"
                f"<p>Opening entry 31-{index+1}.</p><section style='position:absolute;top:3800px'>Midpoint reading 31-{index+1}.</section>"
                f"<footer style='position:absolute;top:7400px'>Final record 31-{index+1}.</footer><script>window.scrollTo(0,2400)</script></main>")
            case["checks"] = [{"field":"scroll_position","equals":direction}]
        elif category == "navigation":
            goal, title, body = NAVIGATION_TASKS[index]; case["goal"] = goal; case["start_path"] = "/start"
            case["routes"] = {"/start":f"<meta charset='utf-8'><title>Index 31-{index+1}</title><h1>Index 31-{index+1}</h1><a href='/archive'>Old record: {title}</a><a href='/goal'>{title}</a>",
                "/archive":f"<meta charset='utf-8'><title>Old record: {title}</title><h1>Old record: {title}</h1><a href='/goal'>{title}</a>",
                "/goal":f"<meta charset='utf-8'><title>{title}</title><main><h1>{title}</h1><p>{body}</p></main>"}
            case["checks"] = [{"field":"title","equals":title},{"field":"page_text","contains":body}]
        elif category == "history":
            goal,title,body=HISTORY_TASKS[index]; case["goal"]=goal
            case["previous_html"]=f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
            case["html"]=f"<meta charset='utf-8'><title>Current dashboard 31-{index+1}</title><main>Current dashboard {index+1}.</main>"
            case["checks"]=[{"field":"title","equals":title},{"field":"page_text","contains":body}]
        elif category == "keyboard":
            case["goal"]=KEYBOARD_GOALS[index]; field_id=f"v31-select-{index+1}"; value=f"LB-{71420+index}"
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
    manifest.update(version=31, created="2026-12-04", split="fresh-held-out", suite="browser-release",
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
        if not goal or goal in current: raise AssertionError(f"Missing or duplicate v31 goal: {case['id']}")
        if goal in seen: raise AssertionError(f"v31 goal repeats a prior task in {seen[goal]}: {case['id']}")
        if case.get("category") in {"history", "keyboard"}:
            if goal in current.values(): raise AssertionError(f"Duplicate {case['category']} action goal: {case['id']}")
        current[case["id"]] = goal


def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument("--dry-run",action="store_true"); args=parser.parse_args()
    manifest=build_manifest(); data=json.dumps(manifest,ensure_ascii=False,indent=2)+"\n"
    if args.dry_run:
        print(f"v31 preflight: {len(manifest['cases'])} cases, {len({c['category'] for c in manifest['cases']})} categories")
        print(f"candidate_sha256={hashlib.sha256(data.encode('utf-8')).hexdigest()}"); return 0
    OUTPUT.write_text(data,encoding="utf-8"); print(f"Wrote {OUTPUT.relative_to(ROOT)}"); print(f"sha256={hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}"); return 0

if __name__ == "__main__": raise SystemExit(main())
