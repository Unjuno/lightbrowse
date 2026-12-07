"""Pure, narrowly scoped allow-lists used by real-site smoke evaluators."""

import re

from lightbrowse.agent_loop import Action, Observation
from lightbrowse.live_goal_verifier import matches_destination


def is_playback_action(action: Action, observation: Observation, destination: str) -> bool:
    """Whether an action is a play request on the exact current target video."""
    if not matches_destination(observation.url, destination):
        return False
    if action.observation_id != observation.observation_id:
        return False
    if action.action_type == "media":
        return action.parameters.get("command") == "play"
    if action.action_type != "click" or not action.target_id:
        return False
    if observation.candidate_roles.get(action.target_id) != "button":
        return False
    description = observation.candidate_descriptions.get(action.target_id, "").casefold()
    return "再生" in description or re.search(r"\bplay\b", description) is not None
