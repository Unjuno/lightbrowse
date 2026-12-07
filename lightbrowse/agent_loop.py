"""Model-led browser action loop with independent goal verification."""

from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any, Callable, Iterable, Mapping, Protocol
from urllib.parse import parse_qs, parse_qsl, urlencode, urlsplit, urlunsplit


SUPPORTED_ACTIONS = frozenset(
    {
        "click",
        "type_text",
        "submit_search",
        "press_key",
        "scroll",
        "navigate",
        "browser_back",
        "browser_forward",
        "reload",
        "stop_loading",
        "media",
        "select_option",
        "wait",
        "ask_user",
        "ignore",
        "finish",
    }
)


class LoopStatus(str, Enum):
    COMPLETED = "completed"
    NEEDS_USER = "needs_user"
    IGNORED = "ignored"
    BUDGET_EXHAUSTED = "budget_exhausted"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class MediaSeek:
    observation_id: str
    origin: float
    position: float
    duration: float | None
    role: str


@dataclass(frozen=True)
class Observation:
    observation_id: str
    url: str
    candidates: tuple[str, ...] = ()
    title: str = ""
    screenshot: bytes | None = field(default=None, repr=False, compare=False)
    screenshot_mime: str = "image/png"
    dom_summary: str = ""
    viewport_size: tuple[int, int] | None = None
    candidate_descriptions: Mapping[str, str] = field(default_factory=dict)
    candidate_roles: Mapping[str, str] = field(default_factory=dict)
    candidate_search_same_origin: Mapping[str, bool] = field(default_factory=dict, repr=False, compare=False)
    candidate_bounds: Mapping[str, tuple[float, float, float, float]] = field(default_factory=dict)
    recovery_context: str | None = None
    candidate_options: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    candidate_media_state: Mapping[str, Mapping[str, Any]] = field(
        default_factory=dict, repr=False, compare=False
    )
    media_seek: MediaSeek | None = field(default=None, repr=False, compare=False)
    # Local-only page feedback for independent postcondition checks. This is
    # deliberately separate from the model-visible DOM summary.
    status_messages: tuple[str, ...] = field(default_factory=tuple, repr=False, compare=False)
    history_index: int | None = None
    previous_history_url: str | None = field(default=None, repr=False)
    next_history_url: str | None = field(default=None, repr=False)
    can_go_back: bool = False
    can_go_forward: bool = False
    can_scroll_up: bool = False
    can_scroll_down: bool = False
    scroll_y: float = 0.0
    scroll_height: float = 0.0
    focused_candidate: str | None = None
    focused_text_selected_all: bool = False
    is_loading: bool = False
    page_load_failed: bool = False
    successful_page_loads: int = 0
    load_attempt: int = 0
    stopped_load_attempt: int | None = None
    page_load_error: str | None = None
    original_history_url: str | None = None
    # Sensitive form values are excluded from repr and model requests, and the
    # browser only fills this when an explicit local postcondition asks for it.
    form_values: Mapping[str, str] = field(default_factory=dict, repr=False, compare=False)
    # Same-origin HTTP(S) link paths help distinguish same-label destinations.
    # Query strings and fragments are intentionally excluded because they may carry secrets.
    candidate_link_paths: Mapping[str, str] = field(default_factory=dict)
    # A narrowly scoped YouTube video identifier is kept in memory so a player
    # proven unsupported can be excluded from this task's later result choices.
    candidate_video_ids: Mapping[str, str] = field(default_factory=dict, repr=False, compare=False)
    unplayable_video_ids: frozenset[str] = field(default_factory=frozenset, repr=False, compare=False)
    candidate_visible: Mapping[str, bool] = field(default_factory=dict)
    # Voice-derived text is withheld from action generation until the planner
    # independently approves the utterance against its audio.
    input_origin: str | None = field(default=None, repr=False, compare=False)
    voice_text_approved: bool = field(default=False, repr=False, compare=False)
    voice_text_alternatives: tuple[str, ...] = field(default_factory=tuple, repr=False, compare=False)


@dataclass(frozen=True)
class Action:
    action_type: str
    observation_id: str
    target_id: str | None = None
    parameters: dict[str, Any] = field(default_factory=dict)
    raw_response: str | None = field(default=None, repr=False, compare=False)


@dataclass(frozen=True)
class ActionResult:
    success: bool
    state_changed: bool
    message: str = ""


@dataclass(frozen=True)
class GoalCheck:
    achieved: bool
    evidence: str = ""
    # False means this verifier has no declared, observable postcondition for
    # this request. Such a result must never be presented as a verified success.
    verifiable: bool = True
    requires_user: bool = False


