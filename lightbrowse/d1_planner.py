"""D1-selected browser action planning."""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import replace
from typing import Any, Callable, Literal, Mapping
from urllib.parse import parse_qsl, urlsplit

from .agent_loop import Action, AgentStep, Observation
from .live_goal_verifier import (
    explicit_history_step,
    explicit_search_query,
    explicit_search_site,
    explicit_scroll_direction,
    explicit_url,
    form_value_postconditions,
    is_select_all_request,
    named_open_target,
    normalized_target_terms,
    requests_media_discovery,
)
from .d1_client import D1SystemOneClient
from .d1_protocol import (
    MIN_AUDIO_TRANSCRIPT_MATCH_MARGIN,
    MIN_AUDIO_TRANSCRIPT_MATCH_PROBABILITY,
    MIN_MICROPHONE_INTENT_APPROVAL_PROBABILITY,
    MIN_VISUAL_CLICK_CONFIRMATION_PROBABILITY,
    D1Choice,
    _MAX_TARGET_ACTION_CHOICES,
    _SEARCH_QUERY_KEYS,
    _VISUAL_REFERENCE_RE,
    _attach_input_audio,
    _bound_target_action_choices,
    _candidate_search_terms,
    _preflight_spoken_value_action,
    _redact_model_paths,
    _scroll_only_link_followup,
    _search_location_key,
    _stable_candidate_description,
    build_systemone_request,
    parse_systemone_choice,
)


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
        audio_request_preapproved: bool = False,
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
        self._audio_request_preapproved = audio_request_preapproved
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
                    input_audio_wav=self._input_audio_wav,
                    input_language=self._input_language,
                    input_requires_review=self._input_requires_review,
                    audio_request_preapproved=True,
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
            intent_choices = {
                "browser_request": "BROWSER GOAL: an explicit browser command or a factual/information-seeking question the browser should research. A question such as 'When did finishing schools originate?' is a search goal even without an imperative. Other examples: 'Search YouTube for cats', 'find a video about birds', 'open Python downloads', 'scroll to the end', 'Type cat video into a Search box'.",
                "not_browser_request": "NO BROWSER GOAL: a greeting, acknowledgement, small talk, personal question to the assistant, commentary, or statement that does not ask the browser to act or research information.",
                "unclear": "INCOMPLETE COMMAND: the speaker is trying to control the browser, but the requested action or its target is missing or ambiguous.",
            }
            intent_instructions = (
                "Classify the original utterance for a continuously listening voice-controlled browser. "
                "The ASR transcript in state.asr_transcript is the words recognized from the attached audio; "
                "original_utterance is the same text for convenience. Use both the audio and transcript. "
                "Select exactly one category. A clear imperative browser command is browser_request even if phrased politely, "
                "and even when the user says only 'search for X' without naming YouTube or a browser. "
                "For example, 'Search YouTube for cat videos' is browser_request, not unclear. "
                "A factual question that expects information from the web is also browser_request, even when it is phrased as a question; "
                "for example, 'When did finishing schools originate?' asks the browser to research an answer. "
                "Do not reject an information-search goal only because it is not imperative. "
                "ASR transcripts are hypotheses, not ground truth: when the original audio clearly asks a browser question, "
                "do not classify it as not_browser_request merely because the transcript is garbled or recognizers disagree. "
                "The subsequent audio-fidelity check must validate any search text before it is used. "
                "Greetings, acknowledgements, personal questions about the assistant, small talk, commentary, and statements without a browser goal "
                "are not_browser_request and should be silently ignored. "
                "Use unclear only for an attempted but incomplete browser command, such as 'open that one' when no item is identifiable. "
                "Judge whether the utterance requests browser action, not whether the target is currently visible or the action can be completed immediately. "
                "An explicit action and intended object make it a browser_request even when the page must first be found or opened; "
                "the action planner can decide the next step or ask about genuinely missing details. "
                "Do not infer a request from the current webpage or topic keywords. "
                "The speaker does not need to mention a browser or website: a clear imperative goal such as "
                "finding a video, playing media, opening a page, searching for a topic, or entering text "
                "is a browser request. For example, 'Type cat video into the Search box' is browser_request, not unclear. "
                "In Japanese, phrases like 「動画を再生して」, 「この話題を調べて」, "
                "and 「前のページに戻って」 are clear requests even without mentioning a browser. "
                "Filling a field, selecting an option, selecting or replacing text, pressing a key, and scrolling to a named part "
                "of a page are also explicit browser requests; for example, 'Set the sample carrier to Blue insulated case', "
                "'Select all text in the current field', 'Press Enter to continue', and 'Reach the end of the planting journal'. "
                "In Japanese, 「検索ボックスに猫の動画と入力して」 is a clear request to enter the exact value 「猫の動画」 in a search field. "
                "Use the original spoken audio "
                "as the source of truth; the machine translation is only a possibly inaccurate aid. "
                "Machine translation may mistranslate short Japanese action verbs; do not reject an "
                "otherwise clear request because its translation sounds awkward."
            )
            if self._input_language == "ja":
                intent_choices = {
                    "browser_request": "ブラウザーの操作依頼、またはブラウザーで調べる情報検索の目標。事実を尋ねる質問文も検索目標です。例:「フィニッシングスクールの起源はいつ？」「YouTubeで猫の動画を検索して」「動画を再生して」「検索欄に猫の動画と入力して」「下までスクロールして」。",
                    "not_browser_request": "ブラウザーで調べる目標を含まない発話。挨拶、相づち、アシスタント自身についての質問、雑談、操作を求めていない説明。",
                    "unclear": "ブラウザーを操作する意図はあるが、対象や操作が不足または曖昧。例:対象が分からない「それを開いて」。",
                }
                intent_instructions = (
                    "常時待機する音声操作ブラウザーのため、元の発話を次の3種類のどれか1つに分類してください。"
                    "state.asr_transcriptは音声認識の文字起こし、original_utteranceは同じ発話のテキストです。"
                    "添付音声と文字起こしの両方を使い、発話者がブラウザーに操作を求めたかを判定してください。"
                    "事実や情報を尋ね、ウェブで答えを調べる目標がある質問文もbrowser_requestです。質問形だけを理由にnot_browser_requestへ分類しないでください。"
                    "例えば「フィニッシングスクールの起源はいつ？」は、それだけで検索して答えを探す目標です。"
                    "ASR文字起こしは仮説であり正解とは限りません。元音声でウェブ検索の質問だと明確に分かる場合、文字起こしが崩れていたり認識器同士が不一致でもnot_browser_requestにしないでください。"
                    "検索語に使う文字列は、後続の音声照合で元音声と一致することを確認します。"
                    "明確な操作と対象があればbrowser_requestです。丁寧な言い方や短い命令でも依頼として扱います。"
                    "ブラウザーやサイトの名前を言う必要はありません。例えば「YouTubeで猫の動画を検索して」や"
                    "「検索ボックスに猫の動画と入力して」は明確なブラウザー操作の依頼です。"
                    "「ダウンロードのページを開いて」「前のページに戻って」のような短いページ移動の依頼もbrowser_requestです。"
                    "ページ内の入力、選択、テキスト置換、キー入力、スクロールもブラウザー操作です。"
                    "対象ページをまだ開いていないことや対象が現在画面に見えないことを理由にunclearにしないでください。"
                    "挨拶、相づち、雑談、アシスタント自身についての質問、操作やウェブ検索を求めていない説明はnot_browser_requestです。"
                    "操作の依頼だが対象や必要な詳細が特定できない場合だけunclearにしてください。"
                    "現在のページや話題だけから操作依頼を推測しないでください。添付された元音声を優先し、"
                    "機械翻訳が不自然でも、明確な日本語の依頼を拒否しないでください。"
                )
            if observation.voice_text_alternatives:
                alternatives = " | ".join(observation.voice_text_alternatives[:2])
                intent_instructions += (
                    " 独立した音声認識器による別候補がstate.asr_alternative_transcriptsにあります。"
                    "文字起こし同士で一致するかではなく、元音声と発話の意味から操作対象を判断してください。"
                    "候補が異なる内容語を示す場合、どちらも自動的に正しいと扱わず、音声で区別できなければunclearです。"
                    f" 別候補: {alternatives}。"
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
                if self._input_language == "ja":
                    fidelity_instructions = (
                        "元の日本語音声と文字起こしを比べてください。文字起こしが、話された依頼の意味と具体的な入力値を保っていればmatchesです。"
                        "かな・漢字の表記差や句読点、フィラーの省略は、発音された語と値が同じなら不一致ではありません。"
                        "値の後の「と」「を」は入力指示へつなぐ助詞の場合があります。"
                        "例えば「検索欄に和風パスタの作り方と入力して」の値は「和風パスタの作り方」です。"
                        "「検索欄へ、函館の天気予報を入力して」では値は「函館の天気予報」で、「検索欄へ」は入力先、読点は話す間の区切りです。"
                        "「と入力して」「を入力して」「と入れてください」の助詞は文字起こしの入力値に含めません。"
                        "内容語が元音声と異なる場合は、この助詞の説明を理由にmatchesへ寄せないでください。"
                        "発話された内容語や値が変わった、足りない、または追加された場合はmismatchです。音声が聞き取れない場合はuncertainです。"
                    )
                    fidelity_options = {
                        "matches": "音声と文字起こしが同じ依頼と具体的な値を表している。",
                        "mismatch": "音声と文字起こしで内容語または具体的な値が異なるか欠けている。",
                        "uncertain": "音声が不明瞭で比較できない。",
                    }
                else:
                    fidelity_instructions = (
                        "Compare only the transcript's meaning and exact values with the original microphone audio. Do not judge whether the request is actionable; "
                        "a separate check decides that. For example, if the audio says 'Search YouTube for cats' and the transcript says the same words, choose matches. "
                        "Do not require punctuation, capitalization, command verbs, or filler words to match exactly; ASR may omit an action word while preserving "
                        "the spoken request. Choose mismatch only when the audio clearly changes, adds, or omits a meaningful topic or exact value. "
                        "Choose uncertain only when the audio is unclear or the key value cannot be checked."
                    )
                    fidelity_options = {
                        "matches": "The transcript faithfully preserves the spoken request and all relevant exact values.",
                        "mismatch": "The transcript changes or omits a relevant spoken word or value.",
                        "uncertain": "The speech or transcript comparison is unclear.",
                    }
                if observation.voice_text_alternatives:
                    alternatives = " | ".join(observation.voice_text_alternatives[:2])
                    fidelity_instructions += (
                        " Independent ASR alternative transcript(s): " + alternatives + ". "
                        "Compare the primary transcript and each alternative with the attached original audio. "
                        "If a content word or exact query is changed, do not mark the primary as matches merely because it sounds similar; "
                        "for Japanese homophones, use the surrounding phrase to identify the most natural spoken meaning; "
                        "choose uncertain when the audio and context cannot resolve it."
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
            if transcript_needs_review and not (
                self._input_requires_review and observation.voice_text_alternatives
            ):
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
            # Independent ASR disagreement is not itself a reason to stop. Let
            # D1 select among the primary and alternate search candidates, then
            # validate its exact proposed query against the original audio in
            # finalize_selected_action. Unclear audio still fails closed there.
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
                })
            model_context_parts.append(
                "Prior D1 voice-intent check approved this as a browser request "
                f"(p(true)={intent_probability:.4f}). Now choose a concrete next action from the current page; "
                "do not repeat the general intent check. If the request is a broad discovery goal, an available "
                "general web search is a valid first action; ask the user only when missing details make every "
                "available action unhelpful or ambiguous. If the approved request is a factual question seeking "
                "information from the web, treat the full question as the search goal and choose the offered "
                "general web-search/address action; do not ask the user to restate the question or name a site."
            )
            if observation.recovery_context:
                model_context_parts.append(
                    "Recovery context: the previous browser action reached an unintended page. "
                    "Reassess the current page and available links/history; choose a concrete recovery action "
                    "when one is available instead of asking the user to choose the navigation step."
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

        def finalize_selected_action(
            action: Action,
            selected_choice: D1Choice,
            trace: Mapping[str, Any],
            choice_description: str | None = None,
        ) -> Action:
            spoken_value_approved: str | None = None
            if (
                (self._require_intent_approval or self._audio_request_preapproved)
                and self._input_audio_wav is not None
                and (
                    action.action_type in {"type_text", "select_option"}
                    or (action.action_type == "navigate" and isinstance(action.parameters.get("destination"), str))
                )
            ):
                transcript_value_mismatch = False
                transcript_value_approved = False
                if action.action_type in {"type_text", "select_option"}:
                    dictated_values = {value for _target, value in form_value_postconditions(goal)}
                    alternative_values = {
                        value
                        for alternative in observation.voice_text_alternatives
                        for _target, value in form_value_postconditions(alternative)
                    }
                    value_parameter = "text" if action.action_type == "type_text" else "option"
                    proposed_value = action.parameters.get(value_parameter)
                    transcript_value_mismatch = bool(
                        (dictated_values or alternative_values)
                        and proposed_value not in dictated_values | alternative_values
                    )
                    transcript_value_approved = bool(
                        dictated_values
                        and proposed_value in dictated_values
                        and not self._input_requires_review
                    )
                elif action.action_type == "navigate":
                    destination = action.parameters.get("destination")
                    mode = action.parameters.get("mode")
                    if mode == "search":
                        dictated_query = explicit_search_query(goal)
                        transcript_value_approved = (
                            dictated_query is not None
                            and destination == dictated_query
                            and not observation.voice_text_alternatives
                        )
                        alternative_queries = {
                            explicit_search_query(alternative)
                            for alternative in observation.voice_text_alternatives[:2]
                        }
                        transcript_value_mismatch = bool(
                            dictated_query is not None
                            and destination != dictated_query
                            and destination not in alternative_queries
                        )
                    else:
                        dictated_url = explicit_url(goal)
                        transcript_value_approved = dictated_url is not None and destination == dictated_url
                        transcript_value_mismatch = bool(
                            dictated_url is not None and destination != dictated_url
                        )
                if transcript_value_mismatch:
                    ask_action = offered["ask-user"][1]
                    trace = {
                        **trace,
                        "calls": calls,
                        "spoken_text_preflight": {"choice": "transcript_value_mismatch"},
                    }
                    return _action_with_decision(
                        ask_action,
                        D1Choice("ask-user", None, 0, {"answers": {"next_action": {"choice": "ask-user"}}}),
                        trace,
                    )
                if transcript_value_approved:
                    # The preceding audio/transcript check approved the full utterance,
                    # and the parsed literal exactly matches the selected value. A
                    # second model comparison adds latency and can reject an already
                    # verified value due only to a lower independent confidence score.
                    if action.action_type == "type_text":
                        spoken_value_approved = action.parameters["text"]
                    elif action.action_type == "select_option":
                        spoken_value_approved = action.parameters["option"]
                    elif action.action_type == "navigate" and action.parameters.get("mode") == "search":
                        spoken_value_approved = action.parameters["destination"]
                else:
                    try:
                        matches, evidence = _preflight_spoken_value_action(
                            action, self._client, self._input_audio_wav, self._input_language,
                            tuple(observation.voice_text_alternatives),
                        )
                    except Exception:
                        matches, evidence = False, {"choice": "verification_error"}
                    calls.append({"type": "spoken_text_preflight", **evidence})
                    if not matches:
                        recovery_attempts: list[dict[str, Any]] = []
                        rejected_choice_id = selected_choice.choice_id
                        if action.action_type == "navigate" and action.parameters.get("mode") == "search":
                            selected_site = action.parameters.get("search_site")
                            selected_query = action.parameters.get("destination")
                            for alternate_id, (alternate_description, alternate_action) in offered.items():
                                if (
                                    alternate_action.action_type != "navigate"
                                    or alternate_action.parameters.get("mode") != "search"
                                    or alternate_action.parameters.get("asr_alternative") is not True
                                    or alternate_action.parameters.get("search_site") != selected_site
                                    or alternate_action.parameters.get("destination") == selected_query
                                ):
                                    continue
                                try:
                                    alternate_matches, alternate_evidence = _preflight_spoken_value_action(
                                        alternate_action, self._client, self._input_audio_wav,
                                        self._input_language, tuple(observation.voice_text_alternatives),
                                    )
                                except Exception:
                                    alternate_matches = False
                                    alternate_evidence = {"choice": "verification_error"}
                                attempt = {
                                    "choice_id": alternate_id,
                                    **alternate_evidence,
                                }
                                recovery_attempts.append(attempt)
                                calls.append({
                                    "type": "spoken_text_preflight",
                                    "asr_alternative": True,
                                    **attempt,
                                })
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
                                    "calls": calls,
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
                            ask_action = offered["ask-user"][1]
                            trace = {
                                **trace,
                                "calls": calls,
                                "spoken_text_preflight": evidence,
                                **({"voice_alternative_recovery": {
                                    "result": "no_approved_alternative",
                                    "attempts": recovery_attempts,
                                }} if recovery_attempts else {}),
                            }
                            return _action_with_decision(
                                ask_action,
                                D1Choice("ask-user", None, 0, {"answers": {"next_action": {"choice": "ask-user"}}}),
                                trace,
                            )
                    if action.action_type in {"type_text", "select_option"}:
                        spoken_value_approved = action.parameters[
                            "text" if action.action_type == "type_text" else "option"
                        ]
                    elif action.action_type == "navigate" and action.parameters.get("mode") == "search":
                        spoken_value_approved = action.parameters["destination"]
            if (
                self._verify_visual_clicks
                and action.action_type == "click"
                and observation.screenshot is not None
                and _VISUAL_REFERENCE_RE.search(goal)
            ):
                if "ask-user" not in offered:
                    raise ValueError("visual click confirmation requires an ask-user action")
                target_description = (
                    observation.candidate_descriptions.get(action.target_id, "")
                    if action.target_id is not None else (choice_description or "screenshot coordinate")
                )
                bounds = observation.candidate_bounds.get(action.target_id or "")
                coordinate = action.parameters.get("coordinate")
                proposed_target = target_description or "screenshot coordinate"
                if bounds is not None:
                    proposed_target += f" at viewport rectangle {tuple(round(value) for value in bounds)}"
                if isinstance(coordinate, Mapping):
                    proposed_target += f" at viewport coordinate ({coordinate.get('x')}, {coordinate.get('y')})"
                confirmation_options = {
                    "execute-confirmed-click": (
                        f"The proposed click on {proposed_target} matches the target the user described in the screenshot."
                    ),
                    "ask-user": (
                        "The proposed click does not match a target visible in the screenshot, or the target is unclear; ask the user without clicking."
                    ),
                }
                confirmation_request = build_systemone_request(
                    goal,
                    observation,
                    confirmation_options,
                    history,
                    instructions=(
                        "Review the proposed click before it is executed. Compare the original request with the current screenshot and DOM description. "
                        "Choose execute-confirmed-click only when the exact proposed target clearly matches what the user referred to. "
                        "If the target is absent, unrelated, or uncertain, choose ask-user. This decision does not execute a click."
                    ),
                    decision_context=f"Proposed click target: {proposed_target}.",
                )
                confirmation = decide_with_trace(
                    confirmation_request, confirmation_options, "visual-target-confirmation"
                )
                combined_trace = {
                    **dict(trace),
                    "visual_target_confirmation": dict(confirmation.raw_response),
                    "calls": calls,
                }
                if (
                    confirmation.choice_id == "ask-user"
                    or confirmation.confidence is None
                    or confirmation.confidence < MIN_VISUAL_CLICK_CONFIRMATION_PROBABILITY
                ):
                    ask_action = offered["ask-user"][1]
                    return preserve_intent_approval(_action_with_decision(
                        ask_action, confirmation, combined_trace
                    ))
                confirmed_action = _action_with_decision(
                    action, selected_choice, combined_trace
                )
                return preserve_intent_approval(replace(
                    confirmed_action,
                    parameters={
                        **confirmed_action.parameters,
                        "visual_target_confirmation_probability": confirmation.confidence,
                    },
                ))
            decided_action = preserve_intent_approval(_action_with_decision(action, selected_choice, trace))
            if spoken_value_approved is not None:
                decided_action = replace(
                    decided_action,
                    parameters={
                        **decided_action.parameters,
                        "spoken_value_preflight_approved": spoken_value_approved,
                    },
                )
            return decided_action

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
        scroll_followup = _scroll_only_link_followup(offered, observation, history)
        if scroll_followup is not None:
            offered, scroll_context = scroll_followup
            model_context = " ".join(filter(None, (model_context, scroll_context)))
        if not offered:
            raise ValueError("browser offered no available actions to D1")

        grouped: dict[str, dict[str, tuple[str, Action]]] = {}
        for choice_id, (description, action) in offered.items():
            group = _action_group(action, observation)
            if group in {"ask-user", "finish"}:
                continue
            grouped.setdefault(group, {})[choice_id] = (description, action)

        def decide_with_trace(
            request: Mapping[str, Any], options: Mapping[str, str], phase: str
        ) -> D1Choice:
            nonlocal action_audio
            started = time.perf_counter()
            try:
                if action_audio is not None:
                    request = _attach_input_audio(request, action_audio)
                    action_audio = None
                choice = self._client.decide(request, options)
            except RuntimeError as exc:
                raise RuntimeError(f"D1 {phase} inference failed: {exc}") from None
            answer = choice.raw_response.get("answers", {})
            answer = answer.get("next_action", {}) if isinstance(answer, Mapping) else {}
            probabilities = answer.get("probabilities", {}) if isinstance(answer, Mapping) else {}
            persisted_response = _redact_model_paths(choice.raw_response)
            calls.append({
                "step": len(history),
                "observation_id": observation.observation_id,
                "phase": phase,
                "endpoint": getattr(self._client, "endpoint", None),
                "offered_ids": list(options),
                "selected_id": choice.choice_id,
                "response": persisted_response,
                "request_sha256": hashlib.sha256(json.dumps(
                    request, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")).hexdigest(),
                "response_sha256": hashlib.sha256(json.dumps(
                    persisted_response, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")).hexdigest(),
                "confidence": choice.confidence,
                "output_tokens": choice.output_tokens,
                "probabilities": {
                    key: value for key, value in probabilities.items()
                    if key in options and type(value) in (int, float) and 0 <= value <= 1
                } if isinstance(probabilities, Mapping) else {},
                "seconds": round(time.perf_counter() - started, 6),
            })
            return choice

        # The original clip is sent once for the first concrete action choice.
        # Later loop iterations use the validated transcript plus fresh page state.
        # A prior step already sent and approved this clip. Follow-up action
        # selection uses the transcript and fresh browser state; keep the clip
        # available only for exact-value preflight when ASR needed review.
        action_audio = None if self._audio_request_preapproved else self._input_audio_wav

        route_choice = None
        route_raw = None
        explicit_playback = bool(re.search(r"一時停止|再生|\b(?:play|pause|resume)\b", goal, re.I))
        initial_approved_voice_action = (
            self._require_intent_approval
            and self._input_audio_wav is not None
            and prior_approval is None
        )
        if self._strategy == "flat" or initial_approved_voice_action:
            # Evaluation option: let D1 choose the exact operation in one typed
            # decision rather than routing and then selecting within a group.
            # The first audio-approved microphone action uses this path so a
            # high-level route choice cannot reclassify a clear search goal as
            # a request for clarification. Follow-up steps return to the normal
            # hierarchical strategy. This remains model-selected; the app maps
            # only the chosen, observation-bound choice ID.
            selected_group = "all"
            selected_offers = dict(offered)
        elif scroll_followup is not None:
            # D1 already selected this exact offscreen link. Keep its continuation
            # in a direct choice so it can decide whether to reveal or activate it.
            selected_group = "scroll-link-followup"
            selected_offers = dict(offered)
        elif len(grouped) > 1:
            visible_page_targets = [
                observation.candidate_descriptions.get(element_id, element_id)
                for element_id in observation.candidates
                if observation.candidate_roles.get(element_id)
                in {"link", "button", "textbox", "searchbox", "textarea", "contenteditable", "combobox", "video", "audio"}
            ][:12]
            visible_link_targets = [
                observation.candidate_descriptions.get(element_id, element_id)
                for element_id in observation.candidates
                if observation.candidate_roles.get(element_id) == "link"
            ][:12]
            visible_button_targets = [
                observation.candidate_descriptions.get(element_id, element_id)
                for element_id in observation.candidates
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
            direct_route_actions: dict[str, str] = {}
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
                        and observation.candidate_descriptions.get(action.target_id or "", "").casefold()
                        == f"link {named_destination.strip()}".casefold()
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
            if requested_search_site and requested_search_query and not focused_requested_site_search:
                accepted_search_queries = {requested_search_query}
                for alternative in observation.voice_text_alternatives[:2]:
                    alternative_site = explicit_search_site(alternative)
                    alternative_query = explicit_search_query(alternative)
                    if alternative_site == requested_search_site and alternative_query:
                        accepted_search_queries.add(alternative_query)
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
            relevant_media_links_available = False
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
                        relevant_media_links_available = True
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
                and "wait-load" in offered and not relevant_media_links_available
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
                "For an explicit request to enter exact text, compare offered editable controls by meaning, not by requiring the page or site name to appear in the field label. If an offered type_text action points to the requested editor, prefer it over scrolling or waiting; the control can be below the viewport and the rest of the page may still be loading. Scroll or wait only when no usable editable control is present in the observation. Ask only when the requested text or target is genuinely missing or multiple controls remain ambiguous. Never submit the form or press Enter unless requested. "
                    "When only a category is offered, choosing it opens its exact actions in the next decision. "
                    "If the requested page or section is already represented by a visible matching link or control, "
                    "choose that exact action when offered, or choose the offered visible-link or current-page route. "
                    "A request naming the current site does not mean a new web search is needed. "
                    "Choose the group that matches the user's intended browser outcome. "
                    "If scrolling was requested to reveal an element for another operation, use the element as soon as it is visible. "
                    "Prioritize the original user request; a machine translation may be inaccurate. "
                    "Filling a visible page field changes the current page; it is not a web search, even if the field is labeled Search. "
                    "For explicit play or pause requests, prefer the exact media operation if offered. "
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
                    "For an approved factual question seeking information from the web, the question itself is a sufficient search query: choose address_bar for the first search step, not ask_user. "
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
                    raise ValueError(
                        "offered route action is stale: "
                        f"choice={route_choice.choice_id!r}, action_observation="
                        f"{selected_action.observation_id!r}, current_observation={observation.observation_id!r}"
                    )
                return finalize_selected_action(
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
            selected_offers, observation, goal=goal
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
                "If it asks a factual question to be answered from the web, use the complete question as the search goal and select an offered search/navigation action instead of asking the user to restate it. "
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
            raise ValueError(
                "offered exact action is stale: "
                f"choice={selected.choice_id!r}, action_observation={action.observation_id!r}, "
                f"current_observation={observation.observation_id!r}"
            )
        trace: dict[str, Any] = {"action": dict(selected.raw_response), "calls": calls}
        if route_raw:
            trace["route"] = route_raw
        return finalize_selected_action(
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
