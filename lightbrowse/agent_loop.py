"""Model-led browser action loop with independent goal verification."""

from __future__ import annotations

import math
import time
from dataclasses import replace
from typing import Callable
from urllib.parse import urlsplit

from .agent_loop_types import (
    SUPPORTED_ACTIONS,
    Action,
    ActionResult,
    AgentStep,
    GoalCheck,
    LoopResult,
    LoopStatus,
    MediaSeek,
    Observation,
    Planner,
    _action_identity,
    _goal_outcome,
    _location_signature,
    _loop_state_signature,
    _search_observation_signature,
    _validate_action,
)


class AgentLoop:
    """Execute only fresh actions selected by the planner; never guess a replacement."""

    def __init__(
        self,
        observe: Callable[[], Observation],
        planner: Planner,
        execute: Callable[[Action, Observation], ActionResult],
        verify: Callable[[str, Observation], GoalCheck],
        *,
        max_actions: int = 12,
        max_duration_seconds: float = 300.0,
        max_state_revisits: int = 1,
        is_cancelled: Callable[[], bool] | None = None,
    ) -> None:
        if max_actions < 0:
            raise ValueError("max_actions must be non-negative")
        if not math.isfinite(max_duration_seconds) or max_duration_seconds <= 0:
            raise ValueError("max_duration_seconds must be a finite positive number")
        if max_state_revisits < 0:
            raise ValueError("max_state_revisits must be non-negative")
        self._observe = observe
        self._planner = planner
        self._execute = execute
        self._verify = verify
        self._max_actions = max_actions
        self._max_duration_seconds = max_duration_seconds
        self._max_state_revisits = max_state_revisits
        self._is_cancelled = is_cancelled or (lambda: False)

    @staticmethod
    def _cancelled_result(
        observation: Observation, goal_check: GoalCheck, steps: list[AgentStep]
    ) -> LoopResult:
        return LoopResult(
            LoopStatus.CANCELLED,
            tuple(steps),
            observation,
            goal_check,
            reason="request cancelled; no further browser actions will be started",
        )

    def run(self, goal: str) -> LoopResult:
        if not goal.strip():
            raise ValueError("goal must not be empty")
        task_deadline = time.monotonic() + self._max_duration_seconds

        verifier_owner = getattr(self._verify, "__self__", None)
        begin_goal = getattr(verifier_owner, "begin_goal", None)
        if callable(begin_goal):
            begin_goal(goal)

        observation = self._observe()
        goal_check = self._verify(goal, observation)
        if self._is_cancelled():
            return self._cancelled_result(observation, goal_check, [])
        steps: list[AgentStep] = []
        visited_states = {_loop_state_signature(observation): {"first_step": 0, "visits": 1}}
        visited_locations = {_location_signature(observation): {"first_step": 0, "visits": 1}}
        if outcome := _goal_outcome(observation, goal_check, steps):
            return outcome
        if time.monotonic() >= task_deadline:
            return LoopResult(
                LoopStatus.BUDGET_EXHAUSTED,
                tuple(steps),
                observation,
                goal_check,
                reason="task time budget exhausted before the first D1 decision",
            )
        action_count = 0
        decision_count = 0
        no_progress = 0
        unchanged_finish_count = 0
        repeated_action_key: tuple[str, str | None, str] | None = None
        pending_recovery_context: str | None = None
        # Invalid/stale decisions and unverified `finish` responses also consume this
        # limit, preventing a broken model from creating an unbounded retry loop.
        max_decisions = max(1, self._max_actions * 3)

        while action_count < self._max_actions and decision_count < max_decisions:
            if self._is_cancelled():
                return self._cancelled_result(observation, goal_check, steps)
            if time.monotonic() >= task_deadline:
                return LoopResult(
                    LoopStatus.BUDGET_EXHAUSTED,
                    tuple(steps),
                    observation,
                    goal_check,
                    reason="task time budget exhausted before the next D1 decision",
                )
            action = self._planner.decide(goal, observation, tuple(steps))
            decision_count += 1
            if self._is_cancelled():
                return self._cancelled_result(observation, goal_check, steps)
            if time.monotonic() >= task_deadline:
                return LoopResult(
                    LoopStatus.BUDGET_EXHAUSTED,
                    tuple(steps),
                    observation,
                    goal_check,
                    reason="D1 decision exceeded the task time budget; the late action was discarded",
                )

            if action.action_type == "ask_user":
                steps.append(AgentStep(action, observation))
                return LoopResult(
                    LoopStatus.NEEDS_USER,
                    tuple(steps),
                    observation,
                    goal_check,
                    reason=str(action.parameters.get("question", "clarification requested")),
                )

            if action.action_type == "ignore":
                steps.append(AgentStep(action, observation))
                return LoopResult(
                    LoopStatus.IGNORED,
                    tuple(steps),
                    observation,
                    goal_check,
                    reason="D1 classified the utterance as unrelated to browser control",
                )

            if action.action_type == "finish":
                after = self._observe()
                unchanged_page = (
                    after.url == observation.url
                    and after.title == observation.title
                    and after.dom_summary == observation.dom_summary
                    and after.form_values == observation.form_values
                )
                unchanged_finish_count = unchanged_finish_count + 1 if unchanged_page else 0
                checked = self._verify(goal, after)
                steps.append(
                    AgentStep(
                        action=action,
                        observation_before=observation,
                        observation_after=after,
                        goal_check_after=checked,
                    )
                )
                observation, goal_check = after, checked
                if self._is_cancelled():
                    return self._cancelled_result(observation, goal_check, steps)
                if outcome := _goal_outcome(after, checked, steps):
                    return outcome
                if not checked.verifiable:
                    return LoopResult(
                        LoopStatus.NEEDS_USER,
                        tuple(steps),
                        after,
                        checked,
                        reason=(
                            "the request has no independent, machine-checkable success condition; "
                            "review the visible page and confirm or refine the request"
                        ),
                    )
                if unchanged_finish_count >= 2:
                    return LoopResult(
                        LoopStatus.NEEDS_USER,
                        tuple(steps),
                        after,
                        checked,
                        reason="repeated completion proposals could not be verified; please clarify the request",
                    )
                continue

            unchanged_finish_count = 0
            validation_error = _validate_action(action, observation)
            if validation_error:
                # Refresh state and send the new observation to the planner. No
                # deterministic target substitution is performed here.
                after = self._observe()
                checked = self._verify(goal, after)
                steps.append(
                    AgentStep(
                        action=action,
                        observation_before=observation,
                        observation_after=after,
                        goal_check_after=checked,
                        validation_error=validation_error,
                    )
                )
                observation, goal_check = after, checked
                if self._is_cancelled():
                    return self._cancelled_result(observation, goal_check, steps)
                if outcome := _goal_outcome(after, checked, steps):
                    return outcome
                continue

            result = self._execute(action, observation)
            action_count += 1
            after = self._observe()
            if fault_injection := getattr(self._execute, "recovery_context_for_result", None):
                injected_context = fault_injection(result, observation, after)
                if injected_context:
                    after = replace(after, recovery_context=injected_context)
                    pending_recovery_context = injected_context
            checked = self._verify(goal, after)
            state_signature = _loop_state_signature(after)
            location_signature = _location_signature(after)
            state_record = visited_states.get(state_signature)
            location_record = visited_locations.get(location_signature)
            state_revisit_count = 0
            location_revisit_count = 0
            if location_record is None:
                visited_locations[location_signature] = {"first_step": len(steps) + 1, "visits": 1}
            else:
                location_record["visits"] += 1
                location_revisit_count = location_record["visits"] - 1
            observation_wait = action.action_type == "wait"
            if state_record is None:
                visited_states[state_signature] = {"first_step": len(steps) + 1, "visits": 1}
            else:
                state_record["visits"] += 1
                state_revisit_count = state_record["visits"] - 1
                revisit_context = (
                        "This visible page state was already observed earlier in the current task, "
                        f"before action {state_record['first_step'] + 1}; the latest action returned to the same state "
                        f"({state_revisit_count} revisit(s)). "
                        "Review the recent actions and choose a genuinely different useful route or target, "
                        "or ask the user. Do not repeat a navigation/click cycle."
                    )
                if observation_wait:
                    # Waiting deliberately observes the same page again; it is
                    # bounded by the task action/time budgets and must not be
                    # treated as a repeated navigation cycle.
                    revisit_context = ""
                if pending_recovery_context:
                    revisit_context = " ".join(filter(None, (pending_recovery_context, revisit_context)))
                if revisit_context:
                    after = replace(after, recovery_context=revisit_context)
            if state_record is None and location_revisit_count == 1:
                location_context = (
                    "This document URL was already visited earlier in the current task, "
                    f"before action {location_record['first_step'] + 1}; the latest action returned to it "
                    f"({location_revisit_count} revisit(s)). Page content may be dynamic, so assess the fresh controls, "
                    "but do not repeat the same navigation/click cycle. Choose a different useful next action or ask the user."
                )
                if pending_recovery_context:
                    location_context = pending_recovery_context + " " + location_context
                after = replace(after, recovery_context=location_context)
            if state_record is None and pending_recovery_context:
                after = replace(after, recovery_context=pending_recovery_context)
            if pending_recovery_context and after.recovery_context:
                pending_recovery_context = None
            previous_observation = observation
            steps.append(
                AgentStep(
                    action=action,
                    observation_before=observation,
                    result=result,
                    observation_after=after,
                    goal_check_after=checked,
                )
            )
            observation, goal_check = after, checked
            if self._is_cancelled():
                return self._cancelled_result(observation, goal_check, steps)
            if outcome := _goal_outcome(after, checked, steps):
                return outcome
            if time.monotonic() >= task_deadline:
                return LoopResult(
                    LoopStatus.BUDGET_EXHAUSTED,
                    tuple(steps),
                    observation,
                    goal_check,
                    reason="task time budget exhausted after the latest action; no further D1 decision was started",
                )
            # A model may confidently repeat a failed navigation or click. The
            # loop must not turn that into repeated network side effects. Stop
            # after two consecutive actions with no observable progress and
            # surface the failure to the user for correction.
            action_key = _action_identity(action, previous_observation)
            progressed = (
                result.state_changed
                and (
                    (after.url, after.title, after.dom_summary)
                    != (previous_observation.url, previous_observation.title, previous_observation.dom_summary)
                    or (
                        action.action_type == "type_text"
                        and tuple(after.form_values.values())
                        != tuple(previous_observation.form_values.values())
                    )
                    or (
                        action.action_type == "scroll"
                        and abs(after.scroll_y - previous_observation.scroll_y) > 0.5
                    )
                )
            )
            if action.action_type == "navigate" and action.parameters.get("mode") == "search":
                # A changing q= URL alone is not task progress. Count a search
                # retry as progress only if the rendered result page actually
                # changes; otherwise paraphrased retries could run indefinitely.
                progressed = _search_observation_signature(after) != _search_observation_signature(previous_observation)
                search_host = (urlsplit(after.url).hostname or "").casefold()
                visible_links = sum(role == "link" for role in after.candidate_roles.values())
                visible_media = any(role in {"video", "audio"} for role in after.candidate_roles.values())
                if (
                    search_host in {"html.duckduckgo.com", "www.google.com", "www.youtube.com", "en.wikipedia.org", "ja.wikipedia.org"}
                    and visible_links <= 1
                    and not visible_media
                ):
                    # A nearly empty search page has not exposed a useful result
                    # to act on. Give the model one recovery decision, but do
                    # not let query paraphrases masquerade as task progress.
                    progressed = False
            if action.action_type == "media" and not result.success and after.url != previous_observation.url:
                # A page transition can replace the player during inference.
                # A new document location warrants re-observation within the same action budget.
                progressed = True
            if progressed:
                no_progress = 0
                repeated_action_key = None
            elif action_key == repeated_action_key:
                no_progress += 1
            else:
                repeated_action_key = action_key
                no_progress = 1
            if not progressed and no_progress == 1:
                previous_feedback = after.recovery_context
                retry_feedback = (
                    f"The previous {action.action_type} action did not change the observed page or satisfy the goal. "
                    "This is a fresh observation. Preserve the original goal and reassess the current DOM and screenshot. "
                    "A single retry is allowed only when the current observation still offers the same valid target "
                    "and suggests that it may succeed; do not repeat an action without a new observation. "
                    "Otherwise choose a different useful target or route, wait if the page is still loading, "
                    "or ask the user if no useful option is available."
                )
                if action.action_type == "wait" and any(
                    state.get("readyState") == 0
                    and state.get("networkState") == 0
                    and state.get("errorCode") is None
                    for state in after.candidate_media_state.values()
                ):
                    retry_feedback = (
                        "The previous wait left the visible media element without a source "
                        "(ready_state=0, network_state=0), and the page did not change. "
                        "Do not repeat the same wait unless a fresh observation shows media loading. "
                        "Choose another relevant result or search route, or ask the user if no useful alternative is available."
                    )
                if (
                    action.action_type == "click"
                    and action.target_id is not None
                    and previous_observation.candidate_roles.get(action.target_id) == "link"
                ):
                    retry_feedback += (
                        " The previous click targeted a link but did not navigate or change the observed page. "
                        "Prefer another visible link that better matches the requested destination, or wait, use browser history, "
                        "or search again when those actions advance the goal. Do not click an unrelated button or control "
                        "as a substitute for the requested page."
                    )
                if (
                    action.action_type == "type_text"
                    and not result.success
                    and "no longer available" in (result.message or "").casefold()
                ):
                    retry_feedback += (
                        " The previous text target disappeared before execution. Inspect this new observation for a replacement "
                        "editable control that clearly represents the same requested field or editor. If one is present, select "
                        "that fresh control and preserve the dictated text exactly; ask the user only when no matching editable "
                        "control is available."
                    )
                after = replace(
                    after,
                    recovery_context=" ".join(filter(None, (previous_feedback, retry_feedback))),
                )
                observation = after
            if no_progress >= 2:
                return LoopResult(
                    LoopStatus.NEEDS_USER,
                    tuple(steps),
                    after,
                    checked,
                    reason="repeated actions made no observable progress; please clarify or correct the request",
                )
            if not observation_wait and (
                state_revisit_count > self._max_state_revisits
                or location_revisit_count > self._max_state_revisits + 1
            ):
                return LoopResult(
                    LoopStatus.NEEDS_USER,
                    tuple(steps),
                    after,
                    checked,
                    reason=(
                        "the same visible page state or document location kept recurring after D1 received recovery context; "
                        "please refine the goal or choose another route"
                    ),
                )

        return LoopResult(
            LoopStatus.BUDGET_EXHAUSTED,
            tuple(steps),
            observation,
            goal_check,
            reason=(
                "task time budget exhausted"
                if time.monotonic() >= task_deadline
                else "action budget exhausted"
                if action_count >= self._max_actions
                else "decision retry budget exhausted"
            ),
        )
