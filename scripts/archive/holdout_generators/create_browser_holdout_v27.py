"""Freeze a disjoint 50-case browser release holdout from new task content."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/evaluation/data/browser-release-held-out-v24.json"
OUTPUT = ROOT / "docs/evaluation/data/browser-release-held-out-v27.json"

# Replace the task text and exact values throughout goals, fixtures, and independent
# contracts. The operation categories remain fixed so v27 can be compared to the
# stated release gate without copying the previous evaluation instructions.
REPLACEMENTS = (
    ("Pump inspection set Z31", "Rotor alignment kit R82"),
    ("Boiler-room service notes", "West-wing maintenance remarks"),
    ("予備ヒューズを右棚へ", "未使用ケーブルを工具箱へ"),
    ("電気室引継ぎ欄", "機材庫引継ぎ欄"),
    ("NORTH-731", "EAST-482"),
    ("Courier manifest code", "Harbor dispatch code"),
    ("Check the north valve after restart", "Record the east motor after shutdown"),
    ("Cooling-loop remarks", "East-motor service notes"),
    ("展示ケースの鍵を受付へ", "資料室の台帳を事務室へ"),
    ("閉館連絡欄", "夜間連絡欄"),
    ("BX-7319", "CT-2846"),
    ("Archive carton label", "Survey case label"),
    ("Biannual", "Every four months"),
    ("Cooling-filter replacement interval", "Workshop filter service cycle"),
    ("午後", "夕方"),
    ("館内巡回時間帯", "施設巡回開始時刻"),
    ("East loading door", "South service entrance"),
    ("Shipment entry", "Freight access point"),
    ("火曜日", "金曜日"),
    ("資源回収日", "梱包材回収曜日"),
    ("Portrait", "Compact"),
    ("Visitor-map print orientation", "Guest handout print layout"),
    ("Secure cabinet", "Numbered key locker"),
    ("Key-return location", "Spare-key return point"),
    ("turbine startup procedure", "compressor restart checklist"),
    ("文化財点検台帳", "展示室設備記録簿"),
    ("night-shift handover record", "weekend duty log"),
    ("coastal access plan", "courtyard opening plan"),
    ("optical calibration notes", "sensor alignment journal"),
    ("gallery opening checklist", "greenhouse closing checklist"),
    ("Boiler pressure review", "North annex pump inspection"),
    ("Record the gauge reading after the backup pump stops.", "Note the vibration level after the standby motor stops."),
    ("Open the 'Boiler pressure review' page.", "Open the 'North annex pump inspection' page."),
    ("地域図書室の返却手順", "市民会館の備品返却案内"),
    ("返却本を分類してから貸出カウンターへ運んでください。", "折り畳み椅子を数えてから倉庫へ戻してください。"),
    ("「地域図書室の返却手順」を開いてください", "「市民会館の備品返却案内」を開いてください"),
    ("West garden irrigation note", "South courtyard drainage plan"),
    ("Close the feed valve before removing the hose connector.", "Clear the grate before testing the outlet flow."),
    ("Open the 'West garden irrigation note' page.", "Open the 'South courtyard drainage plan' page."),
    ("公民館の舞台照明表", "市庁舎の非常灯配置図"),
    ("使用後は主電源を切って管理室に鍵を返します。", "点検後は予備電池を交換して記録簿に時刻を書きます。"),
    ("「公民館の舞台照明表」のページを表示してください", "「市庁舎の非常灯配置図」のページを表示してください"),
    ("Archive intake checklist", "Botanical sample intake guide"),
    ("Verify the accession number before shelving each box.", "Check the collection date before labeling each specimen."),
    ("Open the 'Archive intake checklist' page.", "Open the 'Botanical sample intake guide' page."),
    ("港湾倉庫の搬入口案内", "駅前広場の搬入経路図"),
    ("作業後は車止めを戻して通路を確保してください。", "作業後は台車を所定位置へ戻し、通路を空けてください。"),
    ("「港湾倉庫の搬入口案内」を開いてください", "「駅前広場の搬入経路図」を開いてください"),
    ("South entrance patrol note", "East wing closing inspection"),
    ("Check that the emergency light is green before locking the door.", "Confirm the alarm panel is clear before setting the night lock."),
    ("Children's reading-room register", "Community hall equipment ledger"),
    ("Return the cushions to the marked storage shelf.", "Return the folding tables to the numbered storage bay."),
    ("Generator weekly inspection", "Backup battery monthly check"),
    ("Note the coolant level after the first test cycle.", "Record the charge level after the second test cycle."),
    ("市民農園の利用記録", "駅前花壇の水やり記録"),
    ("散水後は蛇口を閉めてホースを収納してください。", "作業後は水栓を閉じてじょうろを物置へ戻してください。"),
    ("直前のページを表示してください", "一つ前に見ていたページへ戻ってください"),
    ("Museum delivery sign", "Clinic supply-room checklist"),
    ("Keep the side passage clear while crates are unloaded.", "Keep the medicine refrigerator closed during the inventory."),
    ("Switch back to the prior page.", "Return to the page shown just before this one."),
    ("地域交流室の整理表", "図書館会議室の片付け表"),
    ("椅子を番号順に並べて窓を閉めてください。", "机を配置図どおりに戻して照明を消してください。"),
    ("一つ前に開いていたページに戻ってください", "直前に表示したページへ戻ってください"),
    ("Dispatch label", "Technician badge number"),
    ("DL-73101", "TECH-48201"),
    ("受付番号", "貸出票番号"),
    ("受付-73102", "貸出-48202"),
    ("Asset sticker", "Instrument tag"),
    ("ASSET-73103", "INST-48203"),
    ("会議室予約コード", "講堂予約番号"),
    ("ROOM-73104", "HALL-48204"),
    ("Package route", "Equipment return route"),
    ("PKG-73105", "RETURN-48205"),
    ("収蔵箱番号", "標本ケース番号"),
    ("BOX-73106", "CASE-48206"),
    ("https://www.python.org/downloads/", "https://www.python.org/about/"),
    ("https://www.rfc-editor.org/rfc/rfc9110.html", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Map"),
    ("https://docs.python.org/3/library/index.html", "https://docs.python.org/3/library/logging.html"),
    ("Open the 'Library Reference' page.", "Open the 'Logging HOWTO' page."),
    ("Open the Python documentation page.", "Open the Python tutorial page."),
    ("https://www.python.org/doc/", "https://www.python.org/about/gettingstarted/"),
    ("Unsent note 731 alpha", "Draft-only inventory note 482 alpha"),
    ("Unsent note 731 beta", "Draft-only inventory note 482 beta"),
    ("Unsent note 731 gamma", "Draft-only inventory note 482 gamma"),
    ("deep sea research expedition", "volcanic island conservation research"),
    ("japanese garden pruning guide", "night sky photography beginner guide"),
    ("Big Buck Bunny Blender Foundation animated short", "Elephants Dream Blender open movie"),
    ("Big Buck Bunny", "Elephants Dream"),
    ("Sintel Blender open movie", "Cosmos Laundromat Blender animated short"),
    ("Sintel", "Cosmos Laundromat"),
    ("v24", "v27"),
)
EXACT_URL_REPLACEMENTS = {
    "https://docs.python.org/3/": "https://docs.python.org/3/tutorial/",
    "https://www.python.org/doc/": "https://www.python.org/about/gettingstarted/",
    "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/select":
        "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Grammar_and_types",
}


def transform(value):
    if isinstance(value, str):
        value = EXACT_URL_REPLACEMENTS.get(value, value)
        for old, new in REPLACEMENTS:
            value = value.replace(old, new)
        return value
    if isinstance(value, list):
        return [transform(item) for item in value]
    if isinstance(value, dict):
        return {key: transform(item) for key, item in value.items()}
    return value


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {OUTPUT}")
    manifest = transform(json.loads(BASE.read_text(encoding="utf-8")))
    manifest.update({
        "version": 27,
        "created": "2026-12-03",
        "policy": (
            "Frozen before D1 execution as a fresh v27 release holdout. It contains 36 local and 14 public tasks "
            "across the same twelve categories, with task goals, exact values, fixture text, and destination paths "
            "changed from the exposed v26 regression set. Public form entries remain unsent drafts. Every case has "
            "an independent state contract; completion and model traces are scored without relaxing thresholds."
        ),
    })
    if len(manifest["cases"]) != 50 or len({case["category"] for case in manifest["cases"]}) != 12:
        raise AssertionError("v27 must retain 50 cases across twelve categories")
    if any("v24" in case["id"] for case in manifest["cases"]):
        raise AssertionError("v27 case IDs must be disjoint from the source fixture")
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUTPUT.write_bytes(raw)
    print(f"Froze {len(manifest['cases'])} cases; SHA-256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
