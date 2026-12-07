"""Build explicit, observation-bound action choices for D1 Omni to select from."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from .agent_loop import Action, Observation
from .live_goal_verifier import (
    explicit_media_volume, explicit_search_query, explicit_search_site, explicit_scroll_direction, explicit_url,
    matches_destination, named_open_target, needs_playback_sample, SEARCH_RESULT_HOSTS, text_entry_postcondition,
)


_QUOTED_TEXT = re.compile(r"[\"'“”「」『』](.+?)[\"'“”「」『』]")
_COMMAND_LIKE_REQUEST = re.compile(
    r"^(?:please\s+)?(?:search|look\s+up|open|visit|go\s+to|navigate\s+to|"
    r"click|select|scroll|type|enter|fill|write|play|pause|resume|mute|unmute)\b|"
    r"(?:検索|開いて|移動して|クリックして|押して|選択して|スクロールして|入力して|"
    r"記入して|再生して|一時停止して|止めて|戻して|進めて|音量を)",
    re.IGNORECASE,
)
_COMMAND_PREFIX = re.compile(
    r"^\s*(?:please\s+)?(?:search|look\s+up|open|visit|go\s+to|navigate\s+to|"
    r"click|select|scroll|type|enter|fill|write|play|pause|resume|mute|unmute)\b|"
    r"^\s*(?:検索して|検索する|検索し|調べて|調べる|開いて|移動して|クリックして|押して|"
    r"選択して|スクロールして|入力して|記入して|再生して|一時停止して|止めて|戻して|進めて)",
    re.IGNORECASE,
)
_TEXT_FIELD_KEYS = (
    "ENTER", "ESC", "TAB", "SHIFT+TAB", "SPACE", "BACKSPACE", "DELETE",
    "HOME", "END", "LEFT", "RIGHT", "CTRL+A", "CTRL+C", "CTRL+V",
    "CTRL+X", "CTRL+Z",
)
SUPPORTED_KEYS = frozenset(_TEXT_FIELD_KEYS)
_VISUAL_GRID_SIZE = 3
_GRID_VERTICAL = ("top", "middle", "bottom")
_GRID_HORIZONTAL = ("left", "center", "right")
_VISUAL_REFERENCE = re.compile(
    r"見える|見えて|これ|それ|あれ|左|右|上|下|中央|角|端|黄色|黄|赤|青|緑|黒|白|紫|丸|四角|形|色|アイコン|っぽい|"
    r"\b(?:visible|this|that(?!\s+page\b)|there|here|left|right|top|bottom|center|corner|"
    r"yellow|red|blue|green|black|white|purple|circle|square|shape|color|icon|looks like)\b",
    re.IGNORECASE,
)
_GENERIC_MEDIA_QUERY_TERMS = frozenset({
    "clip", "film", "movie", "movies", "short", "shorts", "video", "videos", "watch",
})


def _text_payloads(goal: str) -> list[tuple[str, str]]:
    """Offer exact user-provided text; prefer explicit quoted data over instructions."""
    matches = tuple(_QUOTED_TEXT.finditer(goal))
    if not matches:
        dictated = text_entry_postcondition(goal)
        if dictated:
            return [("dictated", dictated[0])]
        if _COMMAND_LIKE_REQUEST.search(goal.strip()):
            # Never put an unparsed browser instruction into a page field as if
            # the whole instruction were its data. D1 can ask the user to clarify.
            return []
    values: list[tuple[str, str]] = [] if matches else [("request", goal.strip())]
    for index, match in enumerate(matches):
        value = match.group(1).strip()
        if value and all(existing != value for _, existing in values):
            values.append((f"quoted-{index}", value))
    return values


def _stable_candidate_key(element_id: str) -> str:
    match = re.search(r":(e\d+)$", element_id)
    return match.group(1) if match else element_id


def _microphone_search_query(text: str) -> str | None:
    """Extract an explicit query or preserve a plain spoken information query."""
    explicit = explicit_search_query(text)
    if explicit:
        return explicit
    value = text.strip()
    if not value or _COMMAND_PREFIX.search(value):
        return None
    return value


def _candidate_screen_position(observation: Observation, element_id: str) -> str:
    bounds = observation.candidate_bounds.get(element_id)
    if bounds is None or len(bounds) != 4:
        return ""
    x, y, width, height = (int(round(value)) for value in bounds)
    center_x, center_y = x + width // 2, y + height // 2
    return f" at viewport rectangle ({x}, {y}, {width}, {height}), center ({center_x}, {center_y})"


def offer_browser_actions(
    observation: Observation, goal: str, *, allow_finish: bool = True,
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

    current_url = urlsplit(observation.url)
    current_query = " ".join(parse_qs(current_url.query).get("search_query", [""])[0].split()).casefold()
    requested_query = " ".join((explicit_search_query(goal) or "").split()).casefold()
    current_youtube_results_match = (
        current_url.hostname == "www.youtube.com"
        and current_url.path == "/results"
        and bool(requested_query)
        and current_query == requested_query
    )
    search_results_are_current_goal = current_youtube_results_match and needs_playback_sample(goal)
    matching_youtube_result_ids: set[str] = set()
    if search_results_are_current_goal:
        query_terms = {
            term.casefold()
            for term in re.findall(r"[\w]+", explicit_search_query(goal) or "")
            if len(term) >= 4 and term.casefold() not in _GENERIC_MEDIA_QUERY_TERMS
        }
        matching_youtube_result_ids = {
            element_id
            for element_id in observation.candidates
            if observation.candidate_roles.get(element_id) == "link"
            and observation.candidate_video_ids.get(element_id) not in observation.unplayable_video_ids
            and any(
                term in observation.candidate_descriptions.get(element_id, "").casefold()
                for term in query_terms
            )
        }
        if not re.search(r"\byoutube\s+shorts\b|\bshorts\s+video\b", goal, re.IGNORECASE):
            matching_watch_result_ids = {
                element_id for element_id in matching_youtube_result_ids
                if not re.search(
                    r"(?:^|/)shorts(?:/|$)",
                    observation.candidate_link_paths.get(element_id, ""),
                    re.IGNORECASE,
                )
            }
            if matching_watch_result_ids:
                matching_youtube_result_ids = matching_watch_result_ids
    search_query = explicit_search_query(goal)
    if search_query is None:
        named_destination = named_open_target(goal)
        if named_destination:
            site_context = re.search(
                r"\b(?:on|at)\s+(?:the\s+)?(?P<context>.+?)\s+(?:website|site)\b",
                goal,
                re.IGNORECASE,
            )
            context = site_context.group("context") if site_context else ""
            if not context and current_url.hostname and current_url.hostname.casefold() not in SEARCH_RESULT_HOSTS:
                host_labels = [
                    label for label in current_url.hostname.casefold().split(".")
                    if label not in {"www", "docs", "developer", "support", "en"}
                ]
                context = " ".join(host_labels[-2:])
            context = re.sub(r"^(?:(?:the|official)\s+)+", "", context, flags=re.IGNORECASE).strip()
            search_query = " ".join(part for part in (named_destination, context) if part)
        else:
            search_query = goal.strip()
    search_site = explicit_search_site(goal)
    search_provider = search_site.title() if search_site else "DuckDuckGo"
    if not search_results_are_current_goal:
        add(
            "navigate-search",
            f"Search {search_provider} for {search_query}; use when the requested content is not already available on the current page, and do not search for a topic mentioned only in passing",
            "navigate",
            parameters={"destination": search_query, "mode": "search", "search_site": search_site},
        )
    if observation.input_origin == "continuous microphone" and observation.voice_text_approved:
        primary_query = _microphone_search_query(goal)
        for index, alternative in enumerate(observation.voice_text_alternatives[:2]):
            alternative_query = _microphone_search_query(alternative)
            if not alternative_query or alternative_query == primary_query:
                continue
            alternative_site = explicit_search_site(alternative)
            add(
                f"navigate-search-asr-alternative-{index}",
                f"Search {alternative_site.title() if alternative_site else 'the web'} for {alternative_query!r} from an independent ASR transcript; compare its meaning with the primary query and original speech, including context-dependent homophones",
                "navigate",
                parameters={
                    "destination": alternative_query,
                    "mode": "search",
                    "search_site": alternative_site,
                    "asr_alternative": True,
                },
            )
    destination = explicit_url(goal)
    at_destination = bool(destination and matches_destination(observation.url, destination))
    youtube_watch_page = (
        current_url.hostname == "www.youtube.com"
        and current_url.path == "/watch"
        and bool(parse_qs(current_url.query).get("v", [""])[0])
    )
    player_unsupported = any(
        state.get("playbackUnsupported") is True
        for state in observation.candidate_media_state.values()
    )
    if youtube_watch_page and needs_playback_sample(goal):
        # Once D1 has opened a watch URL for this search-and-play goal, do not
        # let the higher-level planner restart the same search before it has
        # inspected or tried the player. A loaded video offers media controls;
        # a late player offers wait-player; an unsupported player retains the
        # explicit back/alternate-result recovery path below.
        offered.pop("navigate-search", None)
        for choice_id in tuple(offered):
            if choice_id.startswith("navigate-search-asr-alternative-"):
                offered.pop(choice_id, None)
    if youtube_watch_page and needs_playback_sample(goal) and player_unsupported:
        # Do not invite the planner to issue the same search again while the
        # browser is still on an unsupported player. Offer only recovery or a
        # clear handoff to the user; the normal search becomes available after
        # returning to the results page.
        offered.pop("navigate-search", None)
        for choice_id in tuple(offered):
            if choice_id.startswith("navigate-search-asr-alternative-"):
                offered.pop(choice_id, None)
        if observation.can_go_back:
            add(
                "browser-back",
                "Return to the YouTube search results because this video is unsupported here; choose a different matching video",
                "browser_back",
            )
        add(
            "ask-user",
            "Ask the user because this video cannot be played and no safe alternate is available",
            "ask_user",
            parameters={"question": "This video is not playable in this browser. Should I try another result?"},
        )
        return offered
    if destination and not at_destination:
        add(
            "navigate-url",
            f"Open the exact URL supplied by the user: {destination}",
            "navigate",
            parameters={"destination": destination, "mode": "url"},
        )
    playback_started_without_sample = any(
        state.get("paused") is False and state.get("clockAdvanced") is not True
        for state in observation.candidate_media_state.values()
    )
    if (
        (at_destination or youtube_watch_page)
        and needs_playback_sample(goal)
        and (not observation.candidate_media_state or playback_started_without_sample)
    ):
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
    if explicit_search_query(goal) is None or observation.page_load_failed:
        add("reload", "Reload the current page", "reload")
    if observation.is_loading:
        add(
            "wait-load",
            "Wait briefly for the current page navigation to finish, then observe its result",
            "wait",
            parameters={"milliseconds": 1200},
        )
        add("stop-loading", "Stop the current page navigation", "stop_loading")
    scroll_target = explicit_scroll_direction(goal)
    if observation.can_scroll_down or scroll_target == "bottom":
        if scroll_target in (None, "bottom"):
            add(
                "scroll-bottom",
                "Scroll directly to the bottom of the current page",
                "scroll",
                parameters={"direction": "bottom"},
            )
        if scroll_target is None:
            add(
                "scroll-down",
                "Scroll the current page down by one viewport-sized step",
                "scroll",
                parameters={"direction": "down", "fraction": 0.8},
            )
    if observation.can_scroll_up or scroll_target == "top":
        if scroll_target in (None, "top"):
            add(
                "scroll-top",
                "Scroll directly to the top of the current page",
                "scroll",
                parameters={"direction": "top"},
            )
        if scroll_target is None:
            add(
                "scroll-up",
                "Scroll the current page up by one viewport-sized step",
                "scroll",
                parameters={"direction": "up", "fraction": 0.8},
            )
    focused_role = observation.candidate_roles.get(observation.focused_candidate or "")
    focused_description = observation.candidate_descriptions.get(observation.focused_candidate or "", "").casefold()
    explicit_query = explicit_search_query(goal)
    focused_is_requested_search = (
        focused_role in {"textbox", "searchbox"}
        and ("search" in focused_description or "検索" in focused_description)
        and explicit_query is not None
    )
    if focused_role in {"textbox", "searchbox", "textarea", "contenteditable", "combobox"} and not focused_is_requested_search:
        for key in _TEXT_FIELD_KEYS:
            key_id = key.lower().replace("+", "-")
            add(
                f"key:{key_id}",
                "Select all text in the focused field (Ctrl+A / 文字をすべて選択)" if key == "CTRL+A"
                else f"Press {key} in the currently focused browser control",
                "press_key",
                parameters={"key": key},
            )
    if focused_is_requested_search and observation.focused_candidate and not search_results_are_current_goal:
        add(
            f"submit-search:{_stable_candidate_key(observation.focused_candidate)}",
            f"Submit the currently focused search field only if its current text exactly matches the user's requested query: {explicit_query}",
            "submit_search",
            target_id=observation.focused_candidate,
            parameters={"query": explicit_query},
        )
    named_target = named_open_target(goal)
    focused_named_search = (
        observation.focused_candidate is not None
        and observation.candidate_roles.get(observation.focused_candidate) == "searchbox"
        and named_target is not None
        and observation.form_values.get(observation.focused_candidate, "").strip().casefold()
        == named_target.strip().casefold()
        and not explicit_query
    )
    if focused_named_search and observation.focused_candidate and not search_results_are_current_goal:
        add(
            f"submit-named-search:{_stable_candidate_key(observation.focused_candidate)}",
            f"Submit the current site's search for the requested page {named_target!r}",
            "submit_search",
            target_id=observation.focused_candidate,
            parameters={"query": named_target},
        )

    # Coordinate actions only make sense when the request identifies a visual
    # target. An empty DOM alone is not evidence that an arbitrary screen cell
    # would advance a navigation/search task; keep the screenshot as context,
    # but ask D1 to use DOM/address-bar actions unless the user refers visually.
    visual_reference_text = goal
    parsed_search_query = explicit_search_query(goal)
    if parsed_search_query:
        visual_reference_text = visual_reference_text.replace(parsed_search_query, " ")
    needs_spatial_choices = _VISUAL_REFERENCE.search(visual_reference_text) is not None
    if needs_spatial_choices and observation.screenshot is not None and observation.viewport_size is not None:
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

    # The controller only enables this for a microphone action after an
    # independent audio/transcript fidelity approval. Never infer trust merely
    # from text that originated in ASR.
    voice_unapproved = (
        observation.input_origin == "continuous microphone"
        and not observation.voice_text_approved
    )
    payloads = [] if voice_unapproved else _text_payloads(goal)
    if observation.voice_text_approved:
        for index, alternative in enumerate(observation.voice_text_alternatives):
            for payload_id, value in _text_payloads(alternative):
                if value and all(existing_value != value for _existing_id, existing_value in payloads):
                    payloads.append((f"alternative-{index}-{payload_id}", value))
    volume = explicit_media_volume(goal)
    youtube_watch_page = (
        current_url.hostname == "www.youtube.com"
        and current_url.path == "/watch"
        and bool(parse_qs(current_url.query).get("v"))
    )
    for element_id in observation.candidates:
        candidate_key = _stable_candidate_key(element_id)
        description = observation.candidate_descriptions.get(element_id, element_id)
        role = observation.candidate_roles.get(element_id, "")
        if (
            needs_playback_sample(goal)
            and current_url.hostname == "www.youtube.com"
            and role == "link"
            and observation.candidate_video_ids.get(element_id) in observation.unplayable_video_ids
        ):
            continue
        if current_youtube_results_match and needs_playback_sample(goal) and role != "link":
            # A matched search page should next choose a visible result. Tabs,
            # layout buttons, and search controls are not video destinations.
            continue
        if (
            matching_youtube_result_ids
            and current_youtube_results_match
            and needs_playback_sample(goal)
            and role == "link"
            and element_id not in matching_youtube_result_ids
        ):
            # On an already-matched YouTube results page, suppress unrelated
            # visible titles (often sponsored clips) only when at least one
            # candidate title shares a specific term with the user's query.
            # If there is no visible textual match, retain all links so the
            # user can still choose visually or D1 can ask for clarification.
            continue
        if needs_playback_sample(goal) and current_url.hostname == "www.youtube.com":
            if role in {"video", "audio"} and not youtube_watch_page:
                # YouTube search/channel previews are not the requested video.
                # Playback may only begin after D1 selects a result and the
                # browser is on a canonical watch URL.
                continue
            if current_youtube_results_match and role == "link":
                bounds = observation.candidate_bounds.get(element_id)
                direct_watch_link = observation.candidate_link_paths.get(element_id, "").startswith("/watch")
                if not direct_watch_link and bounds is not None and (bounds[3] < 38 or bounds[2] < 180):
                    # Narrow/small links in result cards are typically channel,
                    # menu, or metadata links. Preserve compact video-title links
                    # when the page identifies them as direct watch destinations.
                    continue
        if current_youtube_results_match and needs_playback_sample(goal) and role in {"video", "audio"}:
            # A search-results preview is not proof that the requested result was
            # opened. Require D1 to choose a matching visible result first, then
            # expose playback controls on the destination watch page.
            continue
        if (
            current_youtube_results_match
            and needs_playback_sample(goal)
            and role in {"textbox", "searchbox"}
            and ("search" in description.casefold() or "検索" in description)
        ):
            # The requested query is already on the results page. Do not offer
            # search entry again; D1 must choose a visible result next.
            continue
        if (
            current_youtube_results_match
            and role == "button"
            and (
                needs_playback_sample(goal)
                or re.search(r"(?:search|検索|clear search|検索クエリをクリア)", description, re.I)
            )
        ):
            # The requested query is already on this YouTube results page.
            # Search controls are stale intermediate actions, and unrelated
            # page buttons do not advance an explicit request to play a result.
            continue
        add(
            f"click:{candidate_key}",
            (f"Select the matched offscreen same-origin {description}; the browser will scroll it into view, then observe again before clicking"
             if observation.candidate_visible.get(element_id) is False
             else f"Click the currently visible {description}{_candidate_screen_position(observation, element_id)}"),
            "click",
            target_id=element_id,
        )
        if role in {"textbox", "searchbox", "textarea", "contenteditable"}:
            for payload_id, payload in payloads:
                if (
                    role == "searchbox"
                    and payload == named_target
                    and observation.candidate_search_same_origin.get(element_id) is False
                ):
                    continue
                add(
                    f"type:{candidate_key}:{payload_id}",
                    f"Replace text in {description} with this exact user-provided text: {payload}",
                    "type_text",
                    target_id=element_id,
                    parameters={"text": payload, "replace": True},
                )
            if (
                role == "searchbox"
                and named_target
                and observation.candidate_search_same_origin.get(element_id) is not False
                and not explicit_search_query(goal)
                and all(payload != named_target for _payload_id, payload in payloads)
                and observation.form_values.get(element_id, "").strip().casefold()
                != named_target.strip().casefold()
            ):
                # A named page request supplies a safe search term for an actual
                # site searchbox, even when the user did not quote the page name.
                # Keep this value out of ordinary text fields and let D1 choose it.
                add(
                    f"type:{candidate_key}:named-destination",
                    f"Search this site's visible {description} for the requested page {named_target!r}",
                    "type_text",
                    target_id=element_id,
                    parameters={"text": named_target, "replace": True},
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
    if allow_finish:
        add(
            "finish",
            "Propose completion only if current page state visibly proves the user's goal is already complete; merely seeing the target is not proof",
            "finish",
        )
    return offered
