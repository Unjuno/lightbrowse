import base64
import hashlib
import json
import unittest
from dataclasses import replace

from lightbrowse.agent_loop import Action, ActionResult, AgentStep, GoalCheck, Observation
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import (
    MIN_MICROPHONE_INTENT_APPROVAL_PROBABILITY,
    D1Choice, D1Planner, _bound_target_action_choices, _scroll_only_link_followup, build_systemone_request,
)


class FakeChoiceClient:
    def __init__(self, choice_id):
        self.choices = list(choice_id) if isinstance(choice_id, (list, tuple)) else [choice_id]
        self.requests = []

    def decide(self, request, offered_options):
        self.requests.append((request, offered_options))
        choice_id = self.choices.pop(0)
        return D1Choice(choice_id, 0.9, 0, {"answers": {"choice": choice_id}})


class FakePathChoiceClient(FakeChoiceClient):
    def decide(self, request, offered_options):
        choice = super().decide(request, offered_options)
        return D1Choice(
            choice.choice_id,
            choice.confidence,
            choice.output_tokens,
            {"model": r"C:\\Users\\tester\\.models\\d1-omni\\model.gguf", **choice.raw_response},
        )


class FakeLowConfirmationClient(FakeChoiceClient):
    def decide(self, request, offered_options):
        choice = super().decide(request, offered_options)
        if "Proposed click target:" in request["state"].get("decision_context", ""):
            return D1Choice(
                choice.choice_id,
                0.64,
                0,
                {"answers": {"next_action": {"choice": choice.choice_id}}},
            )
        return choice


class FakeVoiceDecisionClient(FakeChoiceClient):
    def __init__(self, intent_probability, choices, transcript_fidelity=None):
        super().__init__(choices)
        self.intent_probability = intent_probability
        self.transcript_fidelity = transcript_fidelity
        self.intent_requests = []

    def request(self, request):
        self.intent_requests.append(request)
        if self.intent_probability >= 0.65:
            intent_choice = "browser_request"
        elif self.intent_probability <= 0.15:
            intent_choice = "not_browser_request"
        else:
            intent_choice = "unclear"
        answers = {"browser_request": {
            "type": "choice",
            "choice": intent_choice,
            "confidence": max(self.intent_probability, 1 - self.intent_probability),
            "probabilities": {
                "browser_request": self.intent_probability,
                "not_browser_request": 1 - self.intent_probability,
                "unclear": 0.0,
            },
        }}
        if "transcript_fidelity" in request["questions"]:
            choice, probabilities = self.transcript_fidelity or (
                "matches", {"matches": 0.9, "mismatch": 0.05, "uncertain": 0.05}
            )
            answers["transcript_fidelity"] = {
                "type": "choice", "choice": choice, "probabilities": probabilities,
                "confidence": probabilities[choice],
            }
        return {"answers": answers}


class CategorizedVoiceDecisionClient(FakeChoiceClient):
    def __init__(self, intent_choice, next_choice="click:downloads", confidence=0.95):
        super().__init__(next_choice)
        self.intent_choice = intent_choice
        self.intent_confidence = confidence
        self.intent_requests = []

    def request(self, request):
        self.intent_requests.append(request)
        return {"answers": {"browser_request": {
            "type": "choice",
            "choice": self.intent_choice,
            "confidence": self.intent_confidence,
        }}}


