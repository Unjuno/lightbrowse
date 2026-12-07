"""Freeze a fresh 50-case release holdout after v37 diagnosis."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v37.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v40.json"

TEXT_TASKS = (
    ("Birch clinic intake note", "Direct visitors to the north desk after lunch", "Enter 'Direct visitors to the north desk after lunch' in the Birch clinic intake note."),
    ("海辺の清掃点検票", "予備の手袋を受付の箱に補充する", "「予備の手袋を受付の箱に補充する」を海辺の清掃点検票に入力してください。"),
    ("Northgate delivery register", "DL-24863", "Set the Northgate delivery register to 'DL-24863'."),
    ("Meadow event-room setup card", "Place the spare microphone beside the lectern", "Write 'Place the spare microphone beside the lectern' in the Meadow event-room setup card."),
    ("西側倉庫の作業記録", "工具を使用後に青い棚へ戻す", "「工具を使用後に青い棚へ戻す」を西側倉庫の作業記録に入力してください。"),
    ("Harbor sensor asset label", "AS-24868", "Replace the Harbor sensor asset label with 'AS-24868'."),
)
OPTION_TASKS = (
    ("Clinic backup pump inspection cycle field", "Every 16 months", "Select 'Every 16 months' for the Clinic backup pump inspection cycle field."),
    ("Library reading-room opening slot field", "09:35–10:05", "Choose '09:35–10:05' for the Library reading-room opening slot field."),
    ("Harbor radio test profile field", "Weekly check", "Set 'Weekly check' for the Harbor radio test profile field."),
    ("Meadow event-room floor review field", "Before every booking", "Select 'Before every booking' for the Meadow event-room floor review field."),
    ("西側倉庫の棚卸し頻度", "半年ごと", "「半年ごと」を西側倉庫の棚卸し頻度で選択してください。"),
    ("Northgate sensor calibration window field", "Every 22 weeks", "Set 'Every 22 weeks' in the Northgate sensor calibration window field."),
)
SCROLL_TASKS = (
    ("Scroll to the bottom of the Birch visitor ledger.", "Birch visitor ledger", "bottom"),
    ("Go back to the beginning of the seaside supply log.", "Seaside supply log", "top"),
    ("Move all the way down to the bottom of the Northgate sensor record.", "Northgate sensor record", "bottom"),
    ("Return the view to the top of the event-room checklist.", "Event-room checklist", "top"),
    ("Go to the very end of the west-storage maintenance log.", "West-storage maintenance log", "bottom"),
    ("Return to the beginning of the harbor instrument sheet.", "Harbor instrument sheet", "top"),
)
NAVIGATION_TASKS = (
    ("Open the 'Birch clinic evening handover' page.", "Birch clinic evening handover", "Leave the reception tablet charging overnight."),
    ("「海辺の落とし物受付方法」を開いてください。", "海辺の落とし物受付方法", "品物の特徴と発見場所を記録してください。"),
    ("Open the 'Northgate parcel collection procedure' page.", "Northgate parcel collection procedure", "Check the recipient code before releasing a package."),
    ("「西側倉庫の入庫案内」のページを表示してください。", "西側倉庫の入庫案内", "搬入口の番号を作業票に記録します。"),
    ("Open the 'Meadow community-room closing checklist' page.", "Meadow community-room closing checklist", "Switch off the ceiling projector after the last booking."),
    ("「港の潮位観測記録票」を開いてください。", "港の潮位観測記録票", "観測値に測定時刻を添えて記入します。"),
)
HISTORY_TASKS = (
    ("Return to the page immediately before this one.", "Birch clinic call schedule", "Use the east entrance after 16:45."),
    ("Go back to the previous page.", "Seaside cleaning supply map", "Fresh cloths are stored in drawer six."),
    ("Show the page I visited just before this one.", "Northgate delivery roster", "Bay 3 is reserved for refrigerated parcels."),
    ("Return to the previously visited page.", "Meadow room reservation board", "The small studio closes at 20:00."),
    ("前のページに戻ってください。", "西側倉庫の安全通路図", "台車は黄色い線の内側に置きます。"),
    ("Take me back to the page I was on just before this one.", "Harbor tide gauge map", "The lower sensor is fixed beside marker H-7."),
)
KEYBOARD_GOALS = (
    "Select every character in the focused birch-reception textbox.",
    "Select the entire text in the focused seaside-stock field.",
    "Highlight the full value in the focused northgate-note textbox.",
    "Select all text in the focused meadow-booking field.",
    "Select the complete text in the focused west-storage textbox.",
    "Highlight every character in the focused harbor-gauge field.",
)
PUBLIC_NAVIGATION = (
    ("https://www.python.org/", "https://docs.python.org/3/library/unittest.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "https://docs.python.org/3/library/fractions.html"),
    ("https://www.python.org/", "https://docs.python.org/3/library/fnmatch.html"),
)
PUBLIC_LINKS = (
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/http.server.html", "http.server — HTTP servers"),
    ("https://docs.python.org/3/library/", "https://docs.python.org/3/library/mailbox.html", "mailbox — Manipulate mailboxes in various formats"),
)
PUBLIC_SCROLL = (
    ("https://docs.python.org/3/library/html.parser.html", "Move all the way down to the bottom of the HTMLParser module documentation."),
    ("https://docs.python.org/3/library/fractions.html", "Scroll to the very end of the fractions module reference."),
    ("https://www.sqlite.org/lang_datefunc.html", "Go to the bottom of the SQLite date and time functions reference."),
)
PUBLIC_FORM_VALUES = ("Draft marker copper 248 kappa", "Draft marker mint 248 omega", "Draft marker indigo 248 tau")
PUBLIC_SEARCH_QUERIES = ("Galapagos tortoise rescue center wildlife documentary", "Iceland puffin cliff nesting season nature video")
PUBLIC_MEDIA = ("Elephants Dream Blender open movie animation", "Elephants Dream")


def set_url(case: dict, start: str, target: str, goal: str) -> None:
    case.update(start_url=start, goal=goal, allowed_destinations=[target],
                allowed_final_urls=[target], checks=[{"field": "url", "equals": target}])


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v37-", "v40-", 1)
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
            case.update(goal=goal, html=(f"<meta charset='utf-8'><title>v40 field record {index+1}</title><main style='height:8800px'><h1>{title}</h1>"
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
            field_id, value = f"v40-selection-{index+1}", f"LB-942{index+1}"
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
        raise AssertionError("v40 requires 50 cases across twelve categories")


def main() -> None:
    manifest = build_manifest()
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze {len(manifest['cases'])} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
