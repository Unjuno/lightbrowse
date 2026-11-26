"""Adapter for Liquid AI D1's typed-choice `/v1/systemone` API."""

from __future__ import annotations

import base64
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from typing import Any, Callable, Literal, Mapping
from urllib.parse import urlsplit, urlunsplit

from .agent_loop import Action, AgentStep, GoalCheck, Observation
from .live_goal_verifier import is_select_all_request, named_open_target, requests_media_discovery


@dataclass(frozen=True)
class D1Choice:
    choice_id: str
    confidence: float | None
    output_tokens: int | None
    raw_response: Mapping[str, Any]


def build_systemone_request(
    goal: str,
    observation: Observation,
    action_options: Mapping[str, str],
    history: tuple[AgentStep, ...] = (),
    *,
    instructions: str | None = None,
    decision_context: str | None = None,
) -> dict[str, Any]:
    """Build a typed decision request; this code offers choices but never selects one."""
    if not goal.strip():
        raise ValueError("goal must not be empty")
    if not action_options:
        raise ValueError("at least one action must be offered")
    if any(not key.strip() or not value.strip() for key, value in action_options.items()):
        raise ValueError("action ids and descriptions must not be empty")

    state: dict[str, Any] = {
        "goal": goal,
        # The UUID remains an application trace/freshness token but is deliberately
        # omitted from model input so arbitrary identifiers do not perturb decisions.
        "observation": "current",
        "url": _safe_model_url(observation.url),
        "title": observation.title,
        "page_status": "loading" if observation.is_loading else (
            "load_failed" if observation.page_load_failed else "ready"
        ),
        # Typed criteria already describe the available actions. Avoid repeating
        # the full control catalog and IDs in the model's token budget.
        "dom_summary": observation.dom_summary.partition("\nVisible actionable elements (")[0],
        "recent_actions": [
            {
                "action_type": step.action.action_type,
                "target_id": step.action.target_id,
                "result": step.result.message if step.result else None,
                "validation_error": step.validation_error,
                "url_after": _safe_model_url(step.observation_after.url) if step.observation_after else None,
                "scroll_change_px": (
                    round(step.observation_after.scroll_y - step.observation_before.scroll_y)
                    if step.action.action_type == "scroll" and step.observation_after else None
                ),
            }
            for step in history[-5:]
        ],
    }
    if decision_context:
        state["decision_context"] = decision_context
    request: dict[str, Any] = {
        "state": state,
        "questions": {
            "next_action": {
                "type": "choice",
                "instructions": instructions or (
                    "Choose exactly one action that advances the user's browser goal from this current observation. "
                    "First decide whether the utterance actually requests a browser task. "
                    "Greetings, introductions, statements, and unclear ASR text are not search requests; choose ask_user for them. "
                    "Prefer a visible page link or control when it directly matches the requested destination. "
                    "Never act on an unrelated visible target. "
                    "Use a web search when it is needed to complete a clear request and the requested content is not available on the current page; "
                    "a request to find and play media implies discovering a suitable item unless the user says otherwise. "
                    "The user may intentionally delegate choosing an item by its type or qualities; do not require an exact title when the stated description is sufficient to find a suitable choice. "
                    "When page_status is loading, prefer wait for navigation to settle and then observe again; "
                    "do not ask for clarification solely because the requested page is still loading. "
                    "Use ask_user when the target or goal is ambiguous. "
                    "Choose finish only when the goal already appears complete; the app will "
                    "verify it independently. For an explicit interaction request, merely seeing "
                    "the target does not mean the requested interaction happened; choose the "
                    "interaction unless the current page visibly proves it is already complete."
                ),
                "criteria": dict(action_options),
            }
        },
    }
    if observation.screenshot is not None:
        encoded = base64.b64encode(observation.screenshot).decode("ascii")
        request["images"] = [f"data:{observation.screenshot_mime};base64,{encoded}"]
    return request


