"""Pinned speech-recognition assets used by the desktop application."""
import os
from pathlib import Path

ASR_REPO = "Systran/faster-whisper-base"
ASR_REVISION = "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"
ASR_FILES = ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt")
ASR_MODEL_ENV = "LIGHTBROWSE_ASR_MODEL"
_ASR_MODELS = {
    "base": (ASR_REPO, ASR_REVISION),
    "small": ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120"),
}


class MissingASRModel(FileNotFoundError):
    """The pinned ASR snapshot has not been provisioned completely."""


def configured_asr_model() -> tuple[str, str]:
    name = os.environ.get(ASR_MODEL_ENV, "base").strip().lower()
    try:
        return _ASR_MODELS[name]
    except KeyError as exc:
        raise ValueError(f"{ASR_MODEL_ENV} must be base or small.") from exc


def installed_asr_model(cache: Path) -> str:
    repo, revision = configured_asr_model()
    snapshot = cache / ("models--" + repo.replace("/", "--")) / "snapshots" / revision
    if all((snapshot / filename).is_file() for filename in ASR_FILES):
        return str(snapshot)
    raise MissingASRModel(f"Pinned ASR snapshot is missing or incomplete: {snapshot}")
