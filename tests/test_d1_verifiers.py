import base64
import json
import unittest

from lightbrowse.agent_loop import Observation
from lightbrowse.d1_verifiers import D1AudioFieldVerifier, D1GoalVerifier



class D1VerifierTests(unittest.TestCase):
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
        self.assertIn("日本語音声", request["state"]["task"])

    def test_audio_field_verifier_confirms_observed_value_against_prior_d1_audio_approval(self):
        class Client:
            def request(self, _payload):
                raise AssertionError("a second audio inference is redundant after D1 preflight approval")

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

        check = D1AudioFieldVerifier(
            Client(), b"RIFF\x04\x00\x00\x00WAVEtest", input_language="en"
        ).check("Type cat video in the search box", observation, approved)

        self.assertTrue(check.achieved)
        self.assertIn("D1-approved", check.evidence)

    def test_audio_field_verifier_uses_d1_approved_alternative_to_mistranscribed_value(self):
        class Client:
            def request(self, _payload):
                raise AssertionError("prior audio approval should be sufficient")

        observation = Observation(
            "voice-form-after", "https://fixture.lightbrowse.test/",
            candidate_descriptions={"search": "searchbox Search"},
            candidate_roles={"search": "searchbox"},
            form_values={"search": "cat videos"},
        )
        approved = ({
            "target_id": "search",
            "field": "searchbox Search",
            "role": "searchbox",
            "value": "cat videos",
        },)

        check = D1AudioFieldVerifier(
            Client(), b"RIFF\x04\x00\x00\x00WAVEtest", input_language="en"
        ).check("Type cat video in the search box", observation, approved)

        self.assertTrue(check.achieved)
        self.assertIn("D1-approved", check.evidence)

    def test_audio_field_verifier_checks_d1_approved_live_field_when_asr_goal_is_unparseable(self):
        class Client:
            def request(self, _payload):
                raise AssertionError("the spoken value was already approved before typing")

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

        check = D1AudioFieldVerifier(
            Client(), b"RIFF\\x04\\x00\\x00\\x00WAVEtest", input_language="ja"
        ).check("検索ボックス2北海道の観光地と入力して", observation, approved)

        self.assertTrue(check.achieved)
        self.assertIn("D1-approved", check.evidence)

    def test_audio_field_verifier_rejects_unparseable_goal_when_live_value_differs_from_audio_approval(self):
        class Client:
            def request(self, _payload):
                raise AssertionError("a page mismatch must fail without another model call")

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
