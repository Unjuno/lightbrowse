"""Confirm screenshot-referenced clicks before they reach the browser adapter."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import Any

from .agent_loop_types import Action, AgentStep, Observation
from .d1_protocol import D1Choice
from .d1_requests import build_systemone_request

MIN_VISUAL_CLICK_CONFIRMATION_PROBABILITY = 0.65
_VISUAL_REFERENCE_RE = re.compile(
    r"見える|見えて|見て|これ|それ|あれ|ここ|そこ|左|右|上|下|中央|角|端|"
    r"黄色|黄|赤|青|緑|黒|白|紫|丸|四角|形|色|アイコン|っぽい|"
    r"\b(?:visible|this|that|there|here|left|right|top|bottom|center|corner|"
    r"yellow|red|blue|green|black|white|purple|circle|square|shape|color|icon|looks like)\b",
    re.IGNORECASE,
)


def confirm_visual_click(
    *,
    goal: str,
    observation: Observation,
    action: Action,
    selected_choice: D1Choice,
    trace: Mapping[str, Any],
    choice_description: str | None,
    offered: Mapping[str, tuple[str, Action]],
    history: tuple[AgentStep, ...],
    calls: list[dict[str, Any]],
    decide_with_trace: Callable[..., D1Choice],
    action_with_decision: Callable[[Action, D1Choice, Mapping[str, Any]], Action],
) -> tuple[Action, float | None]:
    """Ask D1 whether a proposed click matches the user's visual reference.

    The returned confidence is ``None`` when the click was rejected or unclear.
    This function never dispatches the action; it only returns the selected action
    with the confirmation evidence attached.
    """
    if "ask-user" not in offered:
        raise ValueError("visual click confirmation requires an ask-user action")

    target_description = (
        observation.candidate_descriptions.get(action.target_id, "")
        if action.target_id is not None
        else choice_description or "screenshot coordinate"
    )
    bounds = observation.candidate_bounds.get(action.target_id or "")
    coordinate = action.parameters.get("coordinate")
    proposed_target = target_description or "screenshot coordinate"
    if bounds is not None:
        proposed_target += (
            f" at viewport rectangle {tuple(round(value) for value in bounds)}"
        )
    if isinstance(coordinate, Mapping):
        proposed_target += (
            f" at viewport coordinate ({coordinate.get('x')}, {coordinate.get('y')})"
        )
    confirmation_options = {
        "execute-confirmed-click": (
            f"The proposed click on {proposed_target} matches the target the user described in the screenshot."
        ),
        "ask-user": (
            "The proposed click does not match a target visible in the screenshot, "
            "or the target is unclear; ask the user without clicking."
        ),
    }
    confirmation_request = build_systemone_request(
        goal,
        observation,
        confirmation_options,
        history,
        instructions=(
            "Review the proposed click before it is executed. Compare the original "
            "request with the current screenshot and DOM description. Choose "
            "execute-confirmed-click only when the exact proposed target clearly "
            "matches what the user referred to. If the target is absent, unrelated, "
            "or uncertain, choose ask-user. This decision does not execute a click."
        ),
        decision_context=f"Proposed click target: {proposed_target}.",
    )
    confirmation = decide_with_trace(
        confirmation_request, confirmation_options, "visual-target-confirmation"
    )
    combined_trace = {
        **dict(trace),
        "visual_target_confirmation": dict(confirmation.raw_response),
        "calls": calls,
    }
    if (
        confirmation.choice_id == "ask-user"
        or confirmation.confidence is None
        or confirmation.confidence < MIN_VISUAL_CLICK_CONFIRMATION_PROBABILITY
    ):
        ask_action = offered["ask-user"][1]
        return action_with_decision(ask_action, confirmation, combined_trace), None

    confirmed_action = action_with_decision(action, selected_choice, combined_trace)
    return confirmed_action, confirmation.confidence


def needs_visual_click_confirmation(
    *, goal: str, observation: Observation, action: Action, enabled: bool
) -> bool:
    """Return whether this action is a screenshot-referenced click needing review."""
    return bool(
        enabled
        and action.action_type == "click"
        and observation.screenshot is not None
        and _VISUAL_REFERENCE_RE.search(goal)
    )