def parse_systemone_choice(
    response: Mapping[str, Any], offered_options: Mapping[str, str]
) -> D1Choice:
    """Validate and return D1's choice without guessing or substituting a fallback."""
    try:
        answer = response["answers"]["next_action"]
        if answer.get("type") != "choice":
            raise ValueError("D1 response is not a typed choice")
        choice = answer["choice"]
    except (KeyError, TypeError) as exc:
        raise ValueError("D1 response is missing answers.next_action.choice") from exc
    if not isinstance(choice, str) or choice not in offered_options:
        raise ValueError(f"D1 returned a choice that was not an offered choice: {choice!r}")

    confidence = answer.get("confidence")
    if confidence is not None:
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise ValueError("D1 confidence must be numeric")
        confidence = float(confidence)
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("D1 confidence must be between 0 and 1")
    usage = response.get("usage", {})
    output_tokens = usage.get("output_tokens") if isinstance(usage, Mapping) else None
    if output_tokens is not None and (isinstance(output_tokens, bool) or not isinstance(output_tokens, int)):
        raise ValueError("D1 output_tokens must be an integer")
    return D1Choice(choice, confidence, output_tokens, dict(response))


def parse_systemone_noul(response: Mapping[str, Any], question_id: str) -> float:
    try:
        answer = response["answers"][question_id]
        if answer.get("type") != "noul":
            raise ValueError("D1 response is not a typed yes/no answer")
        probability = answer["noul"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"D1 response is missing answers.{question_id}.noul") from exc
    if isinstance(probability, bool) or not isinstance(probability, (int, float)):
        raise ValueError("D1 yes probability must be numeric")
    probability = float(probability)
    if not 0.0 <= probability <= 1.0:
        raise ValueError("D1 yes probability must be between 0 and 1")
    return probability


