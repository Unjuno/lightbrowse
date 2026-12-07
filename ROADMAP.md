# Lightbrowse implementation roadmap

The normative requirements and release gates are in [`docs/specification.md`](docs/specification.md). This roadmap sequences that full scope; later milestones do not replace earlier acceptance requirements.

Current release status is **NOT READY**. See [`docs/evaluation/current-status.md`](docs/evaluation/current-status.md) and the live gate table in [`docs/specification.md`](docs/specification.md#10-evaluation-requirements) for evidence and open gates.

### Release work status — 2026-12-07

| Gate | Latest result | Status |
| --- | --- | --- |
| Held-out browser evaluation | v66: 36/36 local, 14/14 public, 50/50 overall across 12 categories; 0 false completions and 0 invalid traces. | Numeric gate passed for this bounded set |
| Held-out recovery evaluation | v39: 30/30 deliberate recoveries; 0 false completions, invalid traces, invalid faults, or same-observation repeats. | Numeric gate passed for this bounded fault set |
| Browser actions and recovery | Search, navigation, forms, text editing, scroll, keyboard, media, multi-step goals, and injected-failure recovery have D1-selected action and independent verifier evidence. | Structure and frozen numeric gates pass; arbitrary-site behavior remains unproven |
| Latest Windows review package | Latest completed workflow [47707913434](https://github.com/Unjuno/lightbrowse/actions/runs/47707913434) passed 750 tests and rebuilt the unsigned review package for PR commit `b1652f39c82aa383ed24c4b8630012110ad30efe`. Current PR commit `94312a518cbf9b5c4986f9cccc572cd040aa4c4e` passed 750 local source tests and is under Windows review in workflow [47723069921](https://github.com/Unjuno/lightbrowse/actions/runs/47723069921); its package result is pending. See the [latest detailed package report](docs/packaging/windows-review-47703592182.md) for the preceding implementation commit. | Prior review build passes; current build pending; human speech, active privacy, complete model setup, legal clearance, durable source delivery, and signing remain open |
| Fresh source-level model-store setup | Empty external store received pinned multilingual/Japanese ASR assets and CPU runtime; all three recognizers initialized offline. D1 was not fetched because its license acceptance was not performed. See [report](docs/packaging/fresh-model-store-review-2026-12-07.md). | Partial: D1 terms/model, packaged setup, clean-profile inference remain open |
| Human bilingual speech | No qualifying held-out human positive command set/results. Physical microphone and synthetic speech trials are diagnostic regressions only. | Open |
| Exact-package privacy | Latest complete package audit ran with microphone disabled. Active microphone, inference, model download, arbitrary browsing, transient network, and unmonitored storage remain unmeasured on the package. | Open |
| Third-party licensing and notices | Package notice/source inventories are staged and hash-checked. Distribution eligibility, complete Qt/Chromium source/relink obligations, durable source offer, and model/runtime terms still need final clearance. | Open |
| Trusted signing | No trusted code-signing identity is configured; review builds are unsigned. | Open |

The frozen browser and recovery numeric gates pass for their bounded task sets. Workflow [47707913434](https://github.com/Unjuno/lightbrowse/actions/runs/47707913434) passed **750 tests** and rebuilt an unsigned Windows review package for PR commit `b1652f39c82aa383ed24c4b8630012110ad30efe`; the source bundle is temporary. The current PR commit is `94312a518cbf9b5c4986f9cccc572cd040aa4c4e`; its Windows review in workflow [47723069921](https://github.com/Unjuno/lightbrowse/actions/runs/47723069921) is still in progress. A prior exact-package microphone attempt did not verify acoustic end-to-end behavior. Performance optimization is deferred to Gemini per the project owner's direction. Public release remains **NOT READY** until the human bilingual speech gate, full distribution review, active-use privacy, clean model provisioning, durable source delivery, and trusted signing are satisfied. Do not publish a binary while any gate remains open. See the [detailed current evidence](docs/evaluation/current-status.md).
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
