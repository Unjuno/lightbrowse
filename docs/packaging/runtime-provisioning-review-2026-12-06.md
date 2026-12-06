# Runtime and model-store provisioning review (2026-12-06)

## CPU runtime installation and legacy-store migration

The pinned llama.cpp Windows CPU archive was installed first into an empty audit store outside the repository at `D:/CodexData/Lightbrowse/clean-runtime-provision-20261206/`. The installer verified the archive SHA-256 `b2d794fa7587aba29f654d717ff9b73e31caeabf50a7766692903008bbe0855d`, installed the pinned MIT license with SHA-256 `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d`, and the resulting server reported build `12651`, commit `f5e6915c2`.

The existing local model store contained a legacy `llama-runtime-b12651` directory without the installer archive marker or pinned license. The old installer refused to continue. It was not in use by a running server process. The installer now stages and verifies the new archive first, moves the unverified directory to a unique `.unverified-*` sibling without deleting it, installs the pinned runtime, and restores the old directory if the final installation rename fails. The actual existing model store was migrated with this behavior; the prior directory remains preserved for manual review. A subsequent installer run recognized the new marker and returned without downloading again.

## Model assets

- Existing D1 2B weights and multimodal projector passed the exact pinned size/SHA-256 checks. The pinned LFM Open License text also passed its SHA-256 check.
- Whisper-small and ReazonSpeech Japanese snapshots resolved with `HF_HUB_OFFLINE=1` from the already existing local model cache. This confirms the expected cache layout and local resolution, not a fresh download test for those two speech models.
- A completely fresh, combined model setup was not run. Its explicit D1 license acceptance prompt must not be bypassed by the evaluator.

## Tests

- Runtime installer tests: **9 passed**, including preservation of an unverified legacy directory and rollback when replacement fails.
- Full local unittest discovery: **725 tests passed**, with `compileall` successful.
- The Windows review package and corresponding-source companion from workflow [47609736355](https://github.com/Unjuno/lightbrowse/actions/runs/47609736355) passed for source `41e341194eeeec9ae5cda5e4f577a354515e5323`, before this runtime-migration code was added. A new package run is required to bind package evidence to the migrated installer.

This verifies the CPU runtime path and existing cached assets. It does not verify fresh ASR/D1 acquisition in a clean Windows profile, active microphone privacy in the packaged binary, distribution rights, or signing.
