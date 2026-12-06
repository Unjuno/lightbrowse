# Runtime and model-store provisioning review (2026-12-06)

## CPU runtime installation and legacy-store migration

The pinned llama.cpp Windows CPU archive was installed first into an empty audit store outside the repository at `D:/CodexData/Lightbrowse/clean-runtime-provision-20261206/`. The installer verified the archive SHA-256 `b2d794fa7587aba29f654d717ff9b73e31caeabf50a7766692903008bbe0855d`, installed the pinned MIT license with SHA-256 `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d`, and the resulting server reported build `12651`, commit `f5e6915c2`.

The existing local model store contained a legacy `llama-runtime-b12651` directory without the installer archive marker or pinned license. The old installer refused to continue. It was not in use by a running server process. The installer now stages and verifies the new archive first, moves the unverified directory to a unique `.unverified-*` sibling without deleting it, installs the pinned runtime, and restores the old directory if the final installation rename fails. The actual existing model store was migrated with this behavior; the prior directory remains preserved for manual review. A subsequent installer run recognized the new marker and returned without downloading again.

The optional Vulkan path was also installed into a separate empty audit store at `D:/CodexData/Lightbrowse/clean-runtime-provision-vulkan-20261206/`. The installer verified both the CPU fallback and Vulkan runtime. The Vulkan archive marker is `d29a16265d26ef7598209caaf1a544cbfa6abe2858c24b0ce4ae6bff87a76f22`; its bundled MIT license hash is `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d`. The server reports build `12774`, commit `171527522`. A second installer run recognized both backends and returned without downloading again. This verifies provisioning and identity, not GPU inference or performance on a clean machine.

## Model assets

- Existing D1 2B weights and multimodal projector passed the exact pinned size/SHA-256 checks. The pinned LFM Open License text also passed its SHA-256 check.
- Whisper-small and ReazonSpeech Japanese snapshots resolved with `HF_HUB_OFFLINE=1` from the already existing local model cache. This confirms the expected cache layout and local resolution, not a fresh download test for those two speech models.
- A completely fresh, combined model setup was not run. Its explicit D1 license acceptance prompt must not be bypassed by the evaluator.

## Tests

- Runtime installer tests: **9 passed**, including preservation of an unverified legacy directory and rollback when replacement fails.
- Full local unittest discovery: **725 tests passed**, with `compileall` successful.
- The exact-source Windows review workflow [47612790383](https://github.com/Unjuno/lightbrowse/actions/runs/47612790383) completed successfully for source `8a9796bb9f97da2577b142b76081ede77ad9584c`. Package build, Qt WebEngine rendering, clean-folder launch, per-user install/launch/uninstall, model-store preservation, and license-material checks passed. The package remains unsigned; see the [exact-source review](windows-review-47612790383.md).

This verifies CPU and optional Vulkan runtime provisioning and existing cached assets. It does not verify fresh ASR/D1 acquisition in a clean Windows profile, Vulkan inference on a clean machine, active microphone privacy in the packaged binary, distribution rights, or signing.
