"""Helpers for preserving the exact D1 response used for an evaluated action."""


def response_and_calls(action_trace):
    """Return the selected D1 response and all associated calls from an action trace."""
    calls = action_trace.get("calls", [])
    response = action_trace.get("action")
    if response is None:
        response = action_trace.get("route")
    if not calls and isinstance(action_trace.get("intent_approval"), dict):
        intent_call = action_trace["intent_approval"]
        calls = [intent_call]
        response = intent_call.get("response")
    return response, calls
