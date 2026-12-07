"""Loopback-only HTTP transport for the local D1 SystemOne server."""

from __future__ import annotations

import json
import re
import socket
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from .d1_protocol import D1Choice, parse_systemone_choice


class D1SystemOneClient:
    """Small local HTTP client; requests cannot be redirected off loopback."""

    def __init__(self, endpoint: str = "http://127.0.0.1:9932/v1/systemone", timeout: float = 120.0):
        try:
            parts = urlsplit(endpoint)
            port = parts.port
        except (TypeError, ValueError) as exc:
            raise ValueError("D1 endpoint must be a local /v1/systemone HTTP URL") from exc
        if (
            parts.scheme != "http"
            or parts.hostname not in {"127.0.0.1", "localhost"}
            or port is None
            or parts.path not in {"/v1/systemone", "/v1/systemone/"}
            or parts.username is not None
            or parts.password is not None
            or parts.query
            or parts.fragment
        ):
            raise ValueError("D1 endpoint must be a local /v1/systemone HTTP URL")
        self.endpoint = f"http://127.0.0.1:{port}{parts.path}"
        self.timeout = timeout

    def decide(self, request: Mapping[str, Any], offered_options: Mapping[str, str]) -> D1Choice:
        payload = self.request(request)
        return parse_systemone_choice(payload, offered_options)

    def request(self, request: Mapping[str, Any]) -> Mapping[str, Any]:
        body = json.dumps(request, ensure_ascii=False).encode("utf-8")
        http_request = urllib.request.Request(
            self.endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            opener = local_d1_opener()
            with opener.open(http_request, timeout=self.timeout) as response:
                payload = json.loads(_read_d1_response_before_deadline(response, self.timeout))
        except urllib.error.HTTPError as exc:
            response_body = exc.read(4096)
            exc.close()
            diagnostics = _safe_d1_server_diagnostics(response_body)
            suffix = f" ({diagnostics})" if diagnostics else ""
            raise RuntimeError(f"D1 local server returned HTTP {exc.code}{suffix}") from None
        except urllib.error.URLError as exc:
            raise RuntimeError(f"D1 local server is unavailable: {exc.reason}") from exc
        except TimeoutError:
            raise RuntimeError(
                f"D1 local server response exceeded the {self.timeout:g}-second total deadline"
            ) from None
        if not isinstance(payload, Mapping):
            raise ValueError("D1 server response must be a JSON object")
        return payload


def _read_d1_response_before_deadline(response, timeout: float, max_bytes: int = 2_000_000) -> bytes:
    """Read streamed local responses against one wall-clock limit, not an idle timeout."""
    deadline = time.monotonic() + timeout
    chunks = []
    total = 0
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("local D1 response exceeded its total deadline")
        socket_object = getattr(getattr(getattr(response, "fp", None), "raw", None), "_sock", None)
        previous_socket_timeout = None
        if socket_object is not None:
            try:
                previous_socket_timeout = socket_object.gettimeout()
                socket_object.settimeout(remaining)
            except OSError:
                socket_object = None
        try:
            reader = getattr(response, "read1", None)
            chunk = reader(65536) if callable(reader) else response.read(65536)
        except socket.timeout as exc:
            raise TimeoutError("local D1 response read exceeded its total deadline") from exc
        finally:
            if socket_object is not None and previous_socket_timeout is not None:
                try:
                    socket_object.settimeout(previous_socket_timeout)
                except OSError:
                    pass
        if time.monotonic() > deadline:
            raise TimeoutError("local D1 response exceeded its total deadline")
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise ValueError("local D1 response exceeded the maximum allowed size")
        chunks.append(chunk)
    return b"".join(chunks)


def _safe_d1_server_diagnostics(response_body: bytes) -> str | None:
    """Extract only numeric token/batch counts from an untrusted local error body."""
    message = response_body.decode("utf-8", errors="replace")[:4096]
    if "token" not in message.casefold() or not any(
        marker in message.casefold() for marker in ("batch", "n_batch")
    ):
        return None
    token_match = re.search(r"\b(\d[\d,]*)\s+(?:input\s+)?tokens?\b", message, re.IGNORECASE)
    batch_match = re.search(r"\b(?:batch(?:\s+(?:size|limit))?|n_batch)\D{0,24}(\d[\d,]*)\b", message, re.IGNORECASE)
    if not token_match or not batch_match:
        return None
    input_tokens = int(token_match.group(1).replace(",", ""))
    batch_limit = int(batch_match.group(1).replace(",", ""))
    if input_tokens <= 0 or batch_limit <= 0:
        return None
    return f"input_tokens={input_tokens}, batch_limit={batch_limit}"


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Keep local inference requests from forwarding private page data elsewhere."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def local_d1_opener() -> urllib.request.OpenerDirector:
    """Connect directly to validated loopback endpoints without following redirects."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())
