import unittest

from lightbrowse.d1_protocol import parse_systemone_choice, parse_systemone_noul



class D1ProtocolTests(unittest.TestCase):

    def setUp(self):
        self.options = {
            "open-1": "Click visible link 'Downloads' (opens /downloads).",
            "open-2": "Click visible link 'Community' (opens /community).",
            "ask_user": "Ask the user to clarify which destination they want.",
        }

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

    def test_goal_check_reads_yes_probability_from_separate_noul_question(self):
        response = {
            "answers": {"goal_reached": {"type": "noul", "noul": 0.97}},
            "usage": {"input_tokens": 77, "output_tokens": 0},
        }

        self.assertEqual(parse_systemone_noul(response, "goal_reached"), 0.97)

    def test_goal_check_rejects_invalid_probability(self):
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            parse_systemone_noul(
                {"answers": {"goal_reached": {"type": "noul", "noul": 1.5}}},
                "goal_reached",
            )
