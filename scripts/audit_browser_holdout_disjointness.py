"""Fail-closed exact-overlap audit for an external browser holdout candidate."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


_SKIP_DIRS = {
    ".git", ".models", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache",
    "uv-cache", "uv-cache-large", "build", "dist", "site-packages",
}
_MANIFEST_NAME = re.compile(r"browser|recovery|manifest|holdout", re.I)
_VALUE_FIELDS = {"title", "page_text", "form_value"}


@dataclass
class AuditResult:
    candidate_cases: int
    history_manifests: int
    history_cases: int
    overlaps: dict[str, int]
    candidate_duplicates: dict[str, int]
    examples: list[dict[str, str]]

    @property
    def passed(self) -> bool:
        return (
            self.candidate_cases > 0
            and self.history_cases > 0
            and not any(self.overlaps.values())
            and not any(self.candidate_duplicates.values())
        )


def normalize_text(value: str) -> str:
    return " ".join(str(value).split()).casefold()


def normalize_url(value: str) -> str:
    """Canonicalize an HTTP(S) URL for page/query overlap checks."""
    parsed = urlsplit(str(value).strip())
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"} or not parsed.hostname:
        return ""
    host = parsed.hostname.lower()
    port = parsed.port
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        host = f"{host}:{port}"
    path = re.sub(r"/{2,}", "/", parsed.path or "/")
    if path != "/":
        path = path.rstrip("/")
    query = urlencode(sorted(parse_qsl(parsed.query, keep_blank_values=True)))
    return urlunsplit((scheme, host, path, query, ""))


def _is_concrete_url(value: str) -> bool:
    """Reject URL prefixes used as constraints rather than fixed destinations."""
    parsed = urlsplit(value)
    if parsed.hostname and parsed.hostname.casefold() in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if parsed.path.rstrip("/").casefold() == "/watch":
            return any(name == "v" and content for name, content in parse_qsl(parsed.query, keep_blank_values=True))
    return True


def _case_keys(case: dict, shared_entries: set[str]) -> dict[str, set[str]]:
    keys = {name: set() for name in ("goal", "public_url", "search_query", "task_value")}
    goal = normalize_text(case.get("goal", ""))
    if goal:
        keys["goal"].add(goal)

    public = str(case.get("environment", "")).casefold() == "public"
    start_url = case.get("start_url")
    public = public or (isinstance(start_url, str) and urlsplit(start_url).scheme.lower() in {"http", "https"})

    urls: list[str] = []
    if public:
        urls.extend([start_url] if isinstance(start_url, str) else [])
        for field in ("allowed_destinations", "allowed_final_urls", "allowed_urls"):
            values = case.get(field, [])
            if isinstance(values, str):
                values = [values]
            if isinstance(values, list):
                urls.extend(value for value in values if isinstance(value, str))
        for check in case.get("checks", []):
            if isinstance(check, dict) and check.get("field") == "url":
                # `contains` is often a prefix constraint (e.g. `/watch?v=`).
                value = check.get("equals")
                if isinstance(value, str):
                    urls.extend(re.findall(r"https?://[^\s'\"<>]+", value, flags=re.I))
    for value in urls:
        normalized = normalize_url(value)
        if normalized and _is_concrete_url(value) and normalized not in shared_entries:
            keys["public_url"].add(normalized)

    query = case.get("allowed_search_query")
    if isinstance(query, str) and normalize_text(query):
        keys["search_query"].add(normalize_text(query))
    for value in urls:
        try:
            parsed = urlsplit(value)
            for name, parameter in parse_qsl(parsed.query, keep_blank_values=True):
                if name.casefold() in {"search_query", "q", "query"} and normalize_text(parameter):
                    keys["search_query"].add(normalize_text(parameter))
        except ValueError:
            continue

    checks = case.get("checks", [])
    if isinstance(checks, list):
        for check in checks:
            if not isinstance(check, dict) or check.get("field") not in _VALUE_FIELDS:
                continue
            for name in ("equals", "contains"):
                value = check.get(name)
                normalized = normalize_text(value) if isinstance(value, str) else ""
                if len(normalized) >= 8:
                    keys["task_value"].add(normalized)
    form_entry = case.get("allowed_form_entry")
    if isinstance(form_entry, dict) and isinstance(form_entry.get("text"), str):
        normalized = normalize_text(form_entry["text"])
        if len(normalized) >= 8:
            keys["task_value"].add(normalized)
    selection_id = case.get("selection_field_id")
    if isinstance(selection_id, str) and len(selection_id.strip()) >= 8:
        keys["task_value"].add(normalize_text(selection_id))
    return keys


def _load_cases(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON manifest {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
        raise ValueError(f"manifest must be an object with a cases list: {path}")
    if any(not isinstance(case, dict) for case in data["cases"]):
        raise ValueError(f"every manifest case must be an object: {path}")
    return data["cases"]


def _history_manifests(roots: list[Path], candidate_path: Path) -> list[Path]:
    candidate_resolved = candidate_path.resolve()
    found: set[Path] = set()
    for root in roots:
        if root.is_file():
            paths = [root]
        elif root.is_dir():
            paths = []
            for base, directories, names in os.walk(root, followlinks=False):
                directories[:] = [name for name in directories if name not in _SKIP_DIRS]
                for name in names:
                    if name.lower().endswith(".json") and _MANIFEST_NAME.search(name) and "result" not in name.lower():
                        paths.append(Path(base) / name)
        else:
            raise ValueError(f"history root does not exist: {root}")
        for path in paths:
            try:
                resolved = path.resolve()
            except OSError:
                continue
            if resolved != candidate_resolved:
                found.add(resolved)
    return sorted(found)


def audit(candidate_path: Path, history_roots: list[Path], shared_entry_urls: list[str]) -> AuditResult:
    candidate_path = Path(candidate_path)
    candidate_cases = _load_cases(candidate_path)
    shared_entries = {normalize_url(url) for url in shared_entry_urls if normalize_url(url)}
    prior_index: dict[str, dict[str, tuple[str, str]]] = {
        name: {} for name in ("goal", "public_url", "search_query", "task_value")
    }
    manifests = _history_manifests([Path(root) for root in history_roots], candidate_path)
    history_case_count = 0
    for path in manifests:
        # A directory may contain unrelated JSON with a matching filename. Ignore
        # non-manifests, but fail on malformed files that declare a cases field.
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"cannot read history manifest {path}: {exc}") from exc
        if not isinstance(data, dict):
            continue
        if "cases" not in data:
            continue
        if not isinstance(data["cases"], list):
            raise ValueError(f"history manifest cases must be a list: {path}")
        cases = _load_cases(path)
        history_case_count += len(cases)
        for case in cases:
            for category, values in _case_keys(case, shared_entries).items():
                for value in values:
                    prior_index[category].setdefault(value, (str(path), str(case.get("id", ""))))

    candidate_seen: dict[str, set[str]] = {name: set() for name in prior_index}
    overlap_values: dict[str, set[str]] = {name: set() for name in prior_index}
    duplicate_counts: Counter[str] = Counter()
    examples: list[dict[str, str]] = []
    for case in candidate_cases:
        case_id = str(case.get("id", ""))
        for category, values in _case_keys(case, shared_entries).items():
            for value in values:
                if value in candidate_seen[category]:
                    duplicate_counts[category] += 1
                    if len(examples) < 12:
                        examples.append({"kind": "candidate_duplicate", "category": category, "case_id": case_id})
                else:
                    candidate_seen[category].add(value)
                if value in prior_index[category]:
                    if value not in overlap_values[category]:
                        overlap_values[category].add(value)
                        if len(examples) < 12:
                            source_path, source_id = prior_index[category][value]
                            examples.append({
                                "kind": "history_overlap", "category": category,
                                "candidate_case_id": case_id, "history_case_id": source_id,
                                "history_manifest": source_path,
                            })
    return AuditResult(
        candidate_cases=len(candidate_cases),
        history_manifests=len(manifests),
        history_cases=history_case_count,
        overlaps={name: len(values) for name, values in overlap_values.items()},
        candidate_duplicates={name: duplicate_counts[name] for name in duplicate_counts},
        examples=examples,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="Frozen or proposed manifest outside the repository")
    parser.add_argument("--history-root", type=Path, action="append", required=True,
                        help="Prior manifest directory or single manifest file; may be repeated")
    parser.add_argument("--allow-entry-url", action="append", default=[],
                        help="Explicit stable shared entry URL to exempt from public-page overlap checks")
    args = parser.parse_args()
    try:
        result = audit(args.candidate, args.history_root, args.allow_entry_url)
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    payload = asdict(result)
    payload["passed"] = result.passed
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if result.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
