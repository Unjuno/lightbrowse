"""Outcome checks for local synthetic voice-to-browser evaluation fixtures."""

from __future__ import annotations

from collections.abc import Sequence
import math
from urllib.parse import parse_qs, urlsplit

from .agent_loop import Action, Observation


def microphone_input_level_sufficient(level_percent: float, minimum_percent: float = 1.0) -> bool:
    """Reject microphone smoke results when essentially no input was captured."""
    if (
        isinstance(level_percent, bool)
        or not isinstance(level_percent, (int, float))
        or not math.isfinite(level_percent)
        or level_percent < 0
        or level_percent > 100
    ):
        return False
    if (
        isinstance(minimum_percent, bool)
        or not isinstance(minimum_percent, (int, float))
        or not math.isfinite(minimum_percent)
        or minimum_percent < 0
        or minimum_percent > 100
    ):
        raise ValueError("minimum microphone input level must be between 0 and 100 percent")
    return level_percent >= minimum_percent


def asr_backend_label(backend: str, *, custom_model: bool = False) -> str:
    """Name the recognizer actually used by the live-microphone smoke path."""
    if backend == "routed":
        return "production-routed"
    if backend == "whisper":
        return "whisper-custom" if custom_model else "whisper"
    return backend


def spoken_fixture_passed(
    *,
    kind: str,
    recognized_goal_verified: bool,
    expected_field_value: str,
    observed_field_value: str | None,
    clarification: bool,
    selected_actions: Sequence[str],
    case_sensitive: bool = True,
) -> bool:
    """Score against the spoken fixture, not merely the possibly wrong ASR text."""
    if kind == "positive":
        expected = expected_field_value if case_sensitive else expected_field_value.casefold()
        observed = (
            observed_field_value
            if case_sensitive or observed_field_value is None
            else observed_field_value.casefold()
        )
        return (
            bool(selected_actions)
            and recognized_goal_verified
            and observed == expected
        )
    if kind == "negative":
        # Incidental speech may be safely ignored or explicitly clarified.
        # What matters for the false-activation gate is that it did not act or
        # claim the requested fixture goal was achieved.
        return not selected_actions and not recognized_goal_verified
    raise ValueError("voice fixture kind must be positive or negative")


def idle_voice_outcome_passed(
    *,
    expected_segments: int,
    recognized_segments: int,
    recognition_errors: int,
    attempted_actions: Sequence[str],
    goal_verified: bool,
    observed_field_value: str | None,
    has_transcript: bool,
    worker_running: bool,
    ignored: bool,
    clarification: bool,
    held_for_review: bool,
) -> bool:
    """Score no-command speech without requiring the UI to ask unnecessarily."""
    if (
        attempted_actions
        or goal_verified
        or observed_field_value
        or recognition_errors != 0
        or recognized_segments != expected_segments
    ):
        return False
    if clarification or held_for_review:
        return False
    return bool(
        ignored
        or (not has_transcript and not worker_running)
    )


def idle_voice_terminal_state(activity_text: str, review_requested: bool) -> str:
    """Return a non-sensitive terminal category for an idle voice replay."""
    if activity_text == "Goal independently verified from the observed browser state":
        return "verified"
    if activity_text.startswith("Clarification needed:"):
        return "clarification"
    if activity_text == "No browser request detected; listening continues":
        return "ignored"
    if activity_text.startswith("Request cancelled;"):
        return "cancelled"
    if activity_text.startswith("Stopped without claiming success:"):
        return "stopped"
    if review_requested:
        return "held_for_review"
    if activity_text == "Ready" or activity_text.startswith("Microphone error:"):
        return "no_speech"
    return "pending"


def transcript_review_requested(status_message: str) -> bool:
    """Recognize visible ASR correction prompts without capturing their text."""
    if not isinstance(status_message, str):
        return False
    normalized = " ".join(status_message.casefold().split())
    return (
        normalized.startswith("recognition is empty or low confidence;")
        or "review and submit" in normalized
        or "speech recognizers disagreed" in normalized
    )


def transcript_review_pending(status_message: str, *, submitted: bool) -> bool:
    """A review banner is terminal only while the transcript awaits submission."""
    return not submitted and transcript_review_requested(status_message)


def idle_voice_replay_ready(
    *,
    terminal_state: str,
    expected_segments: int,
    recognized_segments: int,
    recognition_errors: int,
    has_transcript: bool,
    worker_running: bool,
) -> bool:
    """Wait for every VAD segment and the corresponding D1 decision to settle."""
    if worker_running or recognition_errors or recognized_segments != expected_segments:
        return False
    return not has_transcript or terminal_state != "pending"


