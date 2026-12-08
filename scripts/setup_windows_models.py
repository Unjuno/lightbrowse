"""Prepare the local runtime and models needed for Windows voice operation."""

import argparse
from pathlib import Path
import subprocess
import sys

from lightbrowse.provisioning import SETUP_SCRIPTS
from lightbrowse.asset_terms import ASSET_TERMS_TEXT


def _confirm_d1_terms(input_fn) -> bool:
    print(ASSET_TERMS_TEXT)
    return input_fn(
        "Type ACCEPT to accept the D1 model terms and begin downloading the listed assets, or anything else to cancel: "
    ).strip() == "ACCEPT"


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
    for name in SETUP_SCRIPTS:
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
