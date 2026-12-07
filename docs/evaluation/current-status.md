# Current release status

**Decision: NOT READY for public release.** This page is the authoritative summary; dated run details remain in the [historical evaluation log](history.md).

## Latest measured evidence

- **Browser goals:** frozen v50 passed 50/50 (36 local, 14 public; 12 categories), with zero false completions and invalid traces. This bounded run used clean source `06cbe7d`; it does not prove arbitrary-site reliability.
- **Recovery:** frozen v27 passed 30/30 with zero invalid faults, repeated no-progress actions, invalid traces, or false completions. This is the bounded fault set on the same source revision.
- **Current-tree browser/recovery rerun:** v46 passed 50/50 and v23 passed 30/30 on revision `769506a52c6b2851fd956ac20a59fd9157503c84`, with D1 Omni 2B Q8_0. The run records `source_dirty: true`, so it is regression evidence rather than clean-tree acceptance. Result paths and hashes are in the [historical log](history.md#2026-12-07-current-tree-browser-and-recovery-reruns).
- **Voice development smoke:** one synthetic Japanese TTS form-entry command passed through file injection, production ASR, D1, browser dispatch, and independent local-fixture verification. ASR was about 3.4 seconds and end-to-end about 5.3 seconds. This is a regression check, not human speech acceptance.
- **Current fixture-contract probe:** one newly synthesized Japanese prompt failed to finish the requested field entry (3 clicks, then clarification; ASR edit distance 6/15). One English prompt dispatched `type_text`, but wrote `spring letter` where the frozen task expected `Spring Letter`; independent verification rejected it (ASR edit distance 4/38). Both used local pages and synthetic SAPI audio, and count only as development diagnostics.
- **Windows review package:** workflow [47773299671](https://github.com/Unjuno/lightbrowse/actions/runs/47773299671) built exact source `a4f9f2e27f97df23715272fc7597aea670007c01`; the 592-file / 589,019,733-byte package passed CI build, source suite, install and selected audits. `main.exe` SHA-256 is `95fb3934322caab780f146ea72d2f69be4d5a0f42f8c07499ad1db53496bfca0`; Authenticode is `NotSigned`.
- **Current-package startup probe:** the same run's exact executable ran 20 seconds with the microphone disabled, closed normally, and recorded no sampled process endpoints or files in isolated monitored roots. It did not exercise listening, ASR/D1, provisioning, browsing, transient connections, or unmonitored storage; it is not active-use privacy clearance.
- **Active-use package diagnostic:** run `47743190570` lasted 90 seconds with a pre-existing model store. The selected microphone was not verified, peak signal was 0.2% RMS, and the app did not reach the Python Downloads page. A 1-byte D1 lock file remained after exit. The package executable hash matched the CI summary, but the privacy report's source commit (`920c6dd…`) contradicted the package summary (`f844881…`); do not count this report as exact-source privacy evidence.
- **Fresh-store provisioning diagnostic:** ASR assets were present, but the pinned llama.cpp runtime was not installed in the clean model store. This does not prove the installed package's first-run setup completes.

## Open release gates

| Gate | Current state |
| --- | --- |
| Held-out human Japanese and English command speech | **Open.** The end-to-end runner and 50 local browser-state contracts are implemented, but no qualifying positive human command set has been collected or frozen. The latest one-per-language synthetic probe failed both exact fixture contracts. Synthetic and read-speech data do not count. |
| Active-use privacy on the exact candidate package | **Open.** The exact package has a successful no-microphone startup probe, and its privacy report is bound to the run, source, executable, and full package inventory. The prior active-use report remains invalid (unverified mic, pre-existing model store, lock residue, conflicting source commit). Continuous listening, inference, provisioning, real browsing and expanded network/storage capture still need an exact-package run. |
| Redistribution and notices | **Open.** The current CI artifact contains a hash-bound candidate crosswalk for all 115 native files, with zero unresolved/ambiguous rows; all rows remain explicitly unreviewed. Qt/Chromium source and relink duties, model terms, native component terms, and runtime eligibility still need final clearance. |
| Clean-machine model provisioning | **Open.** First-run setup in the installed package is not verified; a clean-store diagnostic found ASR files but no pinned llama.cpp runtime. |
| Trusted Windows signing | **Open.** Reviewed binaries were `NotSigned`; no trusted signing identity is configured. |

Do not publish a binary while any gate remains open. Keep frozen acceptance data immutable; tune only with separate development data, then freeze a disjoint set before a new acceptance run.

## Working tree evidence

The 2026-12-07 work identified the missing positive human-voice evaluation runner and exercised synthetic file-backed commands. A follow-up review found no newly eligible bilingual positive-command corpus; see the [voice dataset review](voice-dataset-review.md). See the [voice collection protocol](voice-collection-protocol.md) for runner usage and data boundaries. All 50 positive prompts now have fixed machine-readable page-state contracts; the freezer pins their catalog hash, and the scorer requires matching evidence and rejects false completions. The new `scripts/run_voice_holdout.py` runner validates human-origin metadata, the held-out manifest and audio hashes, replays each item through the source-tree voice path using a local fixture server, and saves only sanitized outcomes outside Git. Workflow [47773299671](https://github.com/Unjuno/lightbrowse/actions/runs/47773299671) passed its full Windows suite and exercised the package/report binding and crosswalk generation on the exact 592-file artifact. The current local full source suite also passes **701 tests**. This still does not close human voice, active-use privacy, redistribution, clean-machine model provisioning, or signing gates. Detailed prior evidence, hashes, and run provenance are in [history.md](history.md).

This source-suite result does not validate the human-voice thresholds, full active-use privacy, or the exact Windows release package.
