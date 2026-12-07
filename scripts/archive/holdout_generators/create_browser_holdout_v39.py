"""Freeze a fresh 50-case release holdout after v37 diagnosis."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v37.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v39.json"

TEXT_TASKS = (
    ("Cedar clinic visitor register", "Notify the west desk before noon", "Enter 'Notify the west desk before noon' in the Cedar clinic visitor register."),
    ("港の備品点検メモ", "予備電池を棚の左側に戻す", "「予備電池を棚の左側に戻す」を港の備品点検メモに入力してください。"),
    ("Riverside parcel dispatch note", "BX-93517", "Set the Riverside parcel dispatch note to 'BX-93517'."),
    ("Orchard meeting-room checklist", "Leave the projector remote on the front table", "Write 'Leave the projector remote on the front table' in the Orchard meeting-room checklist."),
    ("研究棟の来訪記録", "午後は西側の入口を使う", "「午後は西側の入口を使う」を研究棟の来訪記録に入力してください。"),
    ("Meadow sensor inventory tag", "SN-93522", "Replace the Meadow sensor inventory tag with 'SN-93522'."),
)
OPTION_TASKS = (
    ("Clinic generator service interval field", "Every 18 months", "Select 'Every 18 months' for the Clinic generator service interval field."),
    ("Library archive inspection window field", "14:10–14:45", "Choose '14:10–14:45' for the Library archive inspection window field."),
    ("Harbor beacon test mode", "Nightly check", "Set 'Nightly check' for the Harbor beacon test mode."),
    ("Orchard irrigation review cycle field", "After each harvest", "Select 'After each harvest' for the Orchard irrigation review cycle field."),
    ("研究棟の空調確認", "月に二回", "「月に二回」を研究棟の空調確認で選択してください。"),
    ("Meadow radio battery replacement interval field", "Every 26 weeks", "Set 'Every 26 weeks' in the Meadow radio battery replacement interval field."),
)
SCROLL_TASKS = (
    ("Go to the bottom of the Cedar visitor log.", "Cedar visitor log", "bottom"),
    ("Return to the top of the orchard equipment ledger.", "Orchard equipment ledger", "top"),
    ("Move all the way down to the bottom of the river gauge record.", "River gauge record", "bottom"),
    ("Take the view back to the top of the harbor safety checklist.", "Harbor safety checklist", "top"),
    ("Scroll to the very end of the west wing maintenance journal.", "West wing maintenance journal", "bottom"),
    ("Return to the beginning of the meadow instrument sheet.", "Meadow instrument sheet", "top"),
)
NAVIGATION_TASKS = (
    ("Open the 'Cedar weekend reception plan' page.", "Cedar weekend reception plan", "Keep the front counter staffed during lunch."),
    ("「港の予備灯点検手順」を開いてください。", "港の予備灯点検手順", "交換した電池で点灯を確認してください。"),
    ("Open the 'Orchard irrigation startup checklist' page.", "Orchard irrigation startup checklist", "Open the north valve before starting the pump."),
    ("「研究棟の鍵返却案内」のページを表示してください。", "研究棟の鍵返却案内", "返却後に記録簿へ時刻を記入します。"),
    ("Open the 'Riverside loading-bay procedure' page.", "Riverside loading-bay procedure", "Place the wheel stop before unloading."),
    ("「草原観測所の風速記録票」を開いてください。", "草原観測所の風速記録票", "測定時刻と風向を一緒に記録します。"),
)
HISTORY_TASKS = (
    ("Return to the page immediately before this one.", "Cedar appointment calendar", "Use the south entrance after 17:30."),
    ("Go back to the previous page.", "Orchard storage map", "The spare hoses are in bay four."),
    ("Show the page I visited just before this one.", "Riverside radio roster", "Channel 8 is for dock coordination."),
    ("Return to the previously visited page.", "Harbor maintenance calendar", "The west buoy is serviced on Friday."),
    ("前のページに戻ってください。", "研究棟の避難経路図", "夜間は北側の階段を使います。"),
    ("Take me back to the page I was on just before this one.", "Meadow weather sensor map", "The rain gauge is beside marker M-6."),
)
KEYBOARD_GOALS = (
    "Select every character in the focused cedar-visitor textbox.",
    "Select the entire text in the focused orchard-stock field.",
    "Highlight the full value in the focused harbor-note textbox.",
    "Select all text in the focused riverside-label field.",
    "Select the complete text in the focused research-wing textbox.",
    "Highlight every character in the focused meadow-station field.",
)
PUBLIC_NAVIGATION = (
    ("https://www.python.org/", "https://docs.python.org/3/library/http.client.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "https://docs.python.org/3/library/xml.etree.elementtree.html"),
    ("https://www.python.org/", "https://docs.python.org/3/library/pydoc.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/sqlite3.html", "sqlite3 — DB-API 2.0 interface for SQLite databases"),
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/uuid.html", "uuid — UUID objects according to RFC 9562"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/zipfile.html", "Move all the way down to the bottom of the zipfile module reference."),
    ("https://docs.python.org/3/library/urllib.parse.html", "Scroll to the very end of the urllib.parse documentation."),
    ("https://www.sqlite.org/lang_corefunc.html", "Go to the bottom of the SQLite core functions reference."),
)
PUBLIC_FORM_VALUES = ("Draft marker amber 935 theta", "Draft marker teal 935 lambda", "Draft marker violet 935 sigma")
PUBLIC_SEARCH_QUERIES = ("Arctic fox conservation field camera wildlife film", "Hokkaido crane migration wetland documentary")
PUBLIC_MEDIA = ("Big Buck Bunny Blender animated short movie", "Big Buck Bunny")


def set_url(case: dict, start: str, target: str, goal: str) -> None:
    case.update(start_url=start, goal=goal, allowed_destinations=[target],
                allowed_final_urls=[target], checks=[{"field": "url", "equals": target}])


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v37-", "v39-", 1)
        category = case["category"]
        index = int(case["id"].rsplit("-", 1)[-1]) - 1
        if category == "text_entry":
            label, value, goal = TEXT_TASKS[index]
            case.update(goal=goal, html=(f"<meta charset='utf-8'><title>Dispatch slip 38-{index+1}</title><form><label>{label}<input aria-label='{label}'></label>"
                      f"<label>Reference field<input aria-label='Reference field' value='Retain code {index+1}'></label></form>"),
                      checks=[{"field": "form_value", "target_description": f"textbox {label}", "equals": value}])
        elif category == "option_selection":
            label, value, goal = OPTION_TASKS[index]
            options = "".join(f"<option{' selected' if pos == 0 else ''}>{choice}</option>" for pos, choice in enumerate(["Not scheduled", value, "Needs review"]))
            case.update(goal=goal, html=f"<meta charset='utf-8'><title>Control card 38-{index+1}</title><label>{label}<select aria-label='{label}'>{options}</select></label>",
                        checks=[{"field": "form_value", "target_description": f"combobox {label}", "equals": value}])
        elif category == "scroll":
            goal, title, direction = SCROLL_TASKS[index]
            case.update(goal=goal, html=(f"<meta charset='utf-8'><title>v39 field record {index+1}</title><main style='height:8800px'><h1>{title}</h1>"
                      f"<p>Opening record 38-{index+1}.</p><section style='position:absolute;top:4400px'>Middle record 38-{index+1}.</section>"
                      f"<footer style='position:absolute;top:8500px'>Closing record 38-{index+1}.</footer><script>window.scrollTo(0,3100)</script></main>"),
                      checks=[{"field": "scroll_position", "equals": direction}])
        elif category == "navigation":
            goal, title, body = NAVIGATION_TASKS[index]
            case.update(goal=goal, start_path="/start", routes={
                "/start": f"<meta charset='utf-8'><title>Route directory 38-{index+1}</title><h1>Route directory 38-{index+1}</h1><a href='/archive'>Older copy: {title}</a><a href='/goal'>{title}</a>",
                "/archive": f"<meta charset='utf-8'><title>Older copy: {title}</title><h1>Older copy: {title}</h1><a href='/goal'>{title}</a>",
                "/goal": f"<meta charset='utf-8'><title>{title}</title><main><h1>{title}</h1><p>{body}</p></main>"},
                checks=[{"field": "title", "equals": title}, {"field": "page_text", "contains": body}])
        elif category == "history":
            goal, title, body = HISTORY_TASKS[index]
            case.update(goal=goal, previous_html=f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>",
                        html=f"<meta charset='utf-8'><title>Operations desk 38-{index+1}</title><main>Current status board {index+1}.</main>",
                        checks=[{"field": "title", "equals": title}, {"field": "page_text", "contains": body}])
        elif category == "keyboard":
            field_id, value = f"v39-selection-{index+1}", f"LB-942{index+1}"
            case.update(goal=KEYBOARD_GOALS[index], selection_field_id=field_id,
            html=f"<meta charset='utf-8'><title>Stock label 39-{index+1}</title><label>Asset tag<input id='{field_id}' value='{value}'></label><script>document.getElementById('{field_id}').setSelectionRange(1,1)</script>")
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
    manifest.update(version=39, created="2026-12-04", split="fresh-held-out", suite="browser-release",
                    policy="Fresh 50-case holdout frozen before model evaluation. New task statements, fixture fields, route targets, public URLs/queries, and draft values are distinct from earlier browser holdouts. Twelve categories; all outcomes independently checked; external forms are never submitted.")
    validate_unique_goals(manifest)
    return manifest


def validate_unique_goals(manifest: dict) -> None:
    seen = set()
    for path in (ROOT / "docs/evaluation/data").glob("browser-release-held-out-v*.json"):
        if path.resolve() == OUTPUT.resolve() or path.name == "browser-release-held-out-v38.json":
            continue
        try:
            prior = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        prior_cases = prior.get("cases", [])
        if isinstance(prior_cases, list):
            seen.update(case.get("goal") for case in prior_cases
                        if case.get("goal") and case.get("category") not in {"history", "keyboard"})
    current = set()
    for case in manifest["cases"]:
        goal = case.get("goal", "")
        if not goal or (case["category"] not in {"history", "keyboard"} and (goal in seen or goal in current)):
            raise AssertionError(f"Missing, repeated, or previously exposed goal: {case['id']}")
        current.add(goal)
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v39 requires 50 cases across twelve categories")


def main() -> None:
    manifest = build_manifest()
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze {len(manifest['cases'])} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
