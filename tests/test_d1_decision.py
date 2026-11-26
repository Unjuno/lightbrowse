import base64
import json
import threading
import unittest
from io import BytesIO
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError

from lightbrowse.d1_decision import (
    build_systemone_request,
    D1GoalVerifier,
    D1SystemOneClient,
    parse_systemone_choice,
    parse_systemone_noul,
)
from lightbrowse.agent_loop import Action, AgentStep, Observation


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

    def test_recent_action_url_redacts_credentials_query_and_fragment(self):
        destination = Observation("after", "https://user:secret@[::1]:8443/docs?q=private#token")
        step = AgentStep(
            Action("click", self.observation.observation_id),
            self.observation,
            observation_after=destination,
        )
        request = build_systemone_request("Open docs", self.observation, self.options, (step,))
        self.assertEqual(request["state"]["recent_actions"][0]["url_after"], "https://[::1]:8443/docs")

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


if __name__ == "__main__":
    unittest.main()
