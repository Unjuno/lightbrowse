"""Build explicit, observation-bound action choices for D1 Omni to select from."""

from __future__ import annotations

import re

from .agent_loop import Action, Observation
from .live_goal_verifier import (
    explicit_media_volume, explicit_search_query, explicit_search_site, explicit_url,
    matches_destination, needs_playback_sample, text_entry_postcondition,
)


_QUOTED_TEXT = re.compile(r"[\"'“”「」『』](.+?)[\"'“”「」『』]")
_TEXT_FIELD_KEYS = (
    "ENTER", "ESC", "TAB", "SHIFT+TAB", "SPACE", "BACKSPACE", "DELETE",
    "HOME", "END", "LEFT", "RIGHT", "CTRL+A", "CTRL+C", "CTRL+V",
    "CTRL+X", "CTRL+Z",
)
_VISUAL_GRID_SIZE = 3
_GRID_VERTICAL = ("top", "middle", "bottom")
_GRID_HORIZONTAL = ("left", "center", "right")


def _text_payloads(goal: str) -> list[tuple[str, str]]:
    """Offer exact user-provided text; prefer explicit quoted data over instructions."""
    matches = tuple(_QUOTED_TEXT.finditer(goal))
    if not matches:
        dictated = text_entry_postcondition(goal)
        if dictated:
            return [("dictated", dictated[0])]
    values: list[tuple[str, str]] = [] if matches else [("request", goal.strip())]
    for index, match in enumerate(matches):
        value = match.group(1).strip()
        if value and all(existing != value for _, existing in values):
            values.append((f"quoted-{index}", value))
    return values


def _stable_candidate_key(element_id: str) -> str:
    match = re.search(r":(e\d+)$", element_id)
    return match.group(1) if match else element_id


