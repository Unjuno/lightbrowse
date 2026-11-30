# Lightbrowse implementation roadmap

The normative requirements and release gates are in [`docs/specification.md`](docs/specification.md). This roadmap sequences that full scope; later milestones do not replace earlier acceptance requirements.

Current release status is **NOT READY**. See [`docs/evaluation/current-status.md`](docs/evaluation/current-status.md) and the live gate table in [`docs/specification.md`](docs/specification.md#10-evaluation-requirements) for evidence and open gates.

### Release work status — 2026-11-30

| Gate | Latest result | Status |
| --- | --- | --- |
| Frozen browser evaluation | v14: 34/36 local (94.4%), 12/14 public (85.7%), 8 categories, zero false completion | Pass for the frozen set |
| Frozen recovery evaluation | v5: 30/30, zero invalid traces/repeats/false completion | Pass for the frozen set |
| Source suite and Windows package | CI run 46355517947: 467 tests; unsigned package, Qt stage, packaged smoke, per-user install/launch/uninstall pass | Pass for review build |
| Human bilingual speech | Four acoustic-loop TTS regressions passed, but no qualifying held-out human set | Open |
| Current Windows release artifact | CI artifact 15349760332 inventory/hash verified; exact-package no-microphone startup/storage probe completed | Open: full privacy scope and release clearance |
| Privacy and redistribution | Narrow package probe completed; native scan found a PortAudio notice missing from the inspected artifact; source stager now includes a hash-pinned notice, pending a fresh package. Full runtime audit and Qt/Chromium/native/model source/notice review remain unfinished | Open |
| Trusted signing | No Code Signing EKU certificate or configured signing service in the environment | Open |

The next engineering work should preserve the passing frozen browser/recovery gates and validate the exact release candidate. Completion still depends on a qualifying human speech set, final-package privacy/install evidence, completed distribution review, and a trusted signing identity. Do not publish a binary while any of those gates remains open.

## Milestone 0 — Reproducible project and specification

- Keep the user goal, always-listening interaction, local inference, model-led decisions, and final release gates in the system specification.
- Add dependency declarations, a reproducible Windows setup, and a minimal launch command.
- Record actual versions and model/runtime provenance used for verification.

**Exit evidence:** clean Windows environment can install dependencies, launch the app, and run the automated suite.

## Milestone 1 — Browser observation and action surface

- Launch a single-view PySide6/Qt WebEngine browser with address entry and basic navigation.
- Capture a current screenshot plus bounded DOM/accessibility observations with fresh target IDs and viewport coordinates.
- Implement typed browser actions for navigation, click, text editing, keys, scrolling, form controls, and media controls.

**Exit evidence:** local pages and normal public pages show correct observations; supported actions have observable postconditions and stale targets are rejected.

## Milestone 2 — D1 Omni decision loop

- Run D1 Omni locally and provide the user goal, fresh screenshot/DOM state, offered actions, and previous action result.
- Require D1's structured response to select one next action or request clarification.
- Keep task-specific routing and deterministic action selection out of production code.

**Exit evidence:** a trace proves each selected action came from a local D1 response; changed page state and candidate ordering can change the model decision; malformed output pauses or retries without a rule-based guess.

## Milestone 3 — Observe, verify, and recover

- Re-observe after every action and independently check goal completion.
- Feed stale-target, no-progress, and wrong-action outcomes back into D1 for recovery.
- Bound loops by configurable action/time budgets and never trust a model `finish` without verification.

**Exit evidence:** successful tasks stop on verified state; deliberate wrong choices recover or visibly ask the user; no repeated stale action is treated as progress.

## Milestone 4 — Always-on local voice pipeline

- After microphone permission is granted, start microphone waiting automatically when the browser enters its active listening state; use local VAD and Japanese-capable local ASR.
- Show a transcript users can edit, cancel, or submit without a push-to-talk key.
- Make microphone pause/stop immediate and ensure speech and raw audio are not persisted or sent to cloud services.
- Keep audible assistant responses opt-in.

**Exit evidence:** repeatable synthetic/Hugging Face audio evaluation and user-visible live microphone testing cover recognition, corrections, unknown speech, latency, and false activations.

## Milestone 5 — General browser task evaluation

- Cover navigation/search, result selection, text entry/editing, forms, keyboard actions, scrolling, media controls, multi-step goals, and recovery.
- Use separate development, validation, and held-out cases, including candidate-order changes and visual targets.
- Report local reproducible tasks separately from public web tasks and include action traces, false completion, latency, and recovery.

**Exit evidence:** every benchmark gate in the specification passes without rule-based answer selection or task-specific shortcuts.

## Milestone 6 — Privacy, packaging, and release readiness

- Verify off-the-record session cleanup, microphone lifecycle, lack of audio persistence/network upload, and log redaction.
- Build and launch from a clean Windows environment; verify the packaged browser and media behavior.
- Keep the first-party source under Apache-2.0 and inventory Qt, Chromium, codec, model, runtime, and packaging licenses/notices before distribution.

**Exit evidence:** all specification release gates have current evidence and a separate Windows machine can install and run the documented build.
