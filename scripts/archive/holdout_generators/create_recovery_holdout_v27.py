"""Freeze disjoint wrong-page recovery cases v27 before D1 execution."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def revise(value):
    if isinstance(value, str):
        return (value.replace("v26", "v27").replace("V26", "V27")
                .replace("26-", "27-").replace("version 26", "version 27"))
    if isinstance(value, list):
        return [revise(item) for item in value]
    if isinstance(value, dict):
        return {key: revise(item) for key, item in value.items()}
    return value


def freeze(source: Path, output: Path) -> str:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite frozen manifest: {output}")
    manifest = revise(json.loads(source.read_text(encoding="utf-8-sig")))
    cases = manifest.get("cases", [])
    if len(cases) != 30 or len({case.get("id") for case in cases}) != 30:
        raise AssertionError("recovery v27 must contain 30 uniquely identified cases")
    manifest.update(
        version=27,
        created="2026-12-05",
        split="fresh-held-out",
        policy=(
            "Fresh wrong-page recovery holdout v27 frozen before D1 execution on the exact committed candidate. "
            "Thirty unique fixture tasks inject a wrong-link navigation and independently verify the intended page title and detail. "
            "Acceptance requires at least 24/30 recovered, with zero invalid injected faults, same-observation repeats, "
            "invalid traces, or false completions. No external data is changed."
        ),
    )
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(f"Froze 30 cases; SHA-256 {freeze(args.source, args.output)}")


if __name__ == "__main__":
    main()