@dataclass(frozen=True)
class AgentStep:
    action: Action
    observation_before: Observation
    result: ActionResult | None = None
    observation_after: Observation | None = None
    goal_check_after: GoalCheck | None = None
    validation_error: str | None = None


@dataclass(frozen=True)
class LoopResult:
    status: LoopStatus
    steps: tuple[AgentStep, ...]
    final_observation: Observation
    goal_check: GoalCheck
    reason: str = ""


def _goal_outcome(
    observation: Observation, check: GoalCheck, steps: list[AgentStep]
) -> LoopResult | None:
    if check.requires_user:
        return LoopResult(LoopStatus.NEEDS_USER, tuple(steps), observation, check, reason=check.evidence)
    if check.achieved:
        return LoopResult(LoopStatus.COMPLETED, tuple(steps), observation, check)
    return None


class Planner(Protocol):
    def decide(
        self, goal: str, observation: Observation, history: tuple[AgentStep, ...]
    ) -> Action: ...


def _validate_action(action: Action, observation: Observation) -> str | None:
    if action.action_type not in SUPPORTED_ACTIONS:
        return "unsupported_action"
    if action.observation_id != observation.observation_id:
        return "stale_observation"
    if action.action_type == "navigate" and action.parameters.get("mode") == "search":
        destination = action.parameters.get("destination")
        if not isinstance(destination, str) or not destination.strip():
            return "empty_search_query"
    if action.action_type == "click" and not action.target_id:
        coordinate = action.parameters.get("coordinate")
        if not isinstance(coordinate, dict):
            return "missing_target"
        if coordinate.get("observation_id") != observation.observation_id:
            return "stale_observation"
        if observation.viewport_size is None:
            return "coordinate_viewport_missing"
        x, y = coordinate.get("x"), coordinate.get("y")
        width, height = observation.viewport_size
        if (
            isinstance(x, bool)
            or isinstance(y, bool)
            or not isinstance(x, (int, float))
            or not isinstance(y, (int, float))
            or not (0 <= x < width and 0 <= y < height)
        ):
            return "coordinate_out_of_bounds"
    if action.action_type == "press_key":
        # Keep the model's keyboard surface identical to the choices produced
        # by browser_actions. Never let an arbitrary model string reach Qt.
        from .browser_actions import SUPPORTED_KEYS
        key = action.parameters.get("key")
        if not isinstance(key, str) or key.upper() not in SUPPORTED_KEYS:
            return "unsupported_key"
    if action.action_type in {"click", "type_text", "submit_search", "select_option"} and not (
        action.action_type == "click" and not action.target_id
    ):
        if not action.target_id:
            return "missing_target"
        if action.target_id not in observation.candidates:
            return "target_not_available"
    return None


def _stable_candidate_description(description: str) -> str:
    """Ignore dynamic search-result preview metadata when detecting repeated targets."""
    stable = description.split(" media_state=", 1)[0].strip()
    preview = re.search(r"(?i)(?:[.\s·•—-]+)link preview\b", stable)
    if preview:
        stable = stable[:preview.start()].rstrip(" .·•—-")
    return re.sub(r"\s+", " ", stable)


def _action_identity(action: Action, observation: Observation) -> tuple[str, str | None, str]:
    """Compare repeated actions across fresh observations without ephemeral IDs."""
    target = action.target_id
    if target is not None:
        description = observation.candidate_descriptions.get(target)
        if description:
            target = _stable_candidate_description(description)
    parameters = dict(action.parameters)
    # Confidence is diagnostic; a new score does not make the attempted action new.
    parameters.pop("decision_confidence", None)
    # Searching the same goal through the same browser search route is one
    # recovery action even if D1 paraphrases the query on each attempt. Otherwise
    # near-duplicate queries can bypass the no-progress guard indefinitely.
    if action.action_type == "navigate" and parameters.get("mode") == "search":
        parameters.pop("destination", None)
    coordinate = parameters.get("coordinate")
    if isinstance(coordinate, dict):
        parameters["coordinate"] = {
            key: value for key, value in coordinate.items() if key != "observation_id"
        }
    return action.action_type, target, json.dumps(parameters, sort_keys=True, default=str)


def _search_observation_signature(observation: Observation) -> tuple[str, str, tuple[str, ...]]:
    """Compare search-result content while ignoring query URLs and transient geometry."""
    try:
        parts = urlsplit(observation.url)
        page = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    except ValueError:
        page = observation.url
    _, _, controls = observation.dom_summary.partition("Visible actionable elements (")
    descriptions = tuple(
        line.split(" rect=", 1)[0]
        for line in controls.splitlines()[1:]
        if line.strip()
    )
    return page, observation.title, descriptions


