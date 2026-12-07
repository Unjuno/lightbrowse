"""Typed response values and validators for Liquid AI D1's SystemOne API."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class D1Choice:
    choice_id: str
    confidence: float | None
    output_tokens: int | None
    raw_response: Mapping[str, Any]


def parse_systemone_choice(
    response: Mapping[str, Any], offered_options: Mapping[str, str], question_id: str = "next_action"
) -> D1Choice:
    """Validate and return D1's choice without guessing or substituting a fallback."""
    try:
        answer = response["answers"][question_id]
        if answer.get("type") != "choice":
            raise ValueError("D1 response is not a typed choice")
        choice = answer["choice"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"D1 response is missing answers.{question_id}.choice") from exc
    if not isinstance(choice, str) or choice not in offered_options:
        raise ValueError(f"D1 returned a choice that was not an offered choice: {choice!r}")

    confidence = answer.get("confidence")
    if confidence is not None:
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise ValueError("D1 confidence must be numeric")
        confidence = float(confidence)
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("D1 confidence must be between 0 and 1")
    usage = response.get("usage", {})
    output_tokens = usage.get("output_tokens") if isinstance(usage, Mapping) else None
    if output_tokens is not None and (isinstance(output_tokens, bool) or not isinstance(output_tokens, int)):
        raise ValueError("D1 output_tokens must be an integer")
    return D1Choice(choice, confidence, output_tokens, dict(response))


def parse_systemone_noul(response: Mapping[str, Any], question_id: str) -> float:
    try:
        answer = response["answers"][question_id]
        if answer.get("type") != "noul":
            raise ValueError("D1 response is not a typed yes/no answer")
        probability = answer["noul"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"D1 response is missing answers.{question_id}.noul") from exc
    if isinstance(probability, bool) or not isinstance(probability, (int, float)):
        raise ValueError("D1 yes probability must be numeric")
    probability = float(probability)
    if not 0.0 <= probability <= 1.0:
        raise ValueError("D1 yes probability must be between 0 and 1")
    return probability
