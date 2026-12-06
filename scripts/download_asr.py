"""Provision the desktop app's multilingual Whisper ASR weights before first launch."""
import argparse
from pathlib import Path

from huggingface_hub import snapshot_download
from lightbrowse.asr_assets import ASR_FILES, ASR_MODEL_SNAPSHOTS, configured_asr_model


def provision_asr_models(model_dir: Path, downloader=None) -> tuple[Path, ...]:
    """Download and verify both pinned multilingual snapshots required by speech routing."""
    if downloader is None:
        downloader = snapshot_download
    cache_dir = model_dir.expanduser().resolve() / "asr"
    repo, revision = configured_asr_model()
    requested = {(repo, revision), *ASR_MODEL_SNAPSHOTS}
    snapshots = []
    for repo, revision in sorted(requested):
        snapshot = Path(downloader(
            repo, revision=revision, allow_patterns=list(ASR_FILES), cache_dir=cache_dir,
        )).resolve()
        missing = [name for name in ASR_FILES if not (snapshot / name).is_file()]
        if missing:
            raise RuntimeError(
                f"Pinned ASR snapshot is incomplete for {repo}@{revision}: {', '.join(missing)}"
            )
        snapshots.append(snapshot)
        print(f"ASR weights ready in {snapshot}", flush=True)
    return tuple(snapshots)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        repo, revision = configured_asr_model()
    except ValueError as exc:
        parser.error(str(exc))
    provision_asr_models(args.model_dir)


if __name__ == "__main__":
    main()
