import base64
import unittest

from lightbrowse.d1_protocol import D1Choice
from lightbrowse.d1_trace import D1DecisionTrace


class _FakeChoiceClient:
    endpoint = "http://127.0.0.1:9932/v1/systemone"

    def __init__(self, choice_id="open", error=None):
        self.choice_id = choice_id
        self.error = error
        self.requests = []

    def decide(self, request, options):
        self.requests.append((request, options))
        if self.error is not None:
            raise self.error
        return D1Choice(
            self.choice_id,
            0.9,
            3,
            {
                "answers": {
                    "next_action": {
                        "type": "choice",
                        "choice": self.choice_id,
                        "probabilities": {self.choice_id: 0.9, "not-offered": 0.99},
                    }
                }
            },
        )


class D1TraceTests(unittest.TestCase):
    def test_original_audio_is_attached_only_to_the_first_action_choice(self):
        audio = b"RIFF0000WAVE"
        client = _FakeChoiceClient()
        calls = [{"type": "intent"}]
        trace = D1DecisionTrace(
            client,
            observation_id="observation-4",
            step=3,
            calls=calls,
            input_audio_wav=audio,
        )
        request = {"state": {"page": "current"}}
        options = {"open": "Open the offered page"}

        first = trace.decide(request, options, "operation-group")
        second = trace.decide(request, options, "exact-action")

        self.assertEqual(first.choice_id, "open")
        self.assertEqual(second.choice_id, "open")
        first_messages = client.requests[0][0]["state"]["messages"]
        encoded_audio = first_messages[0]["content"][1]["input_audio"]["data"]
        self.assertEqual(encoded_audio, "data:audio/wav;base64," + base64.b64encode(audio).decode("ascii"))
        self.assertNotIn("messages", client.requests[1][0]["state"])
        self.assertEqual([row.get("phase") for row in calls[1:]], ["operation-group", "exact-action"])
        self.assertTrue(all(row["observation_id"] == "observation-4" for row in calls[1:]))
        self.assertEqual(calls[1]["step"], 3)
        self.assertEqual(calls[1]["probabilities"], {"open": 0.9})
        self.assertEqual(len(calls[1]["request_sha256"]), 64)
        self.assertNotIn(audio, repr(calls).encode())

    def test_inference_error_retains_phase_and_client_diagnostic(self):
        client = _FakeChoiceClient(error=RuntimeError("private response body"))
        trace = D1DecisionTrace(
            client,
            observation_id="observation-1",
            step=0,
            calls=[],
        )

        with self.assertRaisesRegex(RuntimeError, "D1 route inference failed") as caught:
            trace.decide({"state": {}}, {"open": "Open"}, "route")
        self.assertEqual(str(caught.exception), "D1 route inference failed: private response body")
        self.assertEqual(len(client.requests), 1)


if __name__ == "__main__":
    unittest.main()
