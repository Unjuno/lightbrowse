# Script index

Scripts stay at the repository root because tests, packaging rules, and documented commands reference these stable paths. See the [repository layout guide](../docs/repository-layout.md) before moving files. Do not move or delete historical generators without updating references and preserving provenance.

## Main maintenance commands

| Purpose | Entry points |
| --- | --- |
| Install pinned local models/runtime | `setup_windows_models.py`; lower-level downloads: `download_d1_2b.py`, `download_asr.py`, `download_reazon_asr.py`, `download_windows_runtime.py` |
| Build and install Windows app | `build_windows.ps1`, `Install-Lightbrowse.ps1`, `Uninstall-Lightbrowse.ps1` |
| Run source browser evaluation | `run_local_browser_evaluation.py`, `score_browser_holdout.py`, `validate_browser_holdout_manifest.py` |
| Run speech evaluation | `freeze_voice_holdout.py`, `score_voice_holdout.py`, `run_idle_audio_evaluation.py`, `evaluate_routed_asr_manifest.py` |
| Review package contents | `verify_package_license_inventory.py`, `audit_native_package.ps1`, `audit_windows_package_privacy.ps1`, `build_corresponding_source_bundle.py` |

## Historical and focused diagnostics

- `create_browser_holdout_v*.py` and `create_recovery_holdout_v*.py` preserve generators for specific frozen evaluation versions. The highest version is not automatically an unexposed acceptance set; see manifest hashes and exposure notes in `docs/evaluation/current-status.md`.
- `*_smoke.py`, `d1_*`, `hf_*`, and `prepare_*` are focused diagnostics. They are not substitutes for frozen scoring or release acceptance.
- `audit_*` and `verify_*` scripts support source/package checks; consult `--help` or the corresponding packaging report before use.

Generated models, recordings, benchmark outputs, and package builds belong outside Git or in ignored local directories. Do not commit raw audio or user data.

