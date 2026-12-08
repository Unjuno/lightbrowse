"""Compare a proposed typed value with explicit values in recognized text."""

from __future__ import annotations

from dataclasses import dataclass

from .agent_loop_types import Action, Observation
from .live_goal_verifier import explicit_search_query, explicit_url, form_value_postconditions


@dataclass(frozen=True)
class TranscriptValueStatus:
    """Whether a proposed value conflicts with or exactly matches the transcript."""

    mismatch: bool
    approved: bool


def compare_transcript_value(
    goal: str,
    observation: Observation,
    action: Action,
) -> TranscriptValueStatus:
    """Check exact form/search/URL text without inferring a new value."""

    mismatch = False
    approved = False
    if action.action_type == "type_text":
        dictated_values = {
            value for _target, value in form_value_postconditions(goal)
        }
        alternative_values = {
            value
            for alternative in observation.voice_text_alternatives
            for _target, value in form_value_postconditions(alternative)
        }
        proposed_value = action.parameters.get("text")
        mismatch = bool(
            (dictated_values or alternative_values)
            and proposed_value not in dictated_values | alternative_values
        )
        approved = bool(dictated_values and proposed_value in dictated_values)
    elif action.action_type == "navigate":
        destination = action.parameters.get("destination")
        if action.parameters.get("mode") == "search":
            dictated_query = explicit_search_query(goal)
            approved = (
                dictated_query is not None
                and destination == dictated_query
                and not observation.voice_text_alternatives
            )
            alternative_queries = {
                explicit_search_query(alternative)
                for alternative in observation.voice_text_alternatives[:2]
            }
            mismatch = bool(
                dictated_query is not None
                and destination != dictated_query
                and destination not in alternative_queries
            )
        else:
            dictated_url = explicit_url(goal)
            approved = dictated_url is not None and destination == dictated_url
            mismatch = bool(
                dictated_url is not None and destination != dictated_url
            )
    return TranscriptValueStatus(mismatch=mismatch, approved=approved)
