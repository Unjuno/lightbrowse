"""Download the revision-pinned Japanese ASR model into the local model store."""
import argparse
from pathlib import Path

from huggingface_hub import snapshot_download

from lightbrowse.asr_assets import JAPANESE_ASR_FILES, JAPANESE_ASR_REPO, JAPANESE_ASR_REVISION


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, type=Path)
    args = parser.parse_args()
    cache = args.model_dir.expanduser().resolve() / "asr"
    snapshot = Path(snapshot_download(
        JAPANESE_ASR_REPO,
        revision=JAPANESE_ASR_REVISION,
        allow_patterns=list(JAPANESE_ASR_FILES),
        cache_dir=cache,
    ))
    missing = [name for name in JAPANESE_ASR_FILES if not (snapshot / name).is_file()]
    if missing:
        raise RuntimeError(f"Japanese ASR snapshot is incomplete: {', '.join(missing)}")
    print(f"Japanese ASR weights ready in {snapshot}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
