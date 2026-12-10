"""D1's action-family and exact-action selection stage.

The planner prepares the current observation, offers, and decision context; this
module owns only the model selection calls and action-choice finalization.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Literal, Mapping
from urllib.parse import parse_qsl, urlsplit

from .agent_loop_types import Action, AgentStep, Observation
from .d1_protocol import D1Choice
from .d1_action_finalizer import D1ActionFinalizer
from .d1_trace import D1DecisionTrace
from .d1_requests import (
    _MAX_TARGET_ACTION_CHOICES,
    _SEARCH_QUERY_KEYS,
    _bound_target_action_choices,
    _candidate_search_terms,
    _redact_model_paths,
    build_systemone_request,
)
from .d1_transport import D1SystemOneClient
from .goal_language import (
    explicit_search_query,
    explicit_search_site,
    explicit_scroll_direction,
    explicit_url,
    form_value_postconditions,
    is_select_all_request,
    matches_destination,
    normalized_target_terms,
    requests_media_discovery,
    text_entry_postcondition,
)

_GENERIC_MEDIA_QUERY_TERMS = frozenset({
    "animated", "animation", "documentary", "film", "foundation", "full",
    "movie", "movies", "official", "open", "short", "shorts", "video",
    "videos", "watch",
})


def _visible_link_label(description: str) -> str:
    label = re.sub(r"\s+destination=.*$", "", description.strip(), flags=re.IGNORECASE)
    return re.sub(r"^link\s+", "", label, flags=re.IGNORECASE).strip().casefold()


def _visible_link_matches_title(description: str, title: str) -> bool:
    label = _visible_link_label(description)
    requested = title.strip().casefold()
    return label == requested or any(
        label.startswith(requested + delimiter)
        for delimiter in (" — ", " – ", " - ")
    )


@dataclass(slots=True)
class D1PreparedDecision:
    """Inputs prepared from one fresh observation before D1 selects a route/action."""

    goal: str
    observation: Observation
    history: tuple[AgentStep, ...]
    offered: dict[str, tuple[str, Action]]
    calls: list[dict[str, Any]]
    model_context: str | None
    intent_probability: float | None
    voice_intent_approved: bool
    explicit_history: int
    named_destination: str | None
    newly_visible_editors: set[str]
    attempted_search_sites: set[str | None]
    current_search_is_sparse: bool


class D1ActionSelection:
    """Run D1's operation-group and exact-action choices for a prepared decision."""

    def __init__(
        self,
        client: D1SystemOneClient,
        *,
        input_audio_wav: bytes | None,
        input_language: str | None,
        require_intent_approval: bool,
        strategy: Literal["hierarchical", "flat"],
        verify_visual_clicks: bool,
    ) -> None:
        self._client = client
        self._input_audio_wav = input_audio_wav
        self._input_language = input_language
        self._require_intent_approval = require_intent_approval
        self._strategy = strategy
        self._verify_visual_clicks = verify_visual_clicks

    def choose(self, state: D1PreparedDecision) -> Action:
        goal = state.goal
        observation = state.observation
        history = state.history
        offered = state.offered
        calls = state.calls
        model_context = state.model_context
        intent_probability = state.intent_probability
        voice_intent_approved = state.voice_intent_approved
        explicit_history = state.explicit_history
        named_destination = state.named_destination
        newly_visible_editors = state.newly_visible_editors
        attempted_search_sites = state.attempted_search_sites
        current_search_is_sparse = state.current_search_is_sparse

        grouped: dict[str, dict[str, tuple[str, Action]]] = {}
        for choice_id, (description, action) in offered.items():
            group = _action_group(action, observation)
            if group in {"ask-user", "finish"}:
                continue
            grouped.setdefault(group, {})[choice_id] = (description, action)

        # The original clip is sent once for the first concrete action choice.
        # Later loop iterations use the validated transcript plus fresh page state.
        decision_trace = D1DecisionTrace(
            self._client,
            observation_id=observation.observation_id,
            step=len(history),
            calls=calls,
            input_audio_wav=self._input_audio_wav,
        )
        decide_with_trace = decision_trace.decide
        finalizer = D1ActionFinalizer(
            goal=goal,
            observation=observation,
            offered=offered,
            calls=calls,
            history=history,
            client=self._client,
            input_audio_wav=self._input_audio_wav,
            input_language=self._input_language,
            require_intent_approval=self._require_intent_approval,
            intent_probability=intent_probability,
            verify_visual_clicks=self._verify_visual_clicks,
            decide_with_trace=decide_with_trace,
            action_with_decision=_action_with_decision,
        )

        route_choice = None
        route_raw = None
        direct_route_actions: dict[str, str] = {}
        route_options: dict[str, str] = {}
        selected_route_actions: dict[str, tuple[str, Action]] = {}
        explicit_playback = bool(re.search(r"一時停止|再生|\b(?:play|pause|resume)\b", goal, re.I))
        if self._strategy == "flat":
            # Evaluation option: let D1 choose the exact operation in one typed
            # decision rather than routing and then selecting within a group.
            # This remains model-selected; the application only maps the choice ID.
            selected_group = "all"
            selected_offers = dict(offered)
        elif len(grouped) > 1:
            visible_page_targets = [
                observation.candidate_descriptions.get(element_id, element_id)
                for element_id in observation.candidates
                if observation.candidate_occluded.get(element_id) is not True
                if observation.candidate_roles.get(element_id)
                in {"link", "button", "textbox", "searchbox", "textarea", "contenteditable", "combobox", "video", "audio"}
            ][:12]
            visible_link_targets = [
                observation.candidate_descriptions.get(element_id, element_id)
                for element_id in observation.candidates
                if observation.candidate_occluded.get(element_id) is not True
                if observation.candidate_roles.get(element_id) == "link"
            ][:12]
            visible_button_targets = [
                observation.candidate_descriptions.get(element_id, element_id)
                for element_id in observation.candidates
                if observation.candidate_occluded.get(element_id) is not True
                if observation.candidate_roles.get(element_id) == "button"
            ][:12]
            page_examples = (
                " Visible current-page targets: " + "; ".join(visible_page_targets) + "."
                if visible_page_targets
                else " No actionable DOM targets are currently visible."
            )
            category_descriptions = {
                "page": "Use a visible link or control on the current page. This includes typing exact text into a visible field, editing a text field or contenteditable area, selecting a form option, clicking, media, or keys. For a clear request to replace or edit text, choose this route when a matching editable target is visible; ask only if the target or required text is missing or ambiguous. Visible links and controls include "
                + "; ".join(visible_page_targets)
                + ". Choose this for a request to fill or change a visible page field, even when that field is labeled Search.",
                "page_links": "Follow a currently visible link that best advances the requested destination or goal. The visible link choices include "
                + "; ".join(visible_link_targets)
                + ". A visible result link may be the requested destination even when its exact URL was not supplied.",
                "page_buttons": "Use a currently visible button only when the user's requested browser outcome calls for a button. Visible buttons include "
                + "; ".join(visible_button_targets)
                + ". Do not use a search-clear, settings, or unrelated button to open a requested page.",
                "address": "Use the browser address bar to open a requested URL or search for content needed to complete the user's goal when it is not on the current page. This does not type into a field shown inside the current page.",
                "scroll": "Move the viewport to reach content that is not currently visible.",
                "history": "Use browser navigation controls such as back, forward, reload, or stop loading.",
                "wait": "Wait briefly for the current page or player to finish loading, then observe again. Do not ask the user to clarify solely because a requested navigation is still loading.",
                "media": (
                    "Control a visible video or audio player. Choose this for explicit play, pause, seek, mute, or volume requests. "
                    "When a matching video is already open and its observed media state is paused, choose its play action "
                    "instead of navigating back to search. Use a fresh observation to decide whether the open player matches the user's goal."
                ),
                "visual": "Click a location in the screenshot for a target that is not represented by a DOM/accessibility element.",
            }
            route_keys = {
                "page": "use_current_page",
                "page_links": "follow_visible_link",
                "page_buttons": "use_visible_button",
                "address": "address_bar",
                "scroll": "scroll_page",
                "history": "history",
                "wait": "wait_for_load",
                "media": "media_player",
                "visual": "visual_target",
            }
            route_options = {}
            select_all = is_select_all_request(goal)
            form_conditions = form_value_postconditions(goal)
            explicit_entry = bool(form_conditions) or bool(re.search(r"入力|記入|\b(?:type|enter|write|replace|edit)\b", goal, re.I))
            revealed_entry = bool(newly_visible_editors and explicit_entry)
            explicit_scroll = not revealed_entry and bool(re.search(
                r"スクロール|\bscroll\b|\b(?:reach|go|move|return)\b.{0,30}\b(?:end|bottom|beginning|top)\b|"
                r"(?:最後|末尾|最終行|先頭)まで(?:移動|進んで|戻って)", goal, re.I,
            ))
            explicit_query_terms = normalized_target_terms(explicit_search_query(goal) or "")
            requested_search_terms = explicit_query_terms or normalized_target_terms(named_destination or "")
            unique_named_route_actions: dict[str, str] = {}
            relevant_named_route_actions: dict[str, str] = {}
            for group, choices in grouped.items():
                matching_named_links = {}
                if group in {"page", "page_links"} and named_destination:
                    matching_named_links = {
                        choice_id: description
                        for choice_id, (description, action) in choices.items()
                        if action.action_type == "click"
                        and _visible_link_matches_title(
                            observation.candidate_descriptions.get(action.target_id or "", ""),
                            named_destination,
                        )
                    }
                if observation.recovery_context and (
                    "unintended page" in observation.recovery_context.casefold()
                    or "fault-injected" in observation.recovery_context.casefold()
                ) and group in {"page", "page_links"}:
                    matching_named_links = {
                        choice_id: description
                        for choice_id, (description, action) in choices.items()
                        if action.action_type == "click" and action.target_id
                        and observation.candidate_roles.get(action.target_id) == "link"
                        and not re.search(r"previous edition|archive|older|old version", description, re.I)
                    }
                relevant_search_links = {}
                if group == "page_links" and requested_search_terms:
                    scored_links = []
                    for choice_id, (description, action) in choices.items():
                        if action.action_type != "click" or not action.target_id:
                            continue
                        candidate_terms = _candidate_search_terms(observation, action.target_id)
                        score = sum(
                            (len(requested_search_terms) - index)
                            if term in candidate_terms else 0
                            for index, term in enumerate(requested_search_terms)
                        ) if not explicit_query_terms else sum(
                            term in candidate_terms for term in requested_search_terms
                        )
                        if score:
                            scored_links.append((score, choice_id, description))
                    if scored_links:
                        best_score = max(score for score, _choice_id, _description in scored_links)
                        relevant_search_links = dict(
                            (choice_id, description)
                            for score, choice_id, description in sorted(
                                scored_links, key=lambda item: (-item[0], item[1])
                            )
                            if score == best_score
                        )
                        relevant_search_links = dict(list(relevant_search_links.items())[:3])
                if named_destination and not explicit_query_terms and not matching_named_links:
                    # Page labels often abbreviate a requested destination (for
                    # example, "About" for "About Python"). Rank links by the
                    # ordered destination terms and let D1 choose among the best
                    # matching live targets instead of a brand/home link.
                    matching_named_links = dict(relevant_search_links)
                has_unique_named_link = len(matching_named_links) == 1
                has_relevant_search_links = bool(relevant_search_links)
                if has_unique_named_link:
                    unique_named_route_actions.update(matching_named_links)
                if len(choices) == 1 or (group == "scroll" and explicit_scroll):
                    # Scrolling has at most four fixed choices. Keep each available
                    # direction directly selectable to avoid a second inference.
                    for choice_id, (description, _action) in choices.items():
                        route_options[choice_id] = description
                        direct_route_actions[choice_id] = choice_id
                else:
                    provider_recovery_choices = {
                        choice_id: description
                        for choice_id, (description, _action) in choices.items()
                        if choice_id in {"navigate-search-google", "navigate-search-youtube"}
                    }
                    if group == "address" and provider_recovery_choices and history and attempted_search_sites:
                        for choice_id in ("navigate-search", *provider_recovery_choices):
                            if choice_id in choices:
                                route_options[choice_id] = choices[choice_id][0]
                                direct_route_actions[choice_id] = choice_id
                        if any(choice_id not in {"navigate-search", *provider_recovery_choices} for choice_id in choices):
                            route_options[route_keys[group]] = category_descriptions[group]
                    else:
                        # If the user explicitly named one visible destination,
                        # let D1 choose that exact link at the route level. A broad
                        # "use current page" category otherwise competes with the
                        # concrete target and often sends D1 into an irrelevant
                        # second selection pass.
                        if not has_unique_named_link and not has_relevant_search_links:
                            route_options[route_keys[group]] = category_descriptions[group]
                    if group == "page" and select_all and "key:ctrl-a" in choices:
                        route_options["key:ctrl-a"] = choices["key:ctrl-a"][0]
                        direct_route_actions["key:ctrl-a"] = "key:ctrl-a"
                    if has_unique_named_link:
                        route_options.update(matching_named_links)
                        direct_route_actions.update({key: key for key in matching_named_links})
                    if has_relevant_search_links:
                        route_options.update(relevant_search_links)
                        direct_route_actions.update({key: key for key in relevant_search_links})
                        if named_destination and not explicit_query_terms:
                            relevant_named_route_actions.update(relevant_search_links)
                    if group == "page" and explicit_entry:
                        entries = {
                            choice_id: description
                            for choice_id, (description, action) in choices.items()
                            if action.action_type == "type_text"
                            and (not revealed_entry or action.target_id in newly_visible_editors)
                        }
                        if len(entries) != 1 and entries and not revealed_entry:
                            parsed_entry = text_entry_postcondition(goal)
                            field_hint = parsed_entry[1] if parsed_entry else re.sub(
                                r"[\"'“「『].*?[\"'”」』]", " ", goal
                            )
                            requested_field_terms = normalized_target_terms(field_hint)
                            target_scores = {
                                action.target_id: sum(
                                    term in _candidate_search_terms(observation, action.target_id)
                                    for term in requested_field_terms
                                )
                                for choice_id in entries
                                for action in (choices[choice_id][1],)
                                if action.target_id is not None
                            }
                            best_score = max(target_scores.values(), default=0)
                            best_targets = {
                                target_id for target_id, score in target_scores.items()
                                if score == best_score and score > 0
                            }
                            if len(best_targets) == 1:
                                entries = {
                                    choice_id: description
                                    for choice_id, description in entries.items()
                                    if choices[choice_id][1].target_id in best_targets
                                }
                        if len(entries) == 1 or (revealed_entry and 1 <= len(entries) <= 3):
                            route_options.update(entries)
                            direct_route_actions.update({key: key for key in entries})
                    if group == "page" and named_destination and not explicit_query_terms:
                        # A named page can be searched through a visible site's
                        # own search field. Keep that concrete model-selected
                        # action available at the route choice even when a long
                        # page has more DOM targets than the later action list
                        # can retain.
                        named_page_searches = {
                            choice_id: description
                            for choice_id, (description, action) in choices.items()
                            if action.action_type == "type_text"
                            and choice_id.endswith(":named-destination")
                        }
                        if len(named_page_searches) == 1:
                            route_options.update(named_page_searches)
                            direct_route_actions.update({key: key for key in named_page_searches})
                    if group == "media" and explicit_playback:
                        playback_choices = {
                            choice_id: description
                            for choice_id, (description, action) in choices.items()
                            if action.parameters.get("command") in {"play", "pause"}
                        }
                        if len(playback_choices) == 2:
                            for choice_id, description in playback_choices.items():
                                route_options[choice_id] = description
                                direct_route_actions[choice_id] = choice_id
            if revealed_entry:
                # Scrolling was only the means to reveal an editor. Once the
                # current observation shows that newly revealed editor, route
                # directly among its exact text-entry actions (or clarification)
                # so another successful scroll cannot consume the task budget.
                revealed_entries = {
                    choice_id: description
                    for choice_id, (description, action) in offered.items()
                    if action.action_type == "type_text"
                    and action.target_id in newly_visible_editors
                }
                if 1 <= len(revealed_entries) <= 3:
                    route_options = {
                        **revealed_entries,
                        "ask_user": (
                            "Ask only if the newly revealed editable area is not the intended target."
                        ),
                    }
                    direct_route_actions = {
                        choice_id: choice_id for choice_id in revealed_entries
                    }
            current_player_actions = {
                choice_id: description
                for choice_id, (description, action) in offered.items()
                if action.action_type == "media"
                and action.target_id in observation.candidate_media_state
                and action.parameters.get("command") in {"play", "pause"}
            } if explicit_playback else {}
            current_player_ids = {
                offered[choice_id][1].target_id for choice_id in current_player_actions
            }
            requested_media_terms = normalized_target_terms(explicit_search_query(goal) or "")
            distinctive_media_terms = tuple(
                term for term in requested_media_terms
                if term not in _GENERIC_MEDIA_QUERY_TERMS
            )
            page_title_terms = set(normalized_target_terms(observation.title))
            exact_media_url = explicit_url(goal)
            media_discovery_query = explicit_search_query(goal) if requests_media_discovery(goal) else None
            media_source_uninitialized = False
            current_page_is_selected_search_result = any(
                step.action.action_type == "click"
                and step.result is not None and step.result.success
                and step.action.target_id is not None
                and step.observation_after is not None
                and matches_destination(step.observation_after.url, observation.url)
                and (urlsplit(step.observation_before.url).hostname or "").casefold() == "www.youtube.com"
                and urlsplit(step.observation_before.url).path == "/results"
                and any(
                    term in _candidate_search_terms(
                        step.observation_before, step.action.target_id
                    )
                    for term in distinctive_media_terms
                )
                for step in history
            )
            current_media_matches_goal = bool(current_player_actions) and (
                not media_discovery_query
                or bool(exact_media_url and matches_destination(observation.url, exact_media_url))
                or current_page_is_selected_search_result
                or any(
                    term in page_title_terms or term in _candidate_search_terms(observation, target_id)
                    for target_id in current_player_ids
                    for term in distinctive_media_terms
                )
            )
            if current_media_matches_goal:
                # An explicit play/pause goal with a currently observed player
                # should not compete against unrelated navigation, scrolling,
                # or generic page routes. D1 still chooses the exact media
                # operation using the user's goal and the observed player state.
                route_options = dict(current_player_actions)
                direct_route_actions = {key: key for key in current_player_actions}
                media_source_uninitialized = bool(current_player_ids) and all(
                    observation.candidate_media_state.get(target_id, {}).get("readyState") == 0
                    and observation.candidate_media_state.get(target_id, {}).get("networkState") == 0
                    and observation.candidate_media_state.get(target_id, {}).get("errorCode") is None
                    for target_id in current_player_ids
                )
                previous_wait_left_same_media_uninitialized = bool(
                    history
                    and history[-1].action.action_type == "wait"
                    and history[-1].observation_after is not None
                    and matches_destination(history[-1].observation_after.url, observation.url)
                    and any(
                        state.get("readyState") == 0
                        and state.get("networkState") == 0
                        and state.get("errorCode") is None
                        for state in history[-1].observation_after.candidate_media_state.values()
                    )
                )
                advancing_clock_missing = any(
                    observation.candidate_media_state.get(target_id, {}).get("paused") is False
                    and observation.candidate_media_state.get(target_id, {}).get("clockAdvanced") is not True
                    for target_id in current_player_ids
                )
                wait_actions = {
                    choice_id: description
                    for choice_id, (description, action) in offered.items()
                    if action.action_type == "wait"
                    and choice_id.startswith("wait-player")
                }
                if advancing_clock_missing:
                    if wait_actions:
                        if media_source_uninitialized:
                            # The element has not acquired a media source. Offer
                            # D1 a compact recovery set: wait, an exact provider
                            # search, a few relevant links, and clarification.
                            # This keeps the decision model within its context
                            # budget without choosing the recovery action here.
                            recovery_options = dict(wait_actions)
                            if previous_wait_left_same_media_uninitialized:
                                recovery_options.clear()
                            recovery_options.update({
                                choice_id: description
                                for choice_id, (description, action) in offered.items()
                                if action.action_type == "navigate"
                                and action.parameters.get("mode") == "search"
                                and action.parameters.get("search_site") == explicit_search_site(goal)
                                and action.parameters.get("destination") == explicit_search_query(goal)
                            })
                            scored_recovery_links = []
                            for choice_id, (description, action) in offered.items():
                                if action.action_type != "click" or not action.target_id:
                                    continue
                                if observation.candidate_roles.get(action.target_id) != "link":
                                    continue
                                terms = _candidate_search_terms(observation, action.target_id)
                                score = sum(term in terms for term in distinctive_media_terms)
                                if score:
                                    scored_recovery_links.append((score, choice_id, description))
                            if scored_recovery_links:
                                best_score = max(score for score, _choice_id, _description in scored_recovery_links)
                                recovery_options.update({
                                    choice_id: description
                                    for score, choice_id, description in sorted(
                                        scored_recovery_links, key=lambda item: (-item[0], item[1])
                                    )[:3]
                                    if score == best_score
                                })
                            route_options = recovery_options
                            route_options["ask_user"] = (
                                "Report that the requested media player has no source and ask the user how to proceed."
                            )
                            direct_route_actions = {
                                key: key for key in recovery_options if key != "ask_user"
                            }
                        else:
                            # Once a loaded player reports itself unpaused,
                            # repeating play/pause is not useful. Let D1 wait
                            # for the independent playback-clock check.
                            route_options = dict(wait_actions)
                            direct_route_actions = {key: key for key in wait_actions}
                        model_context = " ".join(filter(None, (
                            model_context,
                            (
                                "The matching media element is unpaused but has no source yet (ready_state=0, network_state=0). "
                                "Use the offered page/address routes and current screenshot to decide whether to wait or recover to another matching result; do not claim playback without clock progress."
                                if media_source_uninitialized else
                                "The matching media player is already unpaused, but its playback clock has not yet been observed advancing. "
                                "Choose the offered short wait and reobserve when it is available; do not restart playback or navigate away before verifying progress."
                            ),
                        )))

            route_options["ask_user"] = (
                "Ask for a missing detail only when it is needed to choose a useful next action. "
                "Broad content-discovery or media-finding goals can start with an exploratory search; "
                "do not ask for an exact title or site when the user's description is sufficient."
                if voice_intent_approved
                else (
                    "Do not act yet. Ask the user what they want the browser to do when the utterance is a greeting, "
                    "introduction, statement, unclear speech, or unrelated to the visible page targets."
                )
            )
            if current_media_matches_goal and len(current_player_ids) == 1 and not media_source_uninitialized:
                # With one visible player and an explicit playback command,
                # there is no missing target detail to clarify. D1 still
                # chooses play vs pause from the current media state.
                route_options.pop("ask_user", None)
            if "finish" in offered:
                route_options["finish"] = (
                    "The requested end state is already visibly achieved in the current page. "
                    "The mere presence of a requested link, button, or visual target is not completion."
                )
            explicit_scroll = explicit_scroll_direction(goal)
            if explicit_scroll:
                scroll_choice = next((
                    (choice_id, description)
                    for choice_id, (description, action) in offered.items()
                    if action.action_type == "scroll"
                    and action.parameters.get("direction") == explicit_scroll
                ), None)
                if scroll_choice is not None:
                    route_options = {scroll_choice[0]: scroll_choice[1]}
                    direct_route_actions = {scroll_choice[0]: scroll_choice[0]}
            if explicit_history:
                history_action_id = "browser-back" if explicit_history < 0 else "browser-forward"
                if history_action_id in offered:
                    route_options = {history_action_id: offered[history_action_id][0]}
                    direct_route_actions = {history_action_id: history_action_id}
            requested_url = explicit_url(goal)
            if requested_url:
                exact_url_actions = {
                    action_id: description
                    for action_id, (description, action) in offered.items()
                    if action.action_type == "navigate"
                    and action.parameters.get("mode") == "url"
                    and action.parameters.get("destination") == requested_url
                }
                if len(exact_url_actions) == 1:
                    # An explicit URL is already a complete destination. Keep D1
                    # in the choice loop, but remove named-page search routing and
                    # unrelated page actions that could reinterpret the address.
                    route_options = dict(exact_url_actions)
                    direct_route_actions = {key: key for key in exact_url_actions}
            requested_search_site = explicit_search_site(goal)
            requested_search_query = explicit_search_query(goal)
            focused_search_field = (
                observation.focused_candidate is not None
                and observation.candidate_roles.get(observation.focused_candidate)
                in {"searchbox", "textbox"}
            )
            requested_provider_host = {
                "youtube": "www.youtube.com",
                "google": "www.google.com",
                "wikipedia": "ja.wikipedia.org",
            }.get(requested_search_site)
            focused_requested_site_search = (
                focused_search_field
                and (urlsplit(observation.url).hostname or "").casefold() == requested_provider_host
            )
            if (
                requested_search_site
                and requested_search_query
                and not focused_requested_site_search
                and not current_media_matches_goal
            ):
                accepted_search_queries = {requested_search_query}
                for alternative in observation.voice_text_alternatives[:2]:
                    alternative_site = explicit_search_site(alternative)
                    alternative_query = explicit_search_query(alternative)
                    if alternative_site == requested_search_site and alternative_query:
                        accepted_search_queries.add(alternative_query)
                accepted_search_queries.update(
                    action.parameters.get("destination")
                    for _action_id, (_description, action) in offered.items()
                    if action.action_type == "navigate"
                    and action.parameters.get("mode") == "search"
                    and action.parameters.get("search_site") == requested_search_site
                    and action.parameters.get("spoken_value_alternative") is True
                    and isinstance(action.parameters.get("destination"), str)
                )
                exact_search_actions = {
                    action_id: description
                    for action_id, (description, action) in offered.items()
                    if action.action_type == "navigate"
                    and action.parameters.get("mode") == "search"
                    and action.parameters.get("search_site") == requested_search_site
                    and action.parameters.get("destination") in accepted_search_queries
                }
                if exact_search_actions:
                    # This grammar only matches an explicit search imperative with
                    # a concrete provider and query. The parser has already excluded
                    # generic conversation; don't let unrelated visible page links
                    # or an unnecessary clarification veto that exact operation.
                    # D1 still receives and selects the exact browser action.
                    route_options = dict(exact_search_actions)
                    direct_route_actions.update({key: key for key in exact_search_actions})
            if len(form_conditions) == 1 and explicit_url(goal) is None:
                requested_target, requested_value = form_conditions[0]
                target_terms = normalized_target_terms(requested_target.removesuffix("欄"))
                exact_text_actions = {
                    choice_id: description
                    for choice_id, (description, action) in offered.items()
                    if action.action_type == "type_text"
                    and action.parameters.get("text") == requested_value
                    and target_terms
                    and action.target_id in observation.candidate_descriptions
                    and all(
                        term in observation.candidate_descriptions[action.target_id].casefold()
                        .replace("searchbox", "search box")
                        .replace("textbox", "text box")
                        for term in target_terms
                    )
                }
                if len(exact_text_actions) == 1:
                    # The original request supplies the exact text and one visible,
                    # uniquely matching editable field supplies the target. D1 still
                    # selects the action ID; clarification is reserved for cases
                    # where either part is missing or ambiguous.
                    action_id, action_description = next(iter(exact_text_actions.items()))
                    route_options = {action_id: action_description}
                    direct_route_actions = {action_id: action_id}
            if named_destination and not explicit_query_terms:
                # A named destination can be present in an offscreen anchor even
                # when the page's own search index is empty. Promote the strongest
                # live same-origin link matches to the top-level D1 choices so
                # the planner can select one before considering a search engine.
                named_link_scores: list[tuple[int, str, str]] = []
                requested_named_terms = normalized_target_terms(named_destination)
                for choice_id, (description, action) in offered.items():
                    if action.action_type != "click" or not action.target_id:
                        continue
                    if observation.candidate_roles.get(action.target_id) != "link":
                        continue
                    score = sum(
                        term in _candidate_search_terms(observation, action.target_id)
                        for term in requested_named_terms
                    )
                    if score:
                        if observation.candidate_visible.get(action.target_id) is False:
                            score += 1
                        named_link_scores.append((score, choice_id, description))
                if named_link_scores:
                    best_score = max(score for score, _choice_id, _description in named_link_scores)
                    best_named_links = {
                        choice_id: description
                        for score, choice_id, description in sorted(named_link_scores, key=lambda item: (-item[0], item[1]))
                        if score == best_score
                    }
                    if best_named_links:
                        named_site_search_actions = {
                            choice_id: description
                            for choice_id, (description, action) in offered.items()
                            if (
                                action.action_type == "type_text"
                                and choice_id.endswith(":named-destination")
                            ) or (
                                action.action_type == "submit_search"
                                and action.target_id in observation.candidate_roles
                                and observation.candidate_roles[action.target_id] == "searchbox"
                                and action.parameters.get("query", "").strip().casefold()
                                == named_destination.strip().casefold()
                            )
                        }
                        fully_matching_named_links = {
                            choice_id: description
                            for score, choice_id, description in named_link_scores
                            if score == len(requested_named_terms)
                        }
                        if fully_matching_named_links:
                            route_options = dict(list(fully_matching_named_links.items())[:8])
                            direct_route_actions = {choice_id: choice_id for choice_id in route_options}
                            relevant_named_route_actions.update(route_options)
                            # Keep the site's search field as an alternative
                            # to an exact visible link, but do not let generic
                            # matches such as "RFC Standards" crowd it out.
                            if len(named_site_search_actions) == 1:
                                route_options.update(named_site_search_actions)
                                direct_route_actions.update(
                                    {choice_id: choice_id for choice_id in named_site_search_actions}
                                )
                        elif len(named_site_search_actions) == 1:
                            # A named destination can be searched through the
                            # current site even when broad link labels share
                            # only a generic token with the requested name.
                            route_options = dict(named_site_search_actions)
                            direct_route_actions = {
                                choice_id: choice_id for choice_id in named_site_search_actions
                            }
                        else:
                            route_options = dict(list(best_named_links.items())[:8])
                            direct_route_actions = {choice_id: choice_id for choice_id in route_options}
                            relevant_named_route_actions.update(route_options)
            if len(unique_named_route_actions) == 1:
                # The DOM has exactly one link whose visible name matches the
                # explicitly requested destination. Keep D1 in control of whether
                # to follow it while removing unrelated page, visual, search,
                # finish, and redundant clarification choices that have distracted it.
                # A unique exact visible match contains no missing navigation choice;
                # the independent goal verifier still decides whether it succeeded.
                exact_choice, exact_description = next(iter(unique_named_route_actions.items()))
                route_options = {exact_choice: exact_description}
                direct_route_actions = {exact_choice: exact_choice}
            elif (
                requested_url is None
                and named_destination
                and not explicit_search_query(goal)
                and not relevant_named_route_actions
                and any(
                    action.action_type == "navigate" and action.parameters.get("mode") == "search"
                    for _description, action in offered.values()
                )
            ):
                # A quoted/named destination is already a sufficient goal. If it
                # is not among the current page's links, searching is a useful
                # route; unrelated current-page links should not compete with
                # that route. Keep the page's explicit discovery routes available
                # so D1 can inspect or scroll the current document before searching.
                if "address_bar" in route_keys.values():
                    discovery_routes = {
                        route_id: description
                        for route_id, description in route_options.items()
                        if route_id in {"follow_visible_link", "scroll_page"}
                    }
                    named_site_search_actions = {
                        action_id: (
                            f"Search the current site for {named_destination!r} using "
                            f"{observation.candidate_descriptions[action.target_id]}"
                        )
                        for action_id, (_description, action) in offered.items()
                        if action.action_type in {"type_text", "submit_search"}
                        and action.target_id in observation.candidate_roles
                        and observation.candidate_roles[action.target_id] == "searchbox"
                        and (
                            action.parameters.get("text", "").strip().casefold()
                            == named_destination.strip().casefold()
                            if action.action_type == "type_text"
                            else action.parameters.get("query", "").strip().casefold()
                            == named_destination.strip().casefold()
                        )
                    }
                    if named_site_search_actions:
                        route_options = {**discovery_routes, **named_site_search_actions}
                        direct_route_actions = {
                            action_id: action_id for action_id in named_site_search_actions
                        }
                    else:
                        route_options = {
                            "address_bar": category_descriptions["address"],
                            **discovery_routes,
                        }
                        direct_route_actions = {}
            requested_media_query = explicit_search_query(goal)
            current_url_parts = urlsplit(observation.url)
            current_media_query = " ".join(
                dict(parse_qsl(current_url_parts.query, keep_blank_values=True))
                .get("search_query", "").split()
            ).casefold()
            normalized_media_query = " ".join((requested_media_query or "").split()).casefold()
            if (
                requests_media_discovery(goal)
                and requested_media_query
                and current_url_parts.hostname == "www.youtube.com"
                and current_url_parts.path == "/results"
                and current_media_query == normalized_media_query
            ):
                media_terms = normalized_target_terms(requested_media_query)
                media_links: list[tuple[int, str, str]] = []
                for choice_id, (description, action) in offered.items():
                    target_id = action.target_id
                    if (
                        action.action_type != "click"
                        or target_id is None
                        or observation.candidate_roles.get(target_id) != "link"
                    ):
                        continue
                    path = observation.candidate_link_paths.get(target_id, "")
                    if path and not re.match(r"^/watch(?:/|$)", path):
                        continue
                    if re.search(r"(?:^|/)shorts(?:/|$)", path, re.IGNORECASE) and not re.search(
                        r"\byoutube\s+shorts\b|\bshorts\s+video\b", goal, re.IGNORECASE
                    ):
                        continue
                    label_terms = normalized_target_terms(
                        observation.candidate_descriptions.get(target_id, description)
                    )
                    relevance = sum(term in label_terms for term in media_terms)
                    if relevance:
                        media_links.append((relevance, choice_id, description))
                if media_links:
                    best_relevance = max(item[0] for item in media_links)
                    minimum_media_relevance = max(1, (4 * len(media_terms) + 4) // 5)
                    selected_media_links = (
                        {
                            choice_id: description
                            for score, choice_id, description in media_links
                            if score == best_relevance
                        }
                        if best_relevance >= minimum_media_relevance
                        else {}
                    )
                    if selected_media_links:
                        # Once a matching playable result is visible, make the
                        # relevant current links the decision surface. D1 still
                        # selects the title; repeated scrolling cannot outrank it.
                        route_options = selected_media_links
                        direct_route_actions = {key: key for key in selected_media_links}
            if (
                select_all
                and observation.focused_candidate
                and observation.focused_candidate in observation.candidates
                and observation.candidate_roles.get(observation.focused_candidate)
                in {"textbox", "searchbox", "textarea", "contenteditable"}
                and not observation.focused_text_selected_all
                and "key:ctrl-a" in choices
            ):
                # The current focus is already a usable target. Present the
                # specific reversible shortcut and clarification only; unrelated
                # Enter/Delete/navigation keys otherwise compete with Ctrl+A.
                route_options = {
                    "key:ctrl-a": choices["key:ctrl-a"][0],
                    "ask_user": "Ask the user only if the focused text control is not the intended target.",
                }
                direct_route_actions = {"key:ctrl-a": "key:ctrl-a"}
            recovery_search_ids = [
                choice_id for choice_id in ("navigate-search-google", "navigate-search-youtube")
                if choice_id in route_options
            ]
            search_recovery_instruction = (
                "The previous search did not expose usable results. The original goal remains clear. "
                "Choose the most suitable one of the offered alternate-provider actions "
                f"({', '.join(recovery_search_ids)}). If the user asked for a playable song or video and YouTube is offered, "
                "choose YouTube unless the current evidence gives a concrete reason it cannot help. "
                "Do not ask for an exact title or site when the user's description is enough to find a suitable item. "
                "Search is an intermediate step, not task completion."
                if recovery_search_ids and history and attempted_search_sites and current_search_is_sparse
                else ""
            )
            explicit_search_instruction = ""
            explicit_query = explicit_search_query(goal)
            explicit_provider = explicit_search_site(goal)
            current_url = urlsplit(observation.url)
            current_query_values = {
                " ".join(value.split()).casefold()
                for key, value in parse_qsl(current_url.query, keep_blank_values=True)
                if key.casefold() in _SEARCH_QUERY_KEYS
            }
            search_already_navigating = bool(
                explicit_query
                and " ".join(explicit_query.split()).casefold() in current_query_values
            )
            if (
                observation.is_loading and explicit_query and search_already_navigating
                and "wait-load" in offered
            ):
                route_options = {"wait-load": offered["wait-load"][0]}
                direct_route_actions = {"wait-load": "wait-load"}
            elif (
                observation.is_loading and explicit_query and not search_already_navigating
                and "stop-loading" in offered
            ):
                # A new goal-directed search supersedes the old page load. Keep
                # the decision with D1, but remove choices that only repeat or
                # wait on the obsolete navigation.
                route_options = {"stop-loading": offered["stop-loading"][0]}
                direct_route_actions = {"stop-loading": "stop-loading"}
            if explicit_query:
                provider_clause = (
                    f"The user specifically named {explicit_provider.title()} as the search provider; "
                    "choose that offered provider when it is available. "
                    if explicit_provider else
                    "The user explicitly asked for a web search; choose one offered search provider, since the user need not name one. "
                )
                explicit_search_instruction = (
                    f"The explicit search query is {explicit_query!r}. "
                    + provider_clause
                    + "This is a clear browser request, not a reason to reload the unrelated current page or ask what to search. "
                )
            explicit_scroll = explicit_scroll_direction(goal)
            explicit_scroll_instruction = (
                f"The user explicitly asked to scroll the page viewport to the {explicit_scroll}. "
                f"Choose the offered scroll-{explicit_scroll} action to move the viewport; do not navigate or search, "
                "and do not substitute a one-viewport scroll. "
                if explicit_scroll else ""
            )
            named_destination_instruction = (
                f"The user explicitly named the destination page {named_destination!r}. "
                "If the current page contains related content, a relevant section, or a plausible navigation route, "
                "inspect the current page or scroll before leaving it; otherwise use an offered web-search action. "
                "The user does not need to provide an exact URL. "
                if named_destination else ""
            )
            route_request = build_systemone_request(
                goal,
                # Every decision receives the same visual and DOM observation;
                # Omni must be able to use visual evidence even when selecting
                # the operation group rather than an exact page target.
                observation,
                route_options,
                history,
                decision_context=model_context,
                instructions=(
                    (
                        "The D1 microphone-intent check already approved this original utterance as a browser request. "
                        "Do not repeat that classification; decide the next browser operation from the original request and current observation. "
                    )
                    if voice_intent_approved
                    else (
                        "The user submitted this as a direct text browser request. Treat it as intentional; "
                        "do not reclassify it as incidental conversation or ask whether it is a browser request. "
                        "Choose a concrete next browser action from the current observation. "
                    )
                ) + explicit_search_instruction + explicit_scroll_instruction + named_destination_instruction + (
                    "For a browser request, choose the exact offered action when listed, including the requested scroll direction. "
                "When exactly one offered type_text action targets the named visible text field or editor and the user supplied exact text to enter or replace, treat the request as clear and choose that action rather than ask_user. Ask only if the target or text is genuinely missing or ambiguous. Do not submit the form or press Enter unless requested. "
                    "When only a category is offered, choosing it opens its exact actions in the next decision. "
                    "If the requested page or section is already represented by a visible matching link or control, "
                    "choose that exact action when offered, or choose the offered visible-link or current-page route. "
                    "A request naming the current site does not mean a new web search is needed. "
                    "Choose the group that matches the user's intended browser outcome. "
                    "If scrolling was requested to reveal an element for another operation, use the element as soon as it is visible. "
                    "Prioritize the original user request; a machine translation may be inaccurate. "
                    "Filling a visible page field changes the current page; it is not a web search, even if the field is labeled Search. "
                    "For explicit play, pause, stop, seek, mute, or volume requests, choose an exact offered media operation for the matching player. "
                    "Never click a video or audio element to control playback; clicking can toggle or change state unpredictably. "
                    "Search providers are alternatives for the same user goal: for a requested playable song or video, prefer an offered media-focused provider because it exposes playable items; for general information or webpages, prefer a broad web search. "
                    "This is a preference, not a fixed route: use the current page when it directly supports the goal, and choose another offered route when the current evidence makes it more useful. "
                    "For a clear requested outcome whose content is not on the current page, choose search/navigation when offered; "
                    "absence of the target from the current page alone is not a reason to ask the user. "
                    "A broad discovery or media-finding goal does not require a named site; when the requested content is absent "
                    "from the current page, use an offered search/navigation action as an exploratory step. "
                    "For a request to find, locate, or open a specific webpage that is not visible on the current page, "
                    "choose between relevant current-page links, scrolling to inspect a related document, and web search "
                    "based on the current page evidence; use web search when the current page offers no useful route. "
                    "Do not choose reload to discover new information: reload is only useful when the current page failed to load "
                    "or its existing content is stale. A generic or unrelated visible link is not the requested destination. "
                    "The user may intentionally delegate choosing an item by its type or qualities; do not ask for an exact title when the stated description is sufficient to find a suitable choice. "
                    "Do not search for a topic that is only mentioned in passing or when the requested target is already visible. "
                    "Choose ask_user for greetings, statements, unclear speech, or when missing required details make even a general search unhelpful. "
                    "Do not choose finish merely because a requested target is visible; for an explicit click, "
                    "typing, scroll, key, or media operation, choose the operation unless current state proves it happened."
                    + (" " + search_recovery_instruction if search_recovery_instruction else "")
                ),
            )
            route_choice = decide_with_trace(route_request, route_options, "operation-group")
            if route_choice.choice_id not in route_options:
                raise ValueError(
                    f"D1 returned a route that was not offered: {route_choice.choice_id!r}; "
                    f"offered routes: {list(route_options)!r}"
                )
            route_raw = dict(route_choice.raw_response)
            if route_choice.choice_id in direct_route_actions:
                selected_action = offered[direct_route_actions[route_choice.choice_id]][1]
                if selected_action.observation_id != observation.observation_id:
                    raise ValueError("offered action is not bound to the current observation")
                return finalizer.finalize_selected_action(
                    selected_action,
                    route_choice,
                    {"action": route_raw, "calls": calls},
                    route_options[route_choice.choice_id],
                )
            selected_group = next(
                (group for group, route_id in route_keys.items() if route_id == route_choice.choice_id),
                route_choice.choice_id.removeprefix("route:"),
            )
            if route_choice.choice_id in {"ask_user", "finish"}:
                control_id = route_choice.choice_id.replace("_", "-")
                selected_action = offered[control_id][1]
                return finalizer.preserve_intent_approval(
                    _action_with_decision(selected_action, route_choice, {"route": route_raw, "calls": calls})
                )
            selected_offers = dict(grouped[selected_group])
            # Keep concrete actions that were offered at the route level and
            # belong to the selected family. The model may choose the family
            # instead of that action; its exact-action follow-up must still be
            # able to select the same candidate.
            selected_route_actions = {
                choice_id: grouped[selected_group][choice_id]
                for choice_id in route_options
                if choice_id in grouped[selected_group]
            }
            selected_offers.update(selected_route_actions)
        else:
            selected_group = next(iter(grouped), None)
            selected_offers = dict(grouped.get(selected_group, {}))

        # Clarification and proposed completion remain available after routing to an
        # operational group. They are model choices, never automatic substitutions.
        for control_id in ("ask-user", "finish"):
            if control_id in offered:
                selected_offers[control_id] = offered[control_id]
        if selected_group == "address" and named_destination and any(
            action.action_type == "navigate" and action.parameters.get("mode") == "search"
            for _description, action in selected_offers.values()
        ):
            # The explicitly named page is enough information to search for it.
            # Keep D1 choosing the provider/query while avoiding a dead-end
            # clarification choice at the address-action stage.
            selected_offers.pop("ask-user", None)
        if not selected_offers:
            raise ValueError("selected action group has no available actions")
        visible_target_count = len({
            action.target_id
            for _description, action in selected_offers.values()
            if action.target_id is not None
        })
        selected_offers, omitted_targets = _bound_target_action_choices(
            selected_offers,
            observation,
            goal=goal,
            priority_target_ids=tuple(
                action.target_id
                for _description, action in selected_route_actions.values()
                if action.target_id is not None
            ),
            priority_action_ids=tuple(selected_route_actions),
        )
        descriptions = {choice_id: description for choice_id, (description, _) in selected_offers.items()}
        decision_context = (
            f"D1 selected the {selected_group!r} operation group. Choose one exact action from this group. "
            "For a request to enter text into a visible field, the Replace text action focuses the "
            "field and enters the value. Clicking the field alone leaves its text unchanged."
            if route_choice is not None
            else None
        )
        action_instructions = None
        if selected_group == "address" and any(
            action.action_type == "navigate" and action.parameters.get("mode") == "search"
            for _description, action in selected_offers.values()
        ):
            search_guidance = (
                "The user explicitly asked for a web search, and the search query is present in the offered actions. "
                "Choose the provider and query that best advance the original goal; the user does not need to name a search provider. "
                "Ask for clarification only if the goal or essential search terms are genuinely missing."
                if explicit_search_query(goal)
                else "If the requested content is not on the current page, a descriptive search query is enough to find it; an exact URL is not required. "
                "Treat web search as an exploratory step, then inspect results for the requested content. "
                "Choose the provider and query that best advance the original goal; the user does not need to name a search provider. "
                "Ask for clarification only if the goal or essential search terms are genuinely missing."
            )
            named_search_guidance = (
                f" The requested destination page is {named_destination!r}. Use the available descriptive search to locate it "
                "without asking the user for an exact URL."
                if named_destination else ""
            )
            decision_context = " ".join(filter(None, (
                decision_context,
                search_guidance,
                named_search_guidance,
            )))
            action_instructions = (
                "You are choosing the exact action within the browser address-bar operation. "
                "Select one offered URL or search action that best advances the user's original goal. "
                "Search is a valid way to find a page whose exact URL is not known, and the user does not need to name a search provider. "
                "Ask for clarification only when none of the offered destinations or search queries can reasonably help."
                + named_search_guidance
            )
        if omitted_targets:
            omission_context = (
                f"The page has {visible_target_count} "
                f"visible target(s), but only a spatially and role-diverse subset of up to {_MAX_TARGET_ACTION_CHOICES} "
                f"target actions is listed here; {omitted_targets} target(s) have no individual DOM action in this choice. "
                "The screenshot grid remains available for visible targets, or scroll and observe again. "
                "Do not assume an unlisted target is absent from the page."
            )
            decision_context = " ".join(filter(None, (decision_context, omission_context)))
        if explicit_playback:
            paused_players = [
                observation.candidate_descriptions.get(candidate_id, candidate_id)
                for candidate_id in observation.candidates
                if observation.candidate_roles.get(candidate_id) in {"video", "audio"}
                and observation.candidate_media_state.get(candidate_id, {}).get("paused") is True
            ]
            if paused_players:
                player_context = (
                    "The fresh observation shows this paused player already open: "
                    + "; ".join(paused_players[:3])
                    + ". Compare its page title and visible content with the requested media. "
                    "If it matches, choose the offered play operation instead of searching or navigating again."
                )
                decision_context = " ".join(filter(None, (decision_context, player_context)))
        if voice_intent_approved:
            action_instructions = (
                "The original microphone utterance has already passed D1's browser-intent decision. "
                "Do not reclassify it as incidental conversation or ask whether it is a browser request. "
                "Choose the exact offered action that best advances the original goal from this fresh observation. "
                "Use search when the requested content is not on the current page, and prefer wait while a requested page is loading. "
                "Do not act on unrelated visible targets. Choose finish only when the independent goal condition appears satisfied; "
                "ask the user only when the remaining target or required detail is genuinely unclear."
            )
        request = build_systemone_request(
            goal,
            observation,
            descriptions,
            history,
            instructions=action_instructions,
            decision_context=" ".join(part for part in (model_context, decision_context) if part) or None,
        )
        selected = decide_with_trace(request, descriptions, "exact-action")
        # Defensive second check for injected/mock clients as well as the HTTP client.
        if selected.choice_id not in selected_offers:
            raise ValueError(
                f"D1 returned a choice that was not an offered choice: {selected.choice_id!r}"
            )
        action = selected_offers[selected.choice_id][1]
        if action.observation_id != observation.observation_id:
            raise ValueError("offered action is not bound to the current observation")
        trace: dict[str, Any] = {"action": dict(selected.raw_response), "calls": calls}
        if route_raw:
            trace["route"] = route_raw
        return finalizer.finalize_selected_action(
            action, selected, trace, selected_offers[selected.choice_id][0]
        )

def _action_group(action: Action, observation: Observation | None = None) -> str:
    if action.action_type in {"ask_user", "finish"}:
        return action.action_type.replace("_", "-")
    if action.action_type == "click" and action.target_id and observation is not None:
        role = observation.candidate_roles.get(action.target_id)
        if role == "link":
            return "page_links"
        if role == "button":
            return "page_buttons"
    if action.action_type == "navigate":
        return "address"
    if action.action_type == "scroll":
        return "scroll"
    if action.action_type == "media":
        return "media"
    if action.action_type == "wait":
        return "wait"
    if action.action_type in {"browser_back", "browser_forward", "reload", "stop_loading"}:
        return "history"
    if action.action_type == "click" and not action.target_id and "coordinate" in action.parameters:
        return "visual"
    return "page"


def _action_with_decision(action: Action, choice: D1Choice, raw_trace: Mapping[str, Any]) -> Action:
    trace = json.dumps(_redact_model_paths(raw_trace), ensure_ascii=False, separators=(",", ":"))
    return Action(
        action_type=action.action_type,
        observation_id=action.observation_id,
        target_id=action.target_id,
        parameters={**action.parameters, "decision_confidence": choice.confidence},
        raw_response=trace,
    )
