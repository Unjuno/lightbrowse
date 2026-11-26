import json
import unittest

from lightbrowse.agent_loop import Action, ActionResult, AgentStep, GoalCheck, Observation
from lightbrowse.d1_decision import D1Choice, D1Planner


class FakeChoiceClient:
    def __init__(self, choice_id):
        self.choices = list(choice_id) if isinstance(choice_id, (list, tuple)) else [choice_id]
        self.requests = []

    def decide(self, request, offered_options):
        self.requests.append((request, offered_options))
        choice_id = self.choices.pop(0)
        return D1Choice(choice_id, 0.9, 0, {"answers": {"choice": choice_id}})


class FakeVoiceDecisionClient(FakeChoiceClient):
    def __init__(self, intent_probability, choices):
        super().__init__(choices)
        self.intent_probability = intent_probability
        self.intent_requests = []

    def request(self, request):
        self.intent_requests.append(request)
        return {"answers": {"browser_request": {"type": "noul", "noul": self.intent_probability}}}


class D1CompletionRecoveryTests(unittest.TestCase):
    def test_failed_action_is_reported_as_recovery_context_to_d1(self):
        before = Observation("before", "https://example.test/start")
        current = Observation("current", "https://html.duckduckgo.com/html/?q=music", title="DuckDuckGo")
        history = (AgentStep(
            Action("navigate", before.observation_id, parameters={"mode": "search", "destination": "music"}),
            before,
            result=ActionResult(False, False, "navigation failed"),
            observation_after=current,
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
        self.assertIn("Do not repeat the same action", context)

    def test_no_progress_action_is_reported_as_recovery_context_to_d1(self):
        before = Observation("before", "https://example.test/start")
        current = Observation("current", before.url, title="Start")
        history = (AgentStep(
            Action("navigate", before.observation_id, parameters={"mode": "search", "destination": "music"}),
            before,
            result=ActionResult(True, False, "same page"),
            observation_after=current,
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
        self.assertIn("for playable media, YouTube is a relevant candidate", client.requests[0][0]["questions"]["next_action"]["instructions"])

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
        self.assertIn("every relevant alternate provider returned no visible media", client.requests[0][0]["state"]["decision_context"])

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

    def test_microphone_intent_gate_abstains_before_action_choice(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.49, "click:downloads")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, translate_goal=lambda _goal: "Open Downloads", require_intent_approval=True)

        action = planner.decide("ダウンロードを開いて", observation, ())

        self.assertEqual(action.action_type, "ask_user")
        self.assertEqual(action.parameters["intent_approval_probability"], 0.49)
        self.assertEqual(len(client.intent_requests), 1)
        self.assertEqual(client.requests, [])
        state = client.intent_requests[0]["state"]
        self.assertEqual(state["original_utterance"], "ダウンロードを開いて")
        self.assertEqual(state["reference_translation"], "Open Downloads")
        self.assertNotIn("observation", state)

    def test_microphone_intent_gate_allows_d1_to_select_the_action(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.5, "click:downloads")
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
        client = FakeVoiceDecisionClient(0.5, "click:downloads")
        planner = D1Planner(client, lambda obs: {
            "click:downloads": ("Open Downloads", Action("click", obs.observation_id, "downloads")),
            "ask-user": ("Ask the user", Action("ask_user", obs.observation_id)),
        }, require_intent_approval=True)

        planner.decide("曲を再生して", observation, ())

        instructions = client.intent_requests[0]["questions"]["browser_request"]["instructions"]
        self.assertIn("The speaker does not need to mention a browser", instructions)
        self.assertIn("playing media", instructions)
        self.assertIn("Machine translation may mistranslate short Japanese action verbs", instructions)

    def test_approved_broad_voice_goal_does_not_frame_missing_page_target_as_unclear(self):
        observation = Observation("voice", "https://example.test/")
        client = FakeVoiceDecisionClient(0.9, "navigate-search")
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

        action = planner.decide("Play the video", observation, ())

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
        observation = Observation("watch", "https://example.test/watch", candidates=("video",))
        client = FakeChoiceClient(["media_player", "media:video:play"])
        planner = D1Planner(client, lambda obs: {
            "click:video": ("Click video", Action("click", obs.observation_id, "video")),
            "media:video:play": ("Play video", Action("media", obs.observation_id, "video", {"command": "play"})),
            "media:video:pause": ("Pause video", Action("media", obs.observation_id, "video", {"command": "pause"})),
            "ask-user": ("Clarify", Action("ask_user", obs.observation_id)),
        })
        action = planner.decide("Play the video", observation, ())
        self.assertEqual(action.parameters["command"], "play")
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
        self.assertEqual(request["state"]["decision_context"], context)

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
        self.assertIn("scroll_page", client.requests[0][1])
        self.assertEqual(action.action_type, "type_text")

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
        self.assertIn("scroll-down", client.requests[0][1])
        calls = json.loads(result.raw_response)["calls"]
        self.assertEqual(calls[0]["offered_ids"], list(client.requests[0][1]))
        self.assertEqual(calls[0]["selected_id"], "scroll-bottom")
        self.assertEqual(calls[0]["confidence"], 0.9)
        self.assertEqual(calls[0]["output_tokens"], 0)
        self.assertGreaterEqual(calls[0]["seconds"], 0)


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
        self.assertEqual(set(route_choices), {"click:link-a", "navigate-search", "ask_user", "finish"})
        route_instructions = client.requests[0][0]["questions"]["next_action"]["instructions"]
        self.assertTrue(route_instructions.startswith("First decide whether the original utterance"))
        self.assertIn("Do not search for a topic that is only mentioned in passing", route_instructions)
        self.assertIn(
            "absence of the target from the current page alone is not a reason to ask the user",
            route_instructions.casefold(),
        )
        self.assertIn("does not require a named site", route_instructions)
        trace = json.loads(result.raw_response)
        self.assertEqual(trace["action"]["answers"]["choice"], "click:link-a")

    def test_model_selects_exact_action_after_routing_when_group_has_multiple_actions(self):
        observation = Observation(
            "obs-4",
            "https://example.test",
            candidates=("link-a", "link-b"),
            candidate_descriptions={"link-a": "link Downloads", "link-b": "link Community"},
            candidate_roles={"link-a": "link", "link-b": "link"},
        )
        client = FakeChoiceClient(["use_current_page", "click:link-b"])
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
        self.assertEqual(len(client.requests), 2)
        route_choices = client.requests[0][1]
        self.assertIn("use_current_page", route_choices)
        self.assertIn("navigate-search", route_choices)
        self.assertNotIn("click:link-a", route_choices)
        action_choices = client.requests[1][1]
        self.assertEqual(set(action_choices), {"click:link-a", "click:link-b", "ask-user", "finish"})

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