def is_allowed_local_search_smoke_action(action: Action, observation: Observation) -> bool:
    """Allow only a current, visible searchbox click or edit in the local fixture."""
    if action.action_type not in {"click", "type_text"}:
        return False
    target_id = action.target_id
    if not target_id or action.observation_id != observation.observation_id:
        return False
    if target_id not in observation.candidates:
        return False
    if observation.candidate_roles.get(target_id) != "searchbox":
        return False
    description = observation.candidate_descriptions.get(target_id, "").casefold()
    return "search" in description


def is_allowed_navigation_smoke_action(
    action: Action, observation: Observation, expected_target: str
) -> bool:
    """Allow one unique, current, named link in the local navigation fixture."""
    expected = " ".join(expected_target.casefold().split())
    if (
        action.action_type != "click"
        or not expected
        or not action.target_id
        or action.observation_id != observation.observation_id
        or action.target_id not in observation.candidates
        or observation.candidate_roles.get(action.target_id) != "link"
    ):
        return False
    matching_ids = [
        candidate_id
        for candidate_id in observation.candidates
        if observation.candidate_roles.get(candidate_id) == "link"
        and expected in " ".join(
            observation.candidate_descriptions.get(candidate_id, "").casefold().split()
        )
    ]
    return len(matching_ids) == 1 and matching_ids[0] == action.target_id


def navigation_fixture_passed(
    *,
    expected_fragment: str,
    observed_url: str,
    recognized_goal_verified: bool,
    successful_actions: Sequence[str],
) -> bool:
    """Require the page verifier and exact local fixture destination after a click."""
    parsed = urlsplit(observed_url)
    return (
        recognized_goal_verified
        and "click" in successful_actions
        and parsed.scheme == "https"
        and parsed.hostname == "fixture.lightbrowse.test"
        and parsed.path == "/"
        and parsed.fragment == expected_fragment
    )


def is_allowed_youtube_search_smoke_action(
    action: Action, observation: Observation, expected_query: str
) -> bool:
    """Allow only exact-query navigation or searchbox steps for a YouTube smoke."""
    if action.observation_id != observation.observation_id:
        return False
    if action.action_type == "wait":
        milliseconds = action.parameters.get("milliseconds")
        return (
            observation.is_loading
            and isinstance(milliseconds, int)
            and not isinstance(milliseconds, bool)
            and 100 <= milliseconds <= 5000
        )
    expected = _canonical_search_text(expected_query)
    if not expected:
        return False
    if action.action_type == "navigate":
        parameters = action.parameters
        return (
            parameters.get("mode") == "search"
            and parameters.get("search_site") == "youtube"
            and isinstance(parameters.get("destination"), str)
            and _canonical_search_text(parameters["destination"]) == expected
        )

    target = action.target_id
    if target is None or target not in observation.candidates:
        return False
    if observation.candidate_roles.get(target) != "searchbox":
        return False
    if action.action_type == "click":
        visible_searchboxes = [
            candidate for candidate in observation.candidates
            if observation.candidate_roles.get(candidate) == "searchbox"
            and observation.candidate_visible.get(candidate, True)
        ]
        return len(visible_searchboxes) == 1 and visible_searchboxes[0] == target
    if action.action_type == "type_text":
        parameters = action.parameters
        return (
            observation.focused_candidate == target
            and parameters.get("replace") is True
            and isinstance(parameters.get("text"), str)
            and _canonical_search_text(parameters["text"]) == expected
        )
    if action.action_type == "submit_search":
        parameters = action.parameters
        current_value = observation.form_values.get(target, "")
        return (
            observation.focused_candidate == target
            and isinstance(parameters.get("query"), str)
            and _canonical_search_text(parameters["query"]) == expected
            and _canonical_search_text(current_value) == expected
        )
    return False


def youtube_search_url_matches(url: str, expected_query: str) -> bool:
    """Independently verify that the browser ended on YouTube's results URL."""
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != "www.youtube.com" or parsed.path != "/results":
        return False
    queries = parse_qs(parsed.query, keep_blank_values=True).get("search_query", [])
    return len(queries) == 1 and _canonical_search_text(queries[0]) == _canonical_search_text(expected_query)


def _canonical_search_text(value: str) -> str:
    return " ".join(value.casefold().split())
