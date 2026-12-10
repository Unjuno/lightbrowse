from lightbrowse.d1_protocol import D1Choice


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
