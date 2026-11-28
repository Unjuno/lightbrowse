"""Outcome checks for local synthetic voice-to-browser evaluation fixtures."""

from __future__ import annotations

from collections.abc import Sequence

from .agent_loop import Action, Observation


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
) -> bool:
    """Score against the spoken fixture, not merely the possibly wrong ASR text."""
    if kind == "positive":
        return recognized_goal_verified and observed_field_value == expected_field_value
    if kind == "negative":
        return clarification and not selected_actions
    raise ValueError("voice fixture kind must be positive or negative")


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
