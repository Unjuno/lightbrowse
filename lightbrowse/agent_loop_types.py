"""Typed contracts and pure state-policy helpers for the browser action loop."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Protocol
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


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

# Keep the accepted keyboard surface with the action contracts. Action offer
# generation and Qt execution both consume this same allowlist.
TEXT_FIELD_KEYS = (
    "ENTER", "ESC", "TAB", "SHIFT+TAB", "SPACE", "BACKSPACE", "DELETE",
    "HOME", "END", "LEFT", "RIGHT", "CTRL+A", "CTRL+C", "CTRL+V",
    "CTRL+X", "CTRL+Z",
)
SUPPORTED_KEYS = frozenset(TEXT_FIELD_KEYS)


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
    candidate_visible: Mapping[str, bool] = field(default_factory=dict)
    # A target can be geometrically visible but covered by a dialog or overlay.
    candidate_occluded: Mapping[str, bool] = field(default_factory=dict)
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
        # Never let an arbitrary model string reach Qt.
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