def _loop_state_signature(observation: Observation) -> tuple[Any, ...]:
    """Identify a repeated visible page state while ignoring ephemeral IDs and query strings."""
    try:
        parts = urlsplit(observation.url)
        host = (parts.hostname or "").casefold()
        query = urlencode(
            [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if key.casefold() not in {"q", "query", "search_query"}]
        )
        page = urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))
    except ValueError:
        page = observation.url
    page_text = observation.dom_summary.partition("\nVisible actionable elements (")[0]
    # Search result pages often contain changing timestamps, live counts, or
    # rotating recommendation text. Those changes must not make a return to
    # the same result set look like a new state to the cycle/recovery guard.
    try:
        host = (urlsplit(observation.url).hostname or "").casefold()
        path = urlsplit(observation.url).path.rstrip("/").casefold()
    except ValueError:
        host, path = "", ""
    if (host == "www.youtube.com" and path == "/results") or (
        host in {"www.google.com", "html.duckduckgo.com"} and path == "/search"
    ):
        page_text = ""
    targets = tuple(sorted(
        (
            observation.candidate_roles.get(candidate_id, ""),
            _stable_candidate_description(observation.candidate_descriptions.get(candidate_id, "")),
        )
        for candidate_id in observation.candidates
    ))
    focused = _stable_candidate_description(
        observation.candidate_descriptions.get(observation.focused_candidate, "")
    )
    form_values = tuple(sorted((str(key), str(value)) for key, value in observation.form_values.items()))
    return (
        page,
        observation.title,
        page_text,
        targets,
        round(observation.scroll_y, 1),
        focused,
        observation.focused_text_selected_all,
        observation.is_loading,
        observation.page_load_failed,
        form_values,
    )


def _location_signature(observation: Observation) -> tuple[str, str, str, str]:
    """Return a stable document location independent of DOM churn and tracking."""
    try:
        parts = urlsplit(observation.url)
        host = (parts.hostname or "").casefold()
        port = parts.port
        netloc = host if port is None or port in {80, 443} else f"{host}:{port}"
        path = parts.path or "/"
        query = urlencode(
            sorted(
                (key, value)
                for key, value in parse_qsl(parts.query, keep_blank_values=True)
                if not key.casefold().startswith("utm_")
                and key.casefold() not in {"gclid", "fbclid", "si"}
            )
        )
        return parts.scheme.casefold(), netloc, path, query
    except ValueError:
        return "", observation.url, "", ""


def _unsupported_media_recovery_context(observation: Observation) -> str | None:
    if not any(state.get("playbackUnsupported") is True for state in observation.candidate_media_state.values()):
        return None
    return (
        "The selected video is explicitly reported as unsupported by this browser, and its player has not started. "
        "Do not retry this video or claim playback. Return to the prior search results, avoid the failed title, "
        "and choose a different matching video. If no playable match is available, ask the user."
    )


def _youtube_video_id_from_url(url: str) -> str | None:
    try:
        parts = urlsplit(url)
        values = parse_qs(parts.query).get("v", ())
    except (TypeError, ValueError):
        return None
    if (parts.scheme == "https" and parts.hostname == "www.youtube.com"
            and parts.path == "/watch" and len(values) == 1
            and re.fullmatch(r"[A-Za-z0-9_-]{6,64}", values[0])):
        return values[0]
    return None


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

        unplayable_video_ids: set[str] = set()
        pending_recovery_context: str | None = None

        def observe_with_media_history() -> tuple[Observation, str | None]:
            current = self._observe()
            media_context = _unsupported_media_recovery_context(current)
            if media_context:
                failed_video_id = _youtube_video_id_from_url(current.url)
                if failed_video_id:
                    unplayable_video_ids.add(failed_video_id)
                current = replace(current, recovery_context=media_context)
            if unplayable_video_ids:
                current = replace(current, unplayable_video_ids=frozenset(unplayable_video_ids))
            return current, media_context

        observation, initial_media_context = observe_with_media_history()
        if initial_media_context:
            pending_recovery_context = initial_media_context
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
                after, media_context = observe_with_media_history()
                if media_context:
                    pending_recovery_context = media_context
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
                after, media_context = observe_with_media_history()
                if media_context:
                    pending_recovery_context = media_context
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
            after, media_context = observe_with_media_history()
            if media_context:
                pending_recovery_context = media_context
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
                if pending_recovery_context:
                    revisit_context = pending_recovery_context + " " + revisit_context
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
            if (
                state_revisit_count > self._max_state_revisits
                or (
                    location_revisit_count > self._max_state_revisits + 1
                    and after.url != previous_observation.url
                )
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
