"""Compatibility facade for goal-language helpers and live state verification.

New code should import parsers from :mod:`goal_language` and the verifier from
:mod:`goal_state_verifier`; this module preserves the original public imports.
"""

from __future__ import annotations

from . import goal_language as _goal_language
from .goal_language import *  # noqa: F401,F403 - preserve the historical helper API
from .goal_state_verifier import LiveGoalVerifier


def __getattr__(name: str):
    """Resolve legacy private helper imports through the compatibility facade."""
    try:
        return getattr(_goal_language, name)
    except AttributeError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None
