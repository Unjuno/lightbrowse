"""Tamper-evident Ed25519 envelopes for one D1 evaluation run."""

from __future__ import annotations

import base64
import json
from typing import Any, Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


class EvaluationAttestor:
    """Create a per-run keypair; the private key exists only in the evaluator process."""

    def __init__(self) -> None:
        self._private_key = Ed25519PrivateKey.generate()
        self.public_key = base64.b64encode(
            self._private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).decode("ascii")

    def sign(self, payload: Mapping[str, Any]) -> str:
        return base64.b64encode(self._private_key.sign(canonical_json(payload))).decode("ascii")


def verify_signature(payload: Mapping[str, Any], signature: str, public_key: str) -> bool:
    try:
        key_bytes = base64.b64decode(public_key, validate=True)
        signature_bytes = base64.b64decode(signature, validate=True)
        if len(key_bytes) != 32 or len(signature_bytes) != 64:
            return False
        Ed25519PublicKey.from_public_bytes(key_bytes).verify(signature_bytes, canonical_json(payload))
    except (InvalidSignature, ValueError, TypeError):
        return False
    return True
