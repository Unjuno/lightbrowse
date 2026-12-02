import unittest

from scripts.model_trace import response_and_calls


class ModelTraceTests(unittest.TestCase):
    def test_preserves_route_response_for_clarification_action(self):
        route_response = {"model": "d1", "answers": {"next_action": {"choice": "ask_user"}}}
        route_call = {"type": "operation-group", "response": route_response}

        response, calls = response_and_calls({"route": route_response, "calls": [route_call]})

        self.assertEqual(response, route_response)
        self.assertEqual(calls, [route_call])

    def test_prefers_exact_action_response_when_present(self):
        action_response = {"answers": {"next_action": {"choice": "click:e1"}}}
        route_response = {"answers": {"next_action": {"choice": "page_links"}}}

        response, _calls = response_and_calls({"action": action_response, "route": route_response, "calls": []})

        self.assertEqual(response, action_response)

    def test_preserves_intent_approval_only_trace(self):
        intent_response = {"answers": {"browser_request": {"type": "noul", "noul": 0.2}}}
        intent_call = {"response": intent_response}

        response, calls = response_and_calls({"intent_approval": intent_call})

        self.assertEqual(response, intent_response)
        self.assertEqual(calls, [intent_call])


if __name__ == "__main__":
    unittest.main()
