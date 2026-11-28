"""Run a local HF audio sample through local Japanese ASR and D1 on a safe fixture.

The expected D1 behavior depends on the selected sample: ordinary read speech
should be clarified, while an explicit browser request should select an action.
No physical microphone is opened. Pass ``--expected`` to state the test oracle.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

import av
import numpy as np

from lightbrowse.speech import LocalJapaneseASR
from lightbrowse.app import resolve_models_directory
from lightbrowse.asr_assets import installed_asr_model
from lightbrowse.translation import LocalJapaneseToEnglish


def read_mono_16khz(path: Path) -> np.ndarray:
    container = av.open(str(path))
    audio_stream = container.streams.audio[0]
    resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
    chunks = []
    for frame in container.decode(audio_stream):
        chunks.extend(converted.to_ndarray().reshape(-1) for converted in resampler.resample(frame))
    chunks.extend(converted.to_ndarray().reshape(-1) for converted in resampler.resample(None))
    if not chunks:
        return np.empty(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32, copy=False)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("audio", type=Path, help="Local Hugging Face audio sample (MP3/WAV/etc.)")
    parser.add_argument("--expected", choices=("ask_user", "click", "navigate"), default="ask_user")
    parser.add_argument(
        "--asr-cache",
        type=Path,
        help="Optional separate ASR cache for a local model comparison; the normal model store remains unchanged.",
    )
    args = parser.parse_args()
    audio_path = args.audio.resolve(strict=True)
    samples = read_mono_16khz(audio_path)
    models = resolve_models_directory()
    asr_cache = (args.asr_cache or models / "asr").resolve()
    asr = LocalJapaneseASR(model_id=installed_asr_model(asr_cache), model_cache=asr_cache)
    transcript = asr.transcribe(samples, 16000)
    translator = LocalJapaneseToEnglish(models / "opus-mt-ja-en-ct2")
    translated = translator.translate(transcript.text)
    transcript_sha256 = hashlib.sha256(transcript.text.encode("utf-8")).hexdigest()
    print(json.dumps({
        "source_file": audio_path.name,
        "duration_seconds": round(len(samples) / 16000, 2),
        "transcript_characters": len(transcript.text),
        "transcript_sha256": transcript_sha256,
        "language": transcript.language,
        "language_probability": transcript.language_probability,
        "asr_seconds": round(transcript.inference_seconds, 3),
        "translated_characters": len(translated),
        "translated_sha256": hashlib.sha256(translated.encode("utf-8")).hexdigest(),
        "expected_d1_behavior": args.expected,
        "microphone_opened": False,
    }, ensure_ascii=True), flush=True)

    os.environ["LIGHTBROWSE_SMOKE_GOAL"] = transcript.text
    os.environ["LIGHTBROWSE_SMOKE_TRANSLATED_GOAL"] = translated
    os.environ["LIGHTBROWSE_SMOKE_EXPECT"] = args.expected
    from d1_browser_smoke import main as run_browser_smoke

    return run_browser_smoke()


if __name__ == "__main__":
    raise SystemExit(main())
