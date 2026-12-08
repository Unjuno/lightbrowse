"""Post-decision checks and action finalization for the D1 browser planner."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any

from .agent_loop_types import Action, AgentStep, Observation
from .d1_protocol import D1Choice
from .d1_requests import _preflight_spoken_value_action
from .d1_transport import D1SystemOneClient
from .d1_transcript_values import compare_transcript_value
from .d1_visual_confirmation import confirm_visual_click, needs_visual_click_confirmation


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
            transcript_value = compare_transcript_value(
                self.goal, self.observation, action
            )
            if transcript_value.mismatch and not (
                action.action_type == "type_text"
                or (
                    action.action_type == "navigate"
                    and action.parameters.get("mode") == "search"
                )
            ):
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
            if transcript_value.approved:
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
                                or not (
                                    alternate_action.parameters.get("asr_alternative") is True
                                    or alternate_action.parameters.get("spoken_value_alternative") is True
                                )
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
        if needs_visual_click_confirmation(
            goal=self.goal,
            observation=self.observation,
            action=action,
            enabled=self._verify_visual_clicks,
        ):
            confirmed_action, confidence = confirm_visual_click(
                goal=self.goal,
                observation=self.observation,
                action=action,
                selected_choice=selected_choice,
                trace=trace,
                choice_description=choice_description,
                offered=self.offered,
                history=self.history,
                calls=self.calls,
                decide_with_trace=self.decide_with_trace,
                action_with_decision=self.action_with_decision,
            )
            if confidence is None:
                return self.preserve_intent_approval(confirmed_action)
            return self.preserve_intent_approval(
                replace(
                    confirmed_action,
                    parameters={
                        **confirmed_action.parameters,
                        "visual_target_confirmation_probability": confidence,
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
