"""Outcome checks for local synthetic voice-to-browser evaluation fixtures."""

from __future__ import annotations

from collections.abc import Sequence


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
