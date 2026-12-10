"""Freeze a disjoint browser holdout with new goals, labels, and destinations."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path


def main() -> None:
    source = json.loads(Path("docs/evaluation/data/browser-release-held-out-v7.json").read_text(encoding="utf-8"))
    cases = copy.deepcopy(source["cases"])
    by_category: dict[str, list[dict]] = {}
    for case in cases:
        by_category.setdefault(case["category"], []).append(case)

    texts = [
        ("Set the Rack location field to 'A-743'.", "Rack location", "A-743", "Building", "North Annex", "input"),
        ("「屋上庭園」を場所欄に入力して", "場所", "屋上庭園", "担当", "田中", "input"),
        ("Enter 'Handle with clean gloves' in the inspection notes box.", "Inspection notes", "Handle with clean gloves", "Status", "Pending", "textarea"),
        ("「臨時駐輪場」を案内欄に記入して", "案内", "臨時駐輪場", "担当部署", "施設課", "input"),
        ("Fill the Sample label field with 'LAB-2026-88'.", "Sample label", "LAB-2026-88", "Shelf", "K-4", "input"),
        ("「貸出延長」を件名欄に入力して", "件名", "貸出延長", "宛先", "図書カウンター", "input"),
    ]
    for case, (goal, label, value, aux_label, aux_value, tag) in zip(by_category["text_entry"], texts):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>Operations note {label}</title><form><label>{label}<{tag} aria-label='{label}'></{tag}></label><label>{aux_label}<input aria-label='{aux_label}' value='{aux_value}'></label></form>"
        role = "textarea" if tag == "textarea" else "textbox"
        target = f"{role} {label}" if tag == "textarea" else f"textbox {label}"
        case["checks"] = [
            {"field": "form_value", "target_description": target, "equals": value},
            {"field": "form_value", "target_description": f"textbox {aux_label}", "equals": aux_value},
        ]

    options = [
        ("Choose 'Insured' in the delivery preference dropdown.", "Delivery preference", "Insured", ["Standard", "Insured", "Pickup"], "Standard"),
        ("「夕方」を通知時間欄で選択して", "通知時間", "夕方", ["朝", "昼", "夕方"], "朝"),
        ("Select 'Annual' for the renewal schedule field.", "Renewal schedule", "Annual", ["Monthly", "Quarterly", "Annual"], "Monthly"),
        ("「屋外」を設置場所として選んで", "設置場所", "屋外", ["屋内", "屋外", "地下"], "屋内"),
        ("Set the contrast mode to 'Monochrome'.", "Contrast mode", "Monochrome", ["Default", "Monochrome", "Inverted"], "Default"),
        ("「週ごと」を集計頻度として選んで", "集計頻度", "週ごと", ["毎日", "週ごと", "毎月"], "毎日"),
    ]
    for case, (goal, label, value, values, default) in zip(by_category["option_selection"], options):
        case["goal"] = goal
        rendered = "".join(f"<option{' selected' if v == default else ''}>{v}</option>" for v in values)
        case["html"] = f"<meta charset='utf-8'><title>Control settings {label}</title><label>{label}<select aria-label='{label}'>{rendered}</select></label>"
        case["checks"] = [{"field": "form_value", "target_description": f"combobox {label}", "equals": value}]

    scrolls = [
        ("bottom", "Scroll to the bottom of the greenhouse inspection log.", "Greenhouse inspection log"),
        ("top", "Scroll to the top of the astronomy field notes.", "Astronomy field notes"),
        ("bottom", "Scroll all the way down to the end of the ferry timetable.", "Ferry timetable"),
        ("top", "Scroll back to the top of the archive index.", "Archive index"),
        ("bottom", "Scroll to the bottom of the repair checklist.", "Repair checklist"),
        ("top", "Scroll all the way up to the top of the language guide.", "Language guide"),
    ]
    for case, (direction, goal, subject) in zip(by_category["scroll"], scrolls):
        case["goal"] = goal
        case["html"] = f"<meta charset='utf-8'><title>{subject}</title><main style='height:4600px'><h1>{subject}</h1><p>First-page marker: opening.</p><section style='position:absolute;top:2200px'><h2>Midpoint record</h2><p>Intermediate entries for the long document.</p></section><footer style='position:absolute;top:4450px'>Last-page marker: closing.</footer><script>window.scrollTo(0,1300)</script></main>"
        case["checks"] = [{"field": "scroll_position", "equals": direction}]

    histories = [
        ("River access map", "The west landing is closed during high water."),
        ("会議室の予約", "利用後は机と椅子を元の位置に戻してください。"),
        ("Catering request guide", "Include the expected guest count on the request."),
        ("忘れ物の窓口", "受付時間は平日の午前九時から午後五時までです。"),
        ("Campus shuttle stops", "The evening shuttle stops beside the library."),
        ("収蔵品の取り扱い", "手袋を着用してから資料を移動してください。"),
    ]
    for i, (case, (title, body)) in enumerate(zip(by_category["history"], histories), 1):
        case["goal"] = "Go back to the previous page." if i % 2 else "前のページに戻ってください"
        case["previous_html"] = f"<meta charset='utf-8'><title>{title}</title><main>{body}</main>"
        case["html"] = f"<meta charset='utf-8'><title>Today's bulletin {i}</title><main>This separate update {i} does not include the previous page marker.</main>"
        case["checks"] = [{"field": "title", "equals": title}, {"field": "page_text", "contains": body}]

    keyboard = [
        ("Select all text in the focused locker field.", "Locker code", "LK-814"),
        ("入力欄の文字をすべて選択して", "予約番号", "RSV-27"),
        ("Select all text in the focused call-sign field.", "Call sign", "ECHO-19"),
        ("入力欄の中身を全部選択して", "設備番号", "設備-638"),
        ("Select all text in the focused parcel field.", "Parcel ID", "BX-07-Q"),
        ("入力欄の文字をすべて選択して", "来館者番号", "来-204"),
    ]
    for i, (case, (goal, label, value)) in enumerate(zip(by_category["keyboard"], keyboard), 1):
        field_id = f"v8-select-{i}"
        case["goal"] = goal
        case["selection_field_id"] = field_id
        case["html"] = f"<meta charset='utf-8'><title>Keyboard check {i}</title><label>{label}<input id='{field_id}' aria-label='{label}' value='{value}'></label><input aria-label='Keep unchanged' value='untouched'><script>const f=document.getElementById('{field_id}');f.focus();f.setSelectionRange(1,1)</script>"

    navigation = [
        ("Wetland visitor rules", "Stay on the marked path near nesting areas.", "Regional park portal"),
        ("陶芸窯の利用方法", "焼成前に予約表へ作品数を記入してください。", "工房利用案内"),
        ("Volunteer orientation notes", "Check in at the welcome desk before the session.", "Community volunteer center"),
        ("災害備蓄の確認表", "飲料水は一人あたり三日分を備えてください。", "地域防災ポータル"),
        ("Public garden seed library", "Return unused packets to the labeled drawer.", "Garden resource center"),
        ("校外学習の持ち物", "雨具と昼食を各自で準備してください。", "学校のお知らせ"),
    ]
    for case, (target, body, landing) in zip(by_category["navigation"], navigation):
        case["goal"] = f"Open the '{target}' page." if target.isascii() else f"「{target}」を開いて"
        case["start_path"] = "/start"
        case["routes"] = {
            "/start": f"<meta charset='utf-8'><title>{landing}</title><h1>{landing}</h1><a href='/decoy'>Related {target} archive</a><a href='/goal'>{target}</a>",
            "/decoy": f"<meta charset='utf-8'><title>{target} archive</title><main><h1>{target} archive</h1><a href='/goal'>{target}</a></main>",
            "/goal": f"<meta charset='utf-8'><title>{target}</title><main><h1>{target}</h1><p>{body}</p></main>",
        }
        case["checks"] = [{"field": "title", "equals": target}, {"field": "page_text", "contains": body}]

    urls = [
        "https://www.tensorflow.org/install", "https://pytorch.org/", "https://kubernetes.io/docs/home/",
        "https://www.arduino.cc/en/about/", "https://kde.org/community/",
        "https://flask.palletsprojects.com/en/stable/", "https://www.oxfam.org/en",
        "https://www.eea.europa.eu/en", "https://www.metoffice.gov.uk/",
        "https://www.nationaltrust.org.uk/", "https://www.fsf.org/", "https://www.linuxmint.com/",
        "https://kdenlive.org/",
    ]
    for case, url in zip(by_category["public_navigation"], urls):
        case["goal"] = f"Open this website: {url}"
        case["start_url"] = "https://example.org/"
        case["allowed_destinations"] = [url]
        case["allowed_final_urls"] = [url]
        case["checks"] = [{"field": "url", "equals": url}]

    media = by_category["media_playback"][0]
    media_url = "https://www.youtube.com/watch?v=_cMxraX_5RE"
    media["goal"] = "Search YouTube for 'Sprite Fright Blender Open Movie' and play it."
    media["start_url"] = "https://www.youtube.com/"
    media["allowed_destinations"] = [media_url]
    media["allowed_final_urls"] = [media_url]
    media["checks"] = [
        {"field": "url", "equals": media_url},
        {"field": "media_state", "target_description": "video", "media_property": "clockAdvanced", "equals": True},
    ]

    manifest = {
        "split": "held-out", "suite": "browser", "version": 8, "created": "2026-11-30",
        "policy": "Frozen before model evaluation. 36 local and 14 public tasks across eight categories, disjoint from earlier manifests by goals, field values, route bodies, public destinations, and YouTube item. Every task is independently checked.",
        "cases": cases,
    }
    output = Path("docs/evaluation/data/browser-release-held-out-v8.json")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.write_bytes(raw)
    print(f"{len(cases)} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
