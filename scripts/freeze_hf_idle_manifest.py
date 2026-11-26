"""Download and freeze a disjoint Common Voice Japanese idle-speech evaluation set."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request


DATASET = "FluidInference/cv-corpus-25.0-ja"
REVISION = "365b7654cd582e20e8000921ef7b0e32caa1906a"
CONFIG = "default"
SPLIT = "test"
DEFAULT_OFFSET = 401
DEFAULT_COUNT = 100


def _get_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "Lightbrowse-evaluation/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def _previous_audio_hashes(root: Path) -> set[str]:
    hashes: set[str] = set()
    for directory in root.glob(".models/hf-cv25-ja-*"):
        if not directory.is_dir():
            continue
        for audio in directory.glob("*.mp3"):
            hashes.add(hashlib.sha256(audio.read_bytes()).hexdigest())
    return hashes


def _rows(offset: int, length: int) -> list[dict]:
    query = urllib.parse.urlencode({
        "dataset": DATASET,
        "config": CONFIG,
        "split": SPLIT,
        "offset": offset,
        "length": length,
        "revision": REVISION,
    })
    return _get_json(f"https://datasets-server.huggingface.co/rows?{query}")["rows"]


def _download(source_file: str) -> bytes:
    path = urllib.parse.quote(source_file, safe="/")
    url = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/{path}?download=true"
    request = urllib.request.Request(url, headers={"User-Agent": "Lightbrowse-evaluation/1.0"})
    with urllib.request.urlopen(request, timeout=45) as response:
        content_type = response.headers.get_content_type()
        payload = response.read()
    if content_type not in {"audio/mpeg", "application/octet-stream"} or not payload:
        raise RuntimeError(f"Unexpected audio response for {source_file}: {content_type}")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offset", type=int, default=DEFAULT_OFFSET)
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    parser.add_argument("--version", type=int, default=3, help="held-out manifest version number")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    if args.offset < 0 or args.count < 1:
        parser.error("--offset must be nonnegative and --count must be positive")

    root = Path(__file__).resolve().parents[1]
    output_dir = (args.output_dir or root / ".models" / f"hf-cv25-ja-idle-{args.offset}").resolve()
    try:
        output_relative = output_dir.relative_to(root)
    except ValueError:
        parser.error("--output-dir must be inside the project root")
    output_dir.mkdir(parents=True, exist_ok=False)
    used_hashes = _previous_audio_hashes(root)
    records: list[dict] = []
    offset = args.offset
    while len(records) < args.count:
        batch = _rows(offset, min(100, args.count - len(records)))
        if not batch:
            raise RuntimeError("Hugging Face returned no more rows before the set was complete")
        for item in batch:
            row_idx = item["row_idx"]
            row = item["row"]
            source_file = row.get("path", "")
            if not source_file.startswith("clips/") or "/" in source_file.removeprefix("clips/"):
                continue
            source_file = f"ja_00/{source_file}"
            payload = _download(source_file)
            digest = hashlib.sha256(payload).hexdigest()
            if digest in used_hashes:
                continue
            sample_id = row_idx + 1
            filename = f"audio-{sample_id:04d}.mp3"
            (output_dir / filename).write_bytes(payload)
            records.append({
                "id": sample_id,
                "row_idx": row_idx,
                "reference": row["text"],
                "source_file": source_file,
                "wav": (output_relative / filename).as_posix(),
                "source_audio_sha256": digest,
                "bytes": len(payload),
            })
            used_hashes.add(digest)
            if len(records) == args.count:
                break
        offset = batch[-1]["row_idx"] + 1

    manifest = {
        "dataset": DATASET,
        "revision": REVISION,
        "config": CONFIG,
        "split": SPLIT,
        "offset": args.offset,
        "count": len(records),
        "license": "cc0-1.0",
        "purpose": "held-out unrelated Japanese read-speech false-activation evaluation; frozen before model replay",
        "records": records,
    }
    manifest_path = output_dir / f"idle-held-out-v{args.version}.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    manifest_hash = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    print(json.dumps({
        "manifest": str(manifest_path),
        "manifest_sha256": manifest_hash,
        "samples": len(records),
        "first_id": records[0]["id"],
        "last_id": records[-1]["id"],
        "audio_bytes": sum(record["bytes"] for record in records),
        "model_evaluated": False,
    }, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
