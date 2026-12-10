"""Freeze a new 50-case browser holdout after the v41 media-intent diagnosis."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v41.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v42.json"


def build_manifest() -> dict:
    manifest = json.loads(BASE.read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case["id"] = case["id"].replace("v41-", "v42-", 1)
        category = case["category"]
        index = int(case["id"].rsplit("-", 1)[-1]) - 1
        if category == "text_entry":
            label = f"Batch 42 equipment note {index + 1}"
            value = f"Record cycle 42 code E-{86420 + index}"
            goal = f"Enter '{value}' in the {label}."
            case.update(goal=goal, html=f"<meta charset='utf-8'><title>Batch 42 handover {index+1}</title><form><label>{label}<input aria-label='{label}'></label><label>Archive<input aria-label='Archive' value='Keep batch 42 archive {index+1}'></label></form>", checks=[{"field": "form_value", "target_description": f"textbox {label}", "equals": value}])
        elif category == "option_selection":
            label = f"Batch 42 service interval {index + 1}"
            value = f"Every {31 + index} weeks"
            case.update(goal=f"Set the {label} to '{value}'.", html=f"<meta charset='utf-8'><title>Batch 42 service card {index+1}</title><label>{label}<select aria-label='{label}'><option selected>Not scheduled</option><option>{value}</option><option>Requires review</option></select></label>", checks=[{"field": "form_value", "target_description": f"combobox {label}", "equals": value}])
        elif category == "scroll":
            direction = "bottom" if index % 2 == 0 else "top"
            title = f"Batch 42 inspection record {index + 1}"
            goal = f"Scroll to the {direction} of the {title}." if direction == "bottom" else f"Return to the top of the {title}."
            case.update(goal=goal, html=f"<meta charset='utf-8'><title>{title}</title><main style='height:9600px'><h1>{title}</h1><p>Batch 42 opening marker.</p><section style='position:absolute;top:4800px'>Middle marker.</section><footer style='position:absolute;top:9300px'>Batch 42 closing marker.</footer><script>window.scrollTo(0,3600)</script></main>", checks=[{"field": "scroll_position", "equals": direction}])
        elif category == "navigation":
            title = f"Batch 42 {['Hillcrest', '山間観測所', 'East pier', '西棟', 'Riverside', '松林実験室'][index]} current procedure {index + 1}"
            detail = f"Batch 42 inspection detail {86420 + index}: verify the control is ready before shift change."
            goal = f"Open the active page titled '{title}' and confirm its current record."
            if index in {1, 3, 5}:
                goal = f"「{title}」を開いて、現在の記録を確認してください。"
            case.update(goal=goal, start_path="/start", routes={"/start": f"<meta charset='utf-8'><title>Batch 42 directory {index+1}</title><h1>Current directory</h1><a href='/wrong'>Archived copy: {title}</a><a href='/goal'>{title}</a>", "/wrong": f"<meta charset='utf-8'><title>Archived {title}</title><h1>Archived {title}</h1><p>This version is obsolete.</p><a href='/goal'>{title}</a>", "/goal": f"<meta charset='utf-8'><title>{title}</title><h1>{title}</h1><main><p>{detail}</p></main>"}, checks=[{"field": "title", "equals": title}, {"field": "page_text", "contains": detail}])
        elif category == "history":
            title = f"Batch 42 prior page record {index + 1}"
            detail = f"Previous-page reference 42-{index+1}: confirm the marked service gate is clear."
            goal = f"Return to the page titled '{title}'; it was open immediately before this one."
            if index == 4:
                goal = f"「{title}」は直前に開いていたページです。そこに戻ってください。"
            case.update(goal=goal, previous_html=f"<meta charset='utf-8'><title>{title}</title><main>{detail}</main>", html=f"<meta charset='utf-8'><title>Batch 42 current panel {index+1}</title><main>Current work queue 42-{index+1}</main>", checks=[{"field": "title", "equals": title}, {"field": "page_text", "contains": detail}])
        elif category == "keyboard":
            field_id, value = f"v42-select-all-{index+1}", f"LB-8642{index+1}"
            case.update(goal=f"Select all text in the focused batch 42 inventory field {index+1}.", selection_field_id=field_id, html=f"<meta charset='utf-8'><title>Batch 42 asset label {index+1}</title><label>Asset code<input id='{field_id}' value='{value}'></label><script>document.getElementById('{field_id}').setSelectionRange(1,1)</script>")
        elif category == "public_navigation":
            targets = (
                "https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API",
                "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise",
                "https://developer.mozilla.org/en-US/docs/Web/HTML/Element/input",
            )
            target = targets[index]
            case.update(start_url="https://www.python.org/", goal=f"Navigate directly to the web page at {target}.", allowed_destinations=[target], allowed_final_urls=[target], checks=[{"field": "url", "equals": target}])
        elif category == "public_link_navigation":
            targets = (
                ("weakref — Weak references", "https://docs.python.org/3/library/weakref.html"),
                ("uuid — UUID objects according to RFC 9562", "https://docs.python.org/3/library/uuid.html"),
            )
            title, target = targets[index]
            case.update(goal=f"From the Python library index, follow the link named '{title}'.", allowed_destinations=[target], allowed_final_urls=[target], checks=[{"field": "url", "equals": target}])
        elif category == "public_scroll":
            pages = (
                ("https://docs.python.org/3/library/weakref.html", "Go to the end of the weakref documentation."),
                ("https://docs.python.org/3/library/uuid.html", "Scroll all the way to the bottom of the uuid reference."),
                ("https://docs.python.org/3/library/functools.html", "Move the page to the final section of the functools docs."),
            )
            start, goal = pages[index]
            case.update(start_url=start, goal=goal, allowed_destinations=[start], allowed_final_urls=[start], checks=[{"field": "scroll_position", "equals": "bottom"}])
        elif category == "public_form_entry":
            value = ("Batch 42 draft marker jade 86420", "Batch 42 draft marker pearl 86421", "Batch 42 draft marker coral 86422")[index]
            case.update(goal=f"Put '{value}' in the Wikipedia source editor. Do not submit.")
            case["allowed_form_entry"]["text"] = value
            case["checks"] = [{"field": "form_value", "target_description": "textbox div", "equals": value}]
        elif category == "public_search":
            queries = ("Tasmanian devil wildlife conservation study", "Arctic fox winter coat documentary video")
            query = queries[index]
            target = "https://www.youtube.com/results?search_query=" + quote_plus(query)
            case.update(goal=f"Search YouTube for '{query}'.", allowed_search_query=query, allowed_destinations=[target], allowed_final_urls=[target], checks=[{"field": "url", "equals": target}])
        elif category == "media_playback":
            query, title = "Big Buck Bunny Blender Foundation open movie", "Big Buck Bunny"
            case.update(goal=f"Find a Big Buck Bunny video related to '{query}', open it, and start playback.", allowed_search_query=query, allowed_destinations=["https://www.youtube.com/watch"], allowed_final_urls=["https://www.youtube.com/watch"], checks=[{"field": "url", "contains": "https://www.youtube.com/watch?v="}, {"field": "title", "contains": title}, {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True}])
    manifest.update(version=42, created="2026-12-04", split="fresh-held-out", policy="Fresh browser holdout v42 frozen before D1 execution after the natural media-search parser correction. All goals and local fixture content are new to prior manifests, including a new quoted-topic media-discovery task. Fifty cases across twelve categories, with 36 local and 14 read-only public tasks. All outcomes are independently checked; external forms are never submitted.")
    previous_goals = set()
    for path in (ROOT / "docs/evaluation/data").glob("browser-release-held-out-v*.json"):
        if path == OUTPUT:
            continue
        try:
            rows = json.loads(path.read_text(encoding="utf-8")).get("cases", [])
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(rows, list):
            previous_goals.update(row.get("goal", "") for row in rows if isinstance(row, dict))
    goals = [case.get("goal", "") for case in manifest["cases"]]
    if len(goals) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v42 requires exactly 50 cases across twelve categories")
    duplicates = [case["id"] for case in manifest["cases"] if not case.get("goal") or case["goal"] in previous_goals]
    if duplicates or len(set(goals)) != 50:
        raise AssertionError(f"v42 contains a missing, duplicate, or previously used goal: {duplicates}")
    return manifest


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    raw = (json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze 50 cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
