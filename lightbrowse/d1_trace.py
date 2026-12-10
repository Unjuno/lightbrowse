"""Record auditable, sanitized D1 action-choice calls for one planner decision."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Mapping

from .d1_protocol import D1Choice
from .d1_requests import _attach_input_audio, _redact_model_paths


class D1DecisionTrace:
    """Own the one-shot audio attachment and provenance rows for D1 choices."""

    def __init__(
        self,
        client,
        *,
        observation_id: str,
        step: int,
        calls: list[dict[str, Any]],
        input_audio_wav: bytes | None = None,
    ) -> None:
        self._client = client
        self._observation_id = observation_id
        self._step = step
        self._calls = calls
        self._input_audio_wav = input_audio_wav

    def decide(
        self, request: Mapping[str, Any], options: Mapping[str, str], phase: str
    ) -> D1Choice:
        """Call the typed-choice client and append a privacy-filtered trace row."""
        started = time.perf_counter()
        if self._input_audio_wav is not None:
            request = _attach_input_audio(request, self._input_audio_wav)
            self._input_audio_wav = None
        try:
            choice = self._client.decide(request, options)
        except RuntimeError as exc:
            raise RuntimeError(f"D1 {phase} inference failed: {exc}") from None

        answer = choice.raw_response.get("answers", {})
        answer = answer.get("next_action", {}) if isinstance(answer, Mapping) else {}
        probabilities = answer.get("probabilities", {}) if isinstance(answer, Mapping) else {}
        persisted_response = _redact_model_paths(choice.raw_response)
        self._calls.append({
            "step": self._step,
            "observation_id": self._observation_id,
            "phase": phase,
            "endpoint": getattr(self._client, "endpoint", None),
            "offered_ids": list(options),
            "selected_id": choice.choice_id,
            "response": persisted_response,
            "request_sha256": self._sha256(request),
            "response_sha256": self._sha256(persisted_response),
            "confidence": choice.confidence,
            "output_tokens": choice.output_tokens,
            "probabilities": {
                key: value for key, value in probabilities.items()
                if key in options and type(value) in (int, float) and 0 <= value <= 1
            } if isinstance(probabilities, Mapping) else {},
            "seconds": round(time.perf_counter() - started, 6),
        })
        return choice

    @staticmethod
    def _sha256(value: Mapping[str, Any]) -> str:
        canonical = json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()
