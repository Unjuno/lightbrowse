"""Compare flat D1 selection on a single synthetic form observation."""

from pathlib import Path
import argparse

from lightbrowse.agent_loop import Observation
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1SystemOneClient, build_systemone_request

parser = argparse.ArgumentParser()
parser.add_argument("--no-image", action="store_true")
parser.add_argument("--quoted-only", action="store_true", help="Exclude typing the whole request as data")
parser.add_argument("--goal", default='On this page, put "solar eclipse" in the Search query field and stop without submitting the form.')
parser.add_argument("--endpoint", default="http://127.0.0.1:9932/v1/systemone")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
observation = Observation(
    "bench-form",
    "https://fixture.lightbrowse.test/",
    title="Input fixture",
    candidates=("bench-form:e0",),
    candidate_descriptions={"bench-form:e0": "searchbox Search query"},
    candidate_roles={"bench-form:e0": "searchbox"},
    dom_summary=(
        "Page text: Input fixture\nVisible actionable elements (1): "
        "e0 searchbox Search query rect=10,10,300,30"
    ),
    screenshot=None if args.no_image else (root / ".models" / "d1_form_action_search_input.png").read_bytes(),
    viewport_size=(1000, 700),
)
goal = args.goal
offered = offer_browser_actions(observation, goal)
if args.quoted_only:
    offered = {key: value for key, value in offered.items() if not key.endswith(":request")}
choices = {key: value[0] for key, value in offered.items()}
request = build_systemone_request(
    goal,
    observation,
    choices,
    instructions=(
        "Choose the single browser action that best advances the stated goal. "
        "Choose ask-user for greetings, statements, comments, unclear speech, or a request unrelated to all visible page targets. "
        "Do not invent an online search when the user did not ask to search the web. "
        "The app will execute exactly your selected option."
    ) if args.goal != 'On this page, put "solar eclipse" in the Search query field and stop without submitting the form.' else (
        "Choose the single browser action that best advances the stated goal. "
        "This goal is a local form edit: put the quoted words in the visible Search query field and stop without submitting. "
        "Do not start a new web search because the goal is to edit a page field. "
        "Choose ask-user only if the goal cannot be done from the current observation. "
        "The app will execute exactly your selected option."
    ),
)
result = D1SystemOneClient(args.endpoint).decide(request, choices)
answer = result.raw_response.get("answers", {}).get("next_action", {})
print({
    "choice": result.choice_id,
    "confidence": result.confidence,
    "probabilities": answer.get("probabilities"),
    "description": choices[result.choice_id],
})
