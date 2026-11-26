"""Probe a local Hugging Face CTranslate2 Japanese→English model.

This is an evaluation utility only. It does not send results to the browser or
execute actions. Example:

    python scripts/hf_translation_smoke.py "Pythonの公式サイトからダウンロードページを開いてください。"
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


MODEL_DIR = Path(__file__).resolve().parents[1] / ".models" / "opus-mt-ja-en-ct2"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("text", nargs="+", help="Japanese text to translate")
    parser.add_argument("--model-dir", type=Path, default=MODEL_DIR)
    args = parser.parse_args()

    try:
        import ctranslate2
        import sentencepiece
    except ImportError as exc:
        raise SystemExit("Install test dependencies: pip install ctranslate2 sentencepiece") from exc

    if not (args.model_dir / "model.bin").is_file():
        raise SystemExit(f"Translation weights not found under {args.model_dir}")
    source_tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(args.model_dir / "source.spm"))
    target_tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(args.model_dir / "target.spm"))
    translator = ctranslate2.Translator(
        str(args.model_dir), device="cpu", compute_type="int8", intra_threads=4
    )
    # Marian expects the source EOS token; without it this model can loop and
    # produce thousands of repeated tokens. Bound output length as a second cap.
    source_tokens = [source_tokenizer.encode(text, out_type=str) + ["</s>"] for text in args.text]
    started = time.perf_counter()
    results = translator.translate_batch(source_tokens, beam_size=4, max_decoding_length=96)
    elapsed = time.perf_counter() - started
    print(json.dumps({
        "model": "gaudi/opus-mt-ja-en-ctranslate2",
        "model_license_card": "Apache-2.0",
        "device": "cpu",
        "compute_type": "int8",
        "elapsed_seconds": round(elapsed, 3),
        "results": [
            {"input": source, "translated": target_tokenizer.decode(result.hypotheses[0])}
            for source, result in zip(args.text, results)
        ],
        "browser_action_executed": False,
    }, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
