# Browser and recovery acceptance, fresh holdout v65/v38

Run date: 2026-12-06 (Asia/Tokyo)  
Product source measured: `ebc2a4f91b7737d914cd436cc8411a41f84a6f58`  
Model: local `d1-Omni-2B-Q8_0.gguf` through `http://127.0.0.1:9932/v1/systemone`; hierarchical strategy; microphone intent gate disabled because these are explicitly injected text tasks.

## Frozen browser tasks

The browser manifest was frozen before execution at SHA-256 `0a7c1206647a0a8e02e9da018f13b81ee08fbe0f33ba0e2a2efe954de388bde5`. It contains 50 tasks across 12 categories, globally checked against prior frozen goals. The manifest is [browser-release-held-out-v65.json](browser-release-held-out-v65.json).

- Local: **36/36 (100%)**
- Public, read-only: **14/14 (100%)**
- False completions: **0**
- Invalid D1 traces: **0**
- Overall: **50/50**, scorer passed.

The cases include form/text entry, selection, scrolling, direct navigation, back/forward history, keyboard actions, public navigation/links/scroll, unsent public form entry, YouTube search and video playback. Public actions and independent page-state checks were bounded by the frozen manifest. No public form was submitted.

Result JSON: [browser-release-held-out-v65-results.json](browser-release-held-out-v65-results.json), SHA-256 `e46d33c880242b669917d830b8c5251eec2602fd0fa7aae00af90fc2602788b5`.

## Frozen recovery tasks

The independent wrong-page recovery manifest was frozen before model execution at SHA-256 `984b706b9fd585a14257c827415d6a9431e75f688647b94f28b0f04c5cf7eb6c`. It contains 30 new goals and destination details. See [recovery-held-out-v38.json](recovery-held-out-v38.json).

- Recovered and independently verified: **30/30 (100%)**
- Invalid injected faults: **0**
- Identical repeated actions on the same observation: **0**
- Invalid model traces: **0**
- False completions: **0**
- Scorer passed.

Result JSON: [recovery-held-out-v38-results.json](recovery-held-out-v38-results.json), SHA-256 `f76abe7c668405e9b4440edb7ecd84b3adea29829c1eeee76bb06fe8974168ba`.

## Interpretation and remaining gates

This run meets the user-set browser threshold (at least 90% local, 80% public, zero false completions) and recovery threshold (at least 24/30, zero false completions) on a fresh post-fix pair. The previously exposed v64/v37 regression cases are not used as substitutes. The full Python suite also passed **710 tests** before this measured run.

This is **not a release approval**. The browser suite uses text injection and does not measure microphone-origin intent classification. Human-spoken Japanese and English acceptance data remains absent, so the 95% semantic-accuracy and under-1% false-activation gates remain open. Synthetic speech checks remain development regressions only. Windows signing is unavailable on this machine (no valid signing certificate with private key), and the GitHub repository has no signing secret. Component-specific redistribution terms and durable Qt/Chromium corresponding-source and replacement/relink delivery are still not cleared; see [license review](../packaging/license-review.md) and [privacy review](../packaging/privacy-review.md). The Windows package workflow is still being checked and cannot convert those open gates into a pass.
