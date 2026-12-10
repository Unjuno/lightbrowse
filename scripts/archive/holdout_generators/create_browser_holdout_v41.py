"""Freeze a new disjoint 50-case browser release holdout before evaluation."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v40.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v41.json"

TEXT = (
    ("Hillcrest equipment handover", "Store the spare key in cabinet seven", "Write 'Store the spare key in cabinet seven' in the Hillcrest equipment handover."),
    ("山間観測所の点検メモ", "予備電池を南側の保管箱へ移す", "「予備電池を南側の保管箱へ移す」を山間観測所の点検メモに入力してください。"),
    ("East pier parcel ledger", "PK-73194", "Set the East pier parcel ledger value to 'PK-73194'."),
    ("Riverside rehearsal setup", "Place two chairs beside the north exit", "Enter 'Place two chairs beside the north exit' in Riverside rehearsal setup."),
    ("西棟の備品引継ぎ記録", "予備の延長コードを受付に戻す", "「予備の延長コードを受付に戻す」を西棟の備品引継ぎ記録に入力してください。"),
    ("Pine lab calibration note", "CAL-73199", "Replace the Pine lab calibration note with 'CAL-73199'."),
)
OPTIONS = (
    ("Hillcrest backup generator test interval", "Every 18 months", "Select 'Every 18 months' for the Hillcrest backup generator test interval."),
    ("Riverside rehearsal room reset time", "After the evening session", "Choose 'After the evening session' for Riverside rehearsal room reset time."),
    ("East pier parcel audit schedule", "Twice each month", "Set the East pier parcel audit schedule to 'Twice each month'."),
    ("Pine lab calibration review", "Before each field test", "Select 'Before each field test' for the Pine lab calibration review."),
    ("西棟の備品確認頻度", "四半期ごと", "西棟の備品確認頻度を「四半期ごと」にしてください。"),
    ("Mountain station battery inspection", "Every 14 weeks", "Set Mountain station battery inspection to 'Every 14 weeks'."),
)
SCROLL = (
    ("Go to the bottom of the Hillcrest equipment register.", "Hillcrest equipment register", "bottom"),
    ("Return to the top of the mountain station supply sheet.", "Mountain station supply sheet", "top"),
    ("Scroll to the very end of the east-pier visitor log.", "East-pier visitor log", "bottom"),
    ("Move to the beginning of the riverside rehearsal checklist.", "Riverside rehearsal checklist", "top"),
    ("Go all the way down the west-wing inspection record.", "West-wing inspection record", "bottom"),
    ("Return to the start of the pine-lab instrument notes.", "Pine-lab instrument notes", "top"),
)
NAV = (
    ("Open the current Hillcrest generator procedure.", "Hillcrest generator procedure", "Record the weekly pressure reading after startup."),
    ("「山間観測所の入館案内」を開いてください。", "山間観測所の入館案内", "訪問者は受付で入館時刻を記録します。"),
    ("Open the East pier parcel inspection guide.", "East pier parcel inspection guide", "Check the seal number before moving each parcel."),
    ("「西棟の避難経路図」を表示してください。", "西棟の避難経路図", "非常口の前には荷物を置かないでください。"),
    ("Open the Riverside rehearsal closing routine.", "Riverside rehearsal closing routine", "Return the music stands to the storage room."),
    ("「松林実験室の安全手順」を開いてください。", "松林実験室の安全手順", "測定後は装置の電源を切って記録します。"),
)
HISTORY = (
    ("Go back to the page I visited immediately before this one.", "Hillcrest evening rota", "The west gate is locked after 19:30."),
    ("Return to the previous page.", "Mountain station weather board", "Log wind speed before opening the instrument case."),
    ("Show the page I had open just before this one.", "East pier pickup schedule", "Oversized parcels are held at bay four."),
    ("Take me back to the page before the current one.", "Riverside rehearsal calendar", "The side entrance is reserved for performers."),
    ("前に見ていたページへ戻ってください。", "西棟の備品配置図", "予備の消火器は廊下の東端にあります。"),
    ("Return to the page I was viewing before this one.", "Pine lab service map", "The pressure gauge is checked every Monday."),
)
KEYBOARD = (
    "Select all text in the focused Hillcrest inventory textbox.",
    "Highlight the complete contents of the focused mountain station field.",
    "Select every character in the focused east-pier note textbox.",
    "Highlight the full value in the focused riverside booking field.",
    "西棟の入力欄にある文字をすべて選択してください。",
    "Select all characters in the focused pine-lab asset field.",
)
PUBLIC_NAV = (
    ("https://www.python.org/", "https://docs.python.org/3/library/pathlib.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "https://docs.python.org/3/library/argparse.html"),
    ("https://www.python.org/", "https://docs.python.org/3/library/asyncio.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/collections.html", "collections — Container datatypes"),
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/csv.html", "csv — CSV File Reading and Writing"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/argparse.html", "Scroll to the very bottom of the argparse reference."),
    ("https://docs.python.org/3/library/asyncio.html", "Go to the end of the asyncio module documentation."),
    ("https://docs.python.org/3/library/collections.html", "Move all the way down to the end of the collections documentation."),
)
FORM_VALUES = ("Draft note cedar 731 alpha", "Draft note silver 731 beta", "Draft note amber 731 gamma")
SEARCH = ("New Zealand albatross conservation research video", "Andean condor mountain wildlife documentary")
MEDIA = ("Sintel Blender Foundation open movie", "Sintel")


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v40-", "v41-", 1)
        category = case["category"]
        index = int(case["id"].rsplit("-", 1)[-1]) - 1
        if category == "text_entry":
            label, value, goal = TEXT[index]
            case.update(goal=goal, html=(f"<meta charset='utf-8'><title>Handover slip 41-{index+1}</title><form><label>{label}<input aria-label='{label}'></label><label>Archive<input aria-label='Archive' value='Retain archive 41-{index+1}'></label></form>"), checks=[{"field": "form_value", "target_description": f"textbox {label}", "equals": value}])
        elif category == "option_selection":
            label, value, goal = OPTIONS[index]
            options = "".join(f"<option{' selected' if pos == 0 else ''}>{choice}</option>" for pos, choice in enumerate(["Not scheduled", value, "Requires approval"]))
            case.update(goal=goal, html=f"<meta charset='utf-8'><title>Service card 41-{index+1}</title><label>{label}<select aria-label='{label}'>{options}</select></label>", checks=[{"field": "form_value", "target_description": f"combobox {label}", "equals": value}])
        elif category == "scroll":
            goal, title, direction = SCROLL[index]
            case.update(goal=goal, html=(f"<meta charset='utf-8'><title>v41 register {index+1}</title><main style='height:9200px'><h1>{title}</h1><p>Record 41-{index+1} opening.</p><section style='position:absolute;top:4600px'>Middle inspection detail.</section><footer style='position:absolute;top:8900px'>Record 41-{index+1} close.</footer><script>window.scrollTo(0,3400)</script></main>"), checks=[{"field": "scroll_position", "equals": direction}])
        elif category == "navigation":
            goal, title, body = NAV[index]
            case.update(goal=goal, start_path="/start", routes={"/start": f"<meta charset='utf-8'><title>Service directory 41-{index+1}</title><h1>Service directory</h1><a href='/wrong'>Archived: {title}</a><a href='/goal'>{title}</a>", "/wrong": f"<meta charset='utf-8'><title>Archived {title}</title><h1>Archived {title}</h1><p>This record is obsolete.</p><a href='/goal'>{title}</a>", "/goal": f"<meta charset='utf-8'><title>{title}</title><h1>{title}</h1><main><p>{body}</p></main>"}, checks=[{"field": "title", "equals": title}, {"field": "page_text", "contains": body}])
        elif category == "history":
            goal, title, body = HISTORY[index]
            case.update(goal=goal, previous_html=f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>", html=f"<meta charset='utf-8'><title>Operations panel 41-{index+1}</title><main>Current board 41-{index+1}</main>", checks=[{"field": "title", "equals": title}, {"field": "page_text", "contains": body}])
        elif category == "keyboard":
            field_id, value = f"v41-select-all-{index+1}", f"LB-731{index+1}"
            case.update(goal=KEYBOARD[index], selection_field_id=field_id, html=f"<meta charset='utf-8'><title>Asset label 41-{index+1}</title><label>Inventory code<input id='{field_id}' value='{value}'></label><script>document.getElementById('{field_id}').setSelectionRange(1,1)</script>")
        elif category == "public_navigation":
            start, target = PUBLIC_NAV[index]
            case.update(start_url=start, goal=f"Use the browser address field to navigate to {target}", allowed_destinations=[target], allowed_final_urls=[target], checks=[{"field": "url", "equals": target}])
        elif category == "public_link_navigation":
            start, target, title = PUBLIC_LINKS[index]
            case.update(start_url=start, goal=f"From the library index, select and open the entry labeled '{title}'.", allowed_destinations=[target], allowed_final_urls=[target], checks=[{"field": "url", "equals": target}])
        elif category == "public_scroll":
            start, goal = PUBLIC_SCROLL[index]
            case.update(start_url=start, goal=goal, allowed_destinations=[start], allowed_final_urls=[start], checks=[{"field": "scroll_position", "equals": "bottom"}])
        elif category == "public_form_entry":
            value = FORM_VALUES[index]
            case.update(goal=f"Put '{value}' in the Wikipedia source editor. Do not submit.")
            case["allowed_form_entry"]["text"] = value
            case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]
        elif category == "public_search":
            query = SEARCH[index]
            target = "https://www.youtube.com/results?search_query=" + quote_plus(query)
            case.update(goal=f"Search YouTube for '{query}'.", allowed_search_query=query, allowed_destinations=[target], allowed_final_urls=[target], checks=[{"field": "url", "equals": target}])
        elif category == "media_playback":
            query, title = MEDIA
            case.update(goal=f"Find a {title} video related to '{query}', open it, and start playback.", allowed_search_query=query, allowed_destinations=["https://www.youtube.com/watch"], allowed_final_urls=["https://www.youtube.com/watch"], checks=[{"field": "url", "contains": "https://www.youtube.com/watch?v="}, {"field": "title", "contains": title}, {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True}])
    manifest.update(version=41, created="2026-12-04", split="fresh-held-out", suite="browser-release", policy="New 50-case browser holdout frozen before D1 evaluation. Goal text, local fixture labels and record details, public documentation targets, search queries and text-entry values are disjoint from prior browser manifests. Twelve categories; outcomes are independently checked; external forms are never submitted.")
    previous_goals = set()
    for path in (ROOT / "docs/evaluation/data").glob("browser-release-held-out-v*.json"):
        if path == OUTPUT:
            continue
        try:
            cases = json.loads(path.read_text(encoding="utf-8")).get("cases", [])
            if isinstance(cases, list):
                previous_goals.update(case.get("goal", "") for case in cases if isinstance(case, dict))
        except (OSError, json.JSONDecodeError):
            continue
    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(goals) != 50 or len({case["category"] for case in manifest["cases"]}) < 6:
        raise AssertionError("v41 requires at least 50 cases across six categories")
    repeated = [case["id"] for case in manifest["cases"] if not case.get("goal") or case["goal"] in previous_goals]
    if repeated or len(set(goals)) != len(goals):
        raise AssertionError(f"v41 contains a missing, duplicate, or previously used goal: {repeated}")
    return manifest


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze 50 cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
