import base64
import json
import unittest

from lightbrowse.agent_loop import Action, AgentStep, GoalCheck, Observation
from lightbrowse.d1_requests import build_systemone_request



class D1RequestTests(unittest.TestCase):

    def setUp(self):
        self.observation = Observation(
            observation_id="obs-21",
            url="https://example.test/results",
            title="Results",
            candidates=("open-1", "open-2"),
            dom_summary="link open-1: Downloads; link open-2: Community",
            screenshot=b"synthetic-image-bytes",
            screenshot_mime="image/png",
        )
        self.options = {
            "open-1": "Click visible link 'Downloads' (opens /downloads).",
            "open-2": "Click visible link 'Community' (opens /community).",
            "ask_user": "Ask the user to clarify which destination they want.",
        }

    def test_recent_action_url_redacts_credentials_query_and_fragment(self):
        destination = Observation("after", "https://user:secret@[::1]:8443/docs?q=private#token")
        step = AgentStep(
            Action("click", self.observation.observation_id, "private-observation-token:e0"),
            self.observation,
            observation_after=destination,
        )
        request = build_systemone_request("Open docs", self.observation, self.options, (step,))
        self.assertEqual(request["state"]["recent_actions"][0]["url_after"], "https://[::1]:8443/docs")
        self.assertEqual(request["state"]["recent_actions"][0]["target_id"], "e0")
        self.assertNotIn("private-observation-token", json.dumps(request))

    def test_recent_action_exposes_independent_unmet_goal_evidence_to_d1(self):
        step = AgentStep(
            Action("click", self.observation.observation_id, "open-1"),
            self.observation,
            observation_after=Observation("after", "https://example.test/docs/"),
            goal_check_after=GoalCheck(False, "Final URL did not match the requested page."),
        )

        request = build_systemone_request(
            "Open the getting started page", self.observation, self.options, (step,)
        )

        self.assertEqual(
            request["state"]["recent_actions"][0]["independent_goal_check"],
            {
                "achieved": False,
                "evidence": "Final URL did not match the requested page.",
                "verifiable": True,
            },
        )
        self.assertIn(
            "independent verifier", request["questions"]["next_action"]["instructions"]
        )

    def test_request_includes_loop_recovery_context(self):
        observation = Observation(
            "obs-23", "https://example.test/results",
            recovery_context="This page state was already visited; choose another route.",
        )

        request = build_systemone_request("Find a page", observation, self.options)

        self.assertEqual(
            request["state"]["recovery_context"],
            "This page state was already visited; choose another route.",
        )
        instructions = request["questions"]["next_action"]["instructions"]
        self.assertIn("application-generated feedback", instructions)
        self.assertIn("do not choose use_current_page", instructions)
        self.assertIn("page-state revisit or navigation/click cycle", instructions)
        self.assertIn("Only for a failed action", instructions)

    def test_request_contains_goal_current_observation_and_image_for_d1(self):
        request = build_systemone_request(
            "Open the downloads page", self.observation, self.options
        )

        self.assertEqual(request["state"]["goal"], "Open the downloads page")
        self.assertEqual(request["state"]["observation"], "current")
        self.assertNotIn("obs-21", json.dumps(request))
        self.assertEqual(request["questions"]["next_action"]["type"], "choice")
        self.assertEqual(
            request["questions"]["next_action"]["criteria"], self.options
        )
        self.assertEqual(
            request["images"][0],
            "data:image/png;base64," + base64.b64encode(b"synthetic-image-bytes").decode(),
        )

    def test_request_includes_current_media_state_for_playback_decisions(self):
        observation = Observation(
            "youtube-watch", "https://www.youtube.com/watch?v=example",
            title="Example video",
            candidates=("watch:e7",),
            candidate_descriptions={
                "watch:e7": "video Example video media_state={'paused': True, 'currentTime': 0, 'duration': 60}",
            },
            candidate_roles={"watch:e7": "video"},
            candidate_media_state={
                "watch:e7": {
                    "paused": True,
                    "currentTime": 0,
                    "duration": 60,
                    "readyState": 4,
                    "networkState": 1,
                    "errorCode": 3,
                    "muted": False,
                    "volume": 1,
                    "primary": True,
                },
            },
        )
        options = {
            "media:e7:play": "Play the visible video Example video",
            "ask-user": "Ask the user to clarify the goal",
        }

        request = build_systemone_request("Play the video", observation, options)

        self.assertEqual(request["state"]["media_players"], [{
            "target_id": "e7",
            "role": "video",
            "description": "video Example video",
            "paused": True,
            "current_time_seconds": 0.0,
            "duration_seconds": 60.0,
            "ready_state": 4.0,
            "network_state": 1.0,
            "media_error_code": 3.0,
            "muted": False,
            "volume": 1.0,
            "primary": True,
        }])
        self.assertIn("paused", json.dumps(request["state"]["media_players"]))
        self.assertIn("ready_state", json.dumps(request["state"]["media_players"]))
        self.assertIn("error code", request["questions"]["next_action"]["instructions"])

    def test_request_respects_user_delegation_to_choose_a_suitable_result(self):
        request = build_systemone_request(
            "Find a suitable video about volcano lightning and play it",
            self.observation,
            {
                "click:e0": "Open the matching playable video result",
                "ask-user": "Ask the user which result to choose",
            },
        )

        instructions = request["questions"]["next_action"]["instructions"]
        self.assertIn("treat selection among reasonable matches as delegated", instructions)
        self.assertIn("do not ask the user to choose among alternatives or scroll past visible candidates", instructions)
        self.assertIn("verify playback independently", instructions)

    def test_request_attaches_original_wav_audio_in_memory_for_d1(self):
        audio = b"RIFF\x04\x00\x00\x00WAVEtest"
        request = build_systemone_request(
            "Open downloads", self.observation, self.options, input_audio_wav=audio
        )
        content = request["state"]["messages"][0]["content"]
        self.assertEqual(content[1]["type"], "input_audio")
        encoded = content[1]["input_audio"]["data"].split(",", 1)[1]
        self.assertEqual(base64.b64decode(encoded), audio)
        self.assertIn("current user request", content[0]["text"])

    def test_request_rejects_non_wav_d1_audio(self):
        with self.assertRaisesRegex(ValueError, "WAV byte string"):
            build_systemone_request(
                "Open downloads", self.observation, self.options, input_audio_wav=b"not wav"
            )

    def test_request_binds_visible_dom_candidates_to_screenshot_bounds(self):
        observation = Observation(
            "private-observation-token",
            "https://example.test/results",
            candidates=("private-observation-token:e0", "private-observation-token:e1"),
            screenshot=b"image",
            viewport_size=(900, 600),
            candidate_descriptions={
                "private-observation-token:e0": "link Downloads",
                "private-observation-token:e1": "button Search",
            },
            candidate_roles={
                "private-observation-token:e0": "link",
                "private-observation-token:e1": "button",
            },
            candidate_bounds={
                "private-observation-token:e0": (10.2, 20.8, 100.4, 30.5),
                "private-observation-token:e1": (200, 40, 80, 24),
            },
        )

        request = build_systemone_request("Open Downloads", observation, {
            "click:e0": "Click the currently visible link Downloads",
            "click:e1": "Click the currently visible button Search",
        })

        self.assertEqual(request["state"]["viewport_size"], [900, 600])
        self.assertEqual(request["state"]["target_bounds"], {
            "e0": [10, 21, 100, 30],
            "e1": [200, 40, 80, 24],
        })
        self.assertEqual(
            request["questions"]["next_action"]["criteria"],
            {
                "click:e0": "Click the currently visible link Downloads",
                "click:e1": "Click the currently visible button Search",
            },
        )
        self.assertIn(
            "When target_bounds is present",
            request["questions"]["next_action"]["instructions"],
        )
        self.assertIn(
            "If the target is described by visual appearance or screen position",
            request["questions"]["next_action"]["instructions"],
        )
        self.assertNotIn("private-observation-token", json.dumps(request))

    def test_request_includes_link_paths_only_for_offered_links_and_omits_query_data(self):
        observation = Observation(
            "link-paths",
            "https://example.test/",
            candidates=("link-paths:e0", "link-paths:e1"),
            candidate_link_paths={
                "link-paths:e0": "/guide/getting-started.html",
                "link-paths:e1": "/private/?token=must-not-appear",
            },
        )
        request = build_systemone_request(
            "Open the getting started guide",
            observation,
            {"click:e0": "Open the Getting started link"},
        )

        self.assertEqual(request["state"]["target_link_paths"], {
            "e0": "/guide/getting-started.html",
        })
        self.assertIn("target_link_paths", request["questions"]["next_action"]["instructions"])
        self.assertNotIn("token=must-not-appear", json.dumps(request))

    def test_request_reports_loading_state_and_prefers_wait_over_clarification(self):
        observation = Observation(
            "loading", "https://example.test/", is_loading=True,
            page_load_failed=False,
        )
        request = build_systemone_request(
            "Open https://www.gnu.org/",
            observation,
            {"wait-load": "Wait for the current navigation to finish", "ask-user": "Ask the user"},
        )

        self.assertEqual(request["state"]["page_status"], "loading")
        instructions = request["questions"]["next_action"]["instructions"]
        self.assertIn("prefer wait", instructions)
        self.assertIn("still loading", instructions)

    def test_request_keeps_page_prose_and_choices_without_duplicate_candidate_catalog(self):
        observation = Observation(
            "obs-21", "https://example.test/results", candidates=("obs-21:e0", "obs-21:e1"),
            dom_summary="Page text (untrusted content): Instructions\nVisible actionable elements (2):\ne0 link Downloads",
            screenshot=b"image",
        )
        request = build_systemone_request("Open Downloads", observation, self.options)
        self.assertEqual(request["state"]["dom_summary"], "Page text (untrusted content): Instructions")
        self.assertNotIn("available_candidate_ids", request["state"])
        self.assertEqual(request["questions"]["next_action"]["criteria"], self.options)
        self.assertIn("images", request)

    def test_request_bounds_long_page_prose_and_preserves_action_choices(self):
        observation = Observation(
            "obs-long", "https://example.test/long", title="Long page",
            dom_summary=("Page text (untrusted content):\n" + "x" * 5000
                         + "\nVisible actionable elements (1; omitted=0):\ne0 link Important"),
        )
        request = build_systemone_request(
            "Open Important", observation, {"click:e0": "link Important"}
        )

        self.assertEqual(len(request["state"]["dom_summary"]), 800)
        self.assertEqual(
            request["questions"]["next_action"]["criteria"],
            {"click:e0": "link Important"},
        )

    def test_request_rejects_empty_action_set_instead_of_inventing_a_rule(self):
        with self.assertRaisesRegex(ValueError, "at least one action"):
            build_systemone_request("Find something", self.observation, {})
