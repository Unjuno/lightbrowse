"""Record consented human speech for the private Lightbrowse acceptance set.

Audio is written only to an explicit directory outside the Git checkout. This
tool does not upload audio or retain transcripts of negative speech.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath
import wave

from lightbrowse.voice_fixtures import voice_fixture_contract


LANGUAGE_PROMPTS = {
    "ja": ("japanese-voice-recording-prompts.md", "jp"),
    "en": ("english-voice-recording-prompts.md", "en"),
}
NEGATIVE_CONDITIONS = {"conversation", "ambient_noise"}
SPEAKER_ID = re.compile(r"spk_[A-Za-z0-9_-]{1,48}\Z")
CONSENT_PHRASE = "I CONSENT TO LOCAL LIGHTBROWSE EVALUATION"


def load_positive_prompts(language: str, docs_dir: Path | None = None) -> list[tuple[str, str]]:
    if language not in LANGUAGE_PROMPTS:
        raise ValueError("language must be ja or en")
    filename, prefix = LANGUAGE_PROMPTS[language]
    prompt_file = (docs_dir or Path(__file__).resolve().parents[1] / "docs" / "evaluation") / filename
    rows: list[tuple[str, str]] = []
    for line in prompt_file.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 3 or not re.fullmatch(rf"{prefix}\d{{2}}", cells[0]):
            continue
        rows.append((cells[0], cells[1]))
    expected = [f"{prefix}{index:02d}" for index in range(1, 26)]
    if [prompt_id for prompt_id, _ in rows] != expected:
        raise ValueError(f"{prompt_file} must contain each of the 25 frozen {language} prompts once and in order")
    return rows


def validate_data_root(data_root: Path, repository_root: Path | None = None) -> Path:
    root = data_root.expanduser().resolve()
    repository = (repository_root or Path(__file__).resolve().parents[1]).resolve()
    try:
        root.relative_to(repository)
    except ValueError:
        pass
    else:
        raise ValueError("speech data must be stored outside the repository")
    return root


def build_collection_record(
    *,
    record_id: str,
    language: str,
    speaker_id: str,
    kind: str,
    audio_path: str,
    audio_bytes: bytes,
    rights_reference: str,
    prompt_id: str | None = None,
    reference: str | None = None,
    negative_condition: str | None = None,
) -> dict:
    if language not in LANGUAGE_PROMPTS:
        raise ValueError("language must be ja or en")
    if not isinstance(speaker_id, str) or not SPEAKER_ID.fullmatch(speaker_id):
        raise ValueError("speaker_id must be pseudonymous and match spk_... format")
    if not isinstance(record_id, str) or not record_id.strip():
        raise ValueError("record_id must be a non-empty string")
    if not isinstance(audio_bytes, bytes) or not audio_bytes:
        raise ValueError("audio_bytes must be non-empty WAV data")
    relative_audio = PurePosixPath(audio_path)
    if (relative_audio.is_absolute() or ".." in relative_audio.parts
            or "\\" in audio_path or ":" in audio_path):
        raise ValueError("audio_path must remain relative to the selected data root")
    if not isinstance(rights_reference, str) or not rights_reference.strip():
        raise ValueError("rights_reference must identify the local consent record")

    record = {
        "id": record_id,
        "language": language,
        "kind": kind,
        "speaker_id": speaker_id,
        "audio": relative_audio.as_posix(),
        "audio_sha256": hashlib.sha256(audio_bytes).hexdigest(),
        "is_human_speech": True,
        "source_type": "user_recorded",
        "rights_basis": "speaker_consent",
        "rights_reference": rights_reference,
        # Negative samples have no transcript; the empty-string hash binds that
        # explicit absence without retaining what the speaker said.
        "reference_sha256": hashlib.sha256((reference or "").encode("utf-8")).hexdigest(),
    }
    if kind == "positive":
        if reference is None or not reference.strip():
            raise ValueError("positive recording requires its frozen prompt reference")
        prompt_ids = {prompt_id for prompt_id, _ in load_positive_prompts(language)}
        if prompt_id not in prompt_ids:
            raise ValueError(f"prompt_id must identify a frozen {language} prompt")
        voice_fixture_contract(prompt_id, language)
        # Prompt IDs identify immutable, independently verified browser fixtures.
        record.update({"prompt_id": prompt_id, "fixture_id": prompt_id, "reference": reference})
    elif kind == "negative":
        if negative_condition not in NEGATIVE_CONDITIONS:
            raise ValueError("negative recording requires conversation or ambient_noise condition")
        record["negative_condition"] = negative_condition
    else:
        raise ValueError("kind must be positive or negative")
    return record


def append_collection_record(manifest: dict, record: dict) -> None:
    if manifest.get("split") != "collection" or not isinstance(manifest.get("records"), list):
        raise ValueError("target manifest must be an in-progress collection manifest")
    records = manifest["records"]
    if any(existing.get("id") == record.get("id") for existing in records):
        raise ValueError("duplicate record id")
    if any(existing.get("audio_sha256") == record.get("audio_sha256") for existing in records):
        raise ValueError("duplicate audio hash")
    if record.get("kind") == "positive" and any(
        existing.get("kind") == "positive"
        and existing.get("language") == record.get("language")
        and existing.get("prompt_id") == record.get("prompt_id")
        and existing.get("speaker_id") == record.get("speaker_id")
        for existing in records
    ):
        raise ValueError("duplicate prompt and speaker pair")
    records.append(record)


def _write_json_atomic(path: Path, payload: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _record_wav(*, samplerate: int, duration: float, device: int | None) -> bytes:
    import numpy as np
    import sounddevice as sd

    frames = int(samplerate * duration)
    audio = sd.rec(frames, samplerate=samplerate, channels=1, dtype="int16", device=device)
    sd.wait()
    pcm = np.asarray(audio, dtype="<i2").reshape(-1)
    from io import BytesIO

    stream = BytesIO()
    with wave.open(stream, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(samplerate)
        wav.writeframes(pcm.tobytes())
    return stream.getvalue()


def _input_device_info(device: int | None) -> dict:
    import sounddevice as sd

    info = sd.query_devices(device, "input") if device is not None else sd.query_devices(kind="input")
    if int(info.get("max_input_channels", 0)) < 1:
        raise RuntimeError("selected device has no audio input channel")
    samplerate = int(round(float(info["default_samplerate"])))
    return {"name": str(info["name"]), "samplerate": samplerate}


def _save_recording(
    *, root: Path, manifest: dict, record: dict, audio_bytes: bytes,
) -> None:
    resolved_root = root.resolve()
    destination = (resolved_root / record["audio"]).resolve()
    try:
        destination.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError("audio destination must remain under the selected data root") from exc
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"refusing to overwrite an existing recording: {destination}")
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_bytes(audio_bytes)
    if hashlib.sha256(temporary.read_bytes()).hexdigest() != record["audio_sha256"]:
        temporary.unlink(missing_ok=True)
        raise RuntimeError("recording hash changed while saving")
    try:
        append_collection_record(manifest, record)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    temporary.replace(destination)
    _write_json_atomic(root / "collection-manifest.json", manifest)


def _ensure_consent(root: Path, speaker_id: str, language: str) -> str:
    print(
        "This records human speech locally for Lightbrowse acceptance testing.\n"
        "The WAV stays under the selected data folder and is not uploaded or added to the repository.\n"
        "A pseudonymous speaker ID is used; do not enter names or personal details.\n"
        "Positive clips use the displayed fixed browser prompts. Negative clips are not transcribed.\n"
        "You may stop at any time and later delete the local evaluation folder."
    )
    if input(f"Type '{CONSENT_PHRASE}' to record for {speaker_id} ({language}): ").strip() != CONSENT_PHRASE:
        raise RuntimeError("recording cancelled before microphone access")
    consent_id = f"local-consent-{speaker_id}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    consent_path = root / "consent-log.json"
    entries = json.loads(consent_path.read_text(encoding="utf-8")) if consent_path.exists() else {"consents": []}
    entries.setdefault("consents", []).append({
        "consent_id": consent_id,
        "speaker_id": speaker_id,
        "language_session": language,
        "accepted_at_utc": datetime.now(timezone.utc).isoformat(),
        "recording_scope": "local Lightbrowse evaluation only",
        "audio_upload": False,
        "repository_storage": False,
    })
    _write_json_atomic(consent_path, entries)
    return consent_id


def _manifest_for_collection(path: Path) -> dict:
    if not path.exists():
        return {"split": "collection", "records": []}
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("split") != "collection" or not isinstance(manifest.get("records"), list):
        raise ValueError("existing manifest is not an in-progress collection manifest")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, help="explicit local folder outside the repository")
    parser.add_argument("--speaker-id", help="pseudonymous ID such as spk_01; do not use a real name")
    parser.add_argument("--language", choices=tuple(LANGUAGE_PROMPTS))
    parser.add_argument("--device", type=int, help="sounddevice input device number")
    parser.add_argument("--duration", type=float, default=12.0,
                        help="clip duration in seconds for positive prompts (default: 12)")
    parser.add_argument("--negative-condition", choices=tuple(sorted(NEGATIVE_CONDITIONS)))
    parser.add_argument("--count", type=int, help="number of negative clips to record")
    parser.add_argument("--list-inputs", action="store_true", help="list microphone inputs and exit")
    args = parser.parse_args(argv)
    if args.list_inputs:
        import sounddevice as sd

        for index, device in enumerate(sd.query_devices()):
            if int(device.get("max_input_channels", 0)):
                print(f"{index}: {device['name']} ({device['default_samplerate']} Hz)")
        return 0
    if args.data_root is None or args.speaker_id is None or args.language is None:
        parser.error("--data-root, --speaker-id, and --language are required unless --list-inputs is used")
    if args.negative_condition and (args.count is None or args.count < 1):
        parser.error("--negative-condition requires --count >= 1")
    if not args.negative_condition and args.count is not None:
        parser.error("--count is only valid with --negative-condition")
    if args.duration <= 0 or args.duration > 60:
        parser.error("--duration must be greater than 0 and at most 60 seconds")
    if not SPEAKER_ID.fullmatch(args.speaker_id):
        parser.error("--speaker-id must be pseudonymous and match spk_... format")

    try:
        root = validate_data_root(args.data_root)
        device = _input_device_info(args.device)
        root.mkdir(parents=True, exist_ok=True)
        consent_id = _ensure_consent(root, args.speaker_id, args.language)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Recording setup failed: {exc}", file=sys.stderr)
        return 2

    manifest_path = root / "collection-manifest.json"
    manifest = _manifest_for_collection(manifest_path)
    directory = root / "audio"
    directory.mkdir(exist_ok=True)
    tasks: list[dict] = []
    if args.negative_condition:
        for index in range(1, args.count + 1):
            tasks.append({
                "kind": "negative",
                "negative_condition": args.negative_condition,
                "index": index,
                "instruction": (
                    "Speak naturally about an everyday topic without asking a browser to do anything."
                    if args.negative_condition == "conversation"
                    else "Speak a few ordinary sentences while the usual room or household background noise is present; do not issue a browser command."
                ),
            })
    else:
        tasks = [
            {"kind": "positive", "prompt_id": prompt_id, "reference": prompt, "instruction": prompt}
            for prompt_id, prompt in load_positive_prompts(args.language)
        ]

    skipped = 0
    for task in tasks:
        if task["kind"] == "positive" and any(
            row.get("kind") == "positive" and row.get("speaker_id") == args.speaker_id
            and row.get("language") == args.language and row.get("prompt_id") == task["prompt_id"]
            for row in manifest["records"]
        ):
            skipped += 1
            continue
        if task["kind"] == "positive":
            clip_name = f"{args.language}-{task['prompt_id']}-{args.speaker_id}.wav"
            record_id = f"{args.language}-{task['prompt_id']}-{args.speaker_id}"
        else:
            clip_name = (
                f"{args.language}-negative-{task['negative_condition']}-"
                f"{task['index']:03d}-{args.speaker_id}.wav"
            )
            record_id = clip_name[:-4]
        relative_path = f"audio/{clip_name}"
        destination = root / relative_path
        if destination.exists():
            print(f"Skipping existing file not listed in the manifest: {destination}", file=sys.stderr)
            continue
        if task["kind"] == "negative":
            print(f"[{task['index']}/{args.count}] {task['instruction']}")
        else:
            print(f"[{task['prompt_id']}] Say this naturally: {task['instruction']}")
        input("Press Enter when ready to record, or Ctrl+C to stop: ")
        print(f"Recording for {args.duration:g} seconds from {device['name']}…")
        try:
            audio_bytes = _record_wav(
                samplerate=device["samplerate"], duration=args.duration, device=args.device,
            )
        except Exception as exc:
            print(f"Microphone recording failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
        if input("Keep this clip? [y/N] ").strip().casefold() != "y":
            print("Clip discarded; no file or manifest record was written.")
            continue
        record = build_collection_record(
            record_id=record_id,
            language=args.language,
            speaker_id=args.speaker_id,
            kind=task["kind"],
            audio_path=relative_path,
            audio_bytes=audio_bytes,
            prompt_id=task.get("prompt_id"),
            reference=task.get("reference"),
            negative_condition=task.get("negative_condition"),
            rights_reference=consent_id,
        )
        try:
            _save_recording(root=root, manifest=manifest, record=record, audio_bytes=audio_bytes)
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Could not add recording: {exc}", file=sys.stderr)
            return 2
        print("Saved locally. No audio was uploaded.")

    print(json.dumps({
        "collection_manifest": str(manifest_path),
        "speaker_id": args.speaker_id,
        "language": args.language,
        "device": device["name"],
        "records_in_collection": len(manifest["records"]),
        "already_collected_prompts_skipped": skipped,
        "split": "collection; not frozen or scored as held-out",
        "audio_uploaded": False,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
