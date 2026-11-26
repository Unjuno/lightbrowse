"""Download the Apache-2.0 CTranslate2 Japanese→English bridge into ignored .models/."""

from __future__ import annotations

import argparse
from pathlib import Path

from huggingface_hub import snapshot_download


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", type=Path, help="Model store root (defaults to <checkout>/.models)")
    args = parser.parse_args()
    model_root = (args.model_dir or (ROOT / ".models")).expanduser().resolve()
    local_dir = model_root / "opus-mt-ja-en-ct2"
    snapshot_download(
        "gaudi/opus-mt-ja-en-ctranslate2",
        revision="599e1e01d8e539db0eb9270e329bc5969803c20e",
        local_dir=local_dir,
        allow_patterns=[
            "model.bin", "config.json", "shared_vocabulary.json", "source.spm",
            "target.spm", "vocab.json", "README.md", "tokenizer_config.json",
        ],
    )
    print(f"Downloaded local translation weights to {local_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
