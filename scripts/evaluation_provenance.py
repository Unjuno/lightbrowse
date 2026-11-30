"""Collect bounded local provenance for repeatable evaluation result files."""

from __future__ import annotations

import json
import platform
import subprocess
import urllib.error
import urllib.request
from pathlib import Path, PureWindowsPath
from urllib.parse import urlsplit


def source_provenance(repository_root: Path) -> dict[str, str | bool | None]:
    """Return the current Git revision and whether the source tree has changes."""
    try:
        revision = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=repository_root,
            capture_output=True, text=True, timeout=3, check=True,
        ).stdout.strip()
        status = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=normal"],
            cwd=repository_root, capture_output=True, text=True, timeout=3, check=True,
        ).stdout
        source_changes = [
            line for line in status.splitlines()
            if not (line.startswith("?? ") and line[3:].replace("\\", "/").startswith("artifacts/"))
        ]
    except (OSError, subprocess.SubprocessError):
        revision = None
        status = None
    return {"source_revision": revision, "source_dirty": bool(source_changes) if status is not None else None}


def local_model_provenance(endpoint: str, opener=None) -> dict[str, object] | None:
    """Read only the model name and numeric dimensions from a loopback llama.cpp server."""
    parts = urlsplit(endpoint)
    if parts.scheme != "http" or parts.hostname not in {"127.0.0.1", "localhost", "::1"} or not parts.port:
        return None
    host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
    base = f"http://{host}:{parts.port}"
    if opener is None:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(base + "/v1/models", headers={"Accept": "application/json"})
    try:
        with opener.open(request, timeout=3) as response:
            payload = json.loads(response.read())
    except (OSError, ValueError, urllib.error.URLError):
        return None
    models = payload.get("data") or payload.get("models")
    if not isinstance(models, list) or not models or not isinstance(models[0], dict):
        return None
    model = models[0]
    model_id = model.get("id") or model.get("name") or model.get("model")
    result: dict[str, object] = {}
    if isinstance(model_id, str) and model_id:
        # Keep host-local paths out of portable benchmark artifacts.
        result["model_name"] = PureWindowsPath(model_id.replace("/", "\\")).name
    metadata = model.get("meta")
    if isinstance(metadata, dict):
        for key in ("n_ctx", "n_params", "size", "ftype"):
            value = metadata.get(key)
            if isinstance(value, (int, float, str)) and not isinstance(value, bool):
                result[key] = value
    return result or None


def environment_provenance() -> dict[str, str]:
    return {
        "python_version": platform.python_version(),
        "platform": f"{platform.system()} {platform.release()} {platform.machine()}",
    }
