import base64
import json
import threading
import time
import unittest
from io import BytesIO
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError

from lightbrowse.d1_decision import (
    build_systemone_request,
    D1AudioFieldVerifier,
    D1GoalVerifier,
    D1SystemOneClient,
    _preflight_spoken_value_action,
    _read_d1_response_before_deadline,
    parse_systemone_choice,
    parse_systemone_noul,
)
from lightbrowse.agent_loop import Action, AgentStep, GoalCheck, Observation


class D1DecisionTests(unittest.TestCase):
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

    def test_japanese_spoken_value_preflight_explains_paused_destination_phrase(self):
        class Client:
            request_payload = None

            def request(self, payload):
                self.request_payload = payload
                return {"answers": {"proposed_text_fidelity": {
                    "type": "choice", "choice": "matches",
                    "probabilities": {"matches": 0.9, "mismatch": 0.05, "uncertain": 0.05},
                }}}

        client = Client()
        matches, _ = _preflight_spoken_value_action(
            Action("type_text", "obs", "search", {"text": "函館の天気予報"}),
            client,
            bytes([82, 73, 70, 70, 4, 0, 0, 0]) + b"WAVEtest",
            "ja",
        )

        self.assertTrue(matches)
        instructions = client.request_payload["questions"]["proposed_text_fidelity"]["instructions"]
        self.assertIn("「検索欄へ、函館の天気予報を入力して」の入力値は「函館の天気予報」", instructions)
        self.assertIn("読点は話す間", instructions)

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

    def test_request_omits_page_image_for_ordinary_dom_action(self):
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
            request.get("images"),
            None,
        )

    def test_request_attaches_image_for_visual_target_and_coordinate_action(self):
        options = {
            **self.options,
            "screen:r0:c2": "Click the upper-right screenshot cell",
        }
        request = build_systemone_request(
            "Click the blue item on the right", self.observation, options
        )

        self.assertEqual(
            request["images"][0],
            "data:image/png;base64," + base64.b64encode(b"synthetic-image-bytes").decode(),
        )
        self.assertIn("screenshot", request["questions"]["next_action"]["instructions"])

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
            "screen:r0:c2": "Click the upper-right screenshot cell",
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
                "screen:r0:c2": "Click the upper-right screenshot cell",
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
        request = build_systemone_request("Open Downloads on the right", observation, {
            **self.options,
            "screen:r0:c2": "Click the upper-right screenshot cell",
        })
        self.assertEqual(request["state"]["dom_summary"], "Page text (untrusted content): Instructions")
        self.assertNotIn("available_candidate_ids", request["state"])
        self.assertEqual(request["questions"]["next_action"]["criteria"], {
            **self.options,
            "screen:r0:c2": "Click the upper-right screenshot cell",
        })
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

    def test_parser_returns_the_model_choice_and_confidence_without_substitution(self):
        response = {
            "answers": {
                "next_action": {
                    "type": "choice",
                    "choice": "open-2",
                    "confidence": 0.83,
                    "probabilities": {"open-1": 0.17, "open-2": 0.83},
                }
            },
            "usage": {"input_tokens": 143, "output_tokens": 0},
        }

        result = parse_systemone_choice(response, self.options)

        self.assertEqual(result.choice_id, "open-2")
        self.assertEqual(result.confidence, 0.83)
        self.assertEqual(result.output_tokens, 0)
        self.assertEqual(result.raw_response, response)

    def test_parser_rejects_choice_not_offered_to_model(self):
        response = {
            "answers": {"next_action": {"type": "choice", "choice": "guess"}}
        }

        with self.assertRaisesRegex(ValueError, "not an offered choice"):
            parse_systemone_choice(response, self.options)

    def test_request_rejects_empty_action_set_instead_of_inventing_a_rule(self):
        with self.assertRaisesRegex(ValueError, "at least one action"):
            build_systemone_request("Find something", self.observation, {})

    def test_goal_check_reads_yes_probability_from_separate_noul_question(self):
        response = {
            "answers": {"goal_reached": {"type": "noul", "noul": 0.97}},
            "usage": {"input_tokens": 77, "output_tokens": 0},
        }

        self.assertEqual(parse_systemone_noul(response, "goal_reached"), 0.97)

    def test_audio_field_verifier_does_not_trust_an_asr_derived_success(self):
        class Client:
            request_payload = None

            def request(self, payload):
                self.request_payload = payload
                return {"answers": {"spoken_field_values": {
                    "type": "choice", "choice": "mismatch",
                    "probabilities": {"matches": 0.10, "mismatch": 0.85, "uncertain": 0.05},
                }}}

        client = Client()
        observation = Observation(
            "o1", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"o1:e0": "searchbox Search query"},
            form_values={"o1:e0": "cat videos"},
        )
        verifier = D1AudioFieldVerifier(client, b"RIFF\x04\x00\x00\x00WAVEtest")

        check = verifier.check("Type cat videos in the search box.", observation)

        self.assertFalse(check.achieved)
        self.assertTrue(check.requires_user)
        self.assertIn("original speech", check.evidence)
        state = client.request_payload["state"]
        self.assertEqual(state["observed_fields"][0]["observed_value"], "cat videos")
        self.assertIn("original spoken audio", client.request_payload["questions"]["spoken_field_values"]["instructions"])
        self.assertNotIn("original_user_goal_asr", state)

    def test_audio_field_verifier_accepts_a_confident_original_audio_match(self):
        class Client:
            def request(self, _payload):
                return {"answers": {"spoken_field_values": {
                    "type": "choice", "choice": "matches",
                    "probabilities": {"matches": 0.82, "mismatch": 0.10, "uncertain": 0.08},
                }}}

        observation = Observation(
            "o1", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"o1:e0": "searchbox Search query"},
            form_values={"o1:e0": "cat videos"},
        )
        check = D1AudioFieldVerifier(
            Client(), b"RIFF\x04\x00\x00\x00WAVEtest"
        ).check("Type cat videos in the search box.", observation)

        self.assertTrue(check.achieved)
        self.assertIn("compared the observed field value", check.evidence)

    def test_japanese_audio_field_verifier_separates_operation_words_from_typed_value(self):
        class Client:
            request_payload = None

            def request(self, payload):
                self.request_payload = payload
                return {"answers": {"spoken_field_values": {
                    "type": "choice", "choice": "matches",
                    "probabilities": {"matches": 0.82, "mismatch": 0.10, "uncertain": 0.08},
                }}}

        client = Client()
        observation = Observation(
            "ja-audio-check", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"search": "searchbox 検索"},
            candidate_roles={"search": "searchbox"},
            form_values={"search": "猫の動画"},
        )

        check = D1AudioFieldVerifier(
            client, b"RIFF\x04\x00\x00\x00WAVEtest", input_language="ja"
        ).check("検索欄に猫の動画と入力して", observation)

        self.assertTrue(check.achieved)
        request = client.request_payload
        self.assertIn("操作指示", request["questions"]["spoken_field_values"]["instructions"])
        self.assertIn("入力対象の値", request["questions"]["spoken_field_values"]["instructions"])
        self.assertIn("「検索欄に和風パスタの作り方と入力して」", request["questions"]["spoken_field_values"]["instructions"])
        self.assertIn("「検索欄へ、函館の天気予報を入力して」", request["questions"]["spoken_field_values"]["instructions"])
        self.assertIn("「と入れてください」", request["questions"]["spoken_field_values"]["instructions"])
        self.assertIn("日本語音声", request["state"]["task"])

    def test_audio_field_verifier_uses_live_page_check_after_d1_preflight_approval(self):
        class Client:
            def request(self, _payload):
                raise AssertionError("approved page values must not trigger a duplicate audio inference")

        observation = Observation(
            "voice-form-after", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"search": "searchbox Search"},
            candidate_roles={"search": "searchbox"},
            form_values={"search": "cat video"},
        )
        approved = ({
            "target_id": "search",
            "field": "searchbox Search",
            "role": "searchbox",
            "value": "cat video",
        },)

        client = Client()
        check = D1AudioFieldVerifier(
            client, b"RIFF\x04\x00\x00\x00WAVEtest", input_language="en"
        ).check("Type cat video in the search box", observation, approved)

        self.assertTrue(check.achieved)
        self.assertIn("D1-approved", check.evidence)

    def test_audio_field_verifier_rejects_live_page_value_different_from_d1_approval(self):
        class Client:
            def request(self, _payload):
                raise AssertionError("a page mismatch must not trigger another model inference")

        observation = Observation(
            "voice-form-after", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"search": "searchbox Search"},
            candidate_roles={"search": "searchbox"},
            form_values={"search": "cat video"},
        )
        approved = ({
            "target_id": "search",
            "field": "searchbox Search",
            "role": "searchbox",
            "value": "cat videos",
        },)

        check = D1AudioFieldVerifier(
            Client(), b"RIFF\x04\x00\x00\x00WAVEtest", input_language="en"
        ).check("Type cat videos in the search box", observation, approved)

        self.assertFalse(check.achieved)
        self.assertTrue(check.requires_user)
        self.assertIn("does not match", check.evidence)

    def test_audio_field_verifier_requires_review_when_asr_field_values_conflict(self):
        class Client:
            def request(self, _payload):
                raise AssertionError("D1 must not override conflicting exact-value ASR evidence")

        observation = Observation(
            "voice-form-after", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"search": "searchbox Search"},
            candidate_roles={"search": "searchbox"},
            form_values={"search": "Big Buck Bunnie"},
            voice_text_alternatives=("Type Big Buck Bunny into the Search box",),
        )
        approved = ({
            "target_id": "search",
            "field": "searchbox Search",
            "role": "searchbox",
            "value": "Big Buck Bunnie",
        },)

        check = D1AudioFieldVerifier(
            Client(), b"RIFF\x04\x00\x00\x00WAVEtest", input_language="en"
        ).check("Type Big Buck Bunnie in the search box", observation, approved)

        self.assertFalse(check.achieved)
        self.assertTrue(check.requires_user)
        self.assertIn("ASR models disagree", check.evidence)

    def test_audio_field_verifier_fails_closed_when_asr_goal_is_unparseable(self):
        class Client:
            def request(self, payload):
                self.request_payload = payload
                return {"answers": {"spoken_field_values": {
                    "type": "choice", "choice": "matches",
                    "probabilities": {"matches": 0.84, "mismatch": 0.08, "uncertain": 0.08},
                }}}

        observation = Observation(
            "voice-form-after", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"search": "searchbox Search"},
            candidate_roles={"search": "searchbox"},
            form_values={"search": "北海道の観光地"},
        )
        approved = ({
            "target_id": "search",
            "field": "searchbox Search",
            "role": "searchbox",
            "value": "北海道の観光地",
        },)

        client = Client()
        check = D1AudioFieldVerifier(
            client, b"RIFF\\x04\\x00\\x00\\x00WAVEtest", input_language="ja"
        ).check("検索ボックス2北海道の観光地と入力して", observation, approved)

        self.assertFalse(check.achieved)
        self.assertTrue(check.requires_user)
        self.assertIn("review", check.evidence)
        self.assertFalse(hasattr(client, "request_payload"))

    def test_audio_field_verifier_rejects_unparseable_goal_when_live_value_differs_from_audio_approval(self):
        class Client:
            def request(self, _payload):
                raise AssertionError("a page mismatch must fail before another model call")

        observation = Observation(
            "voice-form-after", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"search": "searchbox Search"},
            candidate_roles={"search": "searchbox"},
            form_values={"search": "北海道の観光地2"},
        )
        approved = ({
            "target_id": "search",
            "field": "searchbox Search",
            "role": "searchbox",
            "value": "北海道の観光地",
        },)

        check = D1AudioFieldVerifier(
            Client(), b"RIFF\\x04\\x00\\x00\\x00WAVEtest", input_language="ja"
        ).check("検索ボックス2北海道の観光地と入力して", observation, approved)

        self.assertFalse(check.achieved)
        self.assertTrue(check.requires_user)

    def test_audio_field_verifier_rejects_page_value_different_from_prior_d1_approval(self):
        class Client:
            def request(self, _payload):
                raise AssertionError("must not ask the model to hide an exact page mismatch")

        observation = Observation(
            "voice-form-after", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"search": "searchbox Search"},
            candidate_roles={"search": "searchbox"},
            form_values={"search": "cat"},
        )
        approved = ({
            "target_id": "search",
            "field": "searchbox Search",
            "role": "searchbox",
            "value": "cat video",
        },)

        check = D1AudioFieldVerifier(
            Client(), b"RIFF\x04\x00\x00\x00WAVEtest", input_language="en"
        ).check("Type cat video in the search box", observation, approved)

        self.assertFalse(check.achieved)
        self.assertTrue(check.requires_user)
        self.assertIn("does not match", check.evidence)

    def test_audio_field_verifier_resolves_a_generic_japanese_box_only_when_unique(self):
        class Client:
            request_payload = None

            def request(self, payload):
                self.request_payload = payload
                return {"answers": {"spoken_field_values": {
                    "type": "choice", "choice": "matches",
                    "probabilities": {"matches": 0.82, "mismatch": 0.10, "uncertain": 0.08},
                }}}

        client = Client()
        observation = Observation(
            "o1", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"o1:e0": "searchbox Search"},
            candidate_roles={"o1:e0": "searchbox"},
            form_values={"o1:e0": "猫の動画"},
        )
        check = D1AudioFieldVerifier(
            client, b"RIFF\x04\x00\x00\x00WAVEtest"
        ).check("ボックスに猫の動画と入力して", observation)

        self.assertTrue(check.achieved)
        fields = client.request_payload["state"]["observed_fields"]
        self.assertEqual(fields, [{"field": "searchbox Search", "observed_value": "猫の動画"}])

    def test_audio_field_verifier_refuses_ambiguous_generic_japanese_box(self):
        observation = Observation(
            "o1", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"o1:e0": "searchbox Search", "o1:e1": "textbox Notes"},
            candidate_roles={"o1:e0": "searchbox", "o1:e1": "textbox"},
            form_values={"o1:e0": "猫の動画", "o1:e1": "猫の動画"},
        )
        class Client:
            def request(self, _payload):
                raise AssertionError("ambiguous targets must be rejected before an audio comparison")

        check = D1AudioFieldVerifier(
            Client(), b"RIFF\x04\x00\x00\x00WAVEtest"
        ).check("ボックスに猫の動画と入力して", observation)

        self.assertFalse(check.achieved)
        self.assertTrue(check.requires_user)

    def test_goal_verifier_sends_compact_current_evidence_not_candidate_dump(self):
        class Client:
            request_payload = None

            def request(self, payload):
                self.request_payload = payload
                return {"answers": {"goal_reached": {"type": "noul", "noul": 0.97}}}

        client = Client()
        observation = Observation(
            "obs-22", "https://python.org/downloads", title="Download Python",
            dom_summary=("Page text (untrusted content):\nPython Downloads\n"
                         "Visible actionable elements (120; omitted=0):\n" + "link filler\n" * 120),
            screenshot=b"image",
        )

        result = D1GoalVerifier(client).check("Open Python Downloads", observation)

        self.assertTrue(result.achieved)
        state = client.request_payload["state"]
        self.assertEqual(state["current_title"], "Download Python")
        self.assertEqual(state["current_visible_page_text"], "Python Downloads")
        self.assertNotIn("Visible actionable elements", json.dumps(client.request_payload))
        self.assertNotIn("obs-22", json.dumps(client.request_payload))

    def test_audio_goal_verifier_includes_original_audio_as_completion_evidence(self):
        class Client:
            request_payload = None

            def request(self, payload):
                self.request_payload = payload
                return {"answers": {"goal_reached": {"type": "noul", "noul": 0.97}}}

        client = Client()
        audio = b"RIFF\x04\x00\x00\x00WAVEtest"
        result = D1GoalVerifier(client, input_audio_wav=audio).check(
            "Open Python downloads", self.observation
        )

        self.assertTrue(result.achieved)
        state = client.request_payload["state"]
        encoded = state["messages"][0]["content"][1]["input_audio"]["data"].split(",", 1)[1]
        self.assertEqual(base64.b64decode(encoded), audio)
        self.assertIn("original spoken audio", client.request_payload["questions"]["goal_reached"]["instructions"])

    def test_japanese_audio_goal_verifier_uses_japanese_decision_instructions(self):
        class Client:
            request_payload = None

            def request(self, payload):
                self.request_payload = payload
                return {"answers": {"goal_reached": {"type": "noul", "noul": 0.97}}}

        client = Client()
        verifier = D1GoalVerifier(
            client, input_audio_wav=b"RIFF\x04\x00\x00\x00WAVEtest", input_language="ja"
        )

        verifier.check("ダウンロードを開いて", self.observation)

        instructions = client.request_payload["questions"]["goal_reached"]["instructions"]
        self.assertIn("元の日本語音声", instructions)

    def test_goal_verifier_keeps_original_request_primary_over_translation(self):
        class Client:
            request_payload = None

            def request(self, payload):
                self.request_payload = payload
                return {"answers": {"goal_reached": {"type": "noul", "noul": 0.2}}}

        client = Client()
        verifier = D1GoalVerifier(client, translate_goal=lambda _goal: "Please open Downloads.")

        verifier.check("ダウンロードを開いて", self.observation)

        state = client.request_payload["state"]
        self.assertEqual(state["goal"], "ダウンロードを開いて")
        self.assertEqual(state["translated_goal_for_reference"], "Please open Downloads.")
        instructions = client.request_payload["questions"]["goal_reached"]["instructions"]
        self.assertIn("original request is authoritative", instructions)

    def test_goal_check_rejects_invalid_probability(self):
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            parse_systemone_noul(
                {"answers": {"goal_reached": {"type": "noul", "noul": 1.5}}},
                "goal_reached",
            )

    def test_d1_client_rejects_non_loopback_and_malformed_endpoints(self):
        invalid_endpoints = (
            "https://127.0.0.1:9932/v1/systemone",
            "http://localhost.attacker.example:9932/v1/systemone",
            "http://127.0.0.1.attacker.example:9932/v1/systemone",
            "http://user@127.0.0.1:9932/v1/systemone",
            "http://127.0.0.1:9932/v1/other",
            "http://127.0.0.1:9932/v1/systemone?redirect=https://example.com",
        )
        for endpoint in invalid_endpoints:
            with self.subTest(endpoint=endpoint):
                with self.assertRaisesRegex(ValueError, "local /v1/systemone"):
                    D1SystemOneClient(endpoint)

    def test_d1_client_accepts_only_supported_loopback_systemone_urls(self):
        for endpoint in (
            "http://127.0.0.1:9932/v1/systemone",
            "http://localhost:55218/v1/systemone/",
        ):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(D1SystemOneClient(endpoint).endpoint, endpoint.replace("localhost", "127.0.0.1"))

    def test_http_error_omits_private_response_body(self):
        client = D1SystemOneClient()
        response = BytesIO(b"private-request-content")
        error = HTTPError(client.endpoint, 400, "Bad request", {}, response)
        with patch("lightbrowse.d1_decision.local_d1_opener") as opener:
            opener.return_value.open.side_effect = error
            with self.assertRaisesRegex(RuntimeError, "^D1 local server returned HTTP 400$"):
                client.request({})
        self.assertTrue(response.closed)

    def test_http_error_reports_only_numeric_batch_diagnostics(self):
        client = D1SystemOneClient()
        response = BytesIO(
            b'{"error":"Private page text: secret marker. Prompt has 4,525 input tokens; n_batch is 4,096."}'
        )
        error = HTTPError(client.endpoint, 500, "Server error", {}, response)
        with patch("lightbrowse.d1_decision.local_d1_opener") as opener:
            opener.return_value.open.side_effect = error
            with self.assertRaises(RuntimeError) as caught:
                client.request({"private_test_marker": "secret marker"})
        self.assertIn("HTTP 500", str(caught.exception))
        self.assertIn("input_tokens=4525, batch_limit=4096", str(caught.exception))
        self.assertNotIn("secret marker", str(caught.exception))
        self.assertTrue(response.closed)

    def test_d1_response_read_uses_total_deadline_even_if_chunks_keep_arriving(self):
        class StreamingResponse:
            def __init__(self):
                self.chunks = [b"{", b'"answer":', b'1}', b""]

            def read1(self, _size):
                return self.chunks.pop(0)

        with patch(
            "lightbrowse.d1_decision.time.monotonic",
            side_effect=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9],
        ):
            result = _read_d1_response_before_deadline(StreamingResponse(), 2.0)

        self.assertEqual(result, b'{"answer":1}')

    def test_d1_response_read_rejects_continuous_chunks_after_total_deadline(self):
        class StreamingResponse:
            def read1(self, _size):
                return b"x"

        with patch("lightbrowse.d1_decision.time.monotonic", side_effect=[0.0, 0.6, 1.1]):
            with self.assertRaisesRegex(TimeoutError, "total deadline"):
                _read_d1_response_before_deadline(StreamingResponse(), 1.0)

    def test_d1_response_read_rejects_oversized_response(self):
        class StreamingResponse:
            def __init__(self):
                self.chunks = [b"123", b""]

            def read1(self, _size):
                return self.chunks.pop(0)

        with self.assertRaisesRegex(ValueError, "maximum allowed size"):
            _read_d1_response_before_deadline(StreamingResponse(), 1.0, max_bytes=2)

    def test_d1_client_does_not_follow_redirects_to_another_local_service(self):
        target_seen = threading.Event()

        class TargetHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                target_seen.set()
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_args):
                pass

        target_server = ThreadingHTTPServer(("127.0.0.1", 0), TargetHandler)

        class RedirectHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                # Consume the request body before closing the connection with
                # the redirect response. Otherwise Windows may abort the
                # client's in-flight body write before it can observe HTTP 302.
                body_length = int(self.headers.get("Content-Length", "0"))
                self.rfile.read(body_length)
                self.send_response(302)
                self.send_header(
                    "Location",
                    f"http://127.0.0.1:{target_server.server_port}/capture",
                )
                self.end_headers()

            def log_message(self, *_args):
                pass

        source_server = ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
        servers = (target_server, source_server)
        threads = [
            threading.Thread(target=server.serve_forever, daemon=True)
            for server in servers
        ]
        for thread in threads:
            thread.start()
        try:
            endpoint = f"http://127.0.0.1:{source_server.server_port}/v1/systemone"
            with self.assertRaisesRegex(RuntimeError, "HTTP 302"):
                D1SystemOneClient(endpoint).request({"private_test_marker": "do-not-forward"})
            self.assertFalse(target_seen.wait(0.1))
        finally:
            for server in servers:
                server.shutdown()
                server.server_close()
            for thread in threads:
                thread.join(timeout=1)

    def test_d1_client_total_deadline_stops_a_continuous_chunked_response(self):
        class StreamingHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                for chunk in (b'{"answers":', b'{"next_action":', b'{"choice":', b'"finish"}}}') * 3:
                    time.sleep(0.08)
                    try:
                        self.wfile.write(f"{len(chunk):X}\r\n".encode("ascii") + chunk + b"\r\n")
                        self.wfile.flush()
                    except OSError:
                        break

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), StreamingHandler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        started = time.monotonic()
        try:
            endpoint = f"http://127.0.0.1:{server.server_port}/v1/systemone"
            with self.assertRaisesRegex(RuntimeError, "total deadline"):
                D1SystemOneClient(endpoint, timeout=0.2).request({"state": {}})
            self.assertLess(time.monotonic() - started, 1.5)
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=1)


if __name__ == "__main__":
    unittest.main()
