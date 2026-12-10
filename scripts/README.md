# Script index

Run commands from the repository root. On Windows, use `.\.venv\Scripts\python.exe` for Python tools. Human recordings, consent records, and full traces stay outside Git. Sanitized, provenance-bound score summaries may be checked in under `docs/evaluation/data/` as documented there.

## Setup and model assets

| Script | Purpose |
| --- | --- |
| `setup_windows_models.py` | Consent-gated setup for pinned D1, ASR, and runtime assets. |
| `download_d1_2b.py`, `download_asr.py`, `download_reazon_asr.py`, `download_translation_model.py`, `download_windows_runtime.py` | Download or install individual model/runtime assets. |
| `prepare_pcm_asr.py` | Prepare PCM audio inputs for ASR evaluation. |

## Windows build and package review

| Script | Purpose |
| --- | --- |
| `build_windows.ps1`, `Install-Lightbrowse.ps1`, `Uninstall-Lightbrowse.ps1` | Build and locally install/remove the Windows app. |
| `prepare_qtwebengine_source_asset.ps1`, `stage_windows_webengine_sdk.ps1` | Stage source and SDK materials used by the Windows review workflow. |
| `stage_python_license_materials.py` | Stage Python dependency license files and pinned native-runtime notice candidates into a package inventory. |
| `audit_native_package.ps1`, `audit_windows_package_privacy.ps1` + `ProcessTree.psm1`, `audit_source_voice_smoke.ps1` | Inspect packaged binaries, package behavior and post-close helper processes, and source audio smoke behavior. Keep the process-tree module beside the package privacy script. |
| `create_native_component_crosswalk.py`, `verify_package_license_inventory.py` | Inventory native files and bind them to candidate license/notice records. Crosswalk entries still require human review. |
| `verify_package_audit_binding.py`, `verify_windows_package_artifact.py` | Bind a privacy report to the exact source/package/inventory/CI run, or compare a downloaded artifact ZIP and every package member against its published digest and CI inventory. These checks verify evidence identity, not privacy or distribution clearance. |

For an independently downloaded Windows workflow artifact, run `verify_windows_package_artifact.py` with the GitHub artifact digest and byte count, the inventory CSV, the package-root prefix, and any expected workflow metadata entries. The verifier reads package members directly from the ZIP; it does not extract or execute them. Use paths and identity values from the same workflow run; the release status ledger links the latest verified run and the historical log preserves older examples.

```powershell
$packageZip = 'D:\CodexData\Lightbrowse\package.zip'
$inventory = 'D:\CodexData\Lightbrowse\audit\lightbrowse-review-package-inventory.csv'
$artifactSha256 = 'replace-with-the-GitHub-artifact-digest'
$artifactBytes = 0 # replace with the GitHub artifact size in bytes

.\.venv\Scripts\python.exe scripts\verify_windows_package_artifact.py `
  $packageZip `
  $inventory `
  --artifact-sha256 $artifactSha256 `
  --artifact-bytes $artifactBytes `
  --package-prefix lightbrowse-release-candidate/Lightbrowse.dist/ `
  --allow-control-entry lightbrowse-review-package-inventory.csv `
  --allow-control-entry lightbrowse-review-package-summary.txt
```

## Browser task evaluation

| Script | Purpose |
| --- | --- |
| `create_browser_release_holdout_v52.py` | Freeze a new 50-case browser acceptance set from an external v51 template. Keep both input and output outside Git; the output must be a new path and is validated before model execution. |
| `create_recovery_holdout_v45.py` | Freeze a new 30-case wrong-page recovery acceptance set. Keep the manifest outside Git and audit it against prior manifests before running D1. |
| `audit_browser_holdout_disjointness.py` | Fail-closed overlap audit for a proposed browser or recovery manifest against prior manifest roots. |
| `validate_browser_holdout_manifest.py`, `run_local_browser_evaluation.py`, `score_browser_holdout.py` | Validate, execute, and score browser/recovery tasks. |
| `d1_browser_smoke.py`, `d1_action_selection_smoke.py`, `d1_form_action_smoke.py`, `d1_recovery_smoke.py`, `d1_visual_action_smoke.py`, `d1_form_smoke.py`, `d1_flat_form_choice.py`, `d1_negative_set.py`, `d1_public_scroll_smoke.py`, `d1_url_playback_smoke.py` | Focused local D1/browser diagnostics; not held-out acceptance runs. `d1_action_selection_smoke.py` checks the real local model's selection from competing page/media choices without opening a browser or microphone. |
| `voice_fixture_pages.py` | Serve local pages used by controlled browser/voice evaluations. |

## Speech and model diagnostics

| Script | Purpose |
| --- | --- |
| `record_voice_holdout.py`, `freeze_voice_holdout.py`, `run_voice_holdout.py`, `score_voice_holdout.py` | Collect consented human speech, freeze a manifest, run the positive held-out pipeline, and score sanitized results. |
| `run_idle_audio_evaluation.py`, `freeze_hf_idle_manifest.py`, `freeze_fleurs_idle_manifest.py` | Prepare and evaluate negative/idle audio only; these cannot establish positive command accuracy. |
| `voice_window_smoke.py`, `live_tts_microphone_smoke.py`, `transcript_simulation_smoke.py`, `asr_command_smoke.py` | Development regressions using audio files, synthetic speech, or injected transcripts; not human acceptance. |
| `evaluate_hf_asr_manifest.py`, `evaluate_reazonspeech_manifest.py`, `evaluate_routed_asr_manifest.py`, `hf_audio_negative_batch.py`, `human_audio_negative_vad_batch.py` | Evaluate ASR/negative audio manifests. Check each tool's input-data and output-path requirements before use. |
| `hf_audio_d1_direct.py`, `hf_audio_d1_smoke.py`, `hf_translation_smoke.py` | Focused Hugging Face audio, D1, and translation diagnostics. |
| `evaluation_provenance.py`, `model_decision_attestation.py`, `model_trace.py` | Record/check evaluation provenance and model-decision diagnostics. |

## Historical material

Numbered generators superseded by the current manifests are in [`archive/holdout_generators/`](archive/holdout_generators/README.md). They remain for reproducibility. Do not overwrite frozen files or present historical results as fresh acceptance evidence.

For current release readiness and run provenance, use [`docs/evaluation/current-status.md`](../docs/evaluation/current-status.md). The evaluation protocols and held-out runner details are in [`docs/evaluation/README.md`](../docs/evaluation/README.md); packaging decisions are indexed in [`docs/packaging/README.md`](../docs/packaging/README.md).
