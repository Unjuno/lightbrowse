"""Verify completed browser goals against fresh observed state."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, parse_qsl, urlsplit

from .agent_loop_types import GoalCheck, Observation
from .goal_language import (
    SEARCH_HOSTS,
    SEARCH_RESULT_HOSTS,
    _EN_SUBMISSION_CONFIRMATION,
    _JA_SELECT_OPTION,
    _JA_SUBMISSION_CONFIRMATION,
    _JA_UNQUOTED_SELECT_OPTION,
    _MEDIA_GOALS,
    _MEDIA_VOLUME,
    _NEGATED_MEDIA,
    _NEGATED_SCROLL,
    _SCROLL_BOTTOM,
    _SCROLL_TOP,
    _SEEK_BACK,
    _SEEK_FORWARD,
    _SUBMISSION_INTENT,
    _TARGET_SYNONYMS,
    _URL,
    explicit_history_step,
    explicit_media_volume,
    explicit_search_query,
    explicit_search_site,
    explicit_url,
    form_value_postconditions,
    is_select_all_request,
    matches_destination,
    named_open_target,
    needs_playback_sample,
    normalized_target_terms,
    text_entry_postcondition,
)


def _is_search_results_page(url: str) -> bool:
    location = urlsplit(url)
    host = (location.hostname or "").casefold()
    search_params = parse_qs(location.query)
    return (
        host in SEARCH_RESULT_HOSTS
        and (
            location.path.casefold().rstrip("/")
            in {"/search", "/results", "/html", "/web", "/w/index.php"}
            or host in {"duckduckgo.com", "www.duckduckgo.com"}
        )
        and bool(set(search_params) & {"q", "query", "search", "search_query"})
    )


class LiveGoalVerifier:
    """Verify a limited set of explicit goals from independent browser evidence."""

    def __init__(self) -> None:
        self._active_goal: str | None = None
        self._initial_status_messages: tuple[str, ...] | None = None
        self._history_destination: tuple[int, str] | None = None
        self._initial_seek_id: str | None = None
        self._reload_baseline: tuple[str, int] | None = None
        self._stop_baseline: int | None = None
        self._initial_url: str | None = None

    def begin_goal(self, goal: str) -> None:
        """Reset per-goal baseline so old page feedback cannot satisfy a new task."""
        self._active_goal = goal
        self._initial_status_messages = None
        self._history_destination = None
        self._initial_seek_id = None
        self._reload_baseline = None
        self._stop_baseline = None
        self._initial_url = None

    def check(self, goal: str, observation: Observation) -> GoalCheck:
        if goal != self._active_goal:
            self.begin_goal(goal)
        first_observation = self._initial_status_messages is None
        if first_observation:
            self._initial_url = observation.url
            self._initial_status_messages = tuple(
                self._normalize_status(message) for message in observation.status_messages
            )
            self._initial_seek_id = observation.media_seek.observation_id if observation.media_seek else None

        # Validate an explicit destination before any single-action verifier can
        # return. Otherwise a compound request such as "open this URL and select
        # all" could be marked complete on the right action but wrong page.
        destination = explicit_url(goal)
        if destination:
            if observation.is_loading or observation.page_load_failed:
                return GoalCheck(False, "requested page has not loaded successfully")
            destination_matched = matches_destination(observation.url, destination)
            if (not destination_matched and observation.original_history_url
                    and matches_destination(observation.original_history_url, destination)):
                return GoalCheck(
                    False,
                    "The requested address redirected to a different URL. Confirm the page shown.",
                    requires_user=True,
                )
            if not destination_matched:
                return GoalCheck(False, "current URL does not match the requested destination")

        if re.fullmatch(
            r"(?:このページを)?(?:再読み込み|リロード)して(?:ください)?"
            r"|(?:このページを)?もう一度読み込んで(?:ください)?"
            r"|(?:please )?reload(?: (?:the|this|current) page)?",
            goal.strip().rstrip("。.!！"), re.I,
        ):
            if first_observation:
                self._reload_baseline = (observation.url, observation.successful_page_loads)
            url, loads = self._reload_baseline or (observation.url, observation.successful_page_loads)
            reached = (observation.url == url and observation.successful_page_loads > loads
                       and not observation.is_loading and not observation.page_load_failed)
            return GoalCheck(reached, f"the original page finished another successful load: {reached}")

        if re.fullmatch(
            r"(?:ページの)?読み込みを(?:止めて|停止して)(?:ください)?"
            r"|(?:please )?stop (?:loading(?: the page)?|the (?:current )?page load)",
            goal.strip().rstrip("。.!！"), re.I,
        ):
            if first_observation and observation.is_loading:
                self._stop_baseline = observation.load_attempt
            reached = (
                self._stop_baseline is not None
                and observation.stopped_load_attempt == self._stop_baseline == observation.load_attempt
                and not observation.is_loading
            )
            return GoalCheck(reached, f"the active load was cancelled: {reached}")

        seek_back = _SEEK_BACK.fullmatch(goal.strip())
        seek_forward = _SEEK_FORWARD.fullmatch(goal.strip())
        if seek_back or seek_forward:
            seek = observation.media_seek
            if len(observation.candidate_media_state) > 1:
                return GoalCheck(False, "multiple visible players match the seek request", verifiable=False)
            if not observation.candidate_media_state or seek is None or seek.observation_id == self._initial_seek_id:
                return GoalCheck(False, "no new seek has been observed")
            if (goal.startswith(("動画", "映像")) and seek.role != "video") or (
                goal.startswith("音声") and seek.role != "audio"
            ):
                return GoalCheck(False, "the seek affected a different kind of player")
            expected = max(0, seek.origin + (-10 if seek_back else 10))
            if seek.duration is not None:
                expected = min(seek.duration, expected)
            matched = abs(seek.position - expected) < 0.25
            return GoalCheck(matched, f"observed seek matches the requested direction and distance: {matched}")

        history_step = explicit_history_step(goal)
        if history_step:
            adjacent_url = observation.previous_history_url if history_step < 0 else observation.next_history_url
            if first_observation and observation.history_index is not None and adjacent_url:
                self._history_destination = (observation.history_index + history_step, adjacent_url)
            reached = self._history_destination is not None and (
                observation.history_index, observation.url
            ) == self._history_destination
            direction = "previous" if history_step < 0 else "next"
            return GoalCheck(reached, f"original {direction} history entry reached: {reached}")

        option_request = _JA_SELECT_OPTION.fullmatch(goal.strip())
        unquoted_option_request = _JA_UNQUOTED_SELECT_OPTION.fullmatch(goal.strip())
        if option_request:
            value, target = option_request.groups()
        elif unquoted_option_request:
            target, value = unquoted_option_request.groups()
        else:
            value = target = None
        if value is not None and target is not None:
            terms = normalized_target_terms(target.strip().removesuffix("欄"))
            matching_fields = [
                candidate_id for candidate_id, description in observation.candidate_descriptions.items()
                if terms and observation.candidate_roles.get(candidate_id) == "combobox"
                and all(term in description.casefold() for term in terms)
            ]
            matched = len(matching_fields) == 1 and observation.form_values.get(matching_fields[0]) == value.strip()
            return GoalCheck(matched, f"requested option is selected in the unique matching field: {matched}")

        form_conditions = form_value_postconditions(goal)
        if form_conditions and explicit_url(goal) is None and not _SUBMISSION_INTENT.search(goal):
            used_fields: set[str] = set()
            condition_results: list[bool] = []
            evidence: list[str] = []
            for target, expected_value in form_conditions:
                terms = normalized_target_terms(target.removesuffix("欄"))
                matches = [
                    candidate_id
                    for candidate_id, description in observation.candidate_descriptions.items()
                    if candidate_id in observation.form_values
                    and candidate_id not in used_fields
                    and terms
                    and all(term in (
                        description.casefold()
                        .replace("searchbox", "search box")
                        .replace("textbox", "text box")
                    ) for term in terms)
                ]
                exact_match = len(matches) == 1
                if exact_match:
                    candidate_id = matches[0]
                    used_fields.add(candidate_id)
                    exact_match = observation.form_values[candidate_id] == expected_value
                condition_results.append(exact_match)
                evidence.append(f"{target!r} has the requested value: {exact_match}")
            matched = bool(condition_results) and all(condition_results)
            return GoalCheck(matched, "; ".join(evidence))

        if is_select_all_request(goal):
            return GoalCheck(
                bool(observation.focused_candidate and observation.focused_text_selected_all),
                "all text in the focused field is selected" if observation.focused_text_selected_all
                else "the focused field is not fully selected",
            )

        text_entry = text_entry_postcondition(goal)
        media_request = _URL.sub("", goal)
        has_media_postcondition = any(pattern.search(media_request) for pattern, _, _ in _MEDIA_GOALS)
        has_media_postcondition = has_media_postcondition or explicit_media_volume(media_request) is not None
        has_scroll_postcondition = (
            _SCROLL_BOTTOM.search(goal) is not None or _SCROLL_TOP.search(goal) is not None
        )
        has_search_postcondition = explicit_search_query(goal) is not None
        if destination:
            has_follow_up_postcondition = (
                text_entry is not None
                or bool(form_value_postconditions(goal))
                or has_media_postcondition
                or has_scroll_postcondition
                or has_search_postcondition
                or bool(_SUBMISSION_INTENT.search(goal))
            )
            if not has_follow_up_postcondition:
                has_unparsed_clause = bool(re.search(
                    r"\s+\b(?:and|then|after)\b|それから|その後|そして|してから",
                    goal,
                    re.IGNORECASE,
                ))
                if has_unparsed_clause:
                    return GoalCheck(
                        False,
                        "the requested URL is open, but another goal clause has no supported independent check",
                        verifiable=False,
                    )
                return GoalCheck(
                    True,
                    "current URL matches the requested destination: True",
                )

        query = explicit_search_query(goal)
        if query and text_entry is None:
            if observation.is_loading or observation.page_load_failed:
                return GoalCheck(False, "search page has not loaded successfully")
            page_text = observation.dom_summary.casefold()
            if (
                "unfortunately, bots use duckduckgo too" in page_text
                or "our systems have detected unusual traffic" in page_text
            ):
                return GoalCheck(False, "search provider requires human verification", requires_user=True)
            actual = urlsplit(observation.url)
            site = explicit_search_site(goal)
            if site and actual.hostname != SEARCH_HOSTS[site]:
                return GoalCheck(False, "the requested search site is not open")
            query_params = parse_qs(actual.query)
            actual_queries = [
                value
                for key, values in query_params.items()
                if key.casefold() in {"q", "query", "search", "search_query", "k"}
                for value in values
            ]
            normalized_goal = " ".join(query.casefold().split())
            matched = any(
                " ".join(value.casefold().split()) == normalized_goal
                for value in actual_queries
            )
            if matched and not needs_playback_sample(goal):
                return GoalCheck(
                    True,
                    "explicit web-search query postcondition: requested query appears in the current URL: True",
                )
            if _is_search_results_page(observation.url):
                return GoalCheck(
                    False,
                    "search results are open; the requested media has not been opened and verified as playing",
                )

        if text_entry:
            if _SUBMISSION_INTENT.search(goal):
                confirmation = self._submission_confirmation(goal)
                if confirmation:
                    expected_status = self._normalize_status(confirmation)
                    current_statuses = tuple(
                        self._normalize_status(message)
                        for message in observation.status_messages
                    )
                    newly_visible = (
                        expected_status not in (self._initial_status_messages or ())
                        and expected_status in current_statuses
                    )
                    return GoalCheck(
                        newly_visible,
                        "explicit submission confirmation appeared in a visible status/alert "
                        f"after the request began: {newly_visible}",
                    )
                # A URL change proves navigation, not that the submitted data was
                # accepted. Without an explicit success condition, keep the result
                # unverified and ask the user after a completed navigation.
                navigated_after_submit = (
                    bool(self._initial_url)
                    and observation.url != self._initial_url
                    and not observation.is_loading
                    and not observation.page_load_failed
                    and not observation.url.startswith(("about:", "data:"))
                )
                return GoalCheck(
                    False,
                    "the submission has no explicit success condition; "
                    + ("the page navigated, so confirm the outcome" if navigated_after_submit
                       else "specify a success message or confirm the outcome"),
                    verifiable=False,
                    requires_user=navigated_after_submit,
                )
            expected_value, requested_target = text_entry
            target_terms = normalized_target_terms(_TARGET_SYNONYMS.get(requested_target, requested_target.removesuffix("欄")))
            matches = []
            if target_terms:
                for candidate_id, description in observation.candidate_descriptions.items():
                    normalized_description = (
                        description.casefold()
                        .replace("searchbox", "search box")
                        .replace("textbox", "text box")
                    )
                    if (
                        candidate_id in observation.form_values
                        and all(term in normalized_description for term in target_terms)
                    ):
                        matches.append(candidate_id)
            matched = len(matches) == 1 and observation.form_values[matches[0]] == expected_value
            return GoalCheck(
                matched,
                f"exact requested text appears in one matching visible field: {matched}",
            )

        scroll_bottom = _SCROLL_BOTTOM.search(goal)
        if scroll_bottom:
            if _NEGATED_SCROLL.search(goal[max(0, scroll_bottom.start() - 20):scroll_bottom.end() + 16]):
                return GoalCheck(False, "negated scroll request has no positive postcondition", verifiable=False)
            viewport_height = observation.viewport_size[1] if observation.viewport_size else 0
            reached = (
                observation.scroll_height > viewport_height
                and observation.scroll_y + viewport_height >= observation.scroll_height - 4
            )
            return GoalCheck(reached, f"current viewport reaches page bottom: {reached}")

        scroll_top = _SCROLL_TOP.search(goal)
        if scroll_top:
            if _NEGATED_SCROLL.search(goal[max(0, scroll_top.start() - 20):scroll_top.end() + 16]):
                return GoalCheck(False, "negated scroll request has no positive postcondition", verifiable=False)
            reached = observation.scroll_y <= 4
            return GoalCheck(reached, f"current viewport reaches page top: {reached}")

        target = named_open_target(goal)
        terms = normalized_target_terms(target) if target else ()
        if terms:
            if observation.is_loading or observation.page_load_failed:
                return GoalCheck(False, "named destination has not loaded successfully")
            if _is_search_results_page(observation.url):
                return GoalCheck(False, "search results are open; the requested destination has not been opened")
            page_identity = " ".join(
                f"{observation.url} {observation.title}".casefold().split()
            )
            matched_terms = tuple(term for term in terms if term in page_identity)
            matched = len(matched_terms) == len(terms)
            return GoalCheck(
                matched,
                f"explicit destination tokens in current URL/title: {len(matched_terms)}/{len(terms)}",
            )

        media_mentions = []
        for pattern, property_name, expected in _MEDIA_GOALS:
            media_mentions.extend(
                (match.start(), match.end(), property_name, expected)
                for match in pattern.finditer(media_request)
            )
        volume = explicit_media_volume(media_request)
        if volume is not None:
            volume_match = _MEDIA_VOLUME.search(media_request)
            media_mentions.append((volume_match.start(), volume_match.end(), "volume", volume / 100))
        if media_mentions:
            media_mentions.sort()
            position, end, property_name, expected = media_mentions[-1]
            if _NEGATED_MEDIA.search(media_request[max(0, position - 12) : end + 12]):
                return GoalCheck(
                    False,
                    "negated media request has no positive postcondition",
                    verifiable=False,
                )
            labels = re.findall(r'[「『"“]([^「『」』"“”]+)[」』"”]', goal)
            if len(labels) > 1:
                return GoalCheck(False, "multiple media labels were requested", verifiable=False)
            requested_label = self._normalize_status(labels[0]) if labels else None
            media_goal = re.sub(r'[「『"“][^「『」』"“”]+[」』"”]', "", goal)
            requested_roles = set()
            if re.search(r"動画|映像|\bvideo\b", media_goal, re.I):
                requested_roles.add("video")
            if re.search(r"音声|\baudio\b", media_goal, re.I):
                requested_roles.add("audio")
            if re.search(r"曲|音楽", media_goal):
                requested_roles.update({"audio", "video"})
            matching_media_states = []
            for key, state in observation.candidate_media_state.items():
                role = observation.candidate_roles.get(key)
                if requested_roles and role and role not in requested_roles:
                    continue
                if requested_label is not None:
                    description = observation.candidate_descriptions.get(key, "")
                    label = description.partition(" media_state=")[0].partition(" ")[2]
                    if self._normalize_status(label) != requested_label:
                        continue
                matching_media_states.append(state)
            if len(matching_media_states) > 1:
                primary_states = [state for state in matching_media_states if state.get("primary") is True]
                if len(primary_states) == 1:
                    matching_media_states = primary_states
                else:
                    return GoalCheck(False, "multiple visible media elements match the request", verifiable=False)
            media_values = []
            for state in matching_media_states:
                value = state.get(property_name)
                if destination and property_name == "paused" and expected is False and state.get("clockAdvanced") is not True:
                    value = None
                media_values.append(value)
            actual = media_values[0] if len(media_values) == 1 else None
            if property_name == "volume":
                matched = type(actual) in (float, int) and abs(actual - expected) < 0.001
            else:
                matched = actual is expected
            return GoalCheck(
                matched,
                f"visible media {property_name}={expected}: {matched}",
            )

        return GoalCheck(
            False,
            "no supported independent postcondition could be compiled from this free-form request",
            verifiable=False,
        )

    @staticmethod
    def _normalize_status(value: str) -> str:
        return " ".join(value.casefold().split())

    @staticmethod
    def _submission_confirmation(goal: str) -> str | None:
        match = _EN_SUBMISSION_CONFIRMATION.search(goal) or _JA_SUBMISSION_CONFIRMATION.search(goal)
        if not match:
            return None
        value = next((group for group in match.groups() if group is not None), "").strip()
        return value or None