class D1CompletionRecoveryTests(unittest.TestCase):
    def test_voice_select_option_is_preflighted_and_marked_as_audio_approved(self):
        goal = 'Set Category to "Video".'
        observation = Observation(
            "voice-select", "https://example.test/",
            candidates=("category",),
            candidate_roles={"category": "combobox"},
            candidate_descriptions={"category": "combobox Category"},
            candidate_options={"category": ("Video",)},
            input_origin="continuous microphone",
        )
        offered = {
            "select:category:0": (
                "Select the visible option 'Video' in combobox Category",
                Action("select_option", observation.observation_id, "category", {"option": "Video"}),
            ),
            "ask-user": ("Ask the user", Action("ask_user", observation.observation_id)),
        }

        class Client(FakeVoiceDecisionClient):
            def __init__(self):
                super().__init__(0.99, "select:category:0")
                self.preflight_values = []

            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    self.preflight_values.append(request["state"].get("proposed_text"))
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice", "choice": "matches",
                        "probabilities": {"matches": 0.95, "mismatch": 0.03, "uncertain": 0.02},
                    }}}
                return super().request(request)

        client = Client()
        action = D1Planner(
            client, lambda _observation: offered,
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="en", input_requires_review=True,
        ).decide(goal, observation, ())

        self.assertEqual(action.action_type, "select_option")
        self.assertEqual(action.parameters["option"], "Video")
        self.assertEqual(action.parameters["spoken_value_preflight_approved"], "Video")
        self.assertEqual(client.preflight_values, ["Video"])

    def test_japanese_audio_query_preflight_allows_clear_katakana_latin_name_equivalence(self):
        observation = Observation(
            "voice-code-switch", "https://www.youtube.com/",
            input_origin="continuous microphone",
        )
        offered = {
            "navigate-search": (
                "Search YouTube for Tears of Steel",
                Action("navigate", "voice-code-switch", parameters={
                    "mode": "search", "search_site": "youtube",
                    "destination": "Tears of Steel",
                }),
            ),
            "ask-user": ("Ask for clarification", Action("ask_user", "voice-code-switch")),
        }

        class Client(FakeVoiceDecisionClient):
            def __init__(self):
                super().__init__(0.99, "navigate-search")
                self.preflight_request = None

            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    self.preflight_request = request
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice", "choice": "matches",
                        "probabilities": {"matches": 0.95, "mismatch": 0.03, "uncertain": 0.02},
                    }}}
                return super().request(request)

        client = Client()
        action = D1Planner(
            client, lambda _observation: offered,
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="ja",
        ).decide("動画を見つけて", observation, ())

        self.assertEqual(action.action_type, "navigate", action.raw_response)
        self.assertIsNotNone(client.preflight_request)
        instructions = client.preflight_request["questions"]["proposed_text_fidelity"]["instructions"]
        self.assertIn("カタカナ", instructions)
        self.assertIn("同じ固有名詞", instructions)
        self.assertIn("ティアーズ・オブ・スティール", instructions)
        self.assertIn("翻訳", instructions)

    def test_audio_approved_form_value_survives_an_intermediate_click(self):
        goal = "Enter cat videos into the search box."
        first_observation = Observation(
            "voice-form-click", "https://example.test/", candidates=("search-field",),
            candidate_roles={"search-field": "searchbox"},
            candidate_descriptions={"search-field": "searchbox Search"},
            input_origin="continuous microphone",
        )
        second_observation = replace(first_observation, observation_id="voice-form-type")
        client = FakeVoiceDecisionClient(
            0.99, ("click:search-field", "type:search-field:dictated")
        )
        planner = D1Planner(
            client, lambda obs: offer_browser_actions(obs, goal),
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest", input_language="en",
            strategy="flat",
        )

        first_action = planner.decide(goal, first_observation, ())
        self.assertEqual(first_action.action_type, "click")
        second_action = planner.decide(
            goal,
            second_observation,
            (AgentStep(
                first_action, first_observation, ActionResult(True, True),
                second_observation,
            ),),
        )

        self.assertEqual(second_action.action_type, "type_text")
        self.assertEqual(second_action.parameters["text"], "cat videos")
        self.assertEqual(
            second_action.parameters["spoken_value_preflight_approved"], "cat videos"
        )

    def test_microphone_type_candidate_is_added_only_after_intent_and_audio_approval(self):
        goal = "Type cat video in the search box."
        observation = Observation(
            "voice-form-gated", "https://example.test/", candidates=("search-field",),
            candidate_roles={"search-field": "searchbox"},
            candidate_descriptions={"search-field": "searchbox Search"},
            input_origin="continuous microphone",
        )
        offered_by_observation = []

        def offer(obs):
            from lightbrowse.browser_actions import offer_browser_actions
            result = offer_browser_actions(obs, goal)
            offered_by_observation.append((obs.voice_text_approved, tuple(result)))
            return result

        client = FakeVoiceDecisionClient(0.99, "type:search-field:dictated")
        action = D1Planner(
            client, offer, require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest", input_language="en",
            strategy="flat",
        ).decide(goal, observation, ())

        self.assertEqual(action.action_type, "type_text")
        self.assertEqual(action.parameters["text"], "cat video")
        self.assertTrue(offered_by_observation)
        self.assertFalse(offered_by_observation[0][0])
        self.assertFalse(any(key.startswith("type:") for key in offered_by_observation[0][1]))
        approved_offers = [offers for approved, offers in offered_by_observation if approved]
        self.assertEqual(len(approved_offers), 1)
        self.assertIn("type:search-field:dictated", approved_offers[0])

    def test_d1_can_choose_an_alternative_asr_value_after_original_audio_checks(self):
        goal = "Type cat video in the search box."
        observation = Observation(
            "voice-form-alternative", "https://example.test/", candidates=("search-field",),
            candidate_roles={"search-field": "searchbox"},
            candidate_descriptions={"search-field": "searchbox Search"},
            input_origin="continuous microphone",
            voice_text_alternatives=("Type cat videos in the search box.",),
        )

        def offer(obs):
            from lightbrowse.browser_actions import offer_browser_actions
            return offer_browser_actions(obs, goal)

        class Client(FakeVoiceDecisionClient):
            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice", "choice": "matches",
                        "probabilities": {"matches": 0.95, "mismatch": 0.02, "uncertain": 0.03},
                    }}}
                return super().request(request)

        client = Client(0.99, "type:search-field:alternative-0-dictated")
        action = D1Planner(
            client, offer, require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest", input_language="en",
            strategy="flat",
        ).decide(goal, observation, ())

        self.assertEqual(action.action_type, "type_text")
        self.assertEqual(action.parameters["text"], "cat videos")
        self.assertEqual(action.parameters["spoken_value_preflight_approved"], "cat videos")

    def test_d1_can_choose_and_audio_verify_an_alternate_spoken_search_query(self):
        observation = Observation(
            "voice-search-alternative", "https://example.test/",
            input_origin="continuous microphone",
            voice_text_alternatives=("ユーチューブで手話のあいさつを検索して",),
        )
        goal = "youtubeで主話の挨拶を検索して"

        class Client(FakeVoiceDecisionClient):
            def __init__(self):
                super().__init__(0.99, "navigate-search-asr-alternative-0")
                self.checked_alternate_value = False
                self.alternative_evidence_seen = False

            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    self.checked_alternate_value = True
                    self.alternative_evidence_seen = bool(
                        request["state"].get("asr_alternative_transcripts")
                    )
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice", "choice": "matches",
                        "probabilities": {"matches": 0.95, "mismatch": 0.03, "uncertain": 0.02},
                    }}}
                return super().request(request)

        client = Client()
        action = D1Planner(
            client, lambda obs: offer_browser_actions(obs, goal),
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="ja", input_requires_review=True,
        ).decide(goal, observation, ())

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["destination"], "手話のあいさつ")
        self.assertTrue(client.checked_alternate_value)
        self.assertTrue(client.alternative_evidence_seen)

    def test_d1_retries_alternate_search_only_after_primary_fails_audio_preflight(self):
        observation = Observation(
            "voice-search-recovery", "https://example.test/",
            input_origin="continuous microphone",
            voice_text_alternatives=("ユーチューブで手話のあいさつを検索して",),
        )
        goal = "youtubeで主話の挨拶を検索して"

        class Client(FakeVoiceDecisionClient):
            def __init__(self):
                super().__init__(0.99, "navigate-search")
                self.preflight_values = []

            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    value = request["state"]["proposed_text"]
                    self.preflight_values.append(value)
                    if value == "主話の挨拶":
                        choice = "mismatch"
                        probabilities = {"matches": 0.10, "mismatch": 0.85, "uncertain": 0.05}
                    else:
                        choice = "matches"
                        probabilities = {"matches": 0.95, "mismatch": 0.03, "uncertain": 0.02}
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice", "choice": choice, "probabilities": probabilities,
                    }}}
                return super().request(request)

        client = Client()
        action = D1Planner(
            client, lambda obs: offer_browser_actions(obs, goal),
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="ja", input_requires_review=True,
        ).decide(goal, observation, ())

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["destination"], "手話のあいさつ")
        self.assertEqual(action.parameters["spoken_value_preflight_approved"], "手話のあいさつ")
        self.assertEqual(client.preflight_values, ["主話の挨拶", "手話のあいさつ"])
        trace = json.loads(action.raw_response)
        self.assertEqual(trace["voice_alternative_recovery"]["result"], "approved_alternative")
        self.assertEqual(trace["voice_alternative_recovery"]["rejected_choice_id"], "navigate-search")
        self.assertEqual(
            trace["voice_alternative_recovery"]["selected_choice_id"],
            "navigate-search-asr-alternative-0",
        )
        self.assertEqual(trace["spoken_text_preflight"]["choice"], "matches")

    def test_d1_does_not_run_an_alternate_search_when_its_audio_preflight_fails(self):
        observation = Observation(
            "voice-search-recovery-rejected", "https://example.test/",
            input_origin="continuous microphone",
            voice_text_alternatives=("ユーチューブで手話のあいさつを検索して",),
        )
        goal = "youtubeで主話の挨拶を検索して"

        class Client(FakeVoiceDecisionClient):
            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice", "choice": "mismatch",
                        "probabilities": {"matches": 0.08, "mismatch": 0.87, "uncertain": 0.05},
                    }}}
                return super().request(request)

        action = D1Planner(
            Client(0.99, "navigate-search"),
            lambda obs: offer_browser_actions(obs, goal),
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="ja", input_requires_review=True,
        ).decide(goal, observation, ())

        self.assertEqual(action.action_type, "ask_user")
        trace = json.loads(action.raw_response)
        self.assertEqual(
            trace["voice_alternative_recovery"]["result"],
            "no_approved_alternative",
        )

    def test_asr_disagreement_is_ignored_for_non_browser_speech(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.01, "click:downloads")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Review the transcript", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True, input_audio_wav=b"RIFFaudioWAVE",
            input_language="ja", input_requires_review=True)

        action = planner.decide("今日は晴れています", observation, ())

        self.assertEqual(action.action_type, "ignore")
        self.assertEqual(client.requests, [])

    def test_asr_disagreement_can_proceed_after_d1_approves_command_and_audio(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.99, "click:downloads")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Review the transcript", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True, input_audio_wav=b"RIFFaudioWAVE",
            input_language="ja", input_requires_review=True)

        action = planner.decide("検索欄に電気予報と入力して", observation, ())

        self.assertEqual(action.action_type, "click")
        self.assertEqual(action.parameters["intent_approval_probability"], 0.99)
        self.assertEqual(len(client.requests), 1)
        self.assertIn("messages", client.requests[0][0]["state"])

    def test_d1_audio_match_can_resolve_asr_disagreement_without_weakening_thresholds(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(
            0.99, "click:downloads",
            transcript_fidelity=("matches", {"matches": 0.95, "mismatch": 0.02, "uncertain": 0.03}),
        )
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Review the transcript", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True, input_audio_wav=b"RIFFaudioWAVE",
            input_language="ja", input_requires_review=True)

        action = planner.decide("ダウンロードページを開いて", observation, ())

        self.assertEqual(action.action_type, "click")
        self.assertGreaterEqual(
            action.parameters["intent_approval_probability"],
            MIN_MICROPHONE_INTENT_APPROVAL_PROBABILITY,
        )
        self.assertEqual(len(client.intent_requests), 1)
        self.assertIn("transcript_fidelity", client.intent_requests[0]["questions"])

    def test_asr_disagreement_with_d1_audio_mismatch_still_requires_review(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(
            0.99, "click:downloads",
            transcript_fidelity=("mismatch", {"matches": 0.10, "mismatch": 0.85, "uncertain": 0.05}),
        )
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Review the transcript", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True, input_audio_wav=b"RIFFaudioWAVE",
            input_language="ja", input_requires_review=True)

        action = planner.decide("ダウンロードページを開いて", observation, ())

        self.assertEqual(action.action_type, "ask_user")
        self.assertEqual(action.parameters["voice_transcript_fidelity"]["choice"], "mismatch")
        self.assertEqual(client.requests, [])

    def test_microphone_gate_silently_ignores_model_classified_non_requests(self):
        observation = Observation("voice", "https://example.test/")
        client = CategorizedVoiceDecisionClient("not_browser_request")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True)

        action = planner.decide("Hello, how are you?", observation, ())

        self.assertEqual(action.action_type, "ignore")
        self.assertIn("not_browser_request", client.intent_requests[0]["questions"]["browser_request"]["criteria"])
        self.assertEqual(client.intent_requests[0]["state"]["asr_transcript"], "Hello, how are you?")
        self.assertIn("asr_transcript", client.intent_requests[0]["state"])
        self.assertEqual(client.requests, [])

    def test_microphone_intent_prompt_treats_information_questions_as_search_goals(self):
        observation = Observation("voice", "about:blank")
        cases = (
            ("en", "When did finishing schools originate?", "information-seeking question", "research an answer"),
            ("ja", "フィニッシングスクールの起源はいつ？", "質問文", "質問形だけを理由に"),
        )
        for language, goal, expected_criterion, expected_instruction in cases:
            with self.subTest(language=language):
                client = CategorizedVoiceDecisionClient("not_browser_request")
                planner = D1Planner(
                    client,
                    lambda obs: {
                        "ask-user": ("Ask", Action("ask_user", obs.observation_id)),
                    },
                    require_intent_approval=True,
                    input_language=language,
                )

                planner.decide(goal, observation, ())

                intent = client.intent_requests[0]["questions"]["browser_request"]
                self.assertIn(expected_criterion, intent["criteria"]["browser_request"])
                self.assertIn(expected_instruction, intent["instructions"])

    def test_approved_information_question_is_routed_to_web_search(self):
        goal = "フィニッシングスクールの起源はいつ？"
        observation = Observation(
            "voice-information-question", "about:blank",
            input_origin="continuous microphone",
        )
        client = CategorizedVoiceDecisionClient(
            "browser_request", ("address_bar", "navigate-search-google")
        )
        planner = D1Planner(
            client,
            lambda current: offer_browser_actions(current, goal),
            require_intent_approval=True,
            input_language="ja",
        )

        action = planner.decide(goal, observation, ())

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["mode"], "search")
        route_request = client.requests[0][0]
        self.assertIn(
            "factual question seeking information from the web",
            route_request["state"]["decision_context"],
        )
        self.assertIn(
            "question itself is a sufficient search query",
            route_request["questions"]["next_action"]["instructions"],
        )
        self.assertIn(
            "complete question as the search goal",
            client.requests[1][0]["questions"]["next_action"]["instructions"],
        )

    def test_first_approved_microphone_step_lets_d1_select_the_exact_search_action(self):
        class SearchAudioClient(FakeVoiceDecisionClient):
            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice",
                        "choice": "matches",
                        "confidence": 0.95,
                        "probabilities": {"matches": 0.95, "mismatch": 0.03, "uncertain": 0.02},
                    }}}
                return super().request(request)

        goal = "フィニッシングスクールの起源はいつ？"
        observation = Observation(
            "voice-information-question-flat", "about:blank",
            input_origin="continuous microphone",
        )
        client = SearchAudioClient(0.99, "navigate-search-google")
        planner = D1Planner(
            client,
            lambda current: offer_browser_actions(current, goal),
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="ja",
        )

        action = planner.decide(goal, observation, ())

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["mode"], "search")
        self.assertEqual(len(client.requests), 1)
        offered = client.requests[0][1]
        self.assertIn("navigate-search-google", offered)
        self.assertIn("ask-user", offered)

    def test_d1_can_select_and_validate_an_alternate_information_question_transcript(self):
        class AlternativeSearchClient(FakeVoiceDecisionClient):
            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice",
                        "choice": "matches",
                        "confidence": 0.96,
                        "probabilities": {"matches": 0.96, "mismatch": 0.02, "uncertain": 0.02},
                    }}}
                return super().request(request)

        goal = "京都の清水寺はいつ建てられた？"
        alternative = "清水寺は何年に創建された？"
        observation = Observation(
            "voice-question-asr-disagreement", "about:blank",
            input_origin="continuous microphone",
            voice_text_alternatives=(alternative,),
        )
        client = AlternativeSearchClient(
            0.99,
            "navigate-search-asr-alternative-0",
            transcript_fidelity=("mismatch", {"matches": 0.04, "mismatch": 0.92, "uncertain": 0.04}),
        )
        planner = D1Planner(
            client,
            lambda current: offer_browser_actions(current, goal),
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="ja",
            input_requires_review=True,
        )

        action = planner.decide(goal, observation, ())

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["mode"], "search")
        self.assertEqual(action.parameters["destination"], alternative)
        self.assertEqual(action.parameters["spoken_value_preflight_approved"], alternative)

    def test_non_command_microphone_intent_check_uses_original_audio_to_reject_read_speech(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.01, "click:downloads")
        audio = b"RIFF\x04\x00\x00\x00WAVEtest"
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True, input_audio_wav=audio, input_language="en")

        action = planner.decide("Hello, how are you?", observation, ())

        self.assertEqual(action.action_type, "ignore")
        self.assertEqual(len(client.intent_requests), 1)
        request = client.intent_requests[0]
        self.assertEqual(set(request["questions"]), {"browser_request", "transcript_fidelity"})
        content = request["state"]["messages"][0]["content"]
        self.assertEqual(content[1]["type"], "input_audio")
        self.assertEqual(base64.b64decode(content[1]["input_audio"]["data"].split(",", 1)[1]), audio)

    def test_clear_microphone_intent_and_audio_fidelity_share_original_audio_request(self):
        class CombinedClient(FakeChoiceClient):
            def __init__(self):
                super().__init__("type:search")
                self.intent_requests = []
                self.action_request = None

            def request(self, request):
                self.intent_requests.append(request)
                if set(request["questions"]) == {"browser_request", "transcript_fidelity"}:
                    return {"answers": {
                        "browser_request": {
                            "type": "choice", "choice": "browser_request", "confidence": 0.99,
                            "probabilities": {
                                "browser_request": 0.99, "not_browser_request": 0.005, "unclear": 0.005,
                            },
                        },
                        "transcript_fidelity": {
                            "type": "choice", "choice": "matches", "confidence": 0.95,
                            "probabilities": {"matches": 0.95, "mismatch": 0.02, "uncertain": 0.03},
                        },
                    }}
                raise AssertionError("microphone intent must be checked with original audio")

            def decide(self, request, offered_options):
                self.action_request = request
                return super().decide(request, offered_options)

        observation = Observation(
            "voice-form", "https://example.test/", candidates=("search",),
            candidate_roles={"search": "searchbox"},
            candidate_descriptions={"search": "searchbox Search"},
        )
        audio = b"RIFF\x04\x00\x00\x00WAVEtest"
        client = CombinedClient()
        offered = {
            "type:search": (
                "Replace text in Search",
                Action("type_text", "voice-form", "search", {"text": "cat video"}),
            ),
            "ask-user": ("Review the recognized text", Action("ask_user", "voice-form")),
        }

        action = D1Planner(
            client, lambda _observation: offered,
            require_intent_approval=True, input_audio_wav=audio, input_language="en",
        ).decide("Type cat video into the Search box", observation, ())

        self.assertEqual(action.action_type, "type_text", action.raw_response)
        self.assertEqual(len(client.intent_requests), 1)
        intent_request = client.intent_requests[0]
        self.assertEqual(set(intent_request["questions"]), {"browser_request", "transcript_fidelity"})
        content = intent_request["state"]["messages"][0]["content"]
        self.assertEqual(content[1]["type"], "input_audio")
        self.assertEqual(base64.b64decode(content[1]["input_audio"]["data"].split(",", 1)[1]), audio)
        self.assertIsNotNone(client.action_request)
        self.assertIn("messages", client.action_request["state"])

    def test_microphone_gate_silently_ignores_unclear_speech_until_command_is_clear(self):
        observation = Observation("voice", "https://example.test/")
        client = CategorizedVoiceDecisionClient("unclear")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True)

        action = planner.decide("Maybe...", observation, ())

        self.assertEqual(action.action_type, "ignore")
        self.assertEqual(client.requests, [])

    def test_microphone_gate_continues_to_d1_action_selection_for_clear_requests(self):
        observation = Observation("voice", "https://example.test/")
        client = CategorizedVoiceDecisionClient("browser_request", "click:downloads")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True)

        action = planner.decide("Open Downloads", observation, ())

        self.assertEqual((action.action_type, action.target_id), ("click", "downloads"))
        self.assertEqual(len(client.requests), 1)

    def test_successful_query_entry_is_not_offered_again_when_submission_is_available(self):
        goal = "Search YouTube for 'Agent 327 Operation Barbershop Blender Studio' and play a matching video."
        current = Observation(
            "current", "https://www.youtube.com/", candidates=("current:e0", "current:e1"),
            candidate_descriptions={"current:e0": "textbox Search", "current:e1": "button Search"},
            candidate_roles={"current:e0": "searchbox", "current:e1": "button"},
            focused_candidate="current:e0",
        )
        previous = AgentStep(
            Action("type_text", "previous", "previous:e0", {
                "text": "Agent 327 Operation Barbershop Blender Studio", "replace": True,
            }),
            Observation("previous", "https://www.youtube.com/"),
            result=ActionResult(True, True),
            observation_after=current,
            goal_check_after=GoalCheck(False),
        )
        client = FakeChoiceClient(["use_current_page", "submit-search:e0"])

        action = D1Planner(client, lambda observation: offer_browser_actions(observation, goal)).decide(
            goal, current, (previous,)
        )

        self.assertEqual(action.action_type, "submit_search")
        direct_choices = client.requests[-1][1]
        self.assertIn("submit-search:e0", direct_choices)
        self.assertFalse(any(choice.startswith("type:") for choice in direct_choices))

    def test_visual_click_confirmation_can_reject_an_unrelated_dom_target(self):
        observation = Observation(
            "visual-confirm-negative",
            "https://example.test/",
            title="Fixture",
            candidates=("visual-confirm-negative:e0",),
            candidate_descriptions={"visual-confirm-negative:e0": "link Documentation"},
            candidate_roles={"visual-confirm-negative:e0": "link"},
            candidate_bounds={"visual-confirm-negative:e0": (8, 8, 100, 24)},
            screenshot=b"fixture-image",
            viewport_size=(900, 600),
        )
        client = FakeChoiceClient(["click:e0", "ask-user"])
        offered = {
            "click:e0": (
                "Click the currently visible link Documentation",
                Action("click", observation.observation_id, "visual-confirm-negative:e0"),
            ),
            "ask-user": ("Ask the user to clarify the target", Action("ask_user", observation.observation_id)),
        }

        result = D1Planner(
            client, lambda _observation: offered, verify_visual_clicks=True
        ).decide("Click the yellow square on the right", observation, ())

        self.assertEqual(result.action_type, "ask_user")
        self.assertEqual(len(client.requests), 2)
        confirmation = client.requests[1][0]
        self.assertEqual(
            list(confirmation["questions"]["next_action"]["criteria"]),
            ["execute-confirmed-click", "ask-user"],
        )
        self.assertIn("yellow square", confirmation["state"]["goal"])

    def test_visual_click_confirmation_preserves_a_confirmed_coordinate(self):
        observation = Observation(
            "visual-confirm-positive",
            "https://example.test/",
            screenshot=b"fixture-image",
            viewport_size=(900, 600),
        )
        coordinate = {"x": 750, "y": 100, "observation_id": observation.observation_id}
        client = FakeChoiceClient(["screen:r0:c0", "execute-confirmed-click"])
        offered = {
            "screen:r0:c0": (
                "Click the upper-right screenshot grid cell",
                Action("click", observation.observation_id, parameters={"coordinate": coordinate}),
            ),
            "ask-user": ("Ask the user to clarify the target", Action("ask_user", observation.observation_id)),
        }

        result = D1Planner(
            client, lambda _observation: offered, verify_visual_clicks=True
        ).decide("Click the yellow square on the right", observation, ())

        self.assertEqual(result.action_type, "click")
        self.assertEqual(result.parameters["coordinate"], coordinate)
        self.assertEqual(result.parameters["visual_target_confirmation_probability"], 0.9)
        self.assertEqual(len(client.requests), 2)
        self.assertIn(
            "upper-right screenshot grid cell",
            client.requests[1][0]["state"]["decision_context"],
        )

    def test_visual_click_confirmation_below_confidence_boundary_asks_user(self):
        observation = Observation(
            "visual-confirm-low-confidence",
            "https://example.test/",
            screenshot=b"fixture-image",
            viewport_size=(900, 600),
        )
        coordinate = {"x": 750, "y": 100, "observation_id": observation.observation_id}
        client = FakeLowConfirmationClient(["screen:r0:c0", "execute-confirmed-click"])
        offered = {
            "screen:r0:c0": (
                "Click the upper-right screenshot grid cell",
                Action("click", observation.observation_id, parameters={"coordinate": coordinate}),
            ),
            "ask-user": ("Ask the user to clarify the target", Action("ask_user", observation.observation_id)),
        }

        result = D1Planner(
            client, lambda _observation: offered, verify_visual_clicks=True
        ).decide("Click the yellow square on the right", observation, ())

        self.assertEqual(result.action_type, "ask_user")
        self.assertEqual(len(client.requests), 2)

    def test_candidate_cap_preserves_goal_relevant_targets_without_selecting_them(self):
        target_ids = tuple(f"target-{index}" for index in range(20))
        observation = Observation(
            "many-links",
            "https://example.test/",
            candidates=target_ids,
            candidate_descriptions={
                target_id: "link Downloads" if target_id == "target-19" else f"link unrelated {index}"
                for index, target_id in enumerate(target_ids)
            },
            candidate_roles={target_id: "link" for target_id in target_ids},
            candidate_bounds={target_id: (100, 100, 40, 20) for target_id in target_ids},
            viewport_size=(900, 600),
        )
        offered = {
            f"click:{target_id}": (
                f"Click {observation.candidate_descriptions[target_id]}",
                Action("click", observation.observation_id, target_id),
            )
            for target_id in target_ids
        }

        bounded, omitted = _bound_target_action_choices(
            offered,
            observation,
            goal="Python公式サイトからダウンロードページを開いて",
        )

        self.assertIn("click:target-19", bounded)
        self.assertEqual(omitted, 4)
        self.assertNotEqual(next(iter(bounded)), "click:target-19")

    def test_candidate_cap_reserves_relevant_targets_before_spatial_diversity(self):
        target_ids = tuple(f"target-{index}" for index in range(9))
        observation = Observation(
            "distributed-links", "https://example.test/", candidates=target_ids,
            candidate_descriptions={
                target_id: (
                    "link Getting started guide"
                    if index == 0 else f"link unrelated result {index}"
                )
                for index, target_id in enumerate(target_ids)
            },
            candidate_roles={target_id: "link" for target_id in target_ids},
            candidate_bounds={
                target_id: ((900 if index == 0 else 30 * index), 500 if index == 0 else 30, 20, 20)
                for index, target_id in enumerate(target_ids)
            },
            viewport_size=(1000, 700),
        )
        offered = {
            f"click:{target_id}": (
                observation.candidate_descriptions[target_id],
                Action("click", observation.observation_id, target_id),
            )
            for target_id in target_ids
        }

        bounded, _omitted = _bound_target_action_choices(
            offered, observation, limit=4, goal="Open the getting started guide",
        )

        self.assertIn("click:target-0", bounded)
        self.assertEqual(len(bounded), 4)

    def test_initial_search_provider_is_selected_by_d1_not_a_fixed_web_search(self):
        observation = Observation(
            "start", "https://example.test/", title="Home",
            candidates=("unrelated",), candidate_roles={"unrelated": "link"},
            candidate_descriptions={"unrelated": "link Unrelated article"},
        )
        client = FakeChoiceClient(["address_bar", "navigate-search-youtube"])

        def offer(obs):
            return {
                "navigate-search": (
                    "Search the web",
                    Action("navigate", obs.observation_id,
                           parameters={"mode": "search", "destination": "music", "search_site": None}),
                ),
                "click:unrelated": (
                    "Open the unrelated visible link",
                    Action("click", obs.observation_id, "unrelated"),
                ),
                "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
            }

        action = D1Planner(client, offer).decide("Find and play an uplifting song", observation, ())

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["search_site"], "youtube")
        route_options = client.requests[0][1]
        self.assertIn("address_bar", route_options)
        self.assertNotIn("navigate-search-google", route_options)
        self.assertNotIn("navigate-search-youtube", route_options)
        self.assertIn("click:unrelated", route_options)
        action_options = client.requests[1][1]
        self.assertIn("navigate-search-google", action_options)
        self.assertIn("navigate-search-youtube", action_options)
        self.assertIn("'music'", action_options["navigate-search-google"])
        self.assertIn("'music'", action_options["navigate-search-youtube"])
        self.assertIn("'music'", action_options["navigate-search-youtube"])
        self.assertIn("matching video, song", action_options["navigate-search-youtube"])
        self.assertIn("explicitly asked for a web search", client.requests[1][0]["state"]["decision_context"])
        instructions = client.requests[0][0]["questions"]["next_action"]["instructions"]
        self.assertIn("for a requested playable song or video, prefer an offered media-focused provider", instructions)
        self.assertIn("This is a preference, not a fixed route", instructions)

    def test_explicit_search_goal_keeps_d1_choice_but_removes_unrelated_page_routes(self):
        observation = Observation(
            "start", "https://www.python.org/", title="Python.org",
            candidates=("link-1", "link-2"),
            candidate_roles={"link-1": "link", "link-2": "link"},
            candidate_descriptions={"link-1": "link Downloads", "link-2": "link Community"},
        )
        client = FakeChoiceClient("navigate-search")

        def offer(obs):
            return {
                "navigate-search": (
                    "Search YouTube for lofi hip hop radio",
                    Action("navigate", obs.observation_id,
                           parameters={"mode": "search", "destination": "lofi hip hop radio", "search_site": "youtube"}),
                ),
                "click:downloads": (
                    "Open Downloads",
                    Action("click", obs.observation_id, "link-1"),
                ),
                "click:community": (
                    "Open Community",
                    Action("click", obs.observation_id, "link-2"),
                ),
                "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
                "finish": ("Finish", Action("finish", obs.observation_id)),
            }

        selected = D1Planner(client, offer).decide(
            "Search YouTube for lofi hip hop radio.", observation, (),
        )

        self.assertEqual(selected.action_type, "navigate")
        self.assertEqual(selected.parameters["destination"], "lofi hip hop radio")
        route_options = client.requests[0][1]
        self.assertEqual(set(route_options), {"navigate-search"})
        self.assertEqual(route_options["navigate-search"], "Search YouTube for lofi hip hop radio")

    def test_explicit_youtube_search_uses_provider_even_when_page_searchbox_is_focused(self):
        observation = Observation(
            "focused-search", "https://example.test/", title="Home",
            candidates=("search",),
            candidate_roles={"search": "searchbox"},
            candidate_descriptions={"search": "searchbox Search"},
            focused_candidate="search",
        )
        client = FakeChoiceClient("navigate-search")
        goal = "YouTubeで手話のあいさつを検索して"

        def offer(obs):
            return {
                "navigate-search": (
                    "Search YouTube for 手話のあいさつ",
                    Action("navigate", obs.observation_id, parameters={
                        "mode": "search", "destination": "手話のあいさつ", "search_site": "youtube",
                    }),
                ),
                "type:search": (
                    "Enter 手話のあいさつ into the page searchbox",
                    Action("type_text", obs.observation_id, "search", parameters={
                        "text": "手話のあいさつ", "replace": True,
                    }),
                ),
                "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
            }

        selected = D1Planner(client, offer).decide(goal, observation, ())

        self.assertEqual(selected.action_type, "navigate")
        self.assertEqual(selected.parameters["search_site"], "youtube")
        self.assertEqual(set(client.requests[0][1]), {"navigate-search"})

    def test_katakana_youtube_search_routes_to_youtube_in_production_action_builder(self):
        observation = Observation(
            "focused-search", "https://example.test/", title="Home",
            candidates=("search",),
            candidate_roles={"search": "searchbox"},
            candidate_descriptions={"search": "searchbox Search"},
            focused_candidate="search",
        )
        goal = "ユーチューブで手話のあいさつを検索して"
        client = FakeChoiceClient("navigate-search")

        selected = D1Planner(client, lambda obs: offer_browser_actions(obs, goal)).decide(
            goal, observation, (),
        )

        self.assertEqual(selected.action_type, "navigate")
        self.assertEqual(selected.parameters["search_site"], "youtube")
        self.assertEqual(selected.parameters["destination"], "手話のあいさつ")
        self.assertEqual(set(client.requests[0][1]), {"navigate-search"})

    def test_d1_can_choose_an_audio_approved_alternate_search_transcript(self):
        observation = Observation(
            "voice", "https://example.test/", input_origin="continuous microphone",
            voice_text_approved=True,
            voice_text_alternatives=("ユーチューブで手話のあいさつを検索して",),
        )
        goal = "youtubeで主話の挨拶を検索して"
        client = FakeChoiceClient("navigate-search-asr-alternative-0")

        selected = D1Planner(
            client, lambda obs: offer_browser_actions(obs, goal),
        ).decide(goal, observation, ())

        self.assertEqual(selected.action_type, "navigate")
        self.assertEqual(selected.parameters["destination"], "手話のあいさつ")
        self.assertIn("navigate-search-asr-alternative-0", client.requests[0][1])

    def test_negative_youtube_mention_is_not_reduced_to_a_search_action(self):
        observation = Observation("start", "https://www.python.org/", title="Python.org")
        client = FakeChoiceClient("ask-user")

        def offer(obs):
            return {
                "navigate-search": (
                    "Search the web for the full utterance",
                    Action("navigate", obs.observation_id,
                           parameters={"mode": "search", "destination": obs.title, "search_site": None}),
                ),
                "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
            }

        selected = D1Planner(client, offer).decide(
            "Don't search YouTube for cats; I'm only mentioning it.", observation, (),
        )

        self.assertEqual(selected.action_type, "ask_user")
        self.assertNotEqual(set(client.requests[0][1]), {"navigate-search"})

    def test_search_provider_candidates_are_not_keyword_filtered_by_application(self):
        observation = Observation("start", "https://example.test/", title="Home")
        client = FakeChoiceClient("navigate-search-google")

        def offer(obs):
            return {
                "navigate-search": (
                    "Search the web",
                    Action("navigate", obs.observation_id,
                           parameters={"mode": "search", "destination": "downloads", "search_site": None}),
                ),
                "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
            }

        action = D1Planner(client, offer).decide("Find Python downloads", observation, ())

        self.assertEqual(action.parameters["search_site"], "google")
        self.assertIn("navigate-search-google", client.requests[0][1])
        self.assertIn("navigate-search-youtube", client.requests[0][1])

    def test_dense_page_targets_are_bounded_and_truncation_is_explicit(self):
        candidate_ids = tuple(f"obs:e{index}" for index in range(120))
        descriptions = {candidate_id: f"link Result {index}" for index, candidate_id in enumerate(candidate_ids)}
        roles = {candidate_id: "link" for candidate_id in candidate_ids}
        bounds = {
            candidate_id: ((index % 10) * 100, (index // 10) * 60, 80, 30)
            for index, candidate_id in enumerate(candidate_ids)
        }
        observation = Observation(
            "obs", "https://example.test/results", candidates=candidate_ids,
            viewport_size=(1000, 720), candidate_descriptions=descriptions,
            candidate_roles=roles, candidate_bounds=bounds,
        )
        offered = {
            f"click:e{index}": (descriptions[candidate_id], Action("click", "obs", candidate_id))
            for index, candidate_id in enumerate(candidate_ids)
        }
        offered["ask-user"] = ("Ask the user", Action("ask_user", "obs"))
        offered["finish"] = ("Propose completion", Action("finish", "obs"))
        client = FakeChoiceClient("click:e0")

        action = D1Planner(client, lambda _obs: offered, strategy="flat").decide(
            "Click the Python documentation link", observation, ()
        )

        self.assertEqual(action.action_type, "click")
        submitted_options = client.requests[0][1]
        self.assertLessEqual(sum(key.startswith("click:") for key in submitted_options), 16)
        self.assertEqual(submitted_options["click:e0"], "link Result 0")
        self.assertIn("104 target(s)", client.requests[0][0]["state"]["decision_context"])
        self.assertIn("screenshot grid remains available", client.requests[0][0]["state"]["decision_context"])

    def test_failed_action_is_reported_as_recovery_context_to_d1(self):
        before = Observation("before", "https://example.test/start")
        previous_result_observation = Observation(
            "current", "https://html.duckduckgo.com/html/?q=music", title="DuckDuckGo"
        )
        current = replace(
            previous_result_observation,
            recovery_context="The previous navigate action made no progress.",
        )
        history = (AgentStep(
            Action("navigate", before.observation_id, parameters={"mode": "search", "destination": "music"}),
            before,
            result=ActionResult(False, False, "navigation failed"),
            observation_after=previous_result_observation,
            goal_check_after=GoalCheck(False),
        ),)
        client = FakeChoiceClient("ask-user")
        planner = D1Planner(client, lambda obs: {
            "navigate-search": ("Search again", Action("navigate", obs.observation_id, parameters={"mode": "search", "destination": "music"})),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Find and play a cheerful song", current, history)

        self.assertEqual(action.action_type, "ask_user")
        context = client.requests[0][0]["state"]["decision_context"]
        self.assertIn("previous browser action failed", context)
        self.assertIn("one retry may be considered only from this fresh observation", context)
        recent = client.requests[0][0]["state"]["recent_actions"][0]
        self.assertFalse(recent["succeeded"])
        self.assertFalse(recent["state_changed"])

    def test_no_progress_action_is_reported_as_recovery_context_to_d1(self):
        before = Observation("before", "https://example.test/start")
        previous_result_observation = Observation("current", before.url, title="Start")
        current = replace(
            previous_result_observation,
            recovery_context="The previous navigate action made no progress.",
        )
        history = (AgentStep(
            Action("navigate", before.observation_id, parameters={"mode": "search", "destination": "music"}),
            before,
            result=ActionResult(True, False, "same page"),
            observation_after=previous_result_observation,
            goal_check_after=GoalCheck(False),
        ),)
        client = FakeChoiceClient("ask-user")
        planner = D1Planner(client, lambda obs: {
            "navigate-search": ("Search again", Action("navigate", obs.observation_id, parameters={"mode": "search", "destination": "music"})),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Find and play a cheerful song", current, history)

        self.assertEqual(action.action_type, "ask_user")
        self.assertIn("previous browser action produced no observable state change", client.requests[0][0]["state"]["decision_context"])
        recent = client.requests[0][0]["state"]["recent_actions"][0]
        self.assertTrue(recent["succeeded"])
        self.assertFalse(recent["state_changed"])

    def test_no_progress_click_target_is_removed_before_d1_recovery_choice(self):
        before = Observation(
            "before", "https://search.example.test/",
            candidates=("before:e0",),
            candidate_descriptions={"before:e0": "link Getting started — pandas 3.1.1 documentation"},
            candidate_roles={"before:e0": "link"},
        )
        current = Observation(
            "current", before.url,
            candidates=("current:e0", "current:e1"),
            candidate_descriptions={
                "current:e0": "link Getting started — pandas 3.1.1 documentation · Link preview",
                "current:e1": "link Getting started — pandas 3.1.1 documentation pandas - Python",
            },
            candidate_roles={"current:e0": "link", "current:e1": "link"},
        )
        previous = AgentStep(
            Action("click", before.observation_id, "before:e0"),
            before,
            result=ActionResult(True, False, "click produced no page change"),
            observation_after=current,
        )
        offered = {
            "click:e0": ("Click the exact title", Action("click", current.observation_id, "current:e0")),
            "click:e1": ("Click the result card", Action("click", current.observation_id, "current:e1")),
            "ask-user": ("Ask the user", Action("ask_user", current.observation_id)),
        }
        client = FakeChoiceClient("click:e1")

        action = D1Planner(client, lambda _: offered, strategy="flat").decide(
            "Open the official getting started documentation", current, (previous,)
        )

        submitted = client.requests[0][1]
        context = client.requests[0][0]["state"]["decision_context"]
        self.assertNotIn("click:e0", submitted)
        self.assertIn("click:e1", submitted)
        self.assertIn("ask-user", submitted)
        self.assertIn("no observable page change", context)
        self.assertEqual(action.target_id, "current:e1")

    def test_search_without_results_gives_d1_recovery_evidence(self):
        before = Observation("before", "https://example.test/", title="Home")
        current = Observation(
            "current", "https://html.duckduckgo.com/html/?q=song", title="DuckDuckGo",
            candidates=("home-link",), candidate_roles={"home-link": "link"},
            candidate_descriptions={"home-link": "link DuckDuckGo home"},
        )
        history = (AgentStep(
            Action("navigate", before.observation_id, parameters={"mode": "search", "destination": "song"}),
            before,
            result=ActionResult(True, True, "navigated"),
            observation_after=current,
            goal_check_after=GoalCheck(False),
        ),)
        client = FakeChoiceClient("ask-user")
        planner = D1Planner(client, lambda obs: {
            "navigate-search": ("Search again", Action("navigate", obs.observation_id, parameters={"mode": "search", "destination": "song"})),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Find and play a song", current, history)

        self.assertEqual(action.action_type, "ask_user")
        self.assertIn("at most one link", client.requests[0][0]["state"]["decision_context"])

    def test_d1_can_choose_google_as_recovery_after_empty_generic_search(self):
        before = Observation("before", "https://example.test/", title="Home")
        current = Observation(
            "current", "https://html.duckduckgo.com/html/?q=song", title="DuckDuckGo",
            candidates=("home-link",), candidate_roles={"home-link": "link"},
        )
        history = (AgentStep(
            Action("navigate", before.observation_id, parameters={"mode": "search", "destination": "song", "search_site": None}),
            before,
            result=ActionResult(True, True, "navigated"),
            observation_after=current,
            goal_check_after=GoalCheck(False),
        ),)
        client = FakeChoiceClient("navigate-search-google")
        planner = D1Planner(client, lambda obs: {
            "navigate-search": ("Search the web", Action("navigate", obs.observation_id, parameters={"mode": "search", "destination": "song", "search_site": None})),
            "click:home": ("Open visible home link", Action("click", obs.observation_id, "home-link")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Find and play a song", current, history)

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["search_site"], "google")
        self.assertIn("navigate-search-google", client.requests[0][1])
        self.assertNotIn("address_bar", client.requests[0][1])
        self.assertNotIn("navigate-search", client.requests[0][1])
        self.assertIn(
            "Choose the most suitable one of the offered alternate-provider actions",
            client.requests[0][0]["questions"]["next_action"]["instructions"],
        )

    def test_d1_can_choose_youtube_for_sparse_media_discovery_recovery(self):
        before = Observation("before", "https://example.test/", title="Home")
        current = Observation(
            "current", "https://html.duckduckgo.com/html/?q=song", title="DuckDuckGo",
            candidates=("home-link",), candidate_roles={"home-link": "link"},
        )
        history = (AgentStep(
            Action("navigate", before.observation_id, parameters={"mode": "search", "destination": "song", "search_site": None}),
            before,
            result=ActionResult(True, True, "navigated"),
            observation_after=current,
            goal_check_after=GoalCheck(False),
        ),)
        client = FakeChoiceClient("navigate-search-youtube")
        planner = D1Planner(client, lambda obs: {
            "navigate-search": ("Search the web", Action("navigate", obs.observation_id, parameters={"mode": "search", "destination": "song", "search_site": None})),
            "click:home": ("Open visible home link", Action("click", obs.observation_id, "home-link")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Find and play a song", current, history)

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["search_site"], "youtube")
        self.assertIn("navigate-search-youtube", client.requests[0][1])
        self.assertIn("navigate-search-google", client.requests[0][1])
        self.assertIn("choose YouTube unless the current evidence gives a concrete reason it cannot help", client.requests[0][0]["questions"]["next_action"]["instructions"])

    def test_non_media_recovery_does_not_offer_youtube(self):
        before = Observation("before", "https://example.test/", title="Home")
        current = Observation(
            "current", "https://html.duckduckgo.com/html/?q=python", title="DuckDuckGo",
            candidates=("home-link",), candidate_roles={"home-link": "link"},
        )
        history = (AgentStep(
            Action("navigate", before.observation_id, parameters={"mode": "search", "destination": "python"}),
            before,
            result=ActionResult(True, True, "navigated"),
            observation_after=current,
            goal_check_after=GoalCheck(False),
        ),)
        client = FakeChoiceClient("navigate-search-google")
        planner = D1Planner(client, lambda obs: {
            "navigate-search": ("Search the web", Action("navigate", obs.observation_id, parameters={"mode": "search", "destination": "python"})),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        planner.decide("Find Python downloads", current, history)

        self.assertNotIn("navigate-search-youtube", client.requests[0][1])

    def test_d1_is_not_offered_another_search_after_both_providers_return_sparse_pages(self):
        start = Observation("start", "https://example.test/", title="Home")
        google_page = Observation(
            "google", "https://www.google.com/search?q=song", title="Google",
            candidates=("g-home",), candidate_roles={"g-home": "link"},
        )
        youtube_page = Observation(
            "youtube", "https://www.youtube.com/results?search_query=song", title="YouTube",
            candidates=("y-home",), candidate_roles={"y-home": "link"},
        )
        current = Observation(
            "current", "https://www.google.com/search?q=song", title="Google",
            candidates=("g-home",), candidate_roles={"g-home": "link"},
        )
        history = (
            AgentStep(
                Action("navigate", "start", parameters={"mode": "search", "destination": "song"}),
                start, ActionResult(True, True, "searched"), google_page, GoalCheck(False),
            ),
            AgentStep(
                Action("navigate", "google", parameters={"mode": "search", "destination": "song", "search_site": "youtube"}),
                google_page, ActionResult(True, True, "searched"), youtube_page, GoalCheck(False),
            ),
            AgentStep(
                Action("navigate", "youtube", parameters={"mode": "search", "destination": "song", "search_site": "google"}),
                youtube_page, ActionResult(True, True, "searched"), current, GoalCheck(False),
            ),
        )
        client = FakeChoiceClient("ask-user")
        planner = D1Planner(client, lambda obs: {
            "navigate-search": ("Search the web", Action("navigate", obs.observation_id, parameters={"mode": "search", "destination": "song"})),
            "click:ddg-home": ("Click the visible link", Action("click", obs.observation_id, "ddg-home")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Find and play a song", current, history)

        self.assertEqual(action.action_type, "ask_user")
        self.assertNotIn("navigate-search", client.requests[0][1])
        self.assertNotIn("navigate-search-youtube", client.requests[0][1])
        self.assertIn("every relevant provider tried so far returned no usable results", client.requests[0][0]["state"]["decision_context"])

    def test_sparse_google_search_offers_youtube_and_generic_search_for_d1_recovery(self):
        before = Observation("before", "https://example.test/", title="Home")
        current = Observation(
            "google", "https://www.google.com/search?q=song", title="Google",
            candidates=("google-home",), candidate_roles={"google-home": "link"},
        )
        history = (AgentStep(
            Action("navigate", "before", parameters={
                "mode": "search", "destination": "song", "search_site": "google",
            }),
            before, ActionResult(True, True, "searched"), current, GoalCheck(False),
        ),)
        client = FakeChoiceClient("navigate-search-youtube")
        planner = D1Planner(client, lambda obs: {
            "navigate-search": (
                "Search DuckDuckGo",
                Action("navigate", obs.observation_id, parameters={
                    "mode": "search", "destination": "song", "search_site": None,
                }),
            ),
            "click:google-home": (
                "Open the visible home link",
                Action("click", obs.observation_id, "google-home"),
            ),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Find and play an uplifting song", current, history)

        self.assertEqual((action.action_type, action.parameters["search_site"]), ("navigate", "youtube"))
        offered = client.requests[0][1]
        self.assertNotIn("navigate-search-google", offered)
        self.assertIn("navigate-search-youtube", offered)
        self.assertIn("navigate-search", offered)
        self.assertIn(
            "choose YouTube unless the current evidence gives a concrete reason it cannot help",
            client.requests[0][0]["questions"]["next_action"]["instructions"],
        )

    def test_failed_search_reload_keeps_untried_provider_recovery_available(self):
        before = Observation("before", "https://example.test/", title="Home")
        google_result = Observation(
            "google-result", "https://www.google.com/search?q=song", title="Google",
            candidates=("google-home",), candidate_roles={"google-home": "link"},
            page_load_failed=True,
        )
        google_after_reload = Observation(
            "google-reloaded", "https://www.google.com/search?q=song&sei=tracking", title="Google",
            candidates=("google-home",), candidate_roles={"google-home": "link"},
            page_load_failed=True,
        )
        history = (
            AgentStep(
                Action("navigate", "before", parameters={
                    "mode": "search", "destination": "song", "search_site": "google",
                }),
                before, ActionResult(True, True, "searched"), google_result, GoalCheck(False),
            ),
            AgentStep(
                Action("reload", "google-result"),
                google_result, ActionResult(False, True, "reload failed"), google_after_reload,
                GoalCheck(False),
            ),
        )
        client = FakeChoiceClient("navigate-search-youtube")
        planner = D1Planner(client, lambda obs: {
            "navigate-search": (
                "Search DuckDuckGo",
                Action("navigate", obs.observation_id, parameters={
                    "mode": "search", "destination": "song", "search_site": None,
                }),
            ),
            "reload": ("Reload current page", Action("reload", obs.observation_id)),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Find and play an uplifting song", google_after_reload, history)

        self.assertEqual((action.action_type, action.parameters["search_site"]), ("navigate", "youtube"))
        self.assertIn("navigate-search-youtube", client.requests[0][1])
        self.assertIn(
            "choose YouTube unless the current evidence gives a concrete reason it cannot help",
            client.requests[0][0]["questions"]["next_action"]["instructions"],
        )

    def test_sparse_loaded_search_does_not_offer_reload_as_recovery(self):
        before = Observation("before", "https://example.test/", title="Home")
        current = Observation(
            "google", "https://www.google.com/search?q=song", title="Google",
            candidates=("google-home",), candidate_roles={"google-home": "link"},
        )
        history = (AgentStep(
            Action("navigate", "before", parameters={
                "mode": "search", "destination": "song", "search_site": "google",
            }),
            before, ActionResult(True, True, "searched"), current, GoalCheck(False),
        ),)
        client = FakeChoiceClient("navigate-search-youtube")
        planner = D1Planner(client, lambda obs: {
            "navigate-search": (
                "Search DuckDuckGo",
                Action("navigate", obs.observation_id, parameters={
                    "mode": "search", "destination": "song", "search_site": None,
                }),
            ),
            "reload": ("Reload current page", Action("reload", obs.observation_id)),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        planner.decide("Find and play an uplifting song", current, history)

        self.assertNotIn("reload", client.requests[0][1])
        self.assertIn("navigate-search-youtube", client.requests[0][1])

    def test_failed_sparse_search_keeps_reload_available(self):
        before = Observation("before", "https://example.test/", title="Home")
        current = Observation(
            "google", "https://www.google.com/search?q=song", title="Google",
            candidates=("google-home",), candidate_roles={"google-home": "link"},
            page_load_failed=True,
        )
        history = (AgentStep(
            Action("navigate", "before", parameters={
                "mode": "search", "destination": "song", "search_site": "google",
            }),
            before, ActionResult(True, True, "searched"), current, GoalCheck(False),
        ),)
        client = FakeChoiceClient("reload")
        planner = D1Planner(client, lambda obs: {
            "reload": ("Reload current page", Action("reload", obs.observation_id)),
            "navigate-search": (
                "Search DuckDuckGo",
                Action("navigate", obs.observation_id, parameters={
                    "mode": "search", "destination": "song", "search_site": None,
                }),
            ),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Find and play an uplifting song", current, history)

        self.assertEqual(action.action_type, "reload")
        self.assertIn("reload", client.requests[0][1])

    def test_sparse_search_still_loading_offers_wait_not_reload_or_new_search(self):
        before = Observation("before", "https://example.test/", title="Home")
        current = Observation(
            "google", "https://www.google.com/search?q=song", title="Google",
            candidates=("google-home",), candidate_roles={"google-home": "link"},
            is_loading=True,
        )
        history = (AgentStep(
            Action("navigate", "before", parameters={
                "mode": "search", "destination": "song", "search_site": "google",
            }),
            before, ActionResult(True, True, "searched"), current, GoalCheck(False),
        ),)
        client = FakeChoiceClient("wait-load")
        planner = D1Planner(client, lambda obs: {
            "reload": ("Reload current page", Action("reload", obs.observation_id)),
            "wait-load": ("Wait for loading", Action("wait", obs.observation_id)),
            "navigate-search": (
                "Search DuckDuckGo",
                Action("navigate", obs.observation_id, parameters={
                    "mode": "search", "destination": "song", "search_site": None,
                }),
            ),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Find and play an uplifting song", current, history)

        self.assertEqual(action.action_type, "wait")
        self.assertIn("wait-load", client.requests[0][1])
        self.assertNotIn("reload", client.requests[0][1])
        self.assertNotIn("navigate-search", client.requests[0][1])
        self.assertIn("still loading", client.requests[0][0]["state"]["decision_context"])

    def test_explicit_new_search_cancels_an_obsolete_inflight_page_load(self):
        current = Observation(
            "slow-page", "https://www.youtube.com/", title="YouTube",
            candidates=("search",), candidate_roles={"search": "searchbox"},
            candidate_descriptions={"search": "searchbox Search"}, is_loading=True,
        )
        client = FakeChoiceClient("stop-loading")
        planner = D1Planner(client, lambda observation: {
            "stop-loading": ("Cancel obsolete navigation", Action("stop_loading", observation.observation_id)),
            "wait-load": ("Wait for current navigation", Action("wait", observation.observation_id)),
            "navigate-search-youtube": (
                "Search YouTube for coastal glacier footage",
                Action("navigate", observation.observation_id, parameters={
                    "mode": "search", "search_site": "youtube",
                    "destination": "coastal glacier footage",
                }),
            ),
            "ask-user": ("Ask the user", Action("ask_user", observation.observation_id)),
        })

        action = planner.decide(
            "Search YouTube for 'coastal glacier footage'.", current, ()
        )

        self.assertEqual(action.action_type, "stop_loading")
        self.assertEqual(
            set(client.requests[0][0]["questions"]["next_action"]["criteria"]),
            {"stop-loading"},
        )

    def test_explicit_search_waits_when_its_requested_results_are_already_loading(self):
        current = Observation(
            "search-page", "https://www.youtube.com/results?search_query=coastal+glacier+footage",
            title="YouTube", is_loading=True,
        )
        client = FakeChoiceClient("wait-load")
        planner = D1Planner(client, lambda observation: {
            "stop-loading": ("Cancel current navigation", Action("stop_loading", observation.observation_id)),
            "wait-load": ("Wait for current results", Action("wait", observation.observation_id)),
            "navigate-search-youtube": (
                "Repeat the YouTube search",
                Action("navigate", observation.observation_id, parameters={
                    "mode": "search", "search_site": "youtube",
                    "destination": "coastal glacier footage",
                }),
            ),
            "ask-user": ("Ask the user", Action("ask_user", observation.observation_id)),
        })

        action = planner.decide(
            "Search YouTube for 'coastal glacier footage'.", current, ()
        )

        self.assertEqual(action.action_type, "wait")
        self.assertIn("wait-load", client.requests[0][0]["questions"]["next_action"]["criteria"])

    def test_loading_youtube_results_still_allow_matching_visible_video(self):
        goal = "Search YouTube for 'Glass Half Blender Studio open movie' and play a matching video."
        observation = Observation(
            "youtube-results-loading",
            "https://www.youtube.com/results?search_query=Glass+Half+Blender+Studio+open+movie",
            candidates=("video",),
            candidate_descriptions={"video": "link Glass Half Blender Open Movie destination=/watch"},
            candidate_roles={"video": "link"},
            candidate_link_paths={"video": "/watch"},
            is_loading=True,
        )
        client = FakeChoiceClient("click:video")
        planner = D1Planner(client, lambda current: {
            "click:video": ("Open Glass Half Blender Open Movie", Action("click", current.observation_id, "video")),
            "wait-load": ("Wait for current results", Action("wait", current.observation_id)),
            "stop-loading": ("Stop loading", Action("stop_loading", current.observation_id)),
            "ask-user": ("Ask the user", Action("ask_user", current.observation_id)),
        })

        action = planner.decide(goal, observation, ())

        self.assertEqual(action.action_type, "click")
        self.assertEqual(action.target_id, "video")
        self.assertIn("click:video", client.requests[0][1])
        self.assertNotIn("wait-load", client.requests[0][1])

    def test_d1_is_offered_one_untried_provider_after_sparse_google_recovery(self):
        before = Observation("before", "https://example.test/", title="Home")
        ddg_page = Observation("ddg", "https://html.duckduckgo.com/html/?q=song", title="DuckDuckGo")
        current = Observation(
            "google", "https://www.google.com/search?q=song", title="Google",
            candidates=("home-link",), candidate_roles={"home-link": "link"},
        )
        history = (
            AgentStep(
                Action("navigate", "before", parameters={"mode": "search", "destination": "song"}),
                before, ActionResult(True, True, "searched"), ddg_page, GoalCheck(False),
            ),
            AgentStep(
                Action("navigate", "ddg", parameters={"mode": "search", "destination": "song", "search_site": "google"}),
                ddg_page, ActionResult(True, True, "searched"), current, GoalCheck(False),
            ),
        )
        client = FakeChoiceClient("navigate-search-youtube")
        planner = D1Planner(client, lambda obs: {
            "navigate-search": ("Search the web", Action("navigate", obs.observation_id, parameters={"mode": "search", "destination": "song"})),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Find and play a song", current, history)

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["search_site"], "youtube")
        self.assertIn("navigate-search-youtube", client.requests[0][1])
        self.assertNotIn("navigate-search-google", client.requests[0][1])

    def test_microphone_intent_gate_silently_ignores_below_threshold_request(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.49, "click:downloads")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, translate_goal=lambda _goal: "Open Downloads", require_intent_approval=True)

        action = planner.decide("ダウンロードを開いて", observation, ())

        self.assertEqual(action.action_type, "ignore")
        self.assertEqual(action.parameters["intent_approval_probability"], 0.49)
        self.assertEqual(len(client.intent_requests), 1)
        self.assertEqual(client.requests, [])
        state = client.intent_requests[0]["state"]
        self.assertEqual(state["original_utterance"], "ダウンロードを開いて")
        self.assertEqual(state["reference_translation"], "Open Downloads")
        self.assertNotIn("observation", state)

    def test_microphone_gate_checks_original_audio_before_any_browser_action(self):
        observation = Observation("voice-audio", "https://example.test/")
        client = FakeVoiceDecisionClient(
            0.99,
            "click:downloads",
            transcript_fidelity=("mismatch", {"matches": 0.1, "mismatch": 0.85, "uncertain": 0.05}),
        )
        audio = b"RIFF\x04\x00\x00\x00WAVEtest"
        planner = D1Planner(
            client,
            lambda obs: {
                "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
                "ask-user": ("Review the transcript", Action("ask_user", obs.observation_id)),
            },
            require_intent_approval=True,
            input_audio_wav=audio,
            input_language="ja",
        )

        action = planner.decide("Please enter video", observation, ())

        self.assertEqual(action.action_type, "ask_user")
        self.assertEqual(action.parameters["voice_transcript_fidelity"]["choice"], "mismatch")
        self.assertEqual(client.requests, [])
        self.assertEqual(set(client.intent_requests[0]["questions"]), {"browser_request", "transcript_fidelity"})
        fidelity_request = client.intent_requests[0]
        audio_part = fidelity_request["state"]["messages"][0]["content"][1]
        self.assertEqual(audio_part["type"], "input_audio")
        fidelity = fidelity_request["questions"]["transcript_fidelity"]
        self.assertIn("元の日本語音声", fidelity["instructions"])
        self.assertIn("かな・漢字", fidelity["instructions"])
        self.assertIn("「検索欄に和風パスタの作り方と入力して」", fidelity["instructions"])
        self.assertIn("「検索欄へ、函館の天気予報を入力して」", fidelity["instructions"])
        self.assertIn("「と入れてください」", fidelity["instructions"])

    def test_ambiguous_microphone_speech_is_ignored_before_transcript_review(self):
        class AmbiguousAudioClient(CategorizedVoiceDecisionClient):
            def request(self, request):
                self.intent_requests.append(request)
                return {"answers": {
                    "browser_request": {
                        "type": "choice", "choice": "unclear", "confidence": 0.51,
                    },
                    "transcript_fidelity": {
                        "type": "choice", "choice": "mismatch",
                        "probabilities": {"matches": 0.1, "mismatch": 0.85, "uncertain": 0.05},
                    },
                }}

        observation = Observation("voice-audio", "https://example.test/")
        client = AmbiguousAudioClient("unclear")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Review the transcript", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True, input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest")

        action = planner.decide("Maybe...", observation, ())

        self.assertEqual(action.action_type, "ignore")
        self.assertEqual(client.requests, [])

    def test_microphone_gate_checks_transcript_margin_and_passes_audio_to_action_choice(self):
        observation = Observation("voice-audio", "https://example.test/")
        client = FakeVoiceDecisionClient(
            0.99,
            "click:downloads",
            transcript_fidelity=("matches", {"matches": 0.72, "mismatch": 0.18, "uncertain": 0.10}),
        )
        audio = b"RIFF\x04\x00\x00\x00WAVEtest"
        planner = D1Planner(
            client,
            lambda obs: {
                "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
                "ask-user": ("Review the transcript", Action("ask_user", obs.observation_id)),
            },
            require_intent_approval=True,
            input_audio_wav=audio,
        )

        action = planner.decide("Please enter video", observation, ())

        self.assertEqual(action.action_type, "click")
        self.assertEqual(len(client.requests), 1)
        content = client.requests[0][0]["state"]["messages"][0]["content"]
        self.assertEqual(content[1]["type"], "input_audio")

    def test_microphone_gate_holds_low_confidence_transcript_match_for_review(self):
        observation = Observation("voice-audio-low-match", "https://example.test/")
        client = FakeVoiceDecisionClient(
            0.99,
            "click:downloads",
            transcript_fidelity=("matches", {"matches": 0.653, "mismatch": 0.342, "uncertain": 0.005}),
        )
        planner = D1Planner(
            client,
            lambda obs: {
                "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
                "ask-user": ("Review the transcript", Action("ask_user", obs.observation_id)),
            },
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="ja",
        )

        action = planner.decide("検索欄に東京と入力して", observation, ())

        self.assertEqual(action.action_type, "ask_user")
        self.assertEqual(action.parameters["voice_transcript_fidelity"]["match_probability"], 0.653)
        self.assertEqual(client.requests, [])

    def test_english_audio_fidelity_prompt_separates_command_meaning_from_transcript_match(self):
        observation = Observation("voice-search", "https://example.test/")
        client = FakeVoiceDecisionClient(0.99, "ask-user")
        planner = D1Planner(
            client,
            lambda obs: {
                "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
            },
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="en",
        )

        planner.decide("Search YouTube for cats.", observation, ())

        self.assertEqual(set(client.intent_requests[0]["questions"]), {"browser_request", "transcript_fidelity"})
        fidelity = client.intent_requests[0]["questions"]["transcript_fidelity"]["instructions"]
        self.assertIn("Do not judge whether the request is actionable", fidelity)
        self.assertIn("Search YouTube for cats", fidelity)

    def test_microphone_text_is_rejected_when_d1_proposal_disagrees_with_parsed_value(self):
        class Client(FakeVoiceDecisionClient):
            def __init__(self):
                super().__init__(0.99, "type:search")
                self.preflight_requests = []

            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    self.preflight_requests.append(request)
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice", "choice": "mismatch",
                        "probabilities": {"matches": 0.10, "mismatch": 0.85, "uncertain": 0.05},
                    }}}
                return super().request(request)

        observation = Observation(
            "voice-form", "https://example.test/", candidates=("search",),
            candidate_roles={"search": "searchbox"},
            candidate_descriptions={"search": "searchbox Search"},
            screenshot=b"fixture-screenshot",
        )
        offered = {
            "type:search": ("Replace text in Search", Action("type_text", "voice-form", "search", {"text": "猫の動画"})),
            "ask-user": ("Review the recognized text", Action("ask_user", "voice-form")),
        }
        client = Client()
        planner = D1Planner(
            client, lambda _observation: offered,
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="ja",
        )

        action = planner.decide("検索欄に猫のドームへと入力して", observation, ())

        self.assertEqual(action.action_type, "ask_user")
        self.assertEqual(client.preflight_requests, [])
        self.assertEqual(
            json.loads(action.raw_response)["spoken_text_preflight"]["choice"],
            "transcript_value_mismatch",
        )

    def test_microphone_text_cannot_enter_a_truncated_parsed_value(self):
        observation = Observation(
            "voice-form-truncated", "https://example.test/", candidates=("search",),
            candidate_roles={"search": "searchbox"},
            candidate_descriptions={"search": "searchbox Search"},
        )
        offered = {
            "type:search": (
                "Replace text in Search",
                Action("type_text", "voice-form-truncated", "search", {"text": "猫の動"}),
            ),
            "ask-user": ("Review the recognized text", Action("ask_user", "voice-form-truncated")),
        }
        client = FakeVoiceDecisionClient(0.99, "type:search")

        action = D1Planner(
            client, lambda _observation: offered,
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="ja",
        ).decide("検索ボックスに猫の動画と入力して", observation, ())

        self.assertEqual(action.action_type, "ask_user")
        trace = json.loads(action.raw_response)
        self.assertEqual(trace["spoken_text_preflight"]["choice"], "transcript_value_mismatch")

    def test_approved_transcript_value_skips_a_redundant_second_audio_check(self):
        class Client(FakeVoiceDecisionClient):
            def __init__(self):
                super().__init__(0.99, "type:search")
                self.preflight_requests = []

            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    self.preflight_requests.append(request)
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice", "choice": "mismatch",
                        "probabilities": {"matches": 0.10, "mismatch": 0.85, "uncertain": 0.05},
                    }}}
                return super().request(request)

        observation = Observation(
            "voice-form-matching", "https://example.test/", candidates=("search",),
            candidate_roles={"search": "searchbox"},
            candidate_descriptions={"search": "searchbox Search"},
        )
        offered = {
            "type:search": (
                "Replace text in Search",
                Action("type_text", "voice-form-matching", "search", {"text": "猫の動画"}),
            ),
            "ask-user": ("Review the recognized text", Action("ask_user", "voice-form-matching")),
        }
        client = Client()
        action = D1Planner(
            client, lambda _observation: offered,
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="ja",
        ).decide("検索欄に猫の動画と入力して", observation, ())

        self.assertEqual(action.action_type, "type_text")
        self.assertEqual(action.parameters["text"], "猫の動画")
        self.assertEqual(client.preflight_requests, [])
        self.assertEqual(len(client.intent_requests), 1)
        fidelity_request = client.intent_requests[0]
        self.assertEqual(set(fidelity_request["questions"]), {"browser_request", "transcript_fidelity"})
        self.assertIn("messages", fidelity_request["state"])
        self.assertIn("type:search", client.requests[0][1])

    def test_microphone_type_action_carries_only_a_d1_audio_approved_value(self):
        class Client(FakeVoiceDecisionClient):
            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice", "choice": "matches",
                        "probabilities": {"matches": 0.72, "mismatch": 0.18, "uncertain": 0.10},
                    }}}
                return super().request(request)

        observation = Observation(
            "voice-approved", "https://example.test/", candidates=("search",),
            candidate_roles={"search": "searchbox"},
            candidate_descriptions={"search": "searchbox Search"},
        )
        offered = {
            "type:search": ("Replace text in Search", Action("type_text", "voice-approved", "search", {"text": "cat video"})),
            "ask-user": ("Review the recognized text", Action("ask_user", "voice-approved")),
        }

        action = D1Planner(
            Client(0.99, "type:search"), lambda _observation: offered,
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="en",
        ).decide("Type cat video in the search box", observation, ())

        self.assertEqual(action.action_type, "type_text")
        self.assertEqual(action.parameters["spoken_value_preflight_approved"], "cat video")

    def test_microphone_search_query_is_checked_against_audio_before_navigation(self):
        client = FakeVoiceDecisionClient(
            0.99, "navigate-search",
            transcript_fidelity=("mismatch", {"matches": 0.10, "mismatch": 0.85, "uncertain": 0.05}),
        )

        observation = Observation("voice-search", "https://example.test/", screenshot=b"fixture")
        offered = {
            "navigate-search": (
                "Search for cats",
                Action("navigate", "voice-search", parameters={"mode": "search", "destination": "cats"}),
            ),
            "ask-user": ("Review the request", Action("ask_user", "voice-search")),
        }
        action = D1Planner(
            client, lambda _observation: offered,
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            strategy="flat",
        ).decide("Search for cats", observation, ())

        self.assertEqual(action.action_type, "ask_user")
        self.assertEqual(client.requests, [])

    def test_approved_exact_transcript_value_does_not_get_blocked_by_redundant_second_audio_check(self):
        class Client(FakeVoiceDecisionClient):
            def __init__(self):
                super().__init__(0.99, "navigate-search")
                self.preflight_calls = 0

            def request(self, request):
                if "proposed_text_fidelity" in request["questions"]:
                    self.preflight_calls += 1
                    return {"answers": {"proposed_text_fidelity": {
                        "type": "choice", "choice": "matches",
                        "probabilities": {"matches": 0.58, "mismatch": 0.22, "uncertain": 0.20},
                    }}}
                return super().request(request)

        observation = Observation("voice-search-exact", "https://example.test/", screenshot=b"fixture")
        offered = {
            "navigate-search": (
                "Search for cats",
                Action("navigate", "voice-search-exact", parameters={"mode": "search", "destination": "cats"}),
            ),
            "ask-user": ("Review the request", Action("ask_user", "voice-search-exact")),
        }
        client = Client()

        action = D1Planner(
            client, lambda _observation: offered,
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            input_language="en",
            strategy="flat",
        ).decide("Search for cats", observation, ())

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["destination"], "cats")
        self.assertEqual(client.preflight_calls, 0)

    def test_microphone_search_query_cannot_be_truncated_from_parsed_request(self):
        observation = Observation("voice-search-truncated", "https://example.test/", screenshot=b"fixture")
        offered = {
            "navigate-search": (
                "Search for cats",
                Action("navigate", "voice-search-truncated", parameters={
                    "mode": "search", "destination": "cats",
                }),
            ),
            "ask-user": (
                "Review the recognized request",
                Action("ask_user", "voice-search-truncated"),
            ),
        }
        client = FakeVoiceDecisionClient(0.99, "navigate-search")

        action = D1Planner(
            client, lambda _observation: offered,
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            strategy="flat",
        ).decide("Search for cute cats", observation, ())

        self.assertEqual(action.action_type, "ask_user")
        trace = json.loads(action.raw_response)
        self.assertEqual(trace["spoken_text_preflight"]["choice"], "transcript_value_mismatch")

    def test_microphone_explicit_url_cannot_be_truncated_from_parsed_request(self):
        observation = Observation("voice-url-truncated", "https://example.test/", screenshot=b"fixture")
        offered = {
            "navigate-url": (
                "Open https://example.com/docs",
                Action("navigate", "voice-url-truncated", parameters={
                    "mode": "url", "destination": "https://example.com/",
                }),
            ),
            "ask-user": (
                "Review the recognized request",
                Action("ask_user", "voice-url-truncated"),
            ),
        }
        client = FakeVoiceDecisionClient(0.99, "navigate-url")

        action = D1Planner(
            client, lambda _observation: offered,
            require_intent_approval=True,
            input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest",
            strategy="flat",
        ).decide("Open https://example.com/docs", observation, ())

        self.assertEqual(action.action_type, "ask_user")
        trace = json.loads(action.raw_response)
        self.assertEqual(trace["spoken_text_preflight"]["choice"], "transcript_value_mismatch")

    def test_microphone_intent_gate_silently_ignores_uncertain_model_score(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.581, "click:downloads")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True)

        action = planner.decide("無関係な日本語の読み上げ文", observation, ())

        self.assertEqual(action.action_type, "ignore")
        self.assertEqual(action.parameters["intent_approval_probability"], 0.581)
        self.assertEqual(client.requests, [])

    def test_microphone_intent_gate_allows_score_at_the_configured_boundary(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.65, "click:downloads")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True)

        action = planner.decide("ダウンロードを開いて", observation, ())

        self.assertEqual(action.action_type, "click")
        self.assertEqual(len(client.requests), 1)

    def test_microphone_intent_gate_allows_d1_to_select_the_action(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.65, "click:downloads")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True)

        action = planner.decide("ダウンロードを開いて", observation, ())

        self.assertEqual((action.action_type, action.target_id), ("click", "downloads"))
        self.assertEqual(len(client.intent_requests), 1)
        self.assertEqual(len(client.requests), 1)
        self.assertIn("already passed D1's browser-intent decision", client.requests[0][0]["questions"]["next_action"]["instructions"])
        self.assertNotIn("First decide whether the original utterance", client.requests[0][0]["questions"]["next_action"]["instructions"])
        self.assertIn(
            "Prior D1 voice-intent check approved this as a browser request",
            client.requests[0][0]["state"]["decision_context"],
        )

    def test_microphone_intent_approval_is_reused_for_follow_up_steps_in_same_goal(self):
        before = Observation("voice-start", "https://example.test/")
        after = Observation("voice-next", "https://html.duckduckgo.com/html/?q=music", title="DuckDuckGo")
        client = FakeVoiceDecisionClient(0.9, ["navigate-search", "navigate-search-google"])
        offer = lambda obs: {
            "navigate-search": ("Search the web", Action("navigate", obs.observation_id, parameters={"mode": "search", "destination": "music", "search_site": None})),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }
        planner = D1Planner(client, offer, require_intent_approval=True)
        first = planner.decide("曲を探して", before, ())
        history = (AgentStep(
            first, before, ActionResult(True, True, "search submitted"), after, GoalCheck(False),
        ),)

        second = planner.decide("曲を探して", after, history)

        self.assertEqual(first.parameters["intent_approval_probability"], 0.9)
        self.assertEqual(second.parameters["intent_approval_probability"], 0.9)
        self.assertEqual(second.parameters["search_site"], "google")
        self.assertEqual(len(client.intent_requests), 1)
        self.assertIn("already approved this microphone-origin utterance", client.requests[-1][0]["state"]["decision_context"])
        self.assertIn("Do not reclassify it as incidental conversation", client.requests[-1][0]["questions"]["next_action"]["instructions"])

    def test_microphone_intent_prompt_accepts_implicit_browser_goals(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.65, "click:downloads")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True, input_language="ja")

        planner.decide("曲を再生して", observation, ())

        instructions = client.intent_requests[0]["questions"]["browser_request"]["instructions"]
        self.assertIn("検索ボックスに猫の動画と入力して", instructions)
        self.assertIn("ダウンロードのページを開いて", instructions)
        self.assertIn("明確な操作と対象があればbrowser_requestです", instructions)
        self.assertNotIn("Classify the original utterance", instructions)

    def test_microphone_intent_prompt_includes_clear_english_form_entry_example(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.65, "type:search")
        planner = D1Planner(client, lambda obs: {
            "type:search": (
                "Enter the supplied text in the visible Search field",
                Action("type_text", obs.observation_id, "search", {"text": "cat video"}),
            ),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True, input_language="en")

        planner.decide("Type cat video into the Search box", observation, ())

        instructions = client.intent_requests[0]["questions"]["browser_request"]["instructions"]
        self.assertIn("'Type cat video into the Search box' is browser_request", instructions)

    def test_browser_request_choice_describes_explicit_english_field_entry(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.65, "type:search")
        planner = D1Planner(client, lambda obs: {
            "type:search": (
                "Enter the supplied text in the visible Search field",
                Action("type_text", obs.observation_id, "search", {"text": "cat video"}),
            ),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True, input_language="en")

        planner.decide("Type cat video into the Search box", observation, ())

        criteria = client.intent_requests[0]["questions"]["browser_request"]["criteria"]
        self.assertIn("Type cat video into a Search box", criteria["browser_request"])

    def test_approved_broad_voice_goal_does_not_frame_missing_page_target_as_unclear(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.9, ["address_bar", "navigate-search"])
        planner = D1Planner(client, lambda obs: {
            "click:unrelated": (
                "Open unrelated link",
                Action("click", obs.observation_id, "unrelated"),
            ),
            "navigate-search": (
                "Search the web for a suitable song",
                Action("navigate", obs.observation_id, parameters={"mode": "search", "destination": "song"}),
            ),
            "ask-user": ("Ask for required clarification", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True)

        planner.decide("元気の出る曲をかけて", observation, ())

        ask_description = client.requests[0][0]["questions"]["next_action"]["criteria"]["ask_user"]
        self.assertIn("exploratory search", ask_description)
        self.assertIn("do not ask for an exact title or site", ask_description)

    def test_hierarchical_route_and_exact_action_choice_both_receive_screenshot(self):
        observation = Observation(
            "multimodal", "https://example.test/", candidates=("docs",), screenshot=b"image",
        )
        client = FakeChoiceClient(["media_player", "media:play"])
        planner = D1Planner(client, lambda obs: {
            "click:docs": ("Click documentation", Action("click", obs.observation_id, "docs")),
            "media:play": ("Play video", Action("media", obs.observation_id, "video", {"command": "play"})),
            "media:pause": ("Pause video", Action("media", obs.observation_id, "video", {"command": "pause"})),
            "ask-user": ("Ask the user to clarify", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("Play the video on the right", observation, ())

        self.assertEqual(action.parameters["command"], "play")
        self.assertIn("images", client.requests[0][0])
        self.assertIn("images", client.requests[1][0])

    def test_verified_unmet_state_after_an_action_does_not_offer_finish(self):
        first = Observation("first", "https://example.test/start")
        current = Observation("current", "https://example.test/watch", candidates=("video",))
        history = (AgentStep(Action("navigate", "first"), first, observation_after=current,
                             goal_check_after=GoalCheck(False)),)
        client = FakeChoiceClient("media:play")
        planner = D1Planner(client, lambda obs: {
            "media:play": ("Play", Action("media", obs.observation_id, "video", {"command": "play"})),
            "ask-user": ("Clarify", Action("ask_user", obs.observation_id)),
            "finish": ("Finish", Action("finish", obs.observation_id)),
        })
        self.assertEqual(planner.decide("Play the video", current, history).action_type, "media")
        self.assertNotIn("finish", client.requests[0][1])

    def test_rejected_completion_is_not_offered_again_for_the_same_observation(self):
        before = Observation("before", "https://example.test/")
        current = Observation("current", before.url, candidates=("video",))
        history = (AgentStep(
            Action("finish", before.observation_id),
            before,
            observation_after=current,
            goal_check_after=GoalCheck(False),
        ),)
        client = FakeChoiceClient("click:video")
        planner = D1Planner(client, lambda obs: {
            "click:video": ("Open the video result", Action("click", obs.observation_id, "video")),
            "navigate-search": ("Search", Action("navigate", obs.observation_id)),
            "ask-user": ("Clarify", Action("ask_user", obs.observation_id)),
            "finish": ("Propose completion", Action("finish", obs.observation_id)),
        })

        action = planner.decide("Open the video result", current, history)

        self.assertEqual(action.target_id, "video")
        request, choices = client.requests[0]
        self.assertNotIn("finish", choices)
        self.assertIn("failed independent verification", request["state"]["decision_context"])

    def test_media_route_keeps_play_and_pause_separate(self):
        observation = Observation(
            "watch", "https://example.test/watch", candidates=("video",),
            candidate_roles={"video": "video"},
            candidate_descriptions={"video": "video Elephants Dream animation"},
            candidate_media_state={"video": {"paused": True, "currentTime": 0}},
        )
        client = FakeChoiceClient(["media_player", "media:video:play"])
        planner = D1Planner(client, lambda obs: {
            "click:video": ("Click video", Action("click", obs.observation_id, "video")),
            "media:video:play": ("Play video", Action("media", obs.observation_id, "video", {"command": "play"})),
            "media:video:pause": ("Pause video", Action("media", obs.observation_id, "video", {"command": "pause"})),
            "ask-user": ("Clarify", Action("ask_user", obs.observation_id)),
        })
        action = planner.decide("Search YouTube for Elephants Dream and play a matching video", observation, ())
        self.assertEqual(action.parameters["command"], "play")
        self.assertIn("already open", str(client.requests[0][0]))
        self.assertEqual(set(client.requests[1][1]), {"media:video:play", "media:video:pause", "ask-user"})
        direct_client = FakeChoiceClient("media:video:pause")
        direct_planner = D1Planner(direct_client, planner._offer_actions)
        paused = direct_planner.decide("Pause the video", observation, ())
        self.assertEqual(paused.parameters["command"], "pause")
        self.assertEqual(len(direct_client.requests), 1)

    def test_japanese_song_play_request_offers_d1_the_play_choice_directly(self):
        observation = Observation("watch-song", "https://example.test/watch", candidates=("video",))
        client = FakeChoiceClient("media:video:play")
        planner = D1Planner(client, lambda obs: {
            "media:video:play": ("Play the visible video", Action("media", obs.observation_id, "video", {"command": "play"})),
            "media:video:pause": ("Pause the visible video", Action("media", obs.observation_id, "video", {"command": "pause"})),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        })

        action = planner.decide("元気の出る曲をかけて", observation, ())

        self.assertEqual(action.parameters["command"], "play")
        self.assertEqual(len(client.requests), 1)


class D1PlannerTests(unittest.TestCase):
    def test_named_offscreen_same_origin_link_is_promoted_before_search_routes(self):
        target = "docs:o0"
        search = "docs:e9"
        observation = Observation(
            "docs", "https://docs.python.org/3/library/", title="Python Standard Library",
            candidates=(target, search), candidate_roles={target: "link", search: "searchbox"},
            candidate_descriptions={target: "link heapq — Heap queue algorithm", search: "searchbox Quick search"},
            candidate_link_paths={target: "/3/library/heapq.html"},
            candidate_visible={target: False},
            candidate_search_same_origin={search: True},
        )
        goal = "Open the 'heapq' page."
        offered = offer_browser_actions(observation, goal)
        self.assertIn("click:docs:o0", offered)
        client = FakeChoiceClient("click:docs:o0")

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "click")
        route_choices = client.requests[0][1]
        self.assertIn("click:docs:o0", route_choices)
        self.assertNotIn("navigate-search", route_choices)
        self.assertNotIn("type:e9:named-destination", route_choices)

    def test_named_page_lookup_offers_current_site_search_as_a_d1_selected_route(self):
        observation = Observation(
            "docs", "https://docs.python.org/3/library/", title="Python Standard Library",
            candidates=("docs:e9",),
            candidate_roles={"docs:e9": "searchbox"},
            candidate_descriptions={"docs:e9": "searchbox Quick search"},
        )
        goal = "Open the 'heapq' page."
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient("type:e9:quoted-0")
        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "type_text")
        self.assertEqual(action.parameters["text"], "heapq")
        self.assertIn("type:e9:quoted-0", client.requests[0][1])
        self.assertNotIn("address_bar", client.requests[0][1])

        populated = replace(
            observation, observation_id="docs-after-type", focused_candidate="docs:e9",
            form_values={"docs:e9": "heapq"},
        )
        follow_up_offers = offer_browser_actions(populated, goal)
        self.assertIn("submit-named-search:e9", follow_up_offers)
        submit_client = FakeChoiceClient("submit-named-search:e9")
        submit = D1Planner(submit_client, lambda _observation: follow_up_offers).decide(
            goal, populated, ()
        )
        self.assertEqual(submit.action_type, "submit_search")
        self.assertEqual(submit.parameters["query"], "heapq")
        self.assertIn("submit-named-search:e9", submit_client.requests[0][1])

    def test_named_page_lookup_does_not_type_into_non_search_fields(self):
        observation = Observation(
            "form", "https://docs.python.org/3/library/", title="Python Standard Library",
            candidates=("form:e0",), candidate_roles={"form:e0": "textbox"},
            candidate_descriptions={"form:e0": "textbox Feedback"},
        )
        goal = "Open the 'heapq' page."
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient(["address_bar", "navigate-search"])
        D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        route_options = client.requests[0][1]
        self.assertNotIn("type:e0:quoted-0", route_options)
        self.assertIn("address_bar", route_options)

    def test_named_page_lookup_can_offer_unquoted_destination_to_site_searchbox(self):
        observation = Observation(
            "docs", "https://docs.python.org/3/library/", title="Python Standard Library",
            candidates=("docs:e9",), candidate_roles={"docs:e9": "searchbox"},
            candidate_descriptions={"docs:e9": "searchbox Quick search"},
        )
        goal = "Open the heapq page."
        offered = offer_browser_actions(observation, goal)
        action = offered.get("type:e9:named-destination")

        self.assertIsNotNone(action)
        self.assertEqual(action[1].action_type, "type_text")
        self.assertEqual(action[1].parameters["text"], "heapq")

    def test_unreviewed_voice_origin_is_context_for_d1_not_a_rule_selected_action(self):
        observation = Observation("voice-page", "https://example.test/")
        context = "Unreviewed automatic microphone transcript; ask_user if intent is unclear."
        offered = {
            "navigate-search": (
                "Search the web for the recognized text",
                Action("navigate", observation.observation_id, parameters={"mode": "search"}),
            ),
            "ask-user": ("Ask the user to clarify", Action("ask_user", observation.observation_id)),
        }
        client = FakeChoiceClient("ask-user")
        planner = D1Planner(client, lambda _observation: offered, decision_context=context)

        action = planner.decide("A sentence recognized by the microphone", observation, ())

        self.assertEqual(action.action_type, "ask_user")
        request, _choices = client.requests[0]
        self.assertTrue(request["state"]["decision_context"].startswith(context))

    def test_appearance_only_target_leaves_dom_and_visual_actions_for_d1_to_choose(self):
        observation = Observation("canvas", "https://example.test/", candidates=("docs",))
        offered = {
            "click:docs": ("Click Documentation", Action("click", "canvas", "docs")),
            "screen:center": ("Click center", Action("click", "canvas", parameters={
                "coordinate": {"x": 500, "y": 350, "observation_id": "canvas"},
            })),
            "ask-user": ("Clarify", Action("ask_user", "canvas")),
        }
        client = FakeChoiceClient("click:docs")
        planner = D1Planner(client, lambda _observation: offered)

        action = planner.decide("画面中央の黄色い四角をクリックして", observation, ())

        self.assertEqual(action.target_id, "docs")
        self.assertIn("screen:center", client.requests[0][1])
        self.assertIn("click:docs", client.requests[0][1])

        client = FakeChoiceClient("ask_user")
        planner = D1Planner(client, lambda _observation: offered)
        action = planner.decide("画面中央の黄色い四角をクリックして", observation, ())
        self.assertEqual(action.action_type, "ask_user")
        self.assertIn("screen:center", client.requests[0][1])
        self.assertIn("click:docs", client.requests[0][1])

    def test_d1_selects_between_one_exact_edit_action_and_clarification(self):
        observation = Observation(
            "editable", "https://example.test/",
            candidates=("editable:e0",),
            candidate_descriptions={"editable:e0": "contenteditable Notes"},
            candidate_roles={"editable:e0": "contenteditable"},
            screenshot=b"screenshot",
            viewport_size=(900, 600),
        )
        goal = 'Please replace the Notes area with "Draft a short summary".'
        offered = offer_browser_actions(observation, goal)
        text_action_id = next(
            choice_id for choice_id, (_description, action) in offered.items()
            if action.action_type == "type_text"
        )
        client = FakeChoiceClient(text_action_id)

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "type_text")
        self.assertEqual(action.parameters["text"], "Draft a short summary")
        self.assertEqual(set(client.requests[0][1]), {text_action_id})

    def test_d1_uses_semantic_editor_match_when_site_context_differs_from_field_label(self):
        observation = Observation(
            "wiki-edit", "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
            candidates=("wiki-edit:e0",),
            candidate_descriptions={"wiki-edit:e0": "textarea Wikitext source editor"},
            candidate_roles={"wiki-edit:e0": "textarea"},
            candidate_visible={"wiki-edit:e0": True},
            is_loading=True,
        )
        goal = "Put 'Cycle 52 draft text' in the Wikipedia sandbox source editor and leave it unsent."
        offered = offer_browser_actions(observation, goal)
        type_action_id = "type:e0:quoted-0"
        self.assertIn(type_action_id, offered)
        client = FakeChoiceClient(type_action_id)

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual((action.action_type, action.target_id), ("type_text", "wiki-edit:e0"))
        self.assertEqual(action.parameters["text"], "Cycle 52 draft text")
        instructions = client.requests[0][0]["questions"]["next_action"]["instructions"]
        self.assertIn("compare offered editable controls by meaning", instructions)
        self.assertIn("the rest of the page may still be loading", instructions)

    def test_explicit_typing_offers_a_single_action_directly_and_routes_multiple_fields(self):
        goal = "検索欄に猫の動画と入力して"
        for fields in (("search",), ("search", "nickname")):
            with self.subTest(fields=fields):
                observation = Observation("form", "https://example.test/", candidates=fields)
                offered = {
                    f"type:{field}": (f"Type in {field}", Action("type_text", "form", field))
                    for field in fields
                }
                offered["click:search"] = ("Click search", Action("click", "form", "search"))
                offered["navigate-search"] = ("Search the web", Action("navigate", "form"))
                offered["ask-user"] = ("Clarify", Action("ask_user", "form"))
                choices = ["type:search"] if len(fields) == 1 else ["use_current_page", "type:search"]
                client = FakeChoiceClient(choices)
                planner = D1Planner(client, lambda _observation: offered)

                action = planner.decide(goal, observation, ())

                self.assertEqual(action.target_id, "search")
                self.assertEqual(len(client.requests), len(choices))
                self.assertEqual("type:search" in client.requests[0][1], len(fields) == 1)
                if len(fields) > 1:
                    self.assertIn("contenteditable area", client.requests[0][1]["use_current_page"])
                    self.assertIn(
                        "prefer it over scrolling or waiting",
                        client.requests[0][0]["questions"]["next_action"]["instructions"],
                    )

    def test_scroll_history_identifies_a_newly_visible_editor(self):
        before = Observation("top", "https://example.test/edit", scroll_y=0)
        after = Observation(
            "scrolled", before.url, candidates=("editor",), scroll_y=680,
            candidate_roles={"editor": "textarea"},
            candidate_descriptions={"editor": "textarea Draft"},
        )
        step = AgentStep(Action("scroll", before.observation_id), before, observation_after=after)
        client = FakeChoiceClient("type:editor")
        planner = D1Planner(client, lambda obs: {
            "type:editor": ("Enter the draft", Action("type_text", obs.observation_id, "editor")),
            "click:editor": ("Focus the editor", Action("click", obs.observation_id, "editor")),
            "scroll-down": ("Scroll further", Action("scroll", obs.observation_id)),
            "scroll-up": ("Scroll back", Action("scroll", obs.observation_id)),
        })
        action = planner.decide("Scroll to the editor and enter the draft", after, (step,))
        state = client.requests[0][0]["state"]
        self.assertEqual(state["recent_actions"][0]["scroll_change_px"], 680)
        self.assertIn("revealed an editable text area", state["decision_context"])
        self.assertIn("type:editor", client.requests[0][1])
        self.assertNotIn("scroll_page", client.requests[0][1])
        self.assertNotIn("use_current_page", client.requests[0][1])
        self.assertEqual(action.action_type, "type_text")

    def test_recovery_history_names_the_target_of_a_failed_action(self):
        before = Observation(
            "before-failed-click", "https://example.test/", candidates=("before-failed-click:e1",),
            candidate_descriptions={"before-failed-click:e1": "link Documentation"},
            candidate_roles={"before-failed-click:e1": "link"},
        )
        after = Observation(
            "after-failed-click", before.url, candidates=("after-failed-click:e0",),
            candidate_descriptions={"after-failed-click:e0": "link Community"},
            candidate_roles={"after-failed-click:e0": "link"},
        )
        failed = AgentStep(
            Action("click", before.observation_id, before.candidates[0]), before,
            result=ActionResult(False, False, "transient click failure"), observation_after=after,
        )
        request = build_systemone_request(
            "Open the Documentation page", after,
            {"click:e0": "Click Community", "ask-user": "Ask the user"}, (failed,),
        )
        self.assertEqual(request["state"]["recent_actions"][0]["target_description"], "link Documentation")

    def test_scroll_only_link_click_tells_d1_to_reselect_same_link(self):
        before = Observation(
            "before-scroll-link", "https://docs.python.org/3/library/",
            candidates=("before-scroll-link:o1",),
            candidate_descriptions={"before-scroll-link:o1": "link collections destination=/3/library/collections.html"},
            candidate_roles={"before-scroll-link:o1": "link"},
            candidate_link_paths={"before-scroll-link:o1": "/3/library/collections.html"},
        )
        after = Observation(
            "after-scroll-link", before.url,
            candidates=("after-scroll-link:e1",),
            candidate_descriptions={"after-scroll-link:e1": "link collections destination=/3/library/collections.html"},
            candidate_roles={"after-scroll-link:e1": "link"},
            candidate_visible={"after-scroll-link:e1": False},
            candidate_link_paths={"after-scroll-link:e1": "/3/library/collections.html"},
            candidate_bounds={"after-scroll-link:e1": (100, 900, 220, 35)},
            viewport_size=(1280, 720),
        )
        step = AgentStep(
            Action("click", before.observation_id, before.candidates[0]), before,
            result=ActionResult(
                True, True, "scrolled selected same-origin link into view; observe again before clicking"
            ),
            observation_after=after,
            goal_check_after=GoalCheck(False, "Final URL did not match a predeclared destination."),
        )
        request = build_systemone_request(
            "From the Python standard library contents, open the collections documentation section.",
            after,
            {
                "click:e1": "Click collections",
                "scroll-down": "Scroll down to reveal more of the page",
                "ask-user": "Ask for clarification",
            },
            (step,),
        )
        instructions = request["questions"]["next_action"]["instructions"]
        recent = request["state"]["recent_actions"][0]
        self.assertEqual(recent["result"], step.result.message)
        self.assertEqual(recent["target_visibility_after_scroll"], "still_offscreen")
        self.assertIn("if it is 'still_offscreen', scroll further", instructions)

    def test_scroll_only_link_followup_keeps_d1_in_charge_with_only_relevant_choices(self):
        before = Observation(
            "before-followup", "https://docs.python.org/3/library/",
            candidates=("before-followup:o1",),
            candidate_descriptions={"before-followup:o1": "link collections destination=/3/library/collections.html"},
            candidate_roles={"before-followup:o1": "link"},
            candidate_link_paths={"before-followup:o1": "/3/library/collections.html"},
        )
        after = Observation(
            "after-followup", before.url,
            candidates=("after-followup:o1", "after-followup:o2"),
            candidate_descriptions={
                "after-followup:o1": "link collections destination=/3/library/collections.html",
                "after-followup:o2": "link 3.15 documentation destination=/3/index.html",
            },
            candidate_roles={"after-followup:o1": "link", "after-followup:o2": "link"},
            candidate_visible={"after-followup:o1": False, "after-followup:o2": False},
            candidate_link_paths={
                "after-followup:o1": "/3/library/collections.html",
                "after-followup:o2": "/3/index.html",
            },
            candidate_bounds={
                "after-followup:o1": (100, 900, 220, 35),
                "after-followup:o2": (200, 1100, 180, 35),
            },
            viewport_size=(1280, 720),
        )
        step = AgentStep(
            Action("click", before.observation_id, before.candidates[0]), before,
            result=ActionResult(
                True, True, "scrolled selected same-origin link into view; observe again before clicking"
            ),
            observation_after=after,
            goal_check_after=GoalCheck(False, "Final URL did not match a predeclared destination."),
        )
        offered = {
            "click:after-followup:o1": ("Click collections", Action("click", after.observation_id, "after-followup:o1")),
            "click:after-followup:o2": ("Click version documentation", Action("click", after.observation_id, "after-followup:o2")),
            "scroll-down": ("Scroll down", Action("scroll", after.observation_id, parameters={"direction": "down"})),
            "scroll-up": ("Scroll up", Action("scroll", after.observation_id, parameters={"direction": "up"})),
            "ask-user": ("Ask the user", Action("ask_user", after.observation_id)),
            "finish": ("Propose completion", Action("finish", after.observation_id)),
        }
        followup = _scroll_only_link_followup(offered, after, (step,))
        self.assertIsNotNone(followup)
        choices, context = followup
        self.assertEqual(set(choices), {"click:after-followup:o1", "scroll-down", "scroll-up", "ask-user"})
        self.assertIn("same link remains the target", context)

        client = FakeChoiceClient("scroll-down")
        planner = D1Planner(client, lambda _observation: offered)
        action = planner.decide(
            "From the Python standard library contents, open the 'collections' documentation section.",
            after,
            (step,),
        )
        self.assertEqual(action.action_type, "scroll")
        self.assertEqual(action.parameters["direction"], "down")
        self.assertNotIn("click:after-followup:o2", client.requests[0][1])
        self.assertEqual(
            set(client.requests[0][1]),
            {"click:after-followup:o1", "scroll-down", "scroll-up", "ask-user"},
        )

    def test_scroll_direction_is_a_direct_model_choice(self):
        observation = Observation("obs-scroll", "https://example.test")
        client = FakeChoiceClient("scroll-bottom")
        offered = {
            "scroll-bottom": ("Scroll to bottom", Action("scroll", "obs-scroll", parameters={"direction": "bottom"})),
            "scroll-down": ("Scroll down", Action("scroll", "obs-scroll", parameters={"direction": "down"})),
            "link": ("Click Docs", Action("click", "obs-scroll", "docs")),
            "ask-user": ("Ask the user", Action("ask_user", "obs-scroll")),
            "finish": ("Propose completion", Action("finish", "obs-scroll")),
        }
        result = D1Planner(client, lambda _: offered).decide("Scroll to the bottom", observation, ())
        self.assertEqual(result.parameters["direction"], "bottom")
        self.assertEqual(len(client.requests), 1)
        self.assertEqual(set(client.requests[0][1]), {"scroll-bottom"})
        calls = json.loads(result.raw_response)["calls"]
        self.assertEqual(calls[0]["offered_ids"], list(client.requests[0][1]))
        self.assertEqual(calls[0]["selected_id"], "scroll-bottom")
        self.assertEqual(calls[0]["step"], 0)
        self.assertEqual(calls[0]["observation_id"], observation.observation_id)
        self.assertEqual(calls[0]["response"], {"answers": {"choice": "scroll-bottom"}})
        self.assertEqual(len(calls[0]["request_sha256"]), 64)
        self.assertEqual(len(calls[0]["response_sha256"]), 64)
        self.assertEqual(calls[0]["confidence"], 0.9)
        self.assertEqual(calls[0]["output_tokens"], 0)
        self.assertGreaterEqual(calls[0]["seconds"], 0)

    def test_explicit_page_edge_goal_tells_d1_not_to_navigate(self):
        goal = "Return to the beginning of the倉庫入出庫台帳."
        observation = Observation("obs-scroll-top", "https://example.test", can_scroll_up=True, can_scroll_down=True)
        client = FakeChoiceClient("scroll-top")
        action = D1Planner(client, lambda current: offer_browser_actions(current, goal)).decide(goal, observation, ())

        self.assertEqual(action.action_type, "scroll")
        self.assertEqual(action.parameters["direction"], "top")
        instructions = client.requests[0][0]["questions"]["next_action"]["instructions"]
        self.assertIn("viewport", instructions.casefold())
        self.assertIn("do not navigate or search", instructions.casefold())
        criteria = client.requests[0][0]["questions"]["next_action"]["criteria"]
        self.assertEqual(set(criteria), {"scroll-top"})

    def test_explicit_previous_history_request_routes_only_to_browser_back(self):
        goal = "Go to the previous page in my browsing history."
        observation = Observation(
            "obs-history-back", "https://example.test/current", can_go_back=True,
            previous_history_url="https://example.test/previous",
        )
        client = FakeChoiceClient("browser-back")
        action = D1Planner(client, lambda current: offer_browser_actions(current, goal)).decide(
            goal, observation, ()
        )

        self.assertEqual(action.action_type, "browser_back")
        self.assertEqual(
            set(client.requests[0][0]["questions"]["next_action"]["criteria"]),
            {"browser-back"},
        )

    def test_named_destination_in_address_route_can_use_descriptive_search(self):
        goal = "Open the 'Downloads' page on the official Python website."
        observation = Observation("obs-python-home", "https://www.python.org/")
        client = FakeChoiceClient(["address_bar", "navigate-search"])
        action = D1Planner(client, lambda current: offer_browser_actions(current, goal)).decide(
            goal, observation, ()
        )

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["mode"], "search")
        instructions = client.requests[-1][0]["questions"]["next_action"]["instructions"]
        self.assertIn("Downloads", instructions)
        self.assertIn("search", instructions.casefold())
        self.assertIn("without asking the user for an exact url", instructions.casefold())
        self.assertIn("related content", client.requests[0][0]["questions"]["next_action"]["instructions"].casefold())
        self.assertNotIn("ask_user", client.requests[0][0]["questions"]["next_action"]["criteria"])
        self.assertIn("address_bar", client.requests[0][0]["questions"]["next_action"]["criteria"])
        self.assertNotIn("follow_visible_link", client.requests[0][0]["questions"]["next_action"]["criteria"])
        self.assertNotIn("ask-user", client.requests[-1][0]["questions"]["next_action"]["criteria"])

    def test_explicit_url_goal_routes_to_the_exact_url_action(self):
        goal = "Open this address: https://developer.mozilla.org/en-US/docs/Web/API/Node"
        observation = Observation("obs-explicit-url", "https://example.test/")
        client = FakeChoiceClient("navigate-url")
        offered = offer_browser_actions(observation, goal)

        action = D1Planner(client, lambda _current: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters["mode"], "url")
        self.assertEqual(action.parameters["destination"], "https://developer.mozilla.org/en-US/docs/Web/API/Node")
        self.assertEqual(
            set(client.requests[0][0]["questions"]["next_action"]["criteria"]),
            {"navigate-url"},
        )

    def test_visible_matching_youtube_results_are_offered_before_more_scrolling(self):
        goal = "Search YouTube for 'Spring Blender Studio open movie' and play a matching video."
        observation = Observation(
            "obs-youtube-results",
            "https://www.youtube.com/results?search_query=Spring+Blender+Studio+open+movie",
            candidates=("exact-result", "related-result", "unrelated-result"),
            candidate_descriptions={
                "exact-result": "link Spring - Blender Open Movie",
                "related-result": "link Spring Blender Open Movie Showreel",
                "unrelated-result": "link Blender Studio animation tips",
            },
            candidate_roles={target: "link" for target in (
                "exact-result", "related-result", "unrelated-result",
            )},
            candidate_link_paths={
                "exact-result": "/watch",
                "related-result": "/watch",
                "unrelated-result": "/watch",
            },
            can_scroll_down=True,
        )
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient("click:exact-result")

        action = D1Planner(client, lambda _current: offered).decide(goal, observation, ())

        self.assertEqual((action.action_type, action.target_id), ("click", "exact-result"))
        route_choices = set(client.requests[0][0]["questions"]["next_action"]["criteria"])
        self.assertIn("click:exact-result", route_choices)
        self.assertNotIn("scroll_page", route_choices)

    def test_weak_youtube_title_match_does_not_suppress_more_result_discovery(self):
        goal = "Search YouTube for 'Spring Blender Studio open movie' and play a matching video."
        observation = Observation(
            "obs-youtube-partial-result",
            "https://www.youtube.com/results?search_query=Spring+Blender+Studio+open+movie",
            candidates=("partial-result",),
            candidate_descriptions={"partial-result": "link CGI Spring by Blender Studio"},
            candidate_roles={"partial-result": "link"},
            candidate_link_paths={"partial-result": "/watch"},
            can_scroll_down=True,
        )
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient(["scroll_page", "scroll-down"])

        action = D1Planner(client, lambda _current: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "scroll")
        route_choices = set(client.requests[0][0]["questions"]["next_action"]["criteria"])
        self.assertIn("scroll_page", route_choices)

    def test_named_destination_prefers_the_best_visible_partial_link(self):
        goal = "Open the 'About Python' page."
        observation = Observation(
            "obs-about-python", "https://www.python.org/",
            candidates=("link-home", "link-about"),
            candidate_descriptions={"link-home": "link Python", "link-about": "link About"},
            candidate_roles={"link-home": "link", "link-about": "link"},
        )
        client = FakeChoiceClient("click:link-about")
        offered = offer_browser_actions(observation, goal)
        action = D1Planner(client, lambda _current: offered).decide(goal, observation, ())

        self.assertEqual((action.action_type, action.target_id), ("click", "link-about"))
        criteria = client.requests[0][0]["questions"]["next_action"]["criteria"]
        self.assertIn("click:link-about", criteria)
        self.assertNotIn("click:link-home", criteria)

    def test_named_destination_can_match_a_generic_link_label_by_same_origin_path(self):
        goal = "Open the 'Promise.all' page."
        observation = Observation(
            "obs-promise-all", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise",
            candidates=("promise-all", "promise-constructor"),
            candidate_descriptions={
                "promise-all": "link a",
                "promise-constructor": "link constructor",
            },
            candidate_roles={"promise-all": "link", "promise-constructor": "link"},
            candidate_link_paths={
                "promise-all": "/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/all",
                "promise-constructor": "/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise",
            },
        )
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient("click:promise-all")

        action = D1Planner(client, lambda _current: offered).decide(goal, observation, ())

        self.assertEqual((action.action_type, action.target_id), ("click", "promise-all"))
        route_choices = set(client.requests[0][0]["questions"]["next_action"]["criteria"])
        self.assertIn("click:promise-all", route_choices)
        self.assertNotIn("address_bar", route_choices)

    def test_named_destination_keeps_visible_page_and_scroll_routes_available(self):
        goal = "Open the 'closest' page."
        observation = Observation(
            "obs-element-methods", "https://developer.mozilla.org/en-US/docs/Web/API/Element",
            candidates=("methods", "constructor"),
            candidate_descriptions={
                "methods": "link Instance methods",
                "constructor": "link constructor",
            },
            candidate_roles={"methods": "link", "constructor": "link"},
            candidate_link_paths={
                "methods": "/en-US/docs/Web/API/Element",
                "constructor": "/en-US/docs/Web/API/Element/Element",
            },
            can_scroll_down=True,
        )
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient(["scroll_page", "scroll-down"])

        action = D1Planner(client, lambda _current: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "scroll")
        route_choices = set(client.requests[0][0]["questions"]["next_action"]["criteria"])
        self.assertIn("address_bar", route_choices)
        self.assertIn("follow_visible_link", route_choices)
        self.assertIn("scroll_page", route_choices)

    def test_model_response_path_is_redacted_from_persisted_trace(self):
        observation = Observation("obs-path-redaction", "https://example.test")
        client = FakePathChoiceClient("link")
        offered = {
            "link": ("Click Docs", Action("click", "obs-path-redaction", "docs")),
            "ask-user": ("Ask the user", Action("ask_user", "obs-path-redaction")),
            "finish": ("Propose completion", Action("finish", "obs-path-redaction")),
        }
        result = D1Planner(client, lambda _: offered).decide("Open docs", observation, ())
        calls = json.loads(result.raw_response)["calls"]
        self.assertEqual(calls[0]["response"]["model"], "model.gguf")
        self.assertNotIn("tester", result.raw_response)
        self.assertEqual(
            calls[0]["response_sha256"],
            hashlib.sha256(json.dumps(
                calls[0]["response"], ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")).hexdigest(),
        )


    def test_visual_request_keeps_scroll_available_as_a_group(self):
        observation = Observation("obs-visual", "https://example.test")
        client = FakeChoiceClient(["scroll_page", "scroll-down"])
        offered = {
            "scroll-bottom": ("Scroll to bottom", Action("scroll", "obs-visual", parameters={"direction": "bottom"})),
            "scroll-down": ("Scroll down", Action("scroll", "obs-visual", parameters={"direction": "down"})),
            "link": ("Click Docs", Action("click", "obs-visual", "docs")),
            "ask-user": ("Ask the user", Action("ask_user", "obs-visual")),
            "finish": ("Propose completion", Action("finish", "obs-visual")),
        }
        result = D1Planner(client, lambda _: offered).decide("Click the yellow square", observation, ())
        self.assertEqual(result.parameters["direction"], "down")
        self.assertNotIn("scroll-bottom", client.requests[0][1])
        self.assertIn("scroll-bottom", client.requests[1][1])

    def test_d1_selects_clarification_directly_for_ambiguous_transcript(self):
        observation = Observation("obs-intent", "https://example.test")
        client = FakeChoiceClient("ask-user")
        planner = D1Planner(
            client,
            lambda _obs: {
                "click-link": ("Click Downloads", Action("click", "obs-intent", "link-1")),
                "ask-user": ("Ask the user to clarify", Action("ask_user", "obs-intent")),
                "finish": ("Propose completion", Action("finish", "obs-intent")),
            },
            translate_goal=lambda _goal: "Oh, I am making an introduction.",
        )

        result = planner.decide("日本語ASRの誤認識", observation, ())

        self.assertEqual(result.action_type, "ask_user")
        self.assertEqual(len(client.requests), 1)
        request = client.requests[0][0]
        self.assertEqual(request["state"]["goal"], "日本語ASRの誤認識")
        context = request["state"]["decision_context"]
        self.assertIn("possibly inaccurate", context)
        self.assertIn("Oh, I am making an introduction.", context)
        self.assertIn("Greetings", request["questions"]["next_action"]["instructions"])

    def test_d1_decides_explicit_request_with_translation_context(self):
        observation = Observation("obs-intent-positive", "https://example.test")
        client = FakeChoiceClient("click-link")
        planner = D1Planner(
            client,
            lambda _obs: {
                "click-link": ("Click Downloads", Action("click", "obs-intent-positive", "link-1")),
            },
            translate_goal=lambda _goal: "Please open the Downloads page.",
        )

        result = planner.decide("ダウンロードページを開いてください", observation, ())

        self.assertEqual(result.action_type, "click")
        self.assertEqual(client.requests[0][0]["state"]["goal"], "ダウンロードページを開いてください")
        context = client.requests[0][0]["state"]["decision_context"]
        self.assertIn("original request", context.lower())
        self.assertIn("ダウンロードページ", context)
        self.assertIn("Please open the Downloads page.", context)
        self.assertEqual(len(client.requests), 1)

    def test_each_step_is_a_fresh_model_decision_without_fixed_vote_gate(self):
        observation = Observation("obs-cache", "https://example.test")
        client = FakeChoiceClient(["click-link", "click-link"])
        planner = D1Planner(
            client,
            lambda _obs: {"click-link": ("Click Downloads", Action("click", "obs-cache", "link-1"))},
            translate_goal=lambda _goal: "Please open the Downloads page.",
        )

        first = planner.decide("ダウンロードページを開いてください", observation, ())
        second = planner.decide("ダウンロードページを開いてください", observation, ())

        self.assertEqual(first.action_type, "click")
        self.assertEqual(second.action_type, "click")
        self.assertEqual(len(client.requests), 2)
        self.assertEqual(
            client.requests[0][0]["state"]["goal"],
            "ダウンロードページを開いてください",
        )

    def test_selected_choice_maps_to_exact_action_for_current_observation(self):
        observation = Observation("obs-1", "https://example.test", candidates=("link-1",))
        client = FakeChoiceClient("click-link")
        click = Action("click", "obs-1", target_id="link-1")
        planner = D1Planner(
            client,
            lambda _obs: {
                "click-link": ("Click the visible link called Downloads", click),
                "ask_user": ("Ask the user to clarify", Action("ask_user", "obs-1")),
            },
        )

        result = planner.decide("Open downloads", observation, ())

        self.assertEqual(result.action_type, click.action_type)
        self.assertEqual(result.target_id, click.target_id)
        self.assertEqual(result.observation_id, click.observation_id)
        self.assertEqual(result.parameters["decision_confidence"], 0.9)
        self.assertIsNotNone(result.raw_response)
        self.assertEqual(client.requests[0][0]["state"]["goal"], "Open downloads")

    def test_model_choice_is_not_replaced_when_no_longer_offered(self):
        observation = Observation("obs-2", "https://example.test")
        client = FakeChoiceClient("guess")
        planner = D1Planner(client, lambda _obs: {
            "ask-user": ("Ask user", Action("ask_user", "obs-2"))
        })

        with self.assertRaisesRegex(ValueError, "not an offered choice"):
            planner.decide("Find something", observation, ())

    def test_finish_prompt_requires_evidence_beyond_target_visibility(self):
        observation = Observation(
            "obs-finish-evidence",
            "https://fixture.test/",
            candidates=("canvas",),
            candidate_descriptions={"canvas": "canvas visual target"},
            candidate_roles={"canvas": "canvas"},
            screenshot=b"image",
            viewport_size=(900, 600),
        )
        client = FakeChoiceClient("finish")
        planner = D1Planner(
            client,
            lambda _obs: {
                "click:canvas": (
                    "Click the visible target",
                    Action("click", "obs-finish-evidence", "canvas"),
                ),
                "ask-user": ("Ask the user", Action("ask_user", "obs-finish-evidence")),
                "finish": ("Propose completion", Action("finish", "obs-finish-evidence")),
            },
        )

        planner.decide("Click the visible control", observation, ())

        instructions = client.requests[0][0]["questions"]["next_action"]["instructions"]
        self.assertIn("merely seeing the target", instructions)
        self.assertIn("unless the current page visibly proves", instructions)

    def test_model_selects_the_only_action_in_a_category_without_second_call(self):
        observation = Observation(
            "obs-3",
            "https://example.test",
            candidates=("link-a",),
            candidate_descriptions={"link-a": "link Downloads"},
            candidate_roles={"link-a": "link"},
        )
        client = FakeChoiceClient("click:link-a")
        click = Action("click", "obs-3", target_id="link-a")
        planner = D1Planner(
            client,
            lambda _obs: {
                "click:link-a": ("Click Downloads", click),
                "navigate-search": (
                    "Start a web search",
                    Action("navigate", "obs-3", parameters={"destination": "goal", "mode": "search"}),
                ),
                "ask-user": ("Ask the user", Action("ask_user", "obs-3")),
                "finish": ("Propose completion", Action("finish", "obs-3")),
            },
        )

        result = planner.decide("Open downloads", observation, ())

        self.assertEqual(result.action_type, "click")
        self.assertEqual(result.target_id, "link-a")
        self.assertEqual(len(client.requests), 1)
        route_choices = client.requests[0][1]
        self.assertEqual(set(route_choices), {"click:link-a"})
        route_instructions = client.requests[0][0]["questions"]["next_action"]["instructions"]
        self.assertTrue(route_instructions.startswith("The user submitted this as a direct text browser request"))
        self.assertNotIn("First decide whether the original utterance", route_instructions)
        self.assertIn("Do not search for a topic that is only mentioned in passing", route_instructions)
        self.assertIn(
            "absence of the target from the current page alone is not a reason to ask the user",
            route_instructions.casefold(),
        )
        self.assertIn("does not require a named site", route_instructions)
        trace = json.loads(result.raw_response)
        self.assertEqual(trace["action"]["answers"]["choice"], "click:link-a")

    def test_model_can_select_exact_named_page_link_from_route_choices(self):
        observation = Observation(
            "obs-python-downloads",
            "https://www.python.org/",
            candidates=("downloads", "python-home"),
            candidate_descriptions={
                "downloads": "link Downloads",
                "python-home": "link Python",
            },
            candidate_roles={"downloads": "link", "python-home": "link"},
        )
        client = FakeChoiceClient("click:downloads")
        offered = {
            "click:downloads": ("Click Downloads", Action("click", observation.observation_id, "downloads")),
            "click:python-home": ("Click Python", Action("click", observation.observation_id, "python-home")),
            "navigate-search": (
                "Search the web",
                Action("navigate", observation.observation_id, parameters={"destination": "Downloads", "mode": "search"}),
            ),
            "ask-user": ("Ask the user", Action("ask_user", observation.observation_id)),
            "finish": ("Propose completion", Action("finish", observation.observation_id)),
        }
        planner = D1Planner(client, lambda _obs: offered)

        result = planner.decide(
            "Open the Downloads page on the official Python website.", observation, ()
        )

        self.assertEqual((result.action_type, result.target_id), ("click", "downloads"))
        self.assertEqual(len(client.requests), 1)
        self.assertEqual(set(client.requests[0][1]), {"click:downloads"})

    def test_focused_select_all_request_offers_shortcut_without_unrelated_keys(self):
        observation = Observation(
            "focused-input", "http://127.0.0.1/fixture",
            candidates=("focused-input:e0",),
            candidate_descriptions={"focused-input:e0": "textbox Project code"},
            candidate_roles={"focused-input:e0": "textbox"},
            focused_candidate="focused-input:e0",
        )
        client = FakeChoiceClient("key:ctrl-a")
        planner = D1Planner(client, lambda obs: offer_browser_actions(
            obs, "入力欄の中身をすべて選択して"
        ))

        action = planner.decide("入力欄の中身をすべて選択して", observation, ())

        self.assertEqual((action.action_type, action.parameters["key"]), ("press_key", "CTRL+A"))
        self.assertEqual(set(client.requests[0][1]), {"key:ctrl-a", "ask_user"})

    def test_model_selects_exact_action_after_routing_when_group_has_multiple_actions(self):
        observation = Observation(
            "obs-4",
            "https://example.test",
            candidates=("link-a", "link-b"),
            candidate_descriptions={"link-a": "link Downloads", "link-b": "link Community"},
            candidate_roles={"link-a": "link", "link-b": "link"},
        )
        client = FakeChoiceClient("click:link-b")
        offered = {
            "click:link-a": ("Click Downloads", Action("click", "obs-4", "link-a")),
            "click:link-b": ("Click Community", Action("click", "obs-4", "link-b")),
            "navigate-search": (
                "Search the web",
                Action("navigate", "obs-4", parameters={"destination": "goal", "mode": "search"}),
            ),
            "ask-user": ("Ask the user", Action("ask_user", "obs-4")),
            "finish": ("Propose completion", Action("finish", "obs-4")),
        }
        planner = D1Planner(client, lambda _obs: offered)

        result = planner.decide("Open Community", observation, ())

        self.assertEqual((result.action_type, result.target_id), ("click", "link-b"))
        self.assertEqual(len(client.requests), 1)
        route_choices = client.requests[0][1]
        self.assertEqual(set(route_choices), {"click:link-b"})

    def test_flat_strategy_lets_d1_choose_exact_action_in_one_request(self):
        observation = Observation(
            "obs-flat",
            "https://example.test",
            candidates=("link-a",),
            candidate_descriptions={"link-a": "link Downloads"},
            candidate_roles={"link-a": "link"},
        )
        client = FakeChoiceClient("click:link-a")
        click = Action("click", "obs-flat", target_id="link-a")
        offered = {
            "click:link-a": ("Click Downloads", click),
            "navigate-search": (
                "Search the web",
                Action("navigate", "obs-flat", parameters={"destination": "goal", "mode": "search"}),
            ),
            "ask-user": ("Ask the user", Action("ask_user", "obs-flat")),
            "finish": ("Propose completion", Action("finish", "obs-flat")),
        }
        planner = D1Planner(client, lambda _obs: offered, strategy="flat")

        result = planner.decide("Open Downloads", observation, ())

        self.assertEqual((result.action_type, result.target_id), ("click", "link-a"))
        self.assertEqual(len(client.requests), 1)
        self.assertEqual(set(client.requests[0][1]), set(offered))
        self.assertNotIn("route", json.loads(result.raw_response))


if __name__ == "__main__":
    unittest.main()
