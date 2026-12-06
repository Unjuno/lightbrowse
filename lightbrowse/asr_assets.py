"""Pinned speech-recognition assets used by the desktop application."""
import os
from pathlib import Path

ASR_REPO = "Systran/faster-whisper-base"
ASR_REVISION = "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"
ASR_SMALL_REPO = "Systran/faster-whisper-small"
ASR_SMALL_REVISION = "536b0662742c02347bc0e980a01041f333bce120"
JAPANESE_ASR_REPO = "reazon-research/reazonspeech-k2-v2"
JAPANESE_ASR_REVISION = "291488c8151be24d7da4bf7af26e533fad96e407"
JAPANESE_ASR_FILES = (
    "encoder-epoch-99-avg-1.int8.onnx",
    "decoder-epoch-99-avg-1.int8.onnx",
    "joiner-epoch-99-avg-1.int8.onnx",
    "tokens.txt",
)
ASR_FILES = ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt")
ASR_MODEL_ENV = "LIGHTBROWSE_ASR_MODEL"
_ASR_MODELS = {
    "base": (ASR_REPO, ASR_REVISION),
    "small": (ASR_SMALL_REPO, ASR_SMALL_REVISION),
}
ASR_MODEL_SNAPSHOTS = tuple(_ASR_MODELS.values())


class MissingASRModel(FileNotFoundError):
    """The pinned ASR snapshot has not been provisioned completely."""


def configured_asr_model() -> tuple[str, str]:
    name = os.environ.get(ASR_MODEL_ENV, "small").strip().lower()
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


def installed_asr_verifier_model(cache: Path) -> str:
    """Resolve the other pinned multilingual ASR snapshot for transcript cross-checking."""
    primary_repo, _primary_revision = configured_asr_model()
    verifier_name = "base" if primary_repo == ASR_SMALL_REPO else "small"
    repo, revision = _ASR_MODELS[verifier_name]
    snapshot = cache / ("models--" + repo.replace("/", "--")) / "snapshots" / revision
    if all((snapshot / filename).is_file() for filename in ASR_FILES):
        return str(snapshot)
    raise MissingASRModel(
        f"Pinned ASR cross-check snapshot is missing or incomplete: {snapshot}"
    )


def installed_japanese_asr_model(cache: Path) -> str:
    snapshot = (
        cache / ("models--" + JAPANESE_ASR_REPO.replace("/", "--"))
        / "snapshots" / JAPANESE_ASR_REVISION
    )
    if all((snapshot / filename).is_file() for filename in JAPANESE_ASR_FILES):
        return str(snapshot)
    raise MissingASRModel(f"Pinned Japanese ASR snapshot is missing or incomplete: {snapshot}")