def offer_browser_actions(
    observation: Observation, goal: str
) -> dict[str, tuple[str, Action]]:
    """Enumerate possible ordinary browser actions; the model chooses the next one."""
    if not goal.strip():
        raise ValueError("goal must not be empty")
    offered: dict[str, tuple[str, Action]] = {}

    def add(choice_id: str, description: str, action_type: str, **kwargs) -> None:
        offered[choice_id] = (
            description,
            Action(action_type=action_type, observation_id=observation.observation_id, **kwargs),
        )

    search_query = explicit_search_query(goal) or goal.strip()
    search_site = explicit_search_site(goal)
    add(
        "navigate-search",
        f"Search {search_site or 'the web'} for {search_query}; use when the requested content is not already available on the current page, and do not search for a topic mentioned only in passing",
        "navigate",
        parameters={"destination": search_query, "mode": "search", "search_site": search_site},
    )
    destination = explicit_url(goal)
    at_destination = bool(destination and matches_destination(observation.url, destination))
    if destination and not at_destination:
        add(
            "navigate-url",
            f"Open the exact URL supplied by the user: {destination}",
            "navigate",
            parameters={"destination": destination, "mode": "url"},
        )
    if at_destination and needs_playback_sample(goal) and not observation.candidate_media_state:
        add(
            "wait-player",
            "Wait briefly for the requested page's player to appear, then observe again",
            "wait",
            parameters={"milliseconds": 1200},
        )
    if observation.can_go_back:
        add("browser-back", "Go back one page in browser history", "browser_back")
    if observation.can_go_forward:
        add("browser-forward", "Go forward one page in browser history", "browser_forward")
    add("reload", "Reload the current page", "reload")
    if observation.is_loading:
        add(
            "wait-load",
            "Wait briefly for the current page navigation to finish, then observe its result",
            "wait",
            parameters={"milliseconds": 1200},
        )
        add("stop-loading", "Stop the current page navigation", "stop_loading")
    if observation.can_scroll_down:
        add(
            "scroll-bottom",
            "Scroll directly to the bottom of the current page",
            "scroll",
            parameters={"direction": "bottom"},
        )
        add(
            "scroll-down",
            "Scroll the current page down by one viewport-sized step",
            "scroll",
            parameters={"direction": "down", "fraction": 0.8},
        )
    if observation.can_scroll_up:
        add(
            "scroll-top",
            "Scroll directly to the top of the current page",
            "scroll",
            parameters={"direction": "top"},
        )
        add(
            "scroll-up",
            "Scroll the current page up by one viewport-sized step",
            "scroll",
            parameters={"direction": "up", "fraction": 0.8},
        )
    focused_role = observation.candidate_roles.get(observation.focused_candidate or "")
    if focused_role in {"textbox", "searchbox", "textarea", "contenteditable", "combobox"}:
        for key in _TEXT_FIELD_KEYS:
            key_id = key.lower().replace("+", "-")
            add(
                f"key:{key_id}",
                "Select all text in the focused field (Ctrl+A / 文字をすべて選択)" if key == "CTRL+A"
                else f"Press {key} in the currently focused browser control",
                "press_key",
                parameters={"key": key},
            )

    if observation.screenshot is not None and observation.viewport_size is not None:
        width, height = observation.viewport_size
        for row in range(_VISUAL_GRID_SIZE):
            for column in range(_VISUAL_GRID_SIZE):
                x = int(width * (column + 0.5) / _VISUAL_GRID_SIZE)
                y = int(height * (row + 0.5) / _VISUAL_GRID_SIZE)
                vertical = _GRID_VERTICAL[row]
                horizontal = _GRID_HORIZONTAL[column]
                add(
                    f"screen:r{row}:c{column}",
                    f"Click the {vertical} {horizontal} cell of the 3x3 screenshot grid at ({x}, {y}); use when the visible target is not represented by a DOM element",
                    "click",
                    parameters={
                        "coordinate": {
                            "x": x,
                            "y": y,
                            "observation_id": observation.observation_id,
                        }
                    },
                )

    payloads = _text_payloads(goal)
    volume = explicit_media_volume(goal)
    for element_id in observation.candidates:
        candidate_key = _stable_candidate_key(element_id)
        description = observation.candidate_descriptions.get(element_id, element_id)
        role = observation.candidate_roles.get(element_id, "")
        add(
            f"click:{candidate_key}",
            f"Click the currently visible {description}",
            "click",
            target_id=element_id,
        )
        if role in {"textbox", "searchbox", "textarea", "contenteditable"}:
            for payload_id, payload in payloads:
                add(
                    f"type:{candidate_key}:{payload_id}",
                    f"Replace text in {description} with this exact user-provided text: {payload}",
                    "type_text",
                    target_id=element_id,
                    parameters={"text": payload, "replace": True},
                )
        if role == "combobox":
            for index, option in enumerate(observation.candidate_options.get(element_id, ())):
                add(
                    f"select:{candidate_key}:{index}",
                    f"Select the visible option {option!r} in {description}",
                    "select_option",
                    target_id=element_id,
                    parameters={"option": option},
                )
        if role in {"video", "audio"}:
            if volume is not None:
                add(
                    f"media:{candidate_key}:volume",
                    f"Set the volume of {description} to {volume} percent",
                    "media",
                    target_id=element_id,
                    parameters={"command": "set_volume", "volume": volume / 100},
                )
            for command in ("play", "pause", "seek_back_10", "seek_forward_10", "mute"):
                add(
                    f"media:{candidate_key}:{command}",
                    f"{command.replace('_', ' ')} the visible {role} element {description}",
                    "media",
                    target_id=element_id,
                    parameters={"command": command},
                )

    add(
        "ask-user",
        "Ask the user to clarify the goal or intended target",
        "ask_user",
        parameters={"question": "Please clarify what you want the browser to do."},
    )
    add(
        "finish",
        "Propose completion only if current page state visibly proves the user's goal is already complete; merely seeing the target is not proof",
        "finish",
    )
    return offered
