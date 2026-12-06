"""Provision the desktop app's multilingual Whisper ASR weights before first launch."""
import argparse
from pathlib import Path

from huggingface_hub import snapshot_download
from lightbrowse.asr_assets import ASR_FILES, ASR_MODEL_SNAPSHOTS, configured_asr_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        repo, revision = configured_asr_model()
    except ValueError as exc:
        parser.error(str(exc))
    cache_dir = args.model_dir.expanduser().resolve() / "asr"
    requested = {(repo, revision), *ASR_MODEL_SNAPSHOTS}
    for repo, revision in sorted(requested):
        snapshot = snapshot_download(
            repo, revision=revision, allow_patterns=list(ASR_FILES),
            cache_dir=cache_dir,
        )
        print(f"ASR weights ready in {snapshot}", flush=True)


if __name__ == "__main__":
    main()
