
# Script index

Run commands from the repository root using `.\.venv\Scripts\python.exe` on Windows. Evaluation data and reports with human audio must remain outside Git.

## Setup and packaging

- `setup_windows_models.py` — provision local model assets after reviewing their terms.
- `download_d1_2b.py`, `download_asr.py`, `download_reazon_asr.py`, `download_translation_model.py` — fetch individual model assets.
- `build_windows.ps1`, `Install-Lightbrowse.ps1`, `Uninstall-Lightbrowse.ps1` — build and manage the Windows app.
- `audit_native_package.ps1`, `audit_windows_package_privacy.ps1`, `verify_package_license_inventory.py` — package audits.
- `create_native_component_crosswalk.py` — hash-binds each packaged native binary to candidate component/notice records; every entry requires manual license review.
- `verify_package_audit_binding.py` — bind a privacy report to the exact CI source, package executable, inventory, and workflow run; this validates provenance, not privacy clearance.

## Browser evaluation

- `create_browser_holdout_v50.py` and `create_recovery_holdout_v27.py` — generators for the latest recorded browser and recovery acceptance sets. Older numbered generators remain for reproducibility; do not treat them as current without checking the status ledger.
- `validate_browser_holdout_manifest.py`, `run_local_browser_evaluation.py`, `score_browser_holdout.py` — validate, execute, and score browser/recovery evaluations.
- `transcript_simulation_smoke.py`, `d1_form_action_smoke.py`, `d1_recovery_smoke.py`, `d1_visual_action_smoke.py` — local development diagnostics; not held-out acceptance.

Historical numbered generators are kept under [`archive/holdout_generators/`](archive/holdout_generators/README.md). They produce the same frozen files under `docs/evaluation/`; their results are historical and must not be overwritten or presented as fresh acceptance evidence.

## Voice evaluation

- `record_voice_holdout.py`, `freeze_voice_holdout.py`, `score_voice_holdout.py` — consented human speech collection, freeze, and scoring.
- `run_voice_holdout.py` — execute a frozen held-out set through production ASR → D1 → browser using local-only pages, then save sanitized outcomes outside the repo.
- `voice_window_smoke.py` — source-tree audio-file replay for focused regression checks.
- `run_idle_audio_evaluation.py` — negative/idle audio replay only; it cannot score positive browser commands.
- `live_tts_microphone_smoke.py` — synthetic speech development regression only.

For release readiness and exact run provenance, use [`docs/evaluation/current-status.md`](../docs/evaluation/current-status.md). Do not use historical generator numbers as current results.

See [`docs/evaluation/README.md`](../docs/evaluation/README.md) for the held-out voice runner and scorer commands. The input manifest and output results must stay outside the repository.
