"""Post-decision checks and action finalization for the D1 browser planner."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any

from .agent_loop import Action, AgentStep, Observation
from .d1_protocol import D1Choice
from .d1_requests import _preflight_spoken_value_action, build_systemone_request
from .d1_transport import D1SystemOneClient
from .live_goal_verifier import (
    explicit_search_query,
    explicit_url,
    form_value_postconditions,
)

MIN_VISUAL_CLICK_CONFIRMATION_PROBABILITY = 0.65
_VISUAL_REFERENCE_RE = re.compile(
    r"見える|見えて|見て|これ|それ|あれ|ここ|そこ|左|右|上|下|中央|角|端|"
    r"黄色|黄|赤|青|緑|黒|白|紫|丸|四角|形|色|アイコン|っぽい|"
    r"\b(?:visible|this|that|there|here|left|right|top|bottom|center|corner|"
    r"yellow|red|blue|green|black|white|purple|circle|square|shape|color|icon|looks like)\b",
    re.IGNORECASE,
)


class D1ActionFinalizer:
    """Validate dictated values and visual references before returning a chosen action."""

    def __init__(
        self,
        *,
        goal: str,
        observation: Observation,
        offered: Mapping[str, tuple[str, Action]],
        calls: list[dict[str, Any]],
        history: tuple[AgentStep, ...],
        client: D1SystemOneClient,
        input_audio_wav: bytes | None,
        input_language: str | None,
        require_intent_approval: bool,
        intent_probability: float | None,
        verify_visual_clicks: bool,
        decide_with_trace: Callable[..., D1Choice],
        action_with_decision: Callable[[Action, D1Choice, Mapping[str, Any]], Action],
    ) -> None:
        self.goal = goal
        self.observation = observation
        self.offered = offered
        self.calls = calls
        self.history = history
        self._client = client
        self._input_audio_wav = input_audio_wav
        self._input_language = input_language
        self._require_intent_approval = require_intent_approval
        self.intent_probability = intent_probability
        self._verify_visual_clicks = verify_visual_clicks
        self.decide_with_trace = decide_with_trace
        self.action_with_decision = action_with_decision

    def preserve_intent_approval(self, action: Action) -> Action:
        if not self._require_intent_approval or self.intent_probability is None:
            return action

        return replace(
            action,
            parameters={
                **action.parameters,
                "intent_approval_probability": self.intent_probability,
            },
        )

    def finalize_selected_action(
        self,
        action: Action,
        selected_choice: D1Choice,
        trace: Mapping[str, Any],
        choice_description: str | None = None,
    ) -> Action:
        spoken_value_approved: str | None = None
        if (
            self._require_intent_approval
            and self._input_audio_wav is not None
            and (
                action.action_type == "type_text"
                or (
                    action.action_type == "navigate"
                    and isinstance(action.parameters.get("destination"), str)
                )
            )
        ):
            transcript_value_mismatch = False
            transcript_value_approved = False
            if action.action_type == "type_text":
                dictated_values = {
                    value for _target, value in form_value_postconditions(self.goal)
                }
                alternative_values = {
                    value
                    for alternative in self.observation.voice_text_alternatives
                    for _target, value in form_value_postconditions(alternative)
                }
                proposed_value = action.parameters.get("text")
                transcript_value_mismatch = bool(
                    (dictated_values or alternative_values)
                    and proposed_value not in dictated_values | alternative_values
                )
                transcript_value_approved = bool(
                    dictated_values and proposed_value in dictated_values
                )
            elif action.action_type == "navigate":
                destination = action.parameters.get("destination")
                mode = action.parameters.get("mode")
                if mode == "search":
                    dictated_query = explicit_search_query(self.goal)
                    transcript_value_approved = (
                        dictated_query is not None
                        and destination == dictated_query
                        and (not self.observation.voice_text_alternatives)
                    )
                    alternative_queries = {
                        explicit_search_query(alternative)
                        for alternative in self.observation.voice_text_alternatives[:2]
                    }
                    transcript_value_mismatch = bool(
                        dictated_query is not None
                        and destination != dictated_query
                        and (destination not in alternative_queries)
                    )
                else:
                    dictated_url = explicit_url(self.goal)
                    transcript_value_approved = (
                        dictated_url is not None and destination == dictated_url
                    )
                    transcript_value_mismatch = bool(
                        dictated_url is not None and destination != dictated_url
                    )
            if transcript_value_mismatch:
                ask_action = self.offered["ask-user"][1]
                trace = {
                    **trace,
                    "calls": self.calls,
                    "spoken_text_preflight": {"choice": "transcript_value_mismatch"},
                }
                return self.action_with_decision(
                    ask_action,
                    D1Choice(
                        "ask-user",
                        None,
                        0,
                        {"answers": {"next_action": {"choice": "ask-user"}}},
                    ),
                    trace,
                )
            if transcript_value_approved:
                if action.action_type == "type_text":
                    spoken_value_approved = action.parameters["text"]
                elif (
                    action.action_type == "navigate"
                    and action.parameters.get("mode") == "search"
                ):
                    spoken_value_approved = action.parameters["destination"]
            else:
                try:
                    matches, evidence = _preflight_spoken_value_action(
                        action,
                        self._client,
                        self._input_audio_wav,
                        self._input_language,
                        tuple(self.observation.voice_text_alternatives),
                    )
                except Exception:  # noqa: BLE001
                    matches, evidence = (False, {"choice": "verification_error"})
                self.calls.append({"type": "spoken_text_preflight", **evidence})
                if not matches:
                    recovery_attempts: list[dict[str, Any]] = []
                    rejected_choice_id = selected_choice.choice_id
                    if (
                        action.action_type == "navigate"
                        and action.parameters.get("mode") == "search"
                    ):
                        selected_site = action.parameters.get("search_site")
                        selected_query = action.parameters.get("destination")
                        for alternate_id, (
                            alternate_description,
                            alternate_action,
                        ) in self.offered.items():
                            if (
                                alternate_action.action_type != "navigate"
                                or alternate_action.parameters.get("mode") != "search"
                                or alternate_action.parameters.get("asr_alternative")
                                is not True
                                or (
                                    alternate_action.parameters.get("search_site")
                                    != selected_site
                                )
                                or (
                                    alternate_action.parameters.get("destination")
                                    == selected_query
                                )
                            ):
                                continue
                            try:
                                alternate_matches, alternate_evidence = (
                                    _preflight_spoken_value_action(
                                        alternate_action,
                                        self._client,
                                        self._input_audio_wav,
                                        self._input_language,
                                        tuple(self.observation.voice_text_alternatives),
                                    )
                                )
                            except Exception:  # noqa: BLE001
                                alternate_matches = False
                                alternate_evidence = {"choice": "verification_error"}
                            attempt = {"choice_id": alternate_id, **alternate_evidence}
                            recovery_attempts.append(attempt)
                            self.calls.append(
                                {
                                    "type": "spoken_text_preflight",
                                    "asr_alternative": True,
                                    **attempt,
                                }
                            )
                            if not alternate_matches:
                                continue
                            action = alternate_action
                            choice_description = alternate_description
                            selected_choice = D1Choice(
                                alternate_id,
                                alternate_evidence.get("match_probability"),
                                0,
                                {"answers": {"next_action": {"choice": alternate_id}}},
                            )
                            evidence = alternate_evidence
                            matches = True
                            trace = {
                                **trace,
                                "calls": self.calls,
                                "spoken_text_preflight": evidence,
                                "voice_alternative_recovery": {
                                    "result": "approved_alternative",
                                    "rejected_choice_id": rejected_choice_id,
                                    "selected_choice_id": alternate_id,
                                    "attempts": recovery_attempts,
                                },
                            }
                            break
                    if not matches:
                        ask_action = self.offered["ask-user"][1]
                        trace = {
                            **trace,
                            "calls": self.calls,
                            "spoken_text_preflight": evidence,
                            **(
                                {
                                    "voice_alternative_recovery": {
                                        "result": "no_approved_alternative",
                                        "attempts": recovery_attempts,
                                    }
                                }
                                if recovery_attempts
                                else {}
                            ),
                        }
                        return self.action_with_decision(
                            ask_action,
                            D1Choice(
                                "ask-user",
                                None,
                                0,
                                {"answers": {"next_action": {"choice": "ask-user"}}},
                            ),
                            trace,
                        )
                if action.action_type == "type_text":
                    spoken_value_approved = action.parameters["text"]
                elif (
                    action.action_type == "navigate"
                    and action.parameters.get("mode") == "search"
                ):
                    spoken_value_approved = action.parameters["destination"]
        if (
            self._verify_visual_clicks
            and action.action_type == "click"
            and (self.observation.screenshot is not None)
            and _VISUAL_REFERENCE_RE.search(self.goal)
        ):
            if "ask-user" not in self.offered:
                raise ValueError(
                    "visual click confirmation requires an ask-user action"
                )
            target_description = (
                self.observation.candidate_descriptions.get(action.target_id, "")
                if action.target_id is not None
                else choice_description or "screenshot coordinate"
            )
            bounds = self.observation.candidate_bounds.get(action.target_id or "")
            coordinate = action.parameters.get("coordinate")
            proposed_target = target_description or "screenshot coordinate"
            if bounds is not None:
                proposed_target += (
                    f" at viewport rectangle {tuple(round(value) for value in bounds)}"
                )
            if isinstance(coordinate, Mapping):
                proposed_target += f" at viewport coordinate ({coordinate.get('x')}, {coordinate.get('y')})"
            confirmation_options = {
                "execute-confirmed-click": f"The proposed click on {proposed_target} matches the target the user described in the screenshot.",
                "ask-user": "The proposed click does not match a target visible in the screenshot, or the target is unclear; ask the user without clicking.",
            }
            confirmation_request = build_systemone_request(
                self.goal,
                self.observation,
                confirmation_options,
                self.history,
                instructions="Review the proposed click before it is executed. Compare the original request with the current screenshot and DOM description. Choose execute-confirmed-click only when the exact proposed target clearly matches what the user referred to. If the target is absent, unrelated, or uncertain, choose ask-user. This decision does not execute a click.",
                decision_context=f"Proposed click target: {proposed_target}.",
            )
            confirmation = self.decide_with_trace(
                confirmation_request, confirmation_options, "visual-target-confirmation"
            )
            combined_trace = {
                **dict(trace),
                "visual_target_confirmation": dict(confirmation.raw_response),
                "calls": self.calls,
            }
            if (
                confirmation.choice_id == "ask-user"
                or confirmation.confidence is None
                or confirmation.confidence < MIN_VISUAL_CLICK_CONFIRMATION_PROBABILITY
            ):
                ask_action = self.offered["ask-user"][1]
                return self.preserve_intent_approval(
                    self.action_with_decision(ask_action, confirmation, combined_trace)
                )
            confirmed_action = self.action_with_decision(
                action, selected_choice, combined_trace
            )
            return self.preserve_intent_approval(
                replace(
                    confirmed_action,
                    parameters={
                        **confirmed_action.parameters,
                        "visual_target_confirmation_probability": confirmation.confidence,
                    },
                )
            )
        decided_action = self.preserve_intent_approval(
            self.action_with_decision(action, selected_choice, trace)
        )
        if spoken_value_approved is not None:
            decided_action = replace(
                decided_action,
                parameters={
                    **decided_action.parameters,
                    "spoken_value_preflight_approved": spoken_value_approved,
                },
            )
        return decided_action
