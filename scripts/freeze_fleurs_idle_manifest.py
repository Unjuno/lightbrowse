"""Freeze an English human-speech idle set from the pinned FLEURS test corpus.

Audio stays in ignored local storage. The manifest contains hashes and source
identifiers, not transcript text, and is intended for the file-backed listener
evaluation in ``run_idle_audio_evaluation.py``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import urllib.request
import wave


DATASET = "FluidInference/fleurs-full"
REVISION = "1cca811bb8ea4d370345f108f00518167040282c"
LANGUAGE = "en_us"
DATASET_LICENSE = "CC-BY-4.0"
TRANSCRIPT_URL = (
    f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/"
    f"{LANGUAGE}/{LANGUAGE}.trans.txt"
)


def _download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Lightbrowse-evaluation/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = response.read()
    if not payload:
        raise RuntimeError(f"Empty response from {url}")
    return payload


def _audio_hashes(root: Path) -> set[str]:
    hashes: set[str] = set()
    for audio in root.glob(".models/fleurs-*/**/*.wav"):
        hashes.add(hashlib.sha256(audio.read_bytes()).hexdigest())
    return hashes


def _read_transcripts(payload: bytes) -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in payload.decode("utf-8").splitlines():
        sample_id, separator, transcript = line.partition(" ")
        if not separator or not sample_id.startswith(f"{LANGUAGE}_") or not transcript.strip():
            raise ValueError("Unexpected FLEURS transcript row")
        if sample_id in rows:
            raise ValueError(f"Duplicate FLEURS transcript ID: {sample_id}")
        rows[sample_id] = transcript.strip()
    if not rows:
        raise ValueError("Pinned FLEURS transcript file is empty")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    if args.offset < 0 or args.count < 1:
        parser.error("--offset must be nonnegative and --count must be positive")

    root = Path(__file__).resolve().parents[1]
    output_dir = (args.output_dir or root / ".models" / "fleurs-en-idle-v1").resolve()
    try:
        output_relative = output_dir.relative_to(root)
    except ValueError:
        parser.error("--output-dir must be inside the project root")
    output_dir.mkdir(parents=True, exist_ok=False)

    transcripts = _read_transcripts(_download(TRANSCRIPT_URL))
    sample_ids = sorted(transcripts)
    selected = sample_ids[args.offset: args.offset + args.count]
    if len(selected) != args.count:
        raise RuntimeError(f"Requested {args.count} clips but only found {len(selected)}")

    used_hashes = _audio_hashes(root)
    records = []
    base_url = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/{LANGUAGE}"
    for index, sample_id in enumerate(selected, start=args.offset):
        filename = f"{sample_id}.wav"
        payload = _download(f"{base_url}/{filename}")
        digest = hashlib.sha256(payload).hexdigest()
        if digest in used_hashes:
            raise RuntimeError(f"Duplicate audio already used in a prior FLEURS set: {sample_id}")
        local_name = f"audio-{index:04d}.wav"
        audio_path = output_dir / local_name
        audio_path.write_bytes(payload)
        with wave.open(str(audio_path), "rb") as audio:
            if audio.getnchannels() != 1 or audio.getframerate() != 16000:
                raise RuntimeError(f"Unexpected FLEURS audio format for {sample_id}")
        records.append({
            "id": index + 1,
            "source_file": f"{LANGUAGE}/{filename}",
            "wav": (output_relative / local_name).as_posix(),
            "source_audio_sha256": digest,
            "reference_sha256": hashlib.sha256(transcripts[sample_id].encode("utf-8")).hexdigest(),
            "bytes": len(payload),
        })
        used_hashes.add(digest)

    manifest = {
        "dataset": DATASET,
        "revision": REVISION,
        "split": "test",
        "language": "en",
        "license": DATASET_LICENSE,
        "attribution": "FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech, Conneau et al. (2022), arXiv:2205.12446",
        "purpose": "English human-read-speech negative/idle activation diagnostic; audio and transcripts are not redistributed",
        "offset": args.offset,
        "count": len(records),
        "records": records,
    }
    manifest_path = output_dir / "idle-held-out-v1.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "manifest": str(manifest_path),
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "samples": len(records),
        "audio_bytes": sum(record["bytes"] for record in records),
        "model_evaluated": False,
    }, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
