"""Adapter for Liquid AI D1's typed-choice `/v1/systemone` API."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import replace
from typing import Any, Callable, Literal, Mapping

from .agent_loop_types import Action, AgentStep, Observation
from .d1_protocol import D1Choice, parse_systemone_choice, parse_systemone_noul  # Compatibility exports.
from .d1_action_selection import D1ActionSelection, D1PreparedDecision
from .d1_voice_prompts import build_transcript_fidelity_prompt, build_voice_intent_prompt
from .d1_requests import (
    MIN_AUDIO_TRANSCRIPT_MATCH_MARGIN,
    MIN_AUDIO_TRANSCRIPT_MATCH_PROBABILITY,
    _attach_input_audio,
    _redact_model_paths,
    _search_location_key,
    _stable_candidate_description,
    build_systemone_request,
)
from .d1_transport import D1SystemOneClient
from .goal_language import (
    explicit_history_step,
    explicit_scroll_direction,
    explicit_url,
    named_open_target,
    requests_media_discovery,
)

MIN_MICROPHONE_INTENT_APPROVAL_PROBABILITY = 0.65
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
        input_audio_wav: bytes | None = None,
        input_language: str | None = None,
        input_requires_review: bool = False,
        strategy: Literal["hierarchical", "flat"] = "hierarchical",
        verify_visual_clicks: bool = False,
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
        self._input_audio_wav = input_audio_wav
        self._input_language = input_language
        self._input_requires_review = input_requires_review
        self._strategy = strategy
        self._verify_visual_clicks = verify_visual_clicks

    def decide(
        self, goal: str, observation: Observation, history: tuple[AgentStep, ...]
    ) -> Action:
        translated_goal = self._translate_goal(goal).strip() if self._translate_goal else None
        if self._translate_goal is not None and not translated_goal:
            raise ValueError("translated goal must not be empty")
        explicit_history = explicit_history_step(goal)
        initial_scroll_target = explicit_scroll_direction(goal)
        named_destination = (
            None
            if explicit_history or initial_scroll_target or explicit_url(goal)
            else named_open_target(goal)
        )

        prior_approval = next((
            probability
            for step in reversed(history)
            if (probability := step.action.parameters.get("intent_approval_probability")) is not None
            and probability >= MIN_MICROPHONE_INTENT_APPROVAL_PROBABILITY
        ), None)
        if self._require_intent_approval:
            if prior_approval is not None:
                resumed = D1Planner(
                    self._client,
                    self._offer_actions,
                    translate_goal=self._translate_goal,
                    decision_context=self._decision_context,
                    require_intent_approval=False,
                    input_audio_wav=None,
                    input_language=self._input_language,
                    strategy=self._strategy,
                    verify_visual_clicks=self._verify_visual_clicks,
                ).decide(
                    goal,
                    replace(observation, voice_text_approved=True),
                    history,
                )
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
        if observation.voice_text_approved and observation.voice_text_alternatives:
            alternative_context = (
                "Independent ASR hypotheses disagree. The primary transcript is not guaranteed to be correct. "
                "Compare each offered query with the attached original speech and the user's intended meaning. "
                "For Japanese homophones, use the surrounding phrase to prefer the natural meaning; do not default to the primary transcript "
                "or prefer a kanji spelling when another transcript better fits the spoken context. If the spoken target remains genuinely ambiguous, ask the user. "
                "Alternate transcript candidates: "
                + " | ".join(observation.voice_text_alternatives[:2])
            )
            model_context_parts.append(alternative_context)
            model_context = " ".join(model_context_parts)
        intent_probability = None
        voice_intent_approved = prior_approval is not None
        offered = self._offer_actions(observation)
        previous = history[-1] if history else None
        if (
            previous is not None
            and previous.result is not None
            and previous.result.success
            and previous.action.action_type == "type_text"
            and previous.action.target_id
            and any(
                action.action_type == "submit_search"
                and action.target_id.rsplit(":", 1)[-1] == previous.action.target_id.rsplit(":", 1)[-1]
                and action.parameters.get("query") == previous.action.parameters.get("text")
                for _description, action in offered.values()
            )
        ):
            # A successful exact-query entry is already the state-changing
            # step. Do not offer D1 the same replacement again while a
            # guarded submit action is available; D1 still decides whether to
            # submit or choose another currently offered page action.
            offered = {
                choice_id: item
                for choice_id, item in offered.items()
                if not (
                    item[1].action_type == "type_text"
                    and item[1].target_id
                    and item[1].target_id.rsplit(":", 1)[-1] == previous.action.target_id.rsplit(":", 1)[-1]
                    and item[1].parameters.get("text") == previous.action.parameters.get("text")
                )
            }
        calls: list[dict[str, Any]] = []
        attempted_search_sites = {
            step.action.parameters.get("search_site")
            for step in history
            if step.action.action_type == "navigate" and step.action.parameters.get("mode") == "search"
        }
        attempted_alternate_search_sites = attempted_search_sites & {"google", "youtube"}
        has_generic_search = None in attempted_search_sites
        generic_search = offered.get("navigate-search", (None, None))[1]
        generic_search_terms = (
            generic_search.parameters.get("destination")
            if generic_search is not None else None
        )
        if (
            generic_search is not None
            and generic_search.parameters.get("mode") == "search"
            and generic_search.parameters.get("search_site") is None
            and not history
            and explicit_url(goal) is None
        ):
            # Make search-provider selection a D1 choice at the first search
            # decision. The application exposes alternatives but never chooses
            # one from task keywords or a fixed fallback order.
            offered["navigate-search-google"] = (
                f"Search Google for {generic_search_terms!r} to find a webpage that satisfies the user's goal; use for general information and webpages, not playable media",
                replace(generic_search, parameters={**generic_search.parameters, "search_site": "google"}),
            )
            offered["navigate-search-youtube"] = (
                f"Search YouTube for {generic_search_terms!r} to find a matching video, song, or other playable media; use when the task needs something to play",
                replace(generic_search, parameters={**generic_search.parameters, "search_site": "youtube"}),
            )
        current_search_is_sparse = (
            sum(role == "link" for role in observation.candidate_roles.values()) <= 1
            and not any(role in {"video", "audio"} for role in observation.candidate_roles.values())
        )
        if history:
            previous_search = next((
                step for step in reversed(history)
                if step.action.action_type == "navigate"
                and step.action.parameters.get("mode") == "search"
            ), None)
            previous_search_location = (
                _search_location_key(previous_search.observation_after)
                if previous_search is not None else None
            )
            current_search_location = _search_location_key(observation)
            if (
                previous_search is not None
                and previous_search_location is not None
                and previous_search_location == current_search_location
                and current_search_is_sparse
            ):
                if not observation.page_load_failed:
                    # Reloading a successful sparse results page repeats the
                    # same evidence. Keep reload available for actual load
                    # failures, but let D1 choose among a new provider, a
                    # relevant visible target, back, or clarification here.
                    offered.pop("reload", None)
                generic_action = offered.get("navigate-search", (None, None))[1]
                if generic_action is None:
                    generic_action = previous_search.action
                # Search engines are alternatives D1 can choose from whenever
                # the last search exposes no usable result. Offer every relevant,
                # untried provider; do not impose a fixed provider sequence.
                for key in ("navigate-search", "navigate-search-google", "navigate-search-youtube"):
                    offered.pop(key, None)
                available_providers = []
                if observation.is_loading and not observation.page_load_failed:
                    model_context = " ".join(filter(None, (
                        model_context,
                        "The previous search is still loading. Wait for it to finish and observe the results; do not reload or start another search yet.",
                    )))
                else:
                    for site, choice_id in (
                        (None, "navigate-search"),
                        ("google", "navigate-search-google"),
                        ("youtube", "navigate-search-youtube"),
                    ):
                        if site in attempted_search_sites:
                            continue
                        if site == "youtube" and not requests_media_discovery(goal):
                            continue
                        provider_name = site.title() if site else "DuckDuckGo"
                        if site:
                            description = (
                                f"Search {provider_name} for {generic_action.parameters.get('destination')!r} "
                                "after the previous provider returned sparse results; "
                                "choose it only if this provider is a useful next step"
                            )
                        else:
                            description = (
                                f"Search DuckDuckGo for {generic_action.parameters.get('destination')!r} "
                                "after the previous provider returned sparse results; "
                                "choose it only if this provider is a useful next step"
                            )
                        offered[choice_id] = (
                            description,
                            replace(generic_action, parameters={
                                **generic_action.parameters,
                                "mode": "search",
                                "search_site": site,
                            }),
                        )
                        available_providers.append(provider_name)
                    if available_providers:
                        model_context = " ".join(filter(None, (
                            model_context,
                            "The previous search loaded but returned at most one visible link and no media. "
                            "Inspect the current observation; choose one useful, untried search provider only if it can advance the original goal. "
                            "A reload or unrelated visible link is not a substitute for a useful result. "
                            "Do not repeat any provider already used.",
                        )))
                    else:
                        model_context = " ".join(filter(None, (
                            model_context,
                            "The current search and every relevant provider tried so far returned no usable results. "
                            "Do not repeat a search or reload this sparse page. Choose a clearly relevant visible target or ask the user to refine the request.",
                        )))
        if self._require_intent_approval:
            if "ask-user" not in offered:
                raise ValueError("microphone intent gate requires an ask-user action")
            intent_choices, intent_instructions = build_voice_intent_prompt(
                self._input_language, observation.voice_text_alternatives
            )
            intent_request = {
                "state": {
                    "original_utterance": goal,
                    "asr_transcript": goal,
                    "asr_alternative_transcripts": list(observation.voice_text_alternatives[:2]),
                    "reference_translation": translated_goal,
                    "input_origin": "continuous microphone, editable transcript may have been corrected",
                },
                "questions": {
                    "browser_request": {
                        "type": "choice",
                        "instructions": intent_instructions,
                        "criteria": intent_choices,
                    }
                },
            }
            fidelity_options = None
            if self._input_audio_wav is not None:
                fidelity_instructions, fidelity_options = build_transcript_fidelity_prompt(
                    self._input_language, observation.voice_text_alternatives
                )
                fidelity_question = {
                    "type": "choice",
                    "instructions": fidelity_instructions,
                    "criteria": fidelity_options,
                }
                # D1 must classify the actual utterance, not just ASR text.
                # Sending audio with the initial intent gate also prevents a
                # declarative spoken sentence from becoming a browser request
                # before the model has heard it. The same response checks
                # transcript fidelity, so audio is not sent in a second call.
                intent_request["questions"]["transcript_fidelity"] = fidelity_question
                intent_request = _attach_input_audio(intent_request, self._input_audio_wav)
            started = time.perf_counter()
            try:
                intent_response = self._client.request(intent_request)
            except RuntimeError as exc:
                raise RuntimeError(f"D1 voice-intent inference failed: {exc}") from None
            transcript_fidelity: dict[str, Any] | None = None
            # An ASR disagreement is a reason to ask D1 to inspect the original
            # audio, not a permanent stop by itself. Continue only when D1's
            # transcript-fidelity choice and the existing probability/margin
            # thresholds approve it; mismatch and uncertainty still fail closed.
            transcript_needs_review = False
            intent_classification = parse_systemone_choice(
                intent_response, intent_choices, "browser_request"
            )
            intent_answer = intent_response.get("answers", {}).get("browser_request", {})
            intent_probabilities = (
                intent_answer.get("probabilities", {})
                if isinstance(intent_answer, Mapping) else {}
            )
            classification_confidence = intent_classification.confidence
            if classification_confidence is None and isinstance(intent_probabilities, Mapping):
                probability_value = intent_probabilities.get(intent_classification.choice_id)
                if isinstance(probability_value, (int, float)) and not isinstance(probability_value, bool):
                    classification_confidence = float(probability_value)
            classification_confidence = classification_confidence or 0.0
            probability_true = (
                intent_probabilities.get("browser_request")
                if isinstance(intent_probabilities, Mapping) else None
            )
            if isinstance(probability_true, bool) or not isinstance(probability_true, (int, float)):
                probability_true = (
                    classification_confidence
                    if intent_classification.choice_id == "browser_request" else 0.0
                )
            intent_probability = float(probability_true)
            persisted_intent_response = _redact_model_paths(intent_response)
            intent_trace = {
                "type": "browser_request",
                "step": len(history),
                "observation_id": observation.observation_id,
                "endpoint": getattr(self._client, "endpoint", None),
                "request_sha256": hashlib.sha256(json.dumps(
                    intent_request, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")).hexdigest(),
                "response": persisted_intent_response,
                "response_sha256": hashlib.sha256(json.dumps(
                    persisted_intent_response, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")).hexdigest(),
                "probability": intent_probability,
                "classification": intent_classification.choice_id,
                "classification_confidence": classification_confidence,
                "transcript_fidelity": transcript_fidelity,
                "seconds": round(time.perf_counter() - started, 6),
            }
            calls.append(intent_trace)
            if (
                intent_classification.choice_id == "not_browser_request"
                and classification_confidence >= MIN_MICROPHONE_INTENT_APPROVAL_PROBABILITY
            ):
                ignored_trace = {"intent_approval": intent_trace}
                return Action(
                    action_type="ignore",
                    observation_id=observation.observation_id,
                    parameters={
                        "intent_classification": intent_classification.choice_id,
                        "intent_approval_probability": intent_probability,
                    },
                    raw_response=json.dumps(ignored_trace, separators=(",", ":")),
                )
            if (
                intent_classification.choice_id != "browser_request"
                or intent_probability < MIN_MICROPHONE_INTENT_APPROVAL_PROBABILITY
            ):
                # In hands-free mode, ordinary or ambiguous speech must not
                # start a visible dialogue. The user can repeat the command;
                # reserve clarification for a request that passed this gate.
                return Action(
                    action_type="ignore",
                    observation_id=observation.observation_id,
                    parameters={
                        "intent_classification": intent_classification.choice_id,
                        "intent_approval_probability": intent_probability,
                    },
                    raw_response=json.dumps({"intent_approval": intent_trace}, separators=(",", ":")),
                )
            if self._input_audio_wav is not None:
                fidelity_response = intent_response
                fidelity_request = intent_request
                fidelity_started = started
                try:
                    fidelity = parse_systemone_choice(
                        fidelity_response, fidelity_options, "transcript_fidelity"
                    )
                    answer = fidelity.raw_response.get("answers", {}).get("transcript_fidelity", {})
                    probabilities = answer.get("probabilities", {}) if isinstance(answer, Mapping) else {}
                    match_probability = probabilities.get("matches", 0.0) if isinstance(probabilities, Mapping) else 0.0
                    mismatch_probability = probabilities.get("mismatch", 0.0) if isinstance(probabilities, Mapping) else 0.0
                    uncertain_probability = probabilities.get("uncertain", 0.0) if isinstance(probabilities, Mapping) else 0.0
                    margin = match_probability - max(mismatch_probability, uncertain_probability)
                    transcript_fidelity = {
                        "choice": fidelity.choice_id,
                        "match_probability": match_probability,
                        "margin": margin,
                    }
                    transcript_needs_review = transcript_needs_review or (
                        fidelity.choice_id != "matches"
                        or match_probability < MIN_AUDIO_TRANSCRIPT_MATCH_PROBABILITY
                        or margin < MIN_AUDIO_TRANSCRIPT_MATCH_MARGIN
                    )
                except (KeyError, TypeError, ValueError):
                    transcript_fidelity = {
                        "choice": "verification_error",
                        "match_probability": 0.0,
                        "margin": 0.0,
                    }
                    transcript_needs_review = True
                intent_trace["transcript_fidelity"] = transcript_fidelity
                calls.append({
                    "type": "transcript_fidelity",
                    "step": len(history),
                    "observation_id": observation.observation_id,
                    "endpoint": getattr(self._client, "endpoint", None),
                    "request_sha256": hashlib.sha256(json.dumps(
                        fidelity_request, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                    ).encode("utf-8")).hexdigest(),
                    **transcript_fidelity,
                    "seconds": round(time.perf_counter() - fidelity_started, 6),
                })
            if transcript_needs_review:
                ask_action = offered["ask-user"][1]
                question = (
                    "Japanese speech recognizers disagreed; correct the text or repeat the request"
                    if self._input_requires_review
                    else str(ask_action.parameters.get("question", "Review the transcript"))
                )
                return replace(
                    ask_action,
                    parameters={
                        **ask_action.parameters,
                        "voice_transcript_fidelity": transcript_fidelity,
                        "intent_approval_probability": intent_probability,
                        "asr_requires_review": self._input_requires_review,
                        "question": question,
                    },
                )
            if observation.input_origin == "continuous microphone":
                # The initial action set deliberately withheld ASR-derived
                # text. Add only the text actions from a fresh, explicitly
                # audio-approved view; keep all existing route/search actions.
                approved_observation = replace(observation, voice_text_approved=True)
                voice_text_actions = self._offer_actions(approved_observation)
                offered.update({
                    choice_id: item
                    for choice_id, item in voice_text_actions.items()
                    if item[1].action_type == "type_text"
                    or item[1].parameters.get("asr_alternative") is True
                    or item[1].parameters.get("spoken_value_alternative") is True
                })
            model_context_parts.append(
                "Prior D1 voice-intent check approved this as a browser request "
                f"(p(true)={intent_probability:.4f}). Now choose a concrete next action from the current page; "
                "do not repeat the general intent check. If the request is a broad discovery goal, an available "
                "general web search is a valid first action; ask the user only when missing details make every "
                "available action unhelpful or ambiguous."
            )
            if observation.recovery_context:
                model_context_parts.append(
                    "Recovery context: the previous browser action reached an unintended page. "
                    "Reassess the current page and available links/history; choose a concrete recovery action "
                    "when one is available instead of asking the user to choose the navigation step."
                )
            model_context = " ".join(model_context_parts)
            voice_intent_approved = True


        newly_visible_editors: set[str] = set()
        if history:
            previous = history[-1]
            if (
                previous.observation_after is not None
                and previous.observation_after.observation_id == observation.observation_id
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
                previous.observation_after is not None
                and previous.observation_after.observation_id == observation.observation_id
                and previous.result is not None
                and not previous.result.success
            ):
                model_context = " ".join(filter(None, (
                    model_context,
                    "The previous browser action failed and the page did not change. This is a fresh observation. "
                    "Preserve the original goal; one retry may be considered only from this fresh observation when the same target is still offered and a retry could succeed. "
                    "Otherwise choose a different currently offered action that advances the original goal, or ask the user if none is useful.",
                )))
            elif (
                previous.observation_after is not None
                and previous.observation_after.observation_id == observation.observation_id
                and previous.result is not None
                and not previous.result.state_changed
            ):
                model_context = " ".join(filter(None, (
                    model_context,
                    "The previous browser action produced no observable state change and the goal is still unmet. "
                    "This is a fresh observation. A single retry is allowed only when the current target remains valid and the new state suggests it may succeed; otherwise use a different offered action or ask the user.",
                )))
            if (
                previous.action.action_type == "media"
                and previous.action.parameters.get("command") == "play"
                and previous.result is not None and not previous.result.success
                and previous.observation_after is not None
                and previous.observation_after.observation_id == observation.observation_id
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
                previous.observation_after is not None
                and previous.observation_after.observation_id == observation.observation_id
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
        if history:
            previous = history[-1]
            if (
                previous.action.action_type == "click"
                and previous.result is not None
                and not previous.result.state_changed
                and previous.observation_after is not None
                and previous.observation_after.observation_id == observation.observation_id
                and previous.action.target_id is not None
            ):
                failed_description = _stable_candidate_description(
                    previous.observation_before.candidate_descriptions.get(
                        previous.action.target_id, ""
                    )
                )
                if failed_description:
                    filtered = {
                        choice_id: item
                        for choice_id, item in offered.items()
                        if not (
                            item[1].action_type == "click"
                            and item[1].target_id in observation.candidate_descriptions
                            and _stable_candidate_description(
                                observation.candidate_descriptions[item[1].target_id]
                            ) == failed_description
                        )
                    }
                    if len(filtered) < len(offered):
                        offered = filtered
                        model_context = " ".join(filter(None, (
                            model_context,
                            "The previous click produced no observable page change. "
                            "That exact visible target and duplicate labels are excluded for this decision; "
                            "choose another useful target or ask for clarification.",
                        )))
        if not offered:
            raise ValueError("browser offered no available actions to D1")

        return D1ActionSelection(
            self._client,
            input_audio_wav=self._input_audio_wav,
            input_language=self._input_language,
            require_intent_approval=self._require_intent_approval,
            strategy=self._strategy,
            verify_visual_clicks=self._verify_visual_clicks,
        ).choose(D1PreparedDecision(
            goal=goal,
            observation=observation,
            history=history,
            offered=offered,
            calls=calls,
            model_context=model_context,
            intent_probability=intent_probability,
            voice_intent_approved=voice_intent_approved,
            explicit_history=explicit_history,
            named_destination=named_destination,
            newly_visible_editors=newly_visible_editors,
            attempted_search_sites=attempted_search_sites,
            current_search_is_sparse=current_search_is_sparse,
        ))


def __getattr__(name: str):
    """Preserve the former import path while keeping verifier code separate."""
    if name in {"D1GoalVerifier", "D1AudioFieldVerifier"}:
        from . import d1_verifiers

        return getattr(d1_verifiers, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
