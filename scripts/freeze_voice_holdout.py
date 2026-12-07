"""Freeze a complete, consented local collection as a held-out voice manifest.

This command writes metadata only. It never copies or uploads the WAV files.
The resulting split is immutable by convention: do not tune the application
against it after freezing; every evaluation result must bind to its SHA-256.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys

try:
    from lightbrowse.voice_fixtures import VOICE_FIXTURE_CONTRACTS_SHA256, voice_fixture_contract
    from scripts.record_voice_holdout import LANGUAGE_PROMPTS, SPEAKER_ID, load_positive_prompts, validate_data_root
    from scripts.score_voice_holdout import (
        _MIN_NEGATIVE_PER_LANGUAGE_CONDITION,
        _MIN_POSITIVE_PER_LANGUAGE,
        _MIN_POSITIVE_PER_SPEAKER,
        _MIN_POSITIVE_SPEAKERS_PER_LANGUAGE,
        _PROMPT_IDS,
    )
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from lightbrowse.voice_fixtures import VOICE_FIXTURE_CONTRACTS_SHA256, voice_fixture_contract
    from scripts.record_voice_holdout import LANGUAGE_PROMPTS, SPEAKER_ID, load_positive_prompts, validate_data_root
    from scripts.score_voice_holdout import (
        _MIN_NEGATIVE_PER_LANGUAGE_CONDITION,
        _MIN_POSITIVE_PER_LANGUAGE,
        _MIN_POSITIVE_PER_SPEAKER,
        _MIN_POSITIVE_SPEAKERS_PER_LANGUAGE,
        _PROMPT_IDS,
    )


def _inside(path: Path, root: Path, description: str) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"{description} must remain inside the selected data root") from exc
    return resolved


def freeze_collection(
    collection_path: str | Path,
    data_root: str | Path,
    output_path: str | Path,
    *,
    frozen_at: str | None = None,
) -> dict:
    root = validate_data_root(Path(data_root))
    source_path = _inside(Path(collection_path), root, "collection manifest")
    destination = _inside(Path(output_path), root, "held-out manifest")
    if destination.exists():
        raise FileExistsError(f"refusing to overwrite an existing held-out manifest: {destination}")
    raw = source_path.read_bytes()
    source = json.loads(raw)
    if not isinstance(source, dict):
        raise ValueError("source must be a nonempty in-progress collection manifest")
    records = source.get("records")
    if source.get("split") != "collection" or not isinstance(records, list) or not records:
        raise ValueError("source must be a nonempty in-progress collection manifest")

    consent_path = _inside(root / "consent-log.json", root, "consent log")
    consent_document = json.loads(consent_path.read_text(encoding="utf-8"))
    consents = consent_document.get("consents") if isinstance(consent_document, dict) else None
    if not isinstance(consents, list):
        raise ValueError("consent log must contain a consents list")
    consent_index = {
        row.get("consent_id"): row
        for row in consents
        if isinstance(row, dict) and isinstance(row.get("consent_id"), str)
    }

    positive_counts = {language: 0 for language in LANGUAGE_PROMPTS}
    positive_by_speaker = {language: {} for language in LANGUAGE_PROMPTS}
    positive_by_prompt = {language: {prompt_id: set() for prompt_id in _PROMPT_IDS[language]}
                          for language in LANGUAGE_PROMPTS}
    negative_by_language_condition = {
        language: {"conversation": 0, "ambient_noise": 0} for language in LANGUAGE_PROMPTS
    }
    ids: set[str] = set()
    audio_hashes: set[str] = set()
    validated: list[dict] = []
    frozen_prompt_text = {
        language: dict(load_positive_prompts(language))
        for language in LANGUAGE_PROMPTS
    }

    for record in records:
        if not isinstance(record, dict):
            raise ValueError("each collection record must be an object")
        record_id = record.get("id")
        language = record.get("language")
        speaker_id = record.get("speaker_id")
        kind = record.get("kind")
        if (not isinstance(record_id, str) or not record_id or record_id in ids
                or not isinstance(language, str) or language not in LANGUAGE_PROMPTS
                or not isinstance(speaker_id, str) or not SPEAKER_ID.fullmatch(speaker_id)
                or record.get("is_human_speech") is not True
                or record.get("source_type") != "user_recorded"
                or record.get("rights_basis") != "speaker_consent"):
            raise ValueError("collection records must have unique IDs, supported language, human origin, and speaker consent")
        allowed_fields = {
            "id", "language", "kind", "speaker_id", "audio", "audio_sha256",
            "is_human_speech", "source_type", "rights_basis", "rights_reference",
            "reference_sha256",
        }
        allowed_fields |= {"prompt_id", "fixture_id", "reference"} if kind == "positive" else {"negative_condition"}
        if set(record) != allowed_fields:
            raise ValueError(f"record {record_id} contains missing or unexpected fields; raw transcripts are not allowed")
        ids.add(record_id)
        consent = consent_index.get(record.get("rights_reference"))
        if (not consent or consent.get("speaker_id") != speaker_id
                or consent.get("language_session") != language
                or consent.get("audio_upload") is not False
                or consent.get("repository_storage") is not False):
            raise ValueError(f"record {record_id} has no matching local speaker consent")

        audio_name = record.get("audio")
        if not isinstance(audio_name, str):
            raise ValueError(f"record {record_id} has no relative WAV path")
        relative = PurePosixPath(audio_name)
        if (relative.is_absolute() or ".." in relative.parts or "\\" in audio_name
                or ":" in audio_name or relative.suffix.casefold() != ".wav"):
            raise ValueError(f"record {record_id} audio path escapes the selected data root")
        audio_path = _inside(root.joinpath(*relative.parts), root, f"record {record_id} audio")
        digest = hashlib.sha256(audio_path.read_bytes()).hexdigest()
        if digest != record.get("audio_sha256") or digest in audio_hashes:
            raise ValueError(f"record {record_id} audio is missing, changed, or duplicated")
        audio_hashes.add(digest)
        reference = record.get("reference")
        reference_digest = hashlib.sha256((reference or "").encode("utf-8")).hexdigest()
        if reference_digest != record.get("reference_sha256"):
            raise ValueError(f"record {record_id} reference hash mismatch")

        if kind == "positive":
            prompt_id = record.get("prompt_id")
            if (not isinstance(reference, str) or prompt_id not in frozen_prompt_text[language]
                    or reference != frozen_prompt_text[language][prompt_id]):
                raise ValueError(f"record {record_id} does not match its frozen {language} prompt")
            if record.get("fixture_id") != prompt_id:
                raise ValueError(f"record {record_id} fixture_id must equal its frozen prompt_id")
            voice_fixture_contract(prompt_id, language)
            positive_counts[language] += 1
            speaker_counts = positive_by_speaker[language]
            speaker_counts[speaker_id] = speaker_counts.get(speaker_id, 0) + 1
            positive_by_prompt[language][prompt_id].add(speaker_id)
        elif kind == "negative":
            condition = record.get("negative_condition")
            if condition not in ("conversation", "ambient_noise") or "reference" in record:
                raise ValueError(f"negative record {record_id} must have a supported condition and no transcript")
            if record.get("reference_sha256") != hashlib.sha256(b"").hexdigest():
                raise ValueError(f"negative record {record_id} must not contain a transcript hash")
            negative_by_language_condition[language][condition] += 1
        else:
            raise ValueError(f"record {record_id} must be positive or negative")
        validated.append(record)

    positive_speaker_coverage = {
        language: (
            len(positive_by_speaker[language]),
            min(positive_by_speaker[language].values(), default=0),
        )
        for language in LANGUAGE_PROMPTS
    }
    prompts_covered = all(
        len(speakers) >= _MIN_POSITIVE_SPEAKERS_PER_LANGUAGE
        for language in LANGUAGE_PROMPTS
        for speakers in positive_by_prompt[language].values()
    )
    positives_covered = all(
        positive_counts[language] >= _MIN_POSITIVE_PER_LANGUAGE
        and positive_speaker_coverage[language][0] >= _MIN_POSITIVE_SPEAKERS_PER_LANGUAGE
        and positive_speaker_coverage[language][1] >= _MIN_POSITIVE_PER_SPEAKER
        for language in LANGUAGE_PROMPTS
    )
    negatives_covered = all(
        negative_by_language_condition[language][condition] >= _MIN_NEGATIVE_PER_LANGUAGE_CONDITION
        for language in LANGUAGE_PROMPTS
        for condition in ("conversation", "ambient_noise")
    )
    if not positives_covered or not prompts_covered or not negatives_covered or len(validated) < 200:
        raise ValueError(
            "collection coverage is incomplete; require at least 50 positive commands per language, "
            "two speakers per language for all 25 prompts, 25 negatives in every language/condition stratum, "
            "and 200 total clips"
        )

    frozen = {
        "split": "held-out",
        "dataset_id": "lightbrowse-consented-human-voice-v1",
        "fixture_contracts_sha256": VOICE_FIXTURE_CONTRACTS_SHA256,
        "frozen_at_utc": frozen_at or datetime.now(timezone.utc).isoformat(),
        "source_collection_sha256": hashlib.sha256(raw).hexdigest(),
        "records": validated,
    }
    with destination.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(frozen, ensure_ascii=False, indent=2) + "\n")
    return frozen


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("collection_manifest", type=Path)
    parser.add_argument("data_root", type=Path)
    parser.add_argument("output_manifest", type=Path)
    args = parser.parse_args(argv)
    try:
        frozen = freeze_collection(args.collection_manifest, args.data_root, args.output_manifest)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Could not freeze held-out voice set: {exc}", file=sys.stderr)
        return 2
    output = Path(args.output_manifest).resolve()
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    print(json.dumps({"manifest": str(output), "sha256": digest, "samples": len(frozen["records"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
