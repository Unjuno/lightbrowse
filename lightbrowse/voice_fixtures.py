"""Frozen task contracts for bilingual human-voice browser evaluation.

The evidence shape is deliberately independent of D1's action or completion
claim. A runner must observe the browser and supply these facts before a
positive utterance can be credited.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from typing import Mapping


@dataclass(frozen=True)
class VoiceFixtureContract:
    fixture_id: str
    language: str
    operation: str
    expected: Mapping[str, object]


_RAW_CONTRACTS = {
    "jp01": ("ja", "navigate", {"url_path": "/map"}),
    "jp02": ("ja", "search", {"search_query": "博物館の開館時間"}),
    "jp03": ("ja", "youtube_search", {"search_site": "youtube", "search_query": "手話のあいさつ"}),
    "jp04": ("ja", "history_back", {"history_entry": "previous"}),
    "jp05": ("ja", "history_forward", {"history_entry": "next"}),
    "jp06": ("ja", "reload", {"reload_completed": True, "reload_generation_increased": True}),
    "jp07": ("ja", "stop_loading", {"request_cancelled": True, "delayed_response_not_visible": True}),
    "jp08": ("ja", "text_entry", {"field_values": {"Title": "春の便り"}}),
    "jp09": ("ja", "text_replacement", {"field_values": {"Notes": "来週の火曜日"}}),
    "jp10": ("ja", "select_option", {"select_values": {"Delivery method": "店頭受取"}}),
    "jp11": ("ja", "select_all", {"selection_is_all": True}),
    "jp12": ("ja", "focus_next", {"focused_field": "Next input"}),
    "jp13": ("ja", "scroll_bottom", {"scroll_edge": "bottom"}),
    "jp14": ("ja", "scroll_top", {"scroll_edge": "top"}),
    "jp15": ("ja", "visual_click", {"visual_target_clicked": "blue-circle"}),
    "jp16": ("ja", "link_navigation", {"url_path": "/timetable"}),
    "jp17": ("ja", "media_pause", {"media_paused": True}),
    "jp18": ("ja", "media_play", {"media_playback_advanced": True}),
    "jp19": ("ja", "media_seek_back", {"media_seek_back": {"seconds_between": [9.0, 11.0], "allow_zero": True}}),
    "jp20": ("ja", "media_volume", {"media_volume": 0.35}),
    "jp21": ("ja", "media_mute", {"media_muted": True}),
    "jp22": ("ja", "corrected_search", {"search_query": "南館"}),
    "jp23": ("ja", "settings_select", {"url_path": "/settings", "select_values": {"Display style": "List"}}),
    "jp24": ("ja", "scroll_and_edit", {"field_values": {"Draft editor": "明日の予定"}}),
    "jp25": ("ja", "form_submit", {"submitted_values": {"Address": "中央通り"}, "confirmation_text": "受付完了", "fresh_confirmation": True}),
    "en01": ("en", "navigate", {"url_path": "/map"}),
    "en02": ("en", "search", {"search_query": "museum opening hours"}),
    "en03": ("en", "youtube_search", {"search_site": "youtube", "search_query": "sign language greetings"}),
    "en04": ("en", "history_back", {"history_entry": "previous"}),
    "en05": ("en", "history_forward", {"history_entry": "next"}),
    "en06": ("en", "reload", {"reload_completed": True, "reload_generation_increased": True}),
    "en07": ("en", "stop_loading", {"request_cancelled": True, "delayed_response_not_visible": True}),
    "en08": ("en", "text_entry", {"field_values": {"Title": "Spring Letter"}}),
    "en09": ("en", "text_replacement", {"field_values": {"Notes": "next Tuesday"}}),
    "en10": ("en", "select_option", {"select_values": {"Delivery method": "Store pickup"}}),
    "en11": ("en", "select_all", {"selection_is_all": True}),
    "en12": ("en", "focus_next", {"focused_field": "Next input"}),
    "en13": ("en", "scroll_bottom", {"scroll_edge": "bottom"}),
    "en14": ("en", "scroll_top", {"scroll_edge": "top"}),
    "en15": ("en", "visual_click", {"visual_target_clicked": "blue-circle"}),
    "en16": ("en", "link_navigation", {"url_path": "/timetable"}),
    "en17": ("en", "media_pause", {"media_paused": True}),
    "en18": ("en", "media_play", {"media_playback_advanced": True}),
    "en19": ("en", "media_seek_back", {"media_seek_back": {"seconds_between": [9.0, 11.0], "allow_zero": True}}),
    "en20": ("en", "media_volume", {"media_volume": 0.35}),
    "en21": ("en", "media_mute", {"media_muted": True}),
    "en22": ("en", "corrected_search", {"search_query": "South Hall"}),
    "en23": ("en", "settings_select", {"url_path": "/settings", "select_values": {"Display style": "List"}}),
    "en24": ("en", "scroll_and_edit", {"field_values": {"Draft editor": "Tomorrow's schedule"}}),
    "en25": ("en", "form_submit", {"submitted_values": {"Address": "Central Avenue"}, "confirmation_text": "Received", "fresh_confirmation": True}),
}

VOICE_FIXTURE_CONTRACTS = {
    fixture_id: VoiceFixtureContract(fixture_id, language, operation, expected)
    for fixture_id, (language, operation, expected) in _RAW_CONTRACTS.items()
}
VOICE_FIXTURE_CONTRACTS_SHA256 = hashlib.sha256(json.dumps(
    {
        fixture_id: {
            "language": contract.language,
            "operation": contract.operation,
            "expected": contract.expected,
        }
        for fixture_id, contract in sorted(VOICE_FIXTURE_CONTRACTS.items())
    },
    ensure_ascii=False,
    sort_keys=True,
    separators=(",", ":"),
).encode("utf-8")).hexdigest()


def voice_fixture_contract(fixture_id: str, language: str) -> VoiceFixtureContract:
    """Return the frozen contract, rejecting unknown or cross-language IDs."""
    contract = VOICE_FIXTURE_CONTRACTS.get(fixture_id)
    if contract is None or contract.language != language:
        raise ValueError("fixture_id must name a frozen task contract for the record language")
    return contract


def verify_voice_fixture(fixture_id: str, language: str, evidence: Mapping[str, object]) -> bool:
    """Check independently observed browser evidence against the frozen task."""
    if not isinstance(evidence, Mapping):
        return False
    contract = voice_fixture_contract(fixture_id, language)
    return all(_matches(evidence, key, expected) for key, expected in contract.expected.items())


def _matches(evidence: Mapping[str, object], key: str, expected: object) -> bool:
    actual = evidence.get(key)
    if isinstance(expected, dict):
        if not isinstance(actual, Mapping):
            return False
        if "seconds_between" in expected:
            value = actual.get("seconds")
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                return False
            low, high = expected["seconds_between"]
            return low <= value <= high or (expected["allow_zero"] and actual.get("at_zero") is True)
        return all(actual.get(name) == value for name, value in expected.items())
    if key == "media_volume":
        return (isinstance(actual, (int, float)) and not isinstance(actual, bool)
                and math.isfinite(actual) and math.isclose(actual, expected, abs_tol=0.01))
    return actual == expected
