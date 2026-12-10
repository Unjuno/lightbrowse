import base64
import hashlib
import json
import unittest
from dataclasses import replace

from lightbrowse.agent_loop import Action, ActionResult, AgentStep, GoalCheck, Observation
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import (
    MIN_MICROPHONE_INTENT_APPROVAL_PROBABILITY,
    D1Choice, D1Planner,
)
from lightbrowse.d1_requests import _bound_target_action_choices, build_systemone_request

from tests.d1_test_fakes import (
    CategorizedVoiceDecisionClient, FakeChoiceClient, FakeLowConfirmationClient,
    FakePathChoiceClient, FakeVoiceDecisionClient,
)


class D1PlannerTests(unittest.TestCase):
    def test_explicit_media_commands_offer_page_and_media_routes_to_d1(self):
        observation = Observation(
            "playing-video", "https://fixture.lightbrowse.test/",
            candidates=("video-0",), candidate_roles={"video-0": "video"},
            candidate_descriptions={"video-0": "video Local media"},
            candidate_media_state={"video-0": {"paused": False}},
        )
        offered = offer_browser_actions(observation, "Pause the video.")
        client = FakeChoiceClient("media:video-0:pause")

        action = D1Planner(client, lambda _observation: offered).decide(
            "Pause the video.", observation, ()
        )

        self.assertEqual(action.action_type, "media")
        self.assertEqual(action.parameters.get("command"), "pause")
        route_choices = client.requests[0][1]
        self.assertIn("media:video-0:pause", route_choices)
        self.assertIn("media:video-0:play", route_choices)
        self.assertNotIn("click:video-0", route_choices)
        self.assertNotIn("ask_user", route_choices)
        instructions = client.requests[0][0]["questions"]["next_action"]["instructions"]
        self.assertIn("Never click a video or audio element to control playback", instructions)

    def test_explicit_playback_routes_only_to_current_player_controls(self):
        observation = Observation(
            "youtube-watch", "https://www.youtube.com/watch?v=example",
            title="Example video",
            candidates=("watch:e7",),
            candidate_descriptions={"watch:e7": "video Example video"},
            candidate_roles={"watch:e7": "video"},
            candidate_media_state={"watch:e7": {"paused": True, "currentTime": 0}},
        )
        goal = "https://www.youtube.com/watch?v=example を開いて動画を再生して"
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient(["media:e7:play"])

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "media")
        self.assertEqual(action.parameters.get("command"), "play")
        route_choices = client.requests[0][1]
        self.assertIn("media:e7:play", route_choices)
        self.assertIn("media:e7:pause", route_choices)
        self.assertNotIn("navigate-search", route_choices)
        self.assertNotIn("reload", route_choices)
        self.assertNotIn("click:e7", route_choices)
        self.assertNotIn("address_bar", route_choices)
        self.assertNotIn("use_current_page", route_choices)
        self.assertNotIn("history", route_choices)
        self.assertNotIn("ask_user", route_choices)

    def test_uninitialized_matching_player_offers_wait_search_or_ask(self):
        observation = Observation(
            "youtube-sintel", "https://www.youtube.com/watch?v=example",
            title="Sintel - Full Animated Short Film - YouTube",
            candidates=("watch:e7",),
            candidate_descriptions={"watch:e7": "video video"},
            candidate_roles={"watch:e7": "video"},
            candidate_media_state={
                "watch:e7": {
                    "paused": False, "currentTime": 0.4, "duration": 900,
                    "readyState": 0, "networkState": 0, "errorCode": None,
                    "clockAdvanced": False,
                },
            },
        )
        goal = "Search YouTube for 'Sintel Blender Foundation official animated short film full video' and play a matching video."
        offered = {
            "navigate-search": ("Search YouTube again", Action("navigate", observation.observation_id, parameters={"mode": "search", "destination": "Sintel Blender Foundation official animated short film full video", "search_site": "youtube"})),
            "media:e7:play": ("Play the visible video", Action("media", observation.observation_id, "watch:e7", {"command": "play"})),
            "media:e7:pause": ("Pause the visible video", Action("media", observation.observation_id, "watch:e7", {"command": "pause"})),
            "wait-player": ("Wait briefly for the player clock to advance", Action("wait", observation.observation_id, parameters={"milliseconds": 1200})),
            "ask-user": ("Ask the user", Action("ask_user", observation.observation_id)),
        }
        search_results = Observation(
            "youtube-results", "https://www.youtube.com/results?search_query=Sintel",
            candidates=("result:e2",),
            candidate_descriptions={"result:e2": "link Sintel (2010) full animated short film"},
            candidate_roles={"result:e2": "link"},
            candidate_link_paths={"result:e2": "/watch"},
        )
        history = (AgentStep(
            Action("click", search_results.observation_id, "result:e2"),
            search_results,
            result=ActionResult(True, True, "click executed"),
            observation_after=observation,
        ),)
        client = FakeChoiceClient("wait-player")

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, history)

        self.assertEqual(action.action_type, "wait")
        route_choices = client.requests[0][1]
        self.assertIn("wait-player", route_choices)
        self.assertIn("navigate-search", route_choices)
        self.assertIn("ask_user", route_choices)

    def test_loaded_unpaused_player_waits_before_repeating_playback(self):
        observation = Observation(
            "youtube-sintel-loaded", "https://www.youtube.com/watch?v=example",
            title="Sintel - Full Animated Short Film - YouTube",
            candidates=("watch:e7",),
            candidate_descriptions={"watch:e7": "video video"},
            candidate_roles={"watch:e7": "video"},
            candidate_media_state={"watch:e7": {
                "paused": False, "currentTime": 0.4, "duration": 900,
                "readyState": 2, "networkState": 2, "errorCode": None,
                "clockAdvanced": False,
            }},
        )
        goal = "Search YouTube for 'Sintel Blender Foundation official animated short film full video' and play a matching video."
        offered = {
            "navigate-search": ("Search YouTube again", Action("navigate", observation.observation_id, parameters={"mode": "search", "destination": "Sintel", "search_site": "youtube"})),
            "media:e7:play": ("Play the visible video", Action("media", observation.observation_id, "watch:e7", {"command": "play"})),
            "media:e7:pause": ("Pause the visible video", Action("media", observation.observation_id, "watch:e7", {"command": "pause"})),
            "wait-player": ("Wait for playback progress", Action("wait", observation.observation_id, parameters={"milliseconds": 1200})),
            "ask-user": ("Ask the user", Action("ask_user", observation.observation_id)),
        }
        client = FakeChoiceClient("wait-player")

        D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual(set(client.requests[0][1]), {"wait-player"})

    def test_unchanged_wait_removes_repeat_and_leaves_recovery_to_d1(self):
        previous = Observation(
            "youtube-before-wait", "https://www.youtube.com/watch?v=example",
            title="Sintel - YouTube",
            candidates=("old-video",),
            candidate_roles={"old-video": "video"},
            candidate_media_state={"old-video": {
                "paused": False, "currentTime": 0,
                "readyState": 0, "networkState": 0, "errorCode": None,
            }},
        )
        observation = Observation(
            "youtube-after-wait", previous.url, title=previous.title,
            candidates=("watch:e7",),
            candidate_descriptions={"watch:e7": "video video"},
            candidate_roles={"watch:e7": "video"},
            candidate_media_state={"watch:e7": {
                "paused": False, "currentTime": 0,
                "readyState": 0, "networkState": 0, "errorCode": None,
                "clockAdvanced": False,
            }},
        )
        goal = "Search YouTube for 'Sintel Blender Foundation official animated short film full video' and play a matching video."
        offered = {
            "navigate-search": ("Search YouTube again", Action("navigate", observation.observation_id, parameters={"mode": "search", "destination": "Sintel Blender Foundation official animated short film full video", "search_site": "youtube"})),
            "wait-player": ("Wait for the player", Action("wait", observation.observation_id, parameters={"milliseconds": 1200})),
            "ask-user": ("Ask the user", Action("ask_user", observation.observation_id)),
        }
        history = (AgentStep(
            Action("wait", previous.observation_id, parameters={"milliseconds": 1200}),
            previous,
            result=ActionResult(True, False, "wait completed"),
            observation_after=observation,
        ),)
        client = FakeChoiceClient("navigate-search")

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, history)

        self.assertEqual(action.action_type, "navigate")
        self.assertEqual(action.parameters.get("mode"), "search")
        self.assertIn("navigate-search", client.requests[0][1])
        self.assertNotIn("wait-player", client.requests[0][1])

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

    def test_named_page_can_offer_d1_a_visible_site_search_even_after_many_links(self):
        observation = Observation(
            "rfc-home", "https://www.rfc-editor.org/", title="RFC Editor",
            candidates=tuple([f"rfc:e{index}" for index in range(12)] + ["rfc:e12"]),
            candidate_roles={**{f"rfc:e{index}": "link" for index in range(12)}, "rfc:e12": "searchbox"},
            candidate_descriptions={
                **{f"rfc:e{index}": f"link RFC section {index}" for index in range(12)},
                "rfc:e12": "searchbox Find an RFC",
            },
            candidate_search_same_origin={"rfc:e12": True},
            form_values={"rfc:e12": ""},
        )
        goal = "Open RFC 9308."
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient("type:e12:named-destination")

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "type_text")
        self.assertEqual(action.target_id, "rfc:e12")
        self.assertEqual(action.parameters["text"], "RFC 9308")
        self.assertIn("type:e12:named-destination", client.requests[0][1])
        self.assertFalse(any(key.startswith("click:") for key in client.requests[0][1]))
        self.assertNotIn("address_bar", client.requests[0][1])

    def test_named_page_route_preserves_exact_focused_site_search_submission(self):
        observation = Observation(
            "rfc-home-filled", "https://www.rfc-editor.org/", title="RFC Editor",
            candidates=tuple([f"rfc:e{index}" for index in range(12)] + ["rfc:e12"]),
            candidate_roles={**{f"rfc:e{index}": "link" for index in range(12)}, "rfc:e12": "searchbox"},
            candidate_descriptions={
                **{f"rfc:e{index}": f"link RFC section {index}" for index in range(12)},
                "rfc:e12": "searchbox Find an RFC",
            },
            candidate_search_same_origin={"rfc:e12": True},
            focused_candidate="rfc:e12",
            form_values={"rfc:e12": "RFC 9308"},
        )
        goal = "Open RFC 9308."
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient("submit-named-search:e12")

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "submit_search")
        self.assertEqual(action.parameters["query"], "RFC 9308")
        self.assertIn("submit-named-search:e12", client.requests[0][1])
        self.assertFalse(any(key.startswith("click:") for key in client.requests[0][1]))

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
                        "exactly one offered type_text action",
                        client.requests[0][0]["questions"]["next_action"]["instructions"],
                    )

    def test_concrete_entry_choice_survives_exact_action_target_limit(self):
        target_ids = tuple(f"field-{index}" for index in range(20))
        observation = Observation(
            "dense-form", "https://example.test/form",
            candidates=target_ids,
            candidate_descriptions={target: "textarea" for target in target_ids},
            candidate_roles={target: "textbox" for target in target_ids},
            candidate_bounds={
                target: (10.0, float(index * 20), 200.0, 18.0)
                for index, target in enumerate(target_ids)
            },
            viewport_size=(900, 600),
        )
        goal = "Please type 'frosted glass' in the source editor."
        offered = {
            f"click:{target}": (
                f"Focus visible text field {target}",
                Action("click", observation.observation_id, target),
            )
            for target in target_ids
        }
        offered["type:field-19"] = (
            "Enter the supplied text in the visible text field",
            Action("type_text", observation.observation_id, "field-19", {"text": "frosted glass"}),
        )
        offered["navigate-search"] = (
            "Search the web",
            Action("navigate", observation.observation_id, parameters={"mode": "search", "destination": goal}),
        )
        client = FakeChoiceClient(["use_current_page", "type:field-19"])

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "type_text")
        self.assertEqual(action.target_id, "field-19")
        self.assertIn("type:field-19", client.requests[0][1])
        self.assertIn("type:field-19", client.requests[1][1])
        self.assertLessEqual(len(client.requests[1][1]), 17)

    def test_unique_explicit_entry_skips_competing_current_page_route(self):
        observation = Observation(
            "wiki-form", "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
            candidates=("wiki:e0", "wiki:e1"),
            candidate_descriptions={
                "wiki:e0": "textbox Search Wikipedia",
                "wiki:e1": "textbox Wikipedia sandbox source editor",
            },
            candidate_roles={"wiki:e0": "searchbox", "wiki:e1": "textbox"},
        )
        goal = 'Enter "A short test draft" in the Wikipedia sandbox source editor.'
        offered = offer_browser_actions(observation, goal)
        entry_id = next(
            choice_id for choice_id, (_description, action) in offered.items()
            if action.action_type == "type_text" and action.target_id == "wiki:e1"
        )
        client = FakeChoiceClient(entry_id)

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual((action.action_type, action.target_id), ("type_text", "wiki:e1"))
        self.assertEqual(len(client.requests), 1)
        route_choices = client.requests[0][1]
        self.assertIn(entry_id, route_choices)
        self.assertNotIn("use_current_page", route_choices)
        self.assertNotIn("navigate-search", route_choices)

    def test_exact_editor_hint_routes_past_unrelated_site_search_box(self):
        observation = Observation(
            "wiki-explicit-editor", "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
            candidates=("wiki:search", "wiki:editor"),
            candidate_descriptions={
                "wiki:search": "searchbox Search Wikipedia",
                "wiki:editor": "textbox Wikitext source editor",
            },
            candidate_roles={"wiki:search": "searchbox", "wiki:editor": "textbox"},
        )
        value = "Unsent editor observation check: record the blue cedar sample EC-731 and leave it as a draft."
        goal = f'Type exactly "{value}" into the Wikitext source editor and leave the draft unsent.'
        offered = offer_browser_actions(observation, goal)
        editor_action_id = next(
            choice_id for choice_id, (_description, action) in offered.items()
            if action.action_type == "type_text" and action.target_id == "wiki:editor"
        )
        client = FakeChoiceClient(editor_action_id)

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual((action.action_type, action.target_id), ("type_text", "wiki:editor"))
        self.assertEqual(len(client.requests), 1)
        self.assertIn(editor_action_id, client.requests[0][1])
        self.assertNotIn("type:wiki:search:quoted-0", client.requests[0][1])

    def test_unique_visible_generic_editor_keeps_exact_text_action_as_model_choice(self):
        observation = Observation(
            "wiki-generic-editor", "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
            candidates=("wiki:e0", "wiki:e1", "wiki:e2"),
            candidate_descriptions={
                "wiki:e0": "link Read",
                "wiki:e1": "link View history",
                "wiki:e2": "textbox div",
            },
            candidate_roles={"wiki:e0": "link", "wiki:e1": "link", "wiki:e2": "textbox"},
        )
        value = "A short unsent field note for the archive desk."
        goal = f"Type '{value}' into the Wikipedia sandbox source editor. Do not submit."
        offered = offer_browser_actions(observation, goal)
        text_action_id = next(
            choice_id for choice_id, (_description, action) in offered.items()
            if action.action_type == "type_text" and action.target_id == "wiki:e2"
        )
        client = FakeChoiceClient(text_action_id)

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual((action.action_type, action.target_id), ("type_text", "wiki:e2"))
        self.assertEqual(len(client.requests), 1)
        self.assertIn(text_action_id, client.requests[0][1])
        self.assertIn("use_current_page", client.requests[0][1])

    def test_multiple_possible_editors_do_not_get_collapsed_to_one_by_role(self):
        observation = Observation(
            "wiki-ambiguous-editor", "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
            candidates=("wiki:e0", "wiki:e1"),
            candidate_descriptions={"wiki:e0": "textbox div", "wiki:e1": "textarea div"},
            candidate_roles={"wiki:e0": "textbox", "wiki:e1": "textarea"},
        )
        value = "A short unsent field note for review."
        goal = f"Type '{value}' into the Wikipedia sandbox source editor. Do not submit."
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient("ask_user")

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "ask_user")
        self.assertIn("use_current_page", client.requests[0][1])
        self.assertNotIn("type:e0:quoted-0", client.requests[0][1])
        self.assertNotIn("type:e1:quoted-0", client.requests[0][1])

    def test_explicit_entry_survives_page_route_with_many_other_controls(self):
        candidate_ids = tuple(f"wiki:e{index}" for index in range(38))
        descriptions = {
            target: f"link Wikipedia navigation section {index}"
            for index, target in enumerate(candidate_ids[:-1])
        }
        descriptions[candidate_ids[-1]] = "textarea Wikitext source editor"
        roles = {target: "link" for target in candidate_ids[:-1]}
        roles[candidate_ids[-1]] = "textarea"
        observation = Observation(
            "wiki-crowded-form", "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
            candidates=candidate_ids, candidate_descriptions=descriptions, candidate_roles=roles,
        )
        value = "A short unsent sandbox note."
        goal = f"Type '{value}' into the Wikipedia sandbox source editor. Do not submit."
        offered = {
            f"click:e{index}": (
                f"Follow visible Wikipedia navigation section {index}",
                Action("click", observation.observation_id, candidate_ids[index]),
            )
            for index in range(37)
        }
        offered["click:e37"] = (
            "Focus the visible Wikipedia sandbox source editor",
            Action("click", observation.observation_id, candidate_ids[-1]),
        )
        offered["type:e37:quoted-0"] = (
            f"Replace text in the sandbox source editor with the exact text: {value}",
            Action("type_text", observation.observation_id, candidate_ids[-1], {"text": value, "replace": True}),
        )
        offered["navigate-search"] = (
            "Search the web",
            Action("navigate", observation.observation_id, parameters={"mode": "search", "destination": goal}),
        )
        offered["ask-user"] = (
            "Ask the user to clarify",
            Action("ask_user", observation.observation_id),
        )
        client = FakeChoiceClient(["use_current_page", "type:e37:quoted-0"])

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "type_text")
        self.assertEqual(action.target_id, "wiki:e37")
        self.assertIn("type:e37:quoted-0", client.requests[0][1])
        self.assertIn("type:e37:quoted-0", client.requests[1][1])

    def test_concrete_entry_survives_target_with_more_actions_than_choice_limit(self):
        candidate_ids = tuple(f"wiki:e{index}" for index in range(38))
        descriptions = {
            target: f"link Wikipedia navigation section {index}"
            for index, target in enumerate(candidate_ids[:-1])
        }
        descriptions[candidate_ids[-1]] = "textbox div"
        roles = {target: "link" for target in candidate_ids[:-1]}
        roles[candidate_ids[-1]] = "textbox"
        observation = Observation(
            "wiki-focused-form", "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
            candidates=candidate_ids, candidate_descriptions=descriptions, candidate_roles=roles,
            focused_candidate=candidate_ids[-1],
        )
        value = "An unsent verification note for the sandbox."
        goal = f"Type '{value}' into the Wikipedia sandbox source editor. Do not submit."
        offered = offer_browser_actions(observation, goal)
        self.assertIn("type:e37:quoted-0", offered)
        for index in range(18):
            offered[f"key:e37:{index}"] = (
                f"Press an unrelated editing shortcut {index}",
                Action("press_key", observation.observation_id, candidate_ids[-1], {"key": "TAB"}),
            )
        self.assertGreater(
            sum(action.target_id == candidate_ids[-1] for _description, action in offered.values()),
            16,
        )
        client = FakeChoiceClient(["use_current_page", "type:e37:quoted-0"])

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual(action.action_type, "type_text")
        self.assertEqual(action.target_id, candidate_ids[-1])
        self.assertIn("type:e37:quoted-0", client.requests[0][1])
        self.assertIn("type:e37:quoted-0", client.requests[1][1])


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

    def test_named_destination_exact_label_ignores_route_metadata_suffix(self):
        requested = "Alder dune station gust report"
        goal = f"Open the '{requested}' page."
        observation = Observation(
            "obs-archive-choice", "https://example.test/",
            candidates=("archived", "requested"),
            candidate_descriptions={
                "archived": f"link Archived copy — {requested} destination=/retired",
                "requested": f"link {requested} destination=/goal",
            },
            candidate_roles={"archived": "link", "requested": "link"},
            candidate_link_paths={"archived": "/retired", "requested": "/goal"},
        )
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient("click:requested")

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual((action.action_type, action.target_id), ("click", "requested"))
        route_choices = client.requests[0][1]
        self.assertIn("click:requested", route_choices)
        self.assertNotIn("click:archived", route_choices)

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

    def test_titled_link_goal_with_context_keeps_the_exact_title_as_a_choice(self):
        observation = Observation(
            "stdlib-index", "https://docs.python.org/3/library/",
            candidates=("socket", "test-socket", "socketserver"),
            candidate_descriptions={
                "socket": "link socket — Low-level networking interface destination=/3/library/socket.html",
                "test-socket": "link test.support.socket_helper — Utilities for socket tests destination=/3/library/test.html",
                "socketserver": "link socketserver — A framework for network servers destination=/3/library/socketserver.html",
            },
            candidate_roles={"socket": "link", "test-socket": "link", "socketserver": "link"},
        )
        goal = "From the Python standard library index, open the link titled socket."
        offered = offer_browser_actions(observation, goal)
        client = FakeChoiceClient("click:socket")

        action = D1Planner(client, lambda _observation: offered).decide(goal, observation, ())

        self.assertEqual((action.action_type, action.target_id), ("click", "socket"))
        self.assertEqual(len(client.requests), 1)
        self.assertIn("click:socket", client.requests[0][1])
        self.assertNotIn("click:test-socket", client.requests[0][1])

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
