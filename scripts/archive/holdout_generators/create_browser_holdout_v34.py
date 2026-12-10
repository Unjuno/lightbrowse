"""Generate a fresh, disjoint 50-case browser holdout for release evaluation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v31.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v34.json"

TEXT_TASKS = (
    ("Lighthouse lens replacement log", "Upper seal checked before reopening", "Enter 'Upper seal checked before reopening' in the Lighthouse lens replacement log."),
    ("南館の空調運転メモ", "夕方に送風機の振動を確認", "「夕方に送風機の振動を確認」を南館の空調運転メモに入力してください。"),
    ("Aquarium delivery batch field", "AQ-14762", "Set the Aquarium delivery batch field to 'AQ-14762'."),
    ("Train platform repair note", "Replace the cracked yellow edge marker", "Write 'Replace the cracked yellow edge marker' in the Train platform repair note."),
    ("東棟の展示入替記録", "照明の点灯時間を記録", "「照明の点灯時間を記録」を東棟の展示入替記録に入力してください。"),
    ("Reservoir sample cabinet label", "RS-14765", "Replace the Reservoir sample cabinet label with 'RS-14765'."),
)
OPTION_TASKS = (
    ("Lighthouse beacon inspection interval field", "Every 14 months", "Select", "Select 'Every 14 months' in the Lighthouse beacon inspection interval field."),
    ("Aquarium receiving appointment field", "15:20–16:40", "Choose", "Choose '15:20–16:40' in the Aquarium receiving appointment field."),
    ("Reservoir overflow warning setting", "Enabled", "Set", "Set 'Enabled' in the Reservoir overflow warning setting."),
    ("Train platform cleaning schedule field", "Before the first service", "Select", "Select 'Before the first service' in the Train platform cleaning schedule field."),
    ("East exhibit caption alignment field", "Centered below image", "Choose", "Choose 'Centered below image' in the East exhibit caption alignment field."),
    ("South greenhouse valve review interval field", "Every 10 weeks", "Set", "Set 'Every 10 weeks' in the South greenhouse valve review interval field."),
)
SCROLL_TASKS = (
    ("Please reach the bottom of the lighthouse bearing checklist.", "Lighthouse bearing checklist"),
    ("Scroll back to the beginning of the gallery inventory sheet.", "Gallery inventory sheet"),
    ("Go all the way down to the end of the reservoir inspection report.", "Reservoir inspection report"),
    ("Return to the top of the west archive audit.", "West archive audit"),
    ("Scroll down to the bottom of the greenhouse valve log.", "Greenhouse valve log"),
    ("Move back to the beginning of the train platform maintenance record.", "Train platform maintenance record"),
)
NAVIGATION_TASKS = (
    ("Open the 'Lighthouse bearing inspection guide' page.", "Lighthouse bearing inspection guide", "Check the mounting bolt torque before the winter rotation."),
    ("「南館の空調停止手順」のページを開いてください。", "南館の空調停止手順", "最後に屋上の排気ファンを止めてください。"),
    ("Open the 'Reservoir overflow response card' page.", "Reservoir overflow response card", "Close the upstream gate before measuring the spillway level."),
    ("「東駅のホーム安全点検票」のページを開いてください。", "東駅のホーム安全点検票", "始発前に黄色い誘導灯の点灯を確認してください。"),
    ("Open the 'Aquarium quarantine room checklist' page.", "Aquarium quarantine room checklist", "Record the salinity before moving the new fish."),
    ("「西館の収蔵庫点検カード」のページを開いてください。", "西館の収蔵庫点検カード", "扉を閉じてから湿度計の値を記録してください。"),
)
HISTORY_TASKS = (
    ("Return to the page immediately before this one.", "Lighthouse opening hours", "The west entrance opens at 06:30."),
    ("Take me back to the page I was on just before this one.", "Aquarium water-quality procedure", "Measure salinity before feeding the reef tank."),
    ("Show the page I visited just before this one.", "Reservoir gate operating schedule", "The east sluice is checked every Tuesday."),
    ("Return to the previously visited page.", "Train platform accessibility map", "The elevator entrance is beside exit four."),
    ("前のページに戻ってください。", "南館の空調操作案内", "送風を止めてから電源を切ります。"),
    ("Go back to the page visited immediately before this one.", "West archive closing checklist", "Secure the lower cabinet latch before leaving."),
)
KEYBOARD_GOALS = (
    "Select all text in the focused lighthouse-code textbox.",
    "Highlight the entire text in the focused aquarium-sample field.",
    "Select every character in the focused reservoir-tag textbox.",
    "Highlight all the text in the focused train-signal field.",
    "Select the full value in the focused gallery-label text field.",
    "Highlight every character in the focused greenhouse-valve textbox.",
)
PUBLIC_NAVIGATION = (
    ("https://www.python.org/", "https://docs.python.org/3/library/email.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "https://docs.python.org/3/library/enum.html"),
    ("https://www.python.org/", "https://docs.python.org/3/library/inspect.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/configparser.html", "configparser"),
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/collections.html", "collections"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/email.html", "Scroll down to the bottom of this reference page."),
    ("https://docs.python.org/3/library/enum.html", "Move all the way to the bottom of the page."),
    ("https://www.sqlite.org/lang_expr.html", "Scroll down to the end of this page."),
)
PUBLIC_FORM_VALUES = ("Unsent note amber 147 theta", "Unsent note olive 147 iota", "Unsent note lilac 147 kappa")
PUBLIC_SEARCH_QUERIES = ("Canadian railway mountain pass autumn footage", "Okinawa coral reef sea turtle video")
PUBLIC_MEDIA = (("Tears of Steel Blender Foundation full film", "Tears of Steel"), ("unused", "unused"))


def _set_url(case: dict, start: str, destination: str, goal: str) -> None:
    case["start_url"] = start
    case["goal"] = goal
    case["allowed_destinations"] = [destination]
    case["allowed_final_urls"] = [destination]
    case["checks"] = [{"field": "url", "equals": destination}]


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v31-", "v34-", 1)
        category = case["category"]
        index = int(case["id"].rsplit("-", 1)[-1]) - 1
        if category == "media_playback" and index == 1:
            category = "public_navigation"
            case["category"] = category
            case["id"] = "v34-public-navigation-03"
            index = 2
        if category == "text_entry":
            label, value, goal = TEXT_TASKS[index]; case["goal"] = goal
            case["html"] = (f"<meta charset='utf-8'><title>Service form 34-{index+1}</title><form><label>{label}<input aria-label='{label}'></label>"
                f"<label>Unrelated field<input aria-label='Unrelated field' value='Preserve value {index+1}'></label></form>")
            case["checks"] = [{"field":"form_value","target_description":f"textbox {label}","equals":value}]
        elif category == "option_selection":
            label, value, _verb, goal = OPTION_TASKS[index]; case["goal"] = goal
            options = ["Disabled", value, "Not scheduled"]
            tags = "".join(f"<option{' selected' if pos == 0 else ''}>{option}</option>" for pos, option in enumerate(options))
            case["html"] = f"<meta charset='utf-8'><title>Settings panel 34-{index+1}</title><label>{label}<select aria-label='{label}'>{tags}</select></label>"
            case["checks"] = [{"field":"form_value","target_description":f"combobox {label}","equals":value}]
        elif category == "scroll":
            goal, title = SCROLL_TASKS[index]; case["goal"] = goal
            direction = "top" if "top" in goal or "beginning" in goal or "start" in goal else "bottom"
            case["html"] = (f"<meta charset='utf-8'><title>v34 long record {index+1}</title><main style='height:7600px'><h1>{title}</h1>"
                f"<p>Opening entry 34-{index+1}.</p><section style='position:absolute;top:3800px'>Midpoint reading 34-{index+1}.</section>"
                f"<footer style='position:absolute;top:7400px'>Final record 34-{index+1}.</footer><script>window.scrollTo(0,2400)</script></main>")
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
            case["goal"]=KEYBOARD_GOALS[index]; field_id=f"v34-select-{index+1}"; value=f"LB-{14720+index}"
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
    manifest.update(version=34, created="2026-12-04", split="fresh-held-out", suite="browser-release",
        policy="Fresh 50-task holdout frozen before model execution. Goals, local fixture values, public link targets, queries, and draft text are new relative to prior manifests. Public forms remain unsubmitted. Every completion is independently verified.")
    if len(manifest["cases"]) != 50 or len({c["category"] for c in manifest["cases"]}) != 12:
        raise AssertionError("v34 must contain 50 cases across twelve categories")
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
        if not goal or goal in current: raise AssertionError(f"Missing or duplicate v34 goal: {case['id']}")
        if goal in seen: raise AssertionError(f"v34 goal repeats a prior task in {seen[goal]}: {case['id']}")
        if case.get("category") in {"history", "keyboard"}:
            if goal in current.values(): raise AssertionError(f"Duplicate {case['category']} action goal: {case['id']}")
        current[case["id"]] = goal


def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument("--dry-run",action="store_true"); args=parser.parse_args()
    manifest=build_manifest(); data=json.dumps(manifest,ensure_ascii=False,indent=2)+"\n"
    if args.dry_run:
        print(f"v34 preflight: {len(manifest['cases'])} cases, {len({c['category'] for c in manifest['cases']})} categories")
        print(f"candidate_sha256={hashlib.sha256(data.encode('utf-8')).hexdigest()}"); return 0
    OUTPUT.write_text(data,encoding="utf-8"); print(f"Wrote {OUTPUT.relative_to(ROOT)}"); print(f"sha256={hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}"); return 0

if __name__ == "__main__": raise SystemExit(main())
