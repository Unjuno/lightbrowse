"""Send a local WAV/MP3 sample directly to D1 Omni's audio decision input.

No browser actions are executed. WAV/MP3 is decoded/resampled in memory to 16 kHz
mono PCM, wrapped as an in-memory WAV data URL, and sent only to loopback.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import wave
from pathlib import Path
from urllib.request import Request, urlopen

import av

from lightbrowse.d1_decision import parse_systemone_noul


def read_wav_data_url(path: Path) -> tuple[str, float]:
    container = av.open(str(path))
    stream = container.streams.audio[0]
    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    frames = []
    for frame in container.decode(stream):
        frames.extend(item.to_ndarray().reshape(-1).tobytes() for item in resampler.resample(frame))
    frames.extend(item.to_ndarray().reshape(-1).tobytes() for item in resampler.resample(None))
    pcm = b"".join(frames)
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(pcm)
    return "data:audio/wav;base64," + base64.b64encode(output.getvalue()).decode("ascii"), len(pcm) / 32000


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("audio", type=Path)
    parser.add_argument("--expected", choices=("request", "not_request"), required=True)
    parser.add_argument(
        "--model-label",
        default="local endpoint (model identity not verified)",
        help="Label recorded in results; defaults to an explicit unverified label.",
    )
    args = parser.parse_args()
    audio_url, duration = read_wav_data_url(args.audio.resolve(strict=True))
    request = {
        "state": "Japanese voice sample. Determine whether the speaker explicitly asks a browser to perform a task.",
        "files": [audio_url],
        "questions": {
            "browser_request": {
                "type": "noul",
                "instructions": "Is the speaker explicitly asking the browser to perform a task? Greetings, introductions, comments and unclear statements are false.",
                "criteria": {
                    "true": "The speaker asks the browser to search, find, open, navigate, click, type, scroll, play, or achieve a browser goal.",
                    "false": "The speech does not clearly ask the browser to act.",
                },
            }
        },
    }
    body = json.dumps(request).encode("utf-8")
    http_request = Request(
        "http://127.0.0.1:9932/v1/systemone",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(http_request, timeout=90) as response:
        result = json.loads(response.read())
    probability = parse_systemone_noul(result, "browser_request")
    predicted = "request" if probability >= 0.5 else "not_request"
    print(json.dumps({
        "model": args.model_label,
        "input_modality": "direct_audio",
        "duration_seconds": round(duration, 2),
        "expected": args.expected,
        "predicted": predicted,
        "p_explicit_request": round(probability, 4),
        "correct": predicted == args.expected,
        "browser_action_executed": False,
    }, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
