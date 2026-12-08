"""Deterministic verification for tasks with explicit observable postconditions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .agent_loop_types import GoalCheck, Observation


def _control_description_key(description: str) -> str:
    """Normalize presentation-role words while retaining the exact field label."""
    return " ".join(
        word for word in description.casefold().split()
        if word not in {"textbox", "textarea", "combobox", "input", "select", "field", "box", "欄", "ボックス", "フィールド"}
    )


@dataclass(frozen=True)
class GoalCondition:
    """A declared observable fact; this verifier never infers user intent."""

    field: Literal["url", "title", "page_text", "form_value", "media_state", "scroll_position"]
    contains: str | None = None
    target_id: str | None = None
    target_description: str | None = None
    media_property: Literal["muted", "paused", "clockAdvanced"] | None = None
    equals: str | bool | None = None

    def __post_init__(self) -> None:
        if self.field not in {"url", "title", "page_text", "form_value", "media_state", "scroll_position"}:
            raise ValueError(f"unsupported goal condition field: {self.field!r}")
        if self.field in {"form_value", "media_state"} and not (self.target_id or self.target_description):
            raise ValueError(f"{self.field} condition requires a candidate id or stable description")
        if self.field == "media_state":
            if self.media_property not in {"muted", "paused", "clockAdvanced"}:
                raise ValueError("media_state condition requires a supported media_property")
            if type(self.equals) is not bool or self.contains is not None:
                raise ValueError("media_state condition requires a boolean equals value")
        elif self.field == "scroll_position":
            if self.media_property is not None or self.contains is not None or self.equals not in {"top", "bottom"}:
                raise ValueError("scroll_position condition requires equals 'top' or 'bottom'")
        elif self.media_property is not None:
            raise ValueError("media_property is supported only for media_state conditions")
        elif self.equals is not None and not isinstance(self.equals, str):
            raise ValueError("non-media goal conditions require a string equals value")
        if self.contains is not None and not self.contains.strip():
            raise ValueError("goal condition contains value must not be empty")
        if isinstance(self.equals, str) and not self.equals:
            raise ValueError("goal condition equals value must not be empty")
        if self.contains is None and self.equals is None:
            raise ValueError("goal condition requires contains or equals")


@dataclass(frozen=True)
class GoalContract:
    """Observable success criteria declared by a benchmark task or caller."""

    conditions: tuple[GoalCondition, ...]
    mode: Literal["all", "any"] = "all"

    def __post_init__(self) -> None:
        if not self.conditions:
            raise ValueError("goal contract must contain at least one condition")
        if self.mode not in {"all", "any"}:
            raise ValueError("goal contract mode must be 'all' or 'any'")


class ContractGoalVerifier:
    """Check only explicit page evidence, independent of D1 and the action planner."""

    def __init__(self, contract: GoalContract) -> None:
        self.contract = contract

    def check(self, _goal: str, observation: Observation) -> GoalCheck:
        values = {
            "url": observation.url,
            "title": observation.title,
            "page_text": observation.dom_summary,
        }
        results = []
        for condition in self.contract.conditions:
            if condition.field == "form_value":
                actual = observation.form_values.get(condition.target_id or "")
                if actual is None and condition.target_description:
                    matching_ids = [
                        candidate_id
                        for candidate_id, description in observation.candidate_descriptions.items()
                        if _control_description_key(description)
                        == _control_description_key(condition.target_description)
                    ]
                    if len(matching_ids) == 1:
                        actual = observation.form_values.get(matching_ids[0])
                matched = actual is not None and (
                    actual == condition.equals if condition.equals is not None
                    else condition.contains.casefold() in actual.casefold()
                )
            elif condition.field == "media_state":
                candidate_id = condition.target_id
                if candidate_id not in observation.candidate_media_state and condition.target_description:
                    matching_ids = [
                        item_id
                        for item_id, description in observation.candidate_descriptions.items()
                        if condition.target_description.casefold()
                        in description.split(" media_state=", 1)[0].casefold()
                        and item_id in observation.candidate_media_state
                    ]
                    candidate_id = matching_ids[0] if len(matching_ids) == 1 else None
                actual = (
                    observation.candidate_media_state.get(candidate_id or "", {}).get(
                        condition.media_property or ""
                    )
                )
                matched = type(actual) is bool and actual is condition.equals
            elif condition.field == "scroll_position":
                height = observation.viewport_size[1] if observation.viewport_size else 0
                if condition.equals == "top":
                    matched = observation.scroll_y <= 1
                else:
                    matched = (
                        height > 0
                        and observation.scroll_height >= height
                        and observation.scroll_y + height >= observation.scroll_height - 2
                    )
            else:
                actual = values[condition.field]
                matched = (
                    actual == condition.equals if condition.equals is not None
                    else condition.contains.casefold() in actual.casefold()
                )
            results.append((condition, matched))
        achieved = (
            all(matched for _, matched in results)
            if self.contract.mode == "all"
            else any(matched for _, matched in results)
        )
        evidence = "; ".join(
            f"{condition.field} {condition.target_id or ''} meets "
            f"{('equals ' + repr(condition.equals)) if condition.equals is not None else ('contains ' + repr(condition.contains))}: {matched}"
            for condition, matched in results
        )
        return GoalCheck(achieved=achieved, evidence=f"declared contract ({self.contract.mode}): {evidence}")
