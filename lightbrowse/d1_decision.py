"""Compatibility facade for the split D1 protocol, client, verification, and planner."""

from __future__ import annotations

# Static imports keep packaging tools aware of every implementation module.
from . import d1_client as _d1_client
from . import d1_planner as _d1_planner
from . import d1_protocol as _d1_protocol
from . import d1_verification as _d1_verification
from .d1_client import D1SystemOneClient, _read_d1_response_before_deadline, local_d1_opener
from .d1_planner import D1Planner, _action_group, _action_with_decision
from .d1_protocol import *  # noqa: F403
from .d1_verification import D1AudioFieldVerifier, D1GoalVerifier

# Preserve older internal imports during the module split.
__all__ = (
    "D1Choice", "D1SystemOneClient", "D1GoalVerifier", "D1AudioFieldVerifier", "D1Planner",
    "build_systemone_request", "parse_systemone_choice", "parse_systemone_noul",
    "MIN_MICROPHONE_INTENT_APPROVAL_PROBABILITY", "MIN_AUDIO_TRANSCRIPT_MATCH_PROBABILITY",
    "MIN_AUDIO_TRANSCRIPT_MATCH_MARGIN", "MIN_VISUAL_CLICK_CONFIRMATION_PROBABILITY",
    "_preflight_spoken_value_action", "_read_d1_response_before_deadline",
    "_bound_target_action_choices", "_scroll_only_link_followup", "_safe_model_url",
    "_action_group", "_action_with_decision", "local_d1_opener",
)


def __getattr__(name: str):
    for module in (_d1_protocol, _d1_client, _d1_verification, _d1_planner):
        if hasattr(module, name):
            return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(set(globals()) | set(__all__))