class D1SystemOneClient:
    """Small local HTTP client for llama.cpp; network access is limited to loopback."""

    def __init__(self, endpoint: str = "http://127.0.0.1:9932/v1/systemone", timeout: float = 120.0):
        try:
            parts = urlsplit(endpoint)
            port = parts.port
        except (TypeError, ValueError) as exc:
            raise ValueError("D1 endpoint must be a local /v1/systemone HTTP URL") from exc
        if (
            parts.scheme != "http"
            or parts.hostname not in {"127.0.0.1", "localhost"}
            or port is None
            or parts.path not in {"/v1/systemone", "/v1/systemone/"}
            or parts.username is not None
            or parts.password is not None
            or parts.query
            or parts.fragment
        ):
            raise ValueError("D1 endpoint must be a local /v1/systemone HTTP URL")
        self.endpoint = f"http://127.0.0.1:{port}{parts.path}"
        self.timeout = timeout

    def decide(self, request: Mapping[str, Any], offered_options: Mapping[str, str]) -> D1Choice:
        payload = self.request(request)
        return parse_systemone_choice(payload, offered_options)

    def request(self, request: Mapping[str, Any]) -> Mapping[str, Any]:
        body = json.dumps(request, ensure_ascii=False).encode("utf-8")
        http_request = urllib.request.Request(
            self.endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            opener = local_d1_opener()
            with opener.open(http_request, timeout=self.timeout) as response:
                payload = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            exc.close()
            raise RuntimeError(f"D1 local server returned HTTP {exc.code}") from None
        except urllib.error.URLError as exc:
            raise RuntimeError(f"D1 local server is unavailable: {exc.reason}") from exc
        if not isinstance(payload, Mapping):
            raise ValueError("D1 server response must be a JSON object")
        return payload


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Keep local inference requests from forwarding private page data elsewhere."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def local_d1_opener() -> urllib.request.OpenerDirector:
    """Connect directly to validated loopback endpoints without following redirects."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())


class D1GoalVerifier:
    """A distinct D1 typed yes/no pass; never trusts the planner's `finish` choice."""

    def __init__(
        self,
        client: D1SystemOneClient,
        threshold: float = 0.90,
        *,
        translate_goal: Callable[[str], str] | None = None,
    ) -> None:
        if not 0.5 < threshold <= 1.0:
            raise ValueError("goal verification threshold must be above 0.5 and at most 1")
        self.client = client
        self.threshold = threshold
        self.translate_goal = translate_goal

    def check(self, goal: str, observation: Observation) -> GoalCheck:
        model_goal = self.translate_goal(goal).strip() if self.translate_goal else goal
        visible_text = observation.dom_summary
        marker = "Page text (untrusted content):"
        if marker in visible_text:
            visible_text = visible_text.split(marker, 1)[1]
        visible_text = visible_text.split("Visible actionable elements (", 1)[0].strip()[:1200]
        request: dict[str, Any] = {
            "state": {
                "goal": goal,
                "original_user_goal": goal,
                "current_url": _safe_model_url(observation.url),
                "current_title": observation.title,
                "current_visible_page_text": visible_text,
            },
            "questions": {
                "goal_reached": {
                    "type": "noul",
                    "instructions": (
                        "Judge only the current browser state, not the previous action or its intended effect. "
                        "First determine whether the user's request specifies a browser outcome at all. "
                        "The original request is authoritative; any machine translation is auxiliary and may be inaccurate. "
                        "Greetings, acknowledgments, factual statements, comments, incomplete fragments, and unclear speech are not completed browser goals. "
                        "A short transcript or a page containing a related word is not evidence that a goal is complete. "
                        "For an unclear or non-actionable utterance, return false so the planner can ask the user what they want. "
                        "Compare the requested end result with the current URL, page title, visible page text, and screenshot. "
                        "Return true only when the user explicitly requested an outcome and current page evidence directly confirms that same outcome. "
                        "For example, opening a requested page requires seeing that destination in the current page state; "
                        "merely clicking a link is not enough."
                    ),
                    "criteria": {
                        "true": "Current page evidence directly confirms the user's requested end result.",
                        "false": "The requested end result is not yet clearly confirmed by current page evidence.",
                    },
                }
            },
        }
        if model_goal and model_goal != goal:
            request["state"]["translated_goal_for_reference"] = model_goal
        if observation.screenshot is not None:
            encoded = base64.b64encode(observation.screenshot).decode("ascii")
            request["images"] = [f"data:{observation.screenshot_mime};base64,{encoded}"]
        response = self.client.request(request)
        probability = parse_systemone_noul(response, "goal_reached")
        achieved = probability >= self.threshold
        return GoalCheck(
            achieved=achieved,
            evidence=f"separate D1 goal check p(true)={probability:.4f}; threshold={self.threshold:.2f}",
        )


def _safe_model_url(url: str) -> str:
    """Redact embedded data, credentials, query strings, and fragments before model input."""
    try:
        parts = urlsplit(url)
        scheme = parts.scheme.lower()
        if scheme in {"http", "https"} and parts.hostname:
            host = parts.hostname
            if ":" in host:
                host = f"[{host}]"
            if parts.port:
                host = f"{host}:{parts.port}"
            return urlunsplit((scheme, host, parts.path, "", ""))
        if scheme:
            return f"{scheme}:[redacted]"
    except ValueError:
        pass
    return "[redacted]"


class D1Planner:
    """Use D1 to select one offered action and map only its chosen ID back to an action."""

    def __init__(
        self,
        client: D1SystemOneClient,
        offer_actions: Callable[
            [Observation], Mapping[str, tuple[str, Action]]
        ],
        *,
        translate_goal: Callable[[str], str] | None = None,
        decision_context: str | None = None,
        require_intent_approval: bool = False,
        strategy: Literal["hierarchical", "flat"] = "hierarchical",
    ) -> None:
        if strategy not in {"hierarchical", "flat"}:
            raise ValueError("strategy must be 'hierarchical' or 'flat'")
        self._client = client
        self._offer_actions = offer_actions
        self._translate_goal = translate_goal
        if decision_context is not None and not decision_context.strip():
            raise ValueError("decision_context must not be empty when provided")
        self._decision_context = decision_context
        self._require_intent_approval = require_intent_approval
        self._strategy = strategy

    def decide(
        self, goal: str, observation: Observation, history: tuple[AgentStep, ...]
    ) -> Action:
        translated_goal = self._translate_goal(goal).strip() if self._translate_goal else None
        if self._translate_goal is not None and not translated_goal:
            raise ValueError("translated goal must not be empty")

        prior_approval = next((
            probability
            for step in reversed(history)
            if (probability := step.action.parameters.get("intent_approval_probability")) is not None
            and probability >= 0.5
        ), None)
        if self._require_intent_approval:
            if prior_approval is not None:
                resumed = D1Planner(
                    self._client,
                    self._offer_actions,
                    translate_goal=self._translate_goal,
                    decision_context=self._decision_context,
                    require_intent_approval=False,
                    strategy=self._strategy,
                ).decide(goal, observation, history)
                return replace(
                    resumed,
                    parameters={**resumed.parameters, "intent_approval_probability": prior_approval},
                )

        model_context_parts = [self._decision_context] if self._decision_context else []
        if prior_approval is not None:
            model_context_parts.append(
                f"D1 already approved this microphone-origin utterance as a browser request (p(true)={prior_approval:.4f}). "
                "Continue deciding the browser action from the original request and current observation; do not reclassify it as incidental conversation."
            )
        if self._translate_goal is not None:
            model_context_parts.append(
                f"Machine translation for reference only (possibly inaccurate): {translated_goal}. "
                f"Prioritize the original request (preserve exact user-provided text for typing): {goal}."
            )
        model_context = " ".join(model_context_parts) or None
        intent_probability = None
        voice_intent_approved = prior_approval is not None
        offered = self._offer_actions(observation)
        calls: list[dict[str, Any]] = []
        attempted_search_sites = {
            step.action.parameters.get("search_site")
            for step in history
            if step.action.action_type == "navigate" and step.action.parameters.get("mode") == "search"
        }
        attempted_alternate_search_sites = attempted_search_sites & {"google", "youtube"}
        has_generic_search = None in attempted_search_sites
        current_search_is_sparse = (
            sum(role == "link" for role in observation.candidate_roles.values()) <= 1
            and not any(role in {"video", "audio"} for role in observation.candidate_roles.values())
        )
        if attempted_alternate_search_sites and has_generic_search and current_search_is_sparse:
            generic_action = offered.get("navigate-search", (None, None))[1]
            offered.pop("navigate-search", None)
            offered.pop("navigate-search-google", None)
            offered.pop("navigate-search-youtube", None)
            remaining_search_sites = {"google", "youtube"} - attempted_alternate_search_sites
            if generic_action is not None:
                for site in sorted(remaining_search_sites):
                    if site == "youtube" and not requests_media_discovery(goal):
                        continue
                    offered[f"navigate-search-{site}"] = (
                        f"Search {site.title()} for the user's original goal as a remaining provider after sparse results; select it only if it is the best next step",
                        replace(generic_action, parameters={**generic_action.parameters, "search_site": site}),
                    )
            if any(key.startswith("navigate-search-") for key in offered):
                model_context = " ".join(filter(None, (
                    model_context,
                    "The last alternate search returned no visible media and at most one link. One unused, relevant provider is still available. "
                    "Choose that offered search only if it is more useful than the visible targets; otherwise ask the user. "
                    "Do not repeat a provider already tried.",
                )))
            else:
                model_context = " ".join(filter(None, (
                    model_context,
                    "The generic search and every relevant alternate provider returned no visible media and at most one link. "
                    "Do not start another search. Choose a clearly relevant visible target or ask the user to refine the request.",
                )))
        if history:
            previous_search = history[-1]
            if (
                previous_search.observation_after == observation
                and previous_search.action.action_type == "navigate"
                and previous_search.action.parameters.get("mode") == "search"
                and previous_search.action.parameters.get("search_site") is None
                and "navigate-search" in offered
                and sum(role == "link" for role in observation.candidate_roles.values()) <= 1
                and not any(role in {"video", "audio"} for role in observation.candidate_roles.values())
            ):
                generic_action = offered["navigate-search"][1]
                offered.pop("navigate-search")
                offered["navigate-search-google"] = (
                    "Search Google for the user's original goal because the previous web-search page exposed no usable results; this is one alternate-provider recovery option",
                    replace(generic_action, parameters={**generic_action.parameters, "search_site": "google"}),
                )
                if requests_media_discovery(goal):
                    offered["navigate-search-youtube"] = (
                        "Search YouTube for the user's original media-discovery goal because the previous web-search page exposed no usable results; this is one alternate-provider recovery option",
                        replace(generic_action, parameters={**generic_action.parameters, "search_site": "youtube"}),
                    )
        if self._require_intent_approval:
            if "ask-user" not in offered:
                raise ValueError("microphone intent gate requires an ask-user action")
            intent_request = {
                "state": {
                    "original_utterance": goal,
                    "reference_translation": translated_goal,
                    "input_origin": "continuous microphone, editable transcript may have been corrected",
                },
                "questions": {
                    "browser_request": {
                        "type": "noul",
                        "instructions": (
                            "Judge only whether this utterance explicitly asks the browser to perform an action. "
                            "Do not infer a request from the current webpage or topic keywords. "
                            "The speaker does not need to mention a browser or website: a clear imperative goal such as "
                            "finding a video, playing media, opening a page, searching for a topic, or entering text "
                            "is a browser request. In Japanese, phrases like 「動画を再生して」, 「この話題を調べて」, "
                            "and 「前のページに戻って」 are clear requests even without mentioning a browser. "
                            "Greetings, acknowledgments, ordinary conversation, statements, unrelated speech, "
                            "and unclear or incomplete phrases are false. Use the original Japanese utterance "
                            "as the source of truth; the machine translation is only a possibly inaccurate aid. "
                            "Machine translation may mistranslate short Japanese action verbs; do not reject an "
                            "otherwise clear request because its translation sounds awkward."
                        ),
                        "criteria": {
                            "true": "The speaker clearly asks this browser to search, navigate, select, type, scroll, control media, or achieve a web goal.",
                            "false": "The speaker did not clearly ask the browser to do something.",
                        },
                    }
                },
            }
            started = time.perf_counter()
            intent_response = self._client.request(intent_request)
            intent_probability = parse_systemone_noul(intent_response, "browser_request")
            intent_trace = {
                "type": "browser_request",
                "probability": intent_probability,
                "seconds": round(time.perf_counter() - started, 6),
            }
            calls.append(intent_trace)
            if intent_probability < 0.5:
                ask_action = offered["ask-user"][1]
                return Action(
                    action_type=ask_action.action_type,
                    observation_id=ask_action.observation_id,
                    target_id=ask_action.target_id,
                    parameters={**ask_action.parameters, "intent_approval_probability": intent_probability},
                    raw_response=json.dumps({"intent_approval": intent_trace}, separators=(",", ":")),
                )
            model_context_parts.append(
                "Prior D1 voice-intent check approved this as a browser request "
                f"(p(true)={intent_probability:.4f}). Now choose a concrete next action from the current page; "
                "do not repeat the general intent check. If the request is a broad discovery goal, an available "
                "general web search is a valid first action; ask the user only when missing details make every "
                "available action unhelpful or ambiguous."
            )
            model_context = " ".join(model_context_parts)
            voice_intent_approved = True

        def preserve_intent_approval(action: Action) -> Action:
            if not self._require_intent_approval or intent_probability is None:
                return action
            return replace(
                action,
                parameters={**action.parameters, "intent_approval_probability": intent_probability},
            )

        newly_visible_editors: set[str] = set()
        if history:
            previous = history[-1]
            if (
                previous.observation_after == observation
                and previous.action.action_type == "navigate"
                and previous.action.parameters.get("mode") == "search"
                and not any(role in {"video", "audio"} for role in observation.candidate_roles.values())
                and sum(role == "link" for role in observation.candidate_roles.values()) <= 1
            ):
                model_context = " ".join(filter(None, (
                    model_context,
                    "The last web search loaded but this page exposes no visible media and at most one link, so it may not contain usable results. "
                    "Inspect the current screenshot and page text. Do not repeat the search without evidence that a new query can help; "
                    "choose a useful visible result only if it is relevant. If the original goal is clear and a concrete alternate-provider action is offered, select that action for one recovery attempt before asking the user. Ask the user to refine the request only when no useful recovery action is available.",
                )))
            if (
                previous.observation_after == observation
                and previous.result is not None
                and not previous.result.success
            ):
                model_context = " ".join(filter(None, (
                    model_context,
                    "The previous browser action failed and the page did not change. Do not repeat the same action or destination. "
                    "Choose a different currently offered action that can make progress, or ask the user if no useful alternative is available.",
                )))
            elif (
                previous.observation_after == observation
                and previous.result is not None
                and not previous.result.state_changed
            ):
                model_context = " ".join(filter(None, (
                    model_context,
                    "The previous browser action produced no observable state change and the goal is still unmet. "
                    "Do not repeat that same action; use a different offered action or ask the user.",
                )))
            if (
                previous.action.action_type == "media"
                and previous.action.parameters.get("command") == "play"
                and previous.result is not None and not previous.result.success
                and previous.observation_after == observation
                and observation.candidate_media_state
            ):
                model_context = " ".join(filter(None, (
                    model_context,
                    "The previous play attempt failed. This is a fresh observation with a visible player. "
                    "If it matches the user's requested video or audio, select play on that current player.",
                )))
            if previous.action.action_type == "scroll":
                previous_descriptions = set(previous.observation_before.candidate_descriptions.values())
                newly_visible_editors = {
                    key
                    for key, role in observation.candidate_roles.items()
                    if role in {"textarea", "contenteditable"}
                    and observation.candidate_descriptions.get(key, "") not in previous_descriptions
                }
                if newly_visible_editors:
                    model_context = " ".join(filter(None, (
                        model_context,
                        "The previous scroll revealed an editable text area. "
                        "If it matches the requested field, select a text-entry operation now.",
                    )))
            if (
                previous.observation_after == observation
                and previous.goal_check_after is not None
                and not previous.goal_check_after.achieved
                and (previous.goal_check_after.verifiable or previous.action.action_type == "finish")
            ):
                offered = {
                    choice_id: item for choice_id, item in offered.items()
                    if item[1].action_type != "finish"
                }
                model_context = " ".join(filter(None, (
                    model_context,
                    "The prior completion proposal failed independent verification. "
                    if previous.action.action_type == "finish"
                    else "The independent verifier checked this observation and the goal is still unmet. ",
                    "Use the current state to choose an operation or ask for clarification.",
                )))
        if not offered:
            raise ValueError("browser offered no available actions to D1")

        grouped: dict[str, dict[str, tuple[str, Action]]] = {}
        for choice_id, (description, action) in offered.items():
            group = _action_group(action)
            if group in {"ask-user", "finish"}:
                continue
            grouped.setdefault(group, {})[choice_id] = (description, action)

        def decide_with_trace(request: Mapping[str, Any], options: Mapping[str, str]) -> D1Choice:
            started = time.perf_counter()
            choice = self._client.decide(request, options)
            answer = choice.raw_response.get("answers", {})
            answer = answer.get("next_action", {}) if isinstance(answer, Mapping) else {}
            probabilities = answer.get("probabilities", {}) if isinstance(answer, Mapping) else {}
            calls.append({
                "offered_ids": list(options),
                "selected_id": choice.choice_id,
                "confidence": choice.confidence,
                "output_tokens": choice.output_tokens,
                "probabilities": {
                    key: value for key, value in probabilities.items()
                    if key in options and type(value) in (int, float) and 0 <= value <= 1
                } if isinstance(probabilities, Mapping) else {},
                "seconds": round(time.perf_counter() - started, 6),
            })
            return choice

        route_choice = None
        route_raw = None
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
                if observation.candidate_roles.get(element_id)
                in {"link", "button", "textbox", "searchbox", "textarea", "contenteditable", "combobox", "video", "audio"}
            ][:12]
            page_examples = (
                " Visible current-page targets: " + "; ".join(visible_page_targets) + "."
                if visible_page_targets
                else " No actionable DOM targets are currently visible."
            )
            category_descriptions = {
                "page": "Use a visible link or control on the current page. This includes typing exact text into a visible field, editing page content, selecting a form option, clicking, media, or keys. Visible links and controls include "
                + "; ".join(visible_page_targets)
                + ". Choose this for a request to fill or change a visible page field, even when that field is labeled Search.",
                "address": "Use the browser address bar to open a requested URL or search for content needed to complete the user's goal when it is not on the current page. This does not type into a field shown inside the current page.",
                "scroll": "Move the viewport to reach content that is not currently visible.",
                "history": "Use browser navigation controls such as back, forward, reload, or stop loading.",
                "wait": "Wait briefly for the current page or player to finish loading, then observe again. Do not ask the user to clarify solely because a requested navigation is still loading.",
                "media": "Control a visible video or audio player. Choose this for explicit play, pause, seek, mute, or volume requests.",
                "visual": "Click a location in the screenshot for a target that is not represented by a DOM/accessibility element.",
            }
            route_keys = {
                "page": "use_current_page",
                "address": "address_bar",
                "scroll": "scroll_page",
                "history": "history",
                "wait": "wait_for_load",
                "media": "media_player",
                "visual": "visual_target",
            }
            direct_route_actions: dict[str, str] = {}
            route_options = {}
            select_all = is_select_all_request(goal)
            named_destination = named_open_target(goal)
            explicit_entry = bool(re.search(r"入力|記入|\b(?:type|enter|write)\b", goal, re.I))
            revealed_entry = bool(newly_visible_editors and explicit_entry)
            explicit_scroll = not revealed_entry and bool(re.search(r"スクロール|\bscroll\b", goal, re.I))
            explicit_playback = bool(re.search(r"一時停止|再生|\b(?:play|pause|resume)\b", goal, re.I))
            for group, choices in grouped.items():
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
                    if group == "address" and provider_recovery_choices:
                        route_options.update(provider_recovery_choices)
                        direct_route_actions.update({key: key for key in provider_recovery_choices})
                    else:
                        route_options[route_keys[group]] = category_descriptions[group]
                    if group == "page" and select_all and "key:ctrl-a" in choices:
                        route_options["key:ctrl-a"] = choices["key:ctrl-a"][0]
                        direct_route_actions["key:ctrl-a"] = "key:ctrl-a"
                    if group == "page" and named_destination:
                        matching_links = {
                            choice_id: description
                            for choice_id, (description, action) in choices.items()
                            if action.action_type == "click"
                            and observation.candidate_descriptions.get(action.target_id or "", "").casefold()
                            == f"link {named_destination.strip()}".casefold()
                        }
                        if len(matching_links) == 1:
                            route_options.update(matching_links)
                            direct_route_actions.update({key: key for key in matching_links})
                    if group == "page" and explicit_entry:
                        entries = {
                            choice_id: description
                            for choice_id, (description, action) in choices.items()
                            if action.action_type == "type_text"
                            and (not revealed_entry or action.target_id in newly_visible_editors)
                        }
                        if len(entries) == 1 or (revealed_entry and 1 <= len(entries) <= 3):
                            route_options.update(entries)
                            direct_route_actions.update({key: key for key in entries})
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
            if "finish" in offered:
                route_options["finish"] = (
                    "The requested end state is already visibly achieved in the current page. "
                    "The mere presence of a requested link, button, or visual target is not completion."
                )
            recovery_search_ids = [
                choice_id for choice_id in ("navigate-search-google", "navigate-search-youtube")
                if choice_id in route_options
            ]
            search_recovery_instruction = (
                "The previous generic search did not expose usable results. The original goal remains clear. "
                "Choose the most suitable one of the offered alternate-provider actions "
                f"({', '.join(recovery_search_ids)}); for playable media, YouTube is a relevant candidate. "
                "Search is an intermediate step, not task completion."
                if recovery_search_ids
                else ""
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
                        "First decide whether the original utterance asks this browser to do something. "
                        "If it is ordinary conversation, a statement, a question without a browser request, or unclear "
                        "speech, choose ask_user even when a related keyword matches an offered action. "
                    )
                ) + (
                    "For a browser request, choose the exact offered action when listed, including the requested scroll direction. "
                    "When only a category is offered, choosing it opens its exact actions in the next decision. "
                    "If the requested page or section is already represented by a visible matching link or control, "
                    "choose that exact action when offered, or choose use_current_page when offered. "
                    "A request naming the current site does not mean a new web search is needed. "
                    "Choose the group that matches the user's intended browser outcome. "
                    "If scrolling was requested to reveal an element for another operation, use the element as soon as it is visible. "
                    "Prioritize the original user request; a machine translation may be inaccurate. "
                    "Filling a visible page field changes the current page; it is not a web search, even if the field is labeled Search. "
                    "For explicit play or pause requests, prefer the exact media operation if offered. "
                    "For a clear requested outcome whose content is not on the current page, choose search/navigation when offered; "
                    "absence of the target from the current page alone is not a reason to ask the user. "
                    "A broad discovery or media-finding goal does not require a named site; when the requested content is absent "
                    "from the current page, use an offered search/navigation action as an exploratory step. "
                    "The user may intentionally delegate choosing an item by its type or qualities; do not ask for an exact title when the stated description is sufficient to find a suitable choice. "
                    "Do not search for a topic that is only mentioned in passing or when the requested target is already visible. "
                    "Choose ask_user for greetings, statements, unclear speech, or when missing required details make even a general search unhelpful. "
                    "Do not choose finish merely because a requested target is visible; for an explicit click, "
                    "typing, scroll, key, or media operation, choose the operation unless current state proves it happened."
                    + (" " + search_recovery_instruction if search_recovery_instruction else "")
                ),
            )
            route_choice = decide_with_trace(route_request, route_options)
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
                return preserve_intent_approval(_action_with_decision(
                    selected_action,
                    route_choice,
                    {"action": route_raw, "calls": calls},
                ))
            selected_group = next(
                (group for group, route_id in route_keys.items() if route_id == route_choice.choice_id),
                route_choice.choice_id.removeprefix("route:"),
            )
            if route_choice.choice_id in {"ask_user", "finish"}:
                control_id = route_choice.choice_id.replace("_", "-")
                selected_action = offered[control_id][1]
                return preserve_intent_approval(
                    _action_with_decision(selected_action, route_choice, {"route": route_raw, "calls": calls})
                )
            selected_offers = dict(grouped[selected_group])
        else:
            selected_group = next(iter(grouped), None)
            selected_offers = dict(grouped.get(selected_group, {}))

        # Clarification and proposed completion remain available after routing to an
        # operational group. They are model choices, never automatic substitutions.
        for control_id in ("ask-user", "finish"):
            if control_id in offered:
                selected_offers[control_id] = offered[control_id]
        if not selected_offers:
            raise ValueError("selected action group has no available actions")
        descriptions = {choice_id: description for choice_id, (description, _) in selected_offers.items()}
        decision_context = (
            f"D1 selected the {selected_group!r} operation group. Choose one exact action from this group. "
            "For a request to enter text into a visible field, the Replace text action focuses the "
            "field and enters the value. Clicking the field alone leaves its text unchanged."
            if route_choice is not None
            else None
        )
        action_instructions = None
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
        selected = decide_with_trace(request, descriptions)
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
        return preserve_intent_approval(_action_with_decision(action, selected, trace))


def _action_group(action: Action) -> str:
    if action.action_type in {"ask_user", "finish"}:
        return action.action_type.replace("_", "-")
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
    trace = json.dumps(dict(raw_trace), ensure_ascii=False, separators=(",", ":"))
    return Action(
        action_type=action.action_type,
        observation_id=action.observation_id,
        target_id=action.target_id,
        parameters={**action.parameters, "decision_confidence": choice.confidence},
        raw_response=trace,
    )
