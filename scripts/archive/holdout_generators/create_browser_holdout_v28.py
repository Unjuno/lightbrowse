"""Freeze a corrected fresh 50-case browser holdout with contract consistency checks."""
from __future__ import annotations

import hashlib
import json
import argparse
from pathlib import Path
from urllib.parse import quote_plus

from create_browser_holdout_v27 import BASE as V24_BASE, transform as make_v27


ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v28.json"
FRESH = (
    ("Rotor alignment kit R82", "Transmission relay packet V64"),
    ("boiler-room service notes", "north tower repair notes"),
    ("West-wing maintenance remarks", "North tower repair notes"),
    ("未使用ケーブルを工具箱へ", "交換用アダプターを青い箱へ"),
    ("電気室引継ぎ欄", "北館作業引継ぎ欄"),
    ("機材庫引継ぎ欄", "北館作業引継ぎ欄"),
    ("Harbor dispatch code", "East dock manifest number"),
    ("EAST-482", "DOCK-619"),
    ("Record the east motor after shutdown", "Measure the lift motor before restart"),
    ("cooling-loop remarks", "north lift maintenance notes"),
    ("East-motor service notes", "North lift maintenance notes"),
    ("資料室の台帳を事務室へ", "倉庫の部品表を受付へ"),
    ("夜間連絡欄", "朝番連絡欄"),
    ("Survey case label", "Instrument case label"),
    ("CT-2846", "INST-6194"),
    ("Every four months", "After eight cycles"),
    ("cooling-filter replacement interval", "north pump inspection cycle"),
    ("Workshop filter service cycle", "North pump inspection cycle"),
    ("夕方", "始業前"),
    ("館内巡回時間帯", "設備確認開始時刻"),
    ("施設巡回開始時刻", "設備確認開始時刻"),
    ("South service entrance", "North freight entrance"),
    ("shipment entry", "North freight entrance"),
    ("Freight access point", "North freight entrance"),
    ("金曜日", "水曜日"),
    ("資源回収日", "廃材回収曜日"),
    ("梱包材回収曜日", "廃材回収曜日"),
    ("Compact", "Two-sided"),
    ("visitor-map print orientation", "maintenance chart print layout"),
    ("Guest handout print layout", "Maintenance chart print layout"),
    ("Numbered key locker", "Night desk safe"),
    ("key-return location", "spare-key storage point"),
    ("Spare-key return point", "Spare-key storage point"),
    ("compressor restart checklist", "water-tank shutdown procedure"),
    ("展示室設備記録簿", "体育館設備点検帳"),
    ("weekend duty log", "morning shift record"),
    ("courtyard opening plan", "loading-area access plan"),
    ("sensor alignment journal", "pressure sensor calibration log"),
    ("greenhouse closing checklist", "parking gate opening checklist"),
    ("North annex pump inspection", "Rooftop ventilation check"),
    ("Note the vibration level after the standby motor stops.", "Record the fan speed after the backup unit stops."),
    ("市民会館の備品返却案内", "運動場の用具返却手順"),
    ("折り畳み椅子を数えてから倉庫へ戻してください。", "ボールかごを確認してから用具室へ戻してください。"),
    ("South courtyard drainage plan", "East lot runoff inspection"),
    ("Clear the grate before testing the outlet flow.", "Remove leaves before checking the drain flow."),
    ("市庁舎の非常灯配置図", "診療所の避難灯位置図"),
    ("点検後は予備電池を交換して記録簿に時刻を書きます。", "確認後は点灯時刻を記録して担当者へ報告します。"),
    ("Botanical sample intake guide", "Wildlife survey intake sheet"),
    ("Check the collection date before labeling each specimen.", "Verify the observation time before tagging each sample."),
    ("駅前広場の搬入経路図", "北門の資材搬送ルート図"),
    ("作業後は台車を所定位置へ戻し、通路を空けてください。", "搬送後は台車を倉庫へ戻して出入口を空けてください。"),
    ("Children's reading-room register", "North annex equipment ledger"),
    ("Community hall equipment ledger", "North annex equipment ledger"),
    ("Return the folding tables to the numbered storage bay.", "Store the spare cables in the marked bin."),
    ("Backup battery monthly check", "Rooftop fan quarterly check"),
    ("Record the charge level after the second test cycle.", "Note the airflow reading after the second restart."),
    ("市民農園の利用記録", "北門の開閉点検記録"),
    ("作業後は水栓を閉じてじょうろを物置へ戻してください。", "確認後は南京錠をかけて鍵を受付へ戻してください。"),
    ("Clinic supply-room checklist", "Archive delivery receipt"),
    ("Keep the medicine refrigerator closed during the inventory.", "Keep the document cart inside the marked area."),
    ("Technician badge number", "Site inspector number"),
    ("dispatch-label field", "site inspector number field"),
    ("TECH-48201", "INSPECT-61901"),
    ("貸出票番号", "資材受領番号"),
    ("貸出-48202", "受領-61902"),
    ("Instrument tag", "Ventilation unit tag"),
    ("asset-sticker field", "ventilation unit tag field"),
    ("INST-48203", "VENT-61903"),
    ("講堂予約番号", "設備作業受付番号"),
    ("HALL-48204", "WORK-61904"),
    ("Equipment return route", "Emergency cabinet location"),
    ("package-route field", "emergency cabinet location field"),
    ("RETURN-48205", "CAB-61905"),
    ("標本ケース番号", "保守部品ケース番号"),
    ("収蔵箱番号", "保守部品ケース番号"),
    ("CASE-48206", "PART-61906"),
    ("https://www.python.org/about/", "https://www.iana.org/domains/reserved"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Map", "https://www.python.org/about/"),
    ("https://docs.python.org/3/library/logging.html", "https://docs.python.org/3/library/collections.html"),
    ("https://docs.python.org/3/tutorial/", "https://docs.python.org/3/library/index.html"),
    ("https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Grammar_and_types", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Set"),
    ("Logging HOWTO", "About Python"),
    ("Python tutorial page", "Python standard library index"),
    ("https://www.python.org/about/gettingstarted/", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide"),
    ("Draft-only inventory note 482 alpha", "Unsubmitted field note 619 alpha"),
    ("Draft-only inventory note 482 beta", "Unsubmitted field note 619 beta"),
    ("Draft-only inventory note 482 gamma", "Unsubmitted field note 619 gamma"),
    ("volcanic island conservation research", "historic lighthouse restoration"),
    ("night sky photography beginner guide", "beginner pottery wheel demonstration"),
    ("Elephants Dream Blender open movie", "Agent 327 Operation Barbershop"),
    ("Elephants Dream", "Operation Barbershop"),
    ("Cosmos Laundromat Blender animated short", "Spring Blender Studio open movie"),
    ("Cosmos Laundromat", "Spring Blender Open Movie"),
    ("v27", "v28"),
)


def transform(value):
    if isinstance(value, str):
        for old, new in FRESH:
            value = value.replace(old, new)
        return value
    if isinstance(value, list):
        return [transform(item) for item in value]
    if isinstance(value, dict):
        return {key: transform(item) for key, item in value.items()}
    return value


def _set_public_link(case, *, start, goal, target):
    case["start_url"] = start
    case["goal"] = goal
    case["allowed_destinations"] = [target]
    case["allowed_final_urls"] = [target]
    case["checks"] = [{"field": "url", "equals": target}]


def _set_public_url(case, url, *, start):
    case["start_url"] = start
    case["goal"] = f"Open this address: {url}"
    case["allowed_destinations"] = [url]
    case["allowed_final_urls"] = [url]
    case["checks"] = [{"field": "url", "equals": url}]


def _validate_contracts(manifest):
    seen_goals = {}
    for prior_path in sorted((ROOT / "docs/evaluation/data").glob("browser-release-held-out-v*.json")):
        if prior_path.resolve() == OUTPUT.resolve():
            continue
        prior = json.loads(prior_path.read_text(encoding="utf-8"))
        for prior_case in prior.get("cases", []):
            seen_goals.setdefault(prior_case.get("goal", ""), (prior_path.name, prior_case.get("id")))
    current_goals = set()
    for case in manifest["cases"]:
        goal = case.get("goal", "")
        if not goal or goal in current_goals:
            raise AssertionError(f"Missing or duplicate v28 goal: {case['id']}")
        current_goals.add(goal)
        if goal in seen_goals:
            raise AssertionError(f"v28 goal reuses a prior holdout task: {case['id']} ({seen_goals[goal]})")
        if case["category"] == "text_entry":
            check = case["checks"][0]
            label = check["target_description"].removeprefix("textbox ")
            if (check["equals"] not in case["goal"]
                    or label.casefold() not in case["goal"].casefold()
                    or label.casefold() not in case["html"].casefold()):
                raise AssertionError(f"Inconsistent text-entry task: {case['id']}")
        if case["category"] == "option_selection":
            check = case["checks"][0]
            label = check["target_description"].removeprefix("combobox ")
            if check["equals"] not in case["goal"] or label.casefold() not in case["goal"].casefold() or label.casefold() not in case["html"].casefold() or f">{check['equals']}<" not in case["html"]:
                raise AssertionError(f"Inconsistent option task: {case['id']}")
        if case["category"] == "history":
            if case["checks"][0]["equals"] not in case["previous_html"] or case["checks"][1]["contains"] not in case["previous_html"]:
                raise AssertionError(f"Inconsistent history fixture: {case['id']}")
        if case["category"] == "public_search":
            expected = f"https://www.youtube.com/results?search_query={quote_plus(case['allowed_search_query'])}"
            if case["allowed_destinations"] != [expected] or case["allowed_final_urls"] != [expected] or case["checks"][0]["equals"] != expected:
                raise AssertionError(f"Inconsistent search contract: {case['id']}")
        if case["category"] == "navigation":
            target = case["checks"][0]["equals"]
            if not any(target in html for html in case["routes"].values()):
                raise AssertionError(f"Navigation target absent from fixture: {case['id']}")


def build_manifest() -> dict:
    manifest = transform(make_v27(json.loads(V24_BASE.read_text(encoding="utf-8"))))
    for case in manifest["cases"]:
        if case["id"] == "v28-public-link-01":
            _set_public_link(case, start="https://www.python.org/", goal="Open the 'About Python' page.", target="https://www.python.org/about/")
        elif case["id"] == "v28-public-link-02":
            _set_public_link(case, start="https://docs.python.org/3/", goal="Open the 'Library Reference' page.", target="https://docs.python.org/3/library/index.html")
        elif case["category"] == "public_search":
            query = case["allowed_search_query"]
            target = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
            case["allowed_destinations"] = [target]
            case["allowed_final_urls"] = [target]
            case["checks"] = [{"field": "url", "equals": target}]
        elif case["category"] == "history" and case["id"] == "v28-local-history-02":
            case["previous_html"] = case["previous_html"].replace("Children&#x27;s reading-room register", "North annex equipment ledger")
        if case["category"] == "history":
            case["goal"] = {
                "v28-local-history-01": "その前に見ていたページに戻ってください",
                "v28-local-history-02": "ブラウザで前のページに戻ってください",
                "v28-local-history-03": "その前に表示したページに戻ってください",
                "v28-local-history-04": "Please go back one step in my browsing history.",
                "v28-local-history-05": "Please switch back to the prior page.",
                "v28-local-history-06": "Please return to the previously visited page.",
            }[case["id"]]
        elif case["category"] == "keyboard":
            case["goal"] = {
                "v28-local-keyboard-01": "Select all the text in the focused field.",
                "v28-local-keyboard-02": "Highlight every character in the focused textbox.",
                "v28-local-keyboard-03": "Select the entire text in the focused field.",
                "v28-local-keyboard-04": "Highlight the complete text in the focused textbox.",
                "v28-local-keyboard-05": "Highlight all the text in the focused textbox.",
                "v28-local-keyboard-06": "Select the complete value in the focused field.",
            }[case["id"]]
        elif case["id"] == "v28-public-navigation-01":
            _set_public_url(case, "https://developer.mozilla.org/en-US/docs/Web/API/Document",
                            start="https://developer.mozilla.org/en-US/docs/Web/API/NodeList")
        elif case["id"] == "v28-public-navigation-02":
            _set_public_url(case, "https://developer.mozilla.org/en-US/docs/Web/API/Node",
                            start="https://docs.python.org/3/tutorial/inputoutput.html")
        elif case["id"] == "v28-public-link-01":
            _set_public_link(case,
                start="https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise",
                goal="Open the 'Promise.all' page.",
                target="https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/all")
        elif case["id"] == "v28-public-link-02":
            _set_public_link(case,
                start="https://developer.mozilla.org/en-US/docs/Web/API/Element",
                goal="Open the 'closest' page.",
                target="https://developer.mozilla.org/en-US/docs/Web/API/Element/closest")
        elif case["category"] == "public_scroll":
            urls = {
                "v28-public-scroll-01": "https://developer.mozilla.org/en-US/docs/Web/API/Window",
                "v28-public-scroll-02": "https://docs.python.org/3/tutorial/controlflow.html",
                "v28-public-scroll-03": "https://developer.mozilla.org/en-US/docs/Web/API/Element",
            }
            url = urls[case["id"]]
            case["goal"] = {
                "v28-public-scroll-01": "Reach the bottom of the current page.",
                "v28-public-scroll-02": "Move to the end of this page.",
                "v28-public-scroll-03": "Reach the bottom of the article.",
            }[case["id"]]
            case["start_url"] = url
            case["allowed_destinations"] = [url]
            case["allowed_final_urls"] = [url]
    manifest.update({
        "version": 28,
        "created": "2026-12-03",
        "policy": (
            "Frozen before D1 execution as a fresh v28 release holdout. Fifty tasks cover 36 local and 14 public "
            "cases in twelve categories. Local text, option, history, and navigation fixtures are checked for "
            "consistency with their independent contracts; YouTube search URLs are derived from the frozen query. "
            "Public draft entries remain unsent. Every case uses an independent state condition and existing release thresholds."
        ),
    })
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v28 must retain 50 cases across twelve categories")
    _validate_contracts(manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="validate and print the digest without writing the frozen file")
    args = parser.parse_args()
    if OUTPUT.exists():
        if not args.dry_run:
            raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    manifest = build_manifest()
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if not args.dry_run:
        OUTPUT.write_bytes(raw)
    verb = "Validated" if args.dry_run else "Froze"
    print(f"{verb} {len(manifest['cases'])} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
