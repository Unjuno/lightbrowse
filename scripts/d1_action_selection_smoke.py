"""Check that local D1 selects an action from competing browser choices.

This diagnostic sends a controlled paused-player observation to the local D1
server. It does not open a browser, microphone, or public website, and reports
only offered choice IDs and the selected action.
"""

from __future__ import annotations

import json

from lightbrowse.agent_loop import Observation
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1Planner, D1SystemOneClient


def main() -> int:
    goal = "Pause the video."
    observation = Observation(
        observation_id="d1-action-selection-smoke",
        url="https://fixture.lightbrowse.test/watch",
        title="Local preview video",
        candidates=("video-0",),
        candidate_roles={"video-0": "video"},
        candidate_descriptions={"video-0": "video Local preview video"},
        candidate_media_state={
            "video-0": {"paused": True, "currentTime": 0, "duration": 30}
        },
    )
    offered = offer_browser_actions(observation, goal)
    action = D1Planner(
        D1SystemOneClient(), lambda _observation: offered
    ).decide(goal, observation, ())
    trace = json.loads(action.raw_response)
    choices = [
        {
            "phase": call["phase"],
            "offered_ids": call["offered_ids"],
            "selected_id": call["selected_id"],
        }
        for call in trace.get("calls", [])
    ]
    print(json.dumps({
        "selected_action_type": action.action_type,
        "selected_command": action.parameters.get("command"),
        "d1_choices": choices,
    }, ensure_ascii=False))
    return 0 if action.action_type == "media" and action.parameters.get("command") == "pause" else 1


if __name__ == "__main__":
    raise SystemExit(main())
