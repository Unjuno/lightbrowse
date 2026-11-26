"""Compare local ASR models on the Japanese synthetic command WAV set."""

import argparse
import json
import statistics
import unicodedata
from pathlib import Path

from hf_audio_d1_smoke import read_mono_16khz
from lightbrowse.speech import LocalJapaneseASR, is_auto_submit_confident


MARKERS = {
    "top": ("上", "スクロール"),
    "bottom": ("下", "スクロール"),
    "back": ("前", "戻"),
    "pause": ("停止",),
    "search": ("富士山", "登山", "検索"),
    "type": ("東京駅", "入力"),
}


def normalized_text(text: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFKC", text).casefold()
        if not char.isspace() and not unicodedata.category(char).startswith("P")
    )


def edit_distance(reference: str, actual: str) -> int:
    row = list(range(len(actual) + 1))
    for i, expected in enumerate(reference, 1):
        next_row = [i]
        for j, observed in enumerate(actual, 1):
            next_row.append(min(row[j] + 1, next_row[-1] + 1, row[j - 1] + (expected != observed)))
        row = next_row
    return row[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio_directory", type=Path)
    parser.add_argument("--model", default="Systran/faster-whisper-base")
    parser.add_argument("--cache", type=Path, default=Path(".models/asr"))
    parser.add_argument("--beam-size", type=int, default=1)
    parser.add_argument("--manifest", type=Path, help="JSON array of audio, reference, markers and category fields")
    args = parser.parse_args()
    if args.manifest:
        cases = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    else:
        cases = [
            {"audio": file.name, "category": task, "markers": MARKERS[task]}
            for file in sorted(args.audio_directory.glob("*.wav"))
            if (task := file.stem.rsplit("-", 1)[-1]) in MARKERS
        ]
    if not cases:
        parser.error("no command WAVs found")
    asr = LocalJapaneseASR(
        model_id=args.model, model_cache=args.cache, local_files_only=True, beam_size=args.beam_size
    )
    results = []
    for case in cases:
        audio = args.audio_directory / case["audio"]
        transcript = asr.transcribe(read_mono_16khz(audio), 16000)
        actual = normalized_text(transcript.text)
        reference = normalized_text(case.get("reference", ""))
        markers = case.get("markers", ())
        results.append({
            "case": audio.stem,
            "category": case["category"],
            "markers_matched": all(normalized_text(term) in actual for term in markers) if markers else None,
            "gate_allowed": is_auto_submit_confident(transcript),
            "seconds": transcript.inference_seconds,
            "reference_characters": len(reference),
            "character_errors": edit_distance(reference, actual) if reference else None,
        })
    reference_characters = sum(row["reference_characters"] for row in results)
    print(json.dumps({
        "model": args.model,
        "beam_size": args.beam_size,
        "cases": len(results),
        "marker_cases": sum(row["markers_matched"] is not None for row in results),
        "marker_matches": sum(row["markers_matched"] is True for row in results),
        "gate_allowed": sum(row["gate_allowed"] for row in results),
        "matched_and_allowed": sum(row["markers_matched"] is True and row["gate_allowed"] for row in results),
        "character_error_rate": (
            round(sum(row["character_errors"] or 0 for row in results) / reference_characters, 4)
            if reference_characters else None
        ),
        "median_seconds": round(statistics.median(row["seconds"] for row in results), 3),
        "results": results,
    }, ensure_ascii=True))


if __name__ == "__main__":
    main()
