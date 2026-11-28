"""Prepare the local runtime and models needed for Windows voice operation."""

import argparse
from pathlib import Path
import subprocess
import sys


LICENSE_URL = "https://huggingface.co/LiquidAI/d1-Omni-2B-GGUF/blob/36707287af55fc9ab03e34bda6a6cc82075499b1/LICENSE"


def _confirm_d1_terms(input_fn) -> bool:
    print(
        "D1 Omni 2B model terms before download:\n"
        "- The model uses Liquid AI's LFM Open License v1.0, separate from Lightbrowse's Apache-2.0 source license.\n"
        "- Commercial use by a legal entity with annual revenue of USD 10 million or more is not granted by this license.\n"
        "- Redistribution, notices, and patent terms also apply.\n"
        f"Review the full license: {LICENSE_URL}"
    )
    return input_fn("Type ACCEPT to agree to the model terms and begin downloading, or anything else to cancel: ").strip() == "ACCEPT"


def main(argv=None, input_fn=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--backend", choices=("cpu", "vulkan"), default="cpu")
    parser.add_argument(
        "--accept-d1-license",
        action="store_true",
        help="explicitly confirm the D1 Omni LFM Open License v1.0 terms without an interactive prompt",
    )
    args = parser.parse_args(argv)
    if not args.accept_d1_license:
        if input_fn is None:
            input_fn = input
        if not _confirm_d1_terms(input_fn):
            print("Setup cancelled before downloads; no assets were requested.", file=sys.stderr)
            return 2
    model_dir = args.model_dir.expanduser().resolve()
    scripts = Path(__file__).resolve().parent
    for name in (
        "download_windows_runtime.py",
        "download_asr.py",
        "download_reazon_asr.py",
        "download_d1_2b.py",
    ):
        print(f"Running {name}", flush=True)
        command = [sys.executable, str(scripts / name), "--model-dir", str(model_dir)]
        if name == "download_windows_runtime.py":
            command.extend(("--backend", args.backend))
        result = subprocess.run(command)
        if result.returncode:
            print(f"Setup stopped at {name} (exit {result.returncode}).", file=sys.stderr)
            return 1
    print(f"Model store ready: {model_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
