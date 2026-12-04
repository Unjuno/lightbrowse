# Lightbrowse implementation roadmap

The normative requirements and release gates are in [`docs/specification.md`](docs/specification.md). This roadmap sequences that full scope; later milestones do not replace earlier acceptance requirements.

Current release status is **NOT READY**. See [`docs/evaluation/current-status.md`](docs/evaluation/current-status.md) and the live gate table in [`docs/specification.md`](docs/specification.md#10-evaluation-requirements) for evidence and open gates.

### Release work status — 2026-12-05

| Gate | Latest result | Status |
| --- | --- | --- |
| Held-out browser evaluation | v46 on clean source `1a52be7`: 36/36 local, 14/14 public, 50/50 overall across 12 categories; 0 false completions and 0 invalid traces. | Numeric gate passed for this bounded set |
| Held-out recovery evaluation | v23 on the same clean source: 30/30 recoveries; 0 false completions, invalid traces, invalid faults, or no-progress repeats. | Numeric gate passed for this bounded fault set |
| Browser actions and recovery | Search, forms, text editing, scroll, keyboard, media, and recovery have independent task evidence. A current Japanese TTS homophone case now recovers to an audio-verified ASR alternative and stops after one successful search. | Synthetic and bounded; broader arbitrary-site use remains unproven |
| Windows review package | Exact-source review [47383755279](https://github.com/Unjuno/lightbrowse/actions/runs/47383755279) for `bfe6336` passed: 592-file / 588,992,597-byte unsigned package, locked source suite, WebEngine smoke, clean-folder launch, isolated per-user install/launch/uninstall, uninstaller checks, and 90/90 verified license-material hashes. `main.exe` SHA-256 `9a5be3cbd9f9de640d5023733ad43f4cc8109d830d0ae267729626353a871372`. Commits after evaluated product source `1a52be7` contain documentation only. | Package/install checks pass; unsigned review artifact only |
| Human bilingual speech | No qualifying held-out human command set/results. SAPI and other synthetic microphone checks are development regressions only. | Open |
| Exact-package privacy | Package audit [47383755279](https://github.com/Unjuno/lightbrowse/actions/runs/47383755279) observed 20-second startup with microphone disabled: no sampled endpoints or files in monitored roots. Active microphone, inference, model download, arbitrary browsing, transient network and unmonitored storage remain unmeasured on the package. | Partial; active-use review open |
| Third-party licensing and notices | First-party Apache-2.0 and package notice/source inventories are staged and hash-checked. Distribution eligibility, complete Qt/Chromium source/relink obligations, and model/runtime terms still need final clearance. | Open |
| Trusted signing | No valid trusted code-signing identity is configured; unsigned review build cannot meet the signed release condition. | Open |

The frozen browser and recovery numeric gates pass on the same clean source revision, and the exact-source Windows review package passes build and installation checks. Public release remains **NOT READY** until the human bilingual speech gate, full distribution review, active-use privacy, clean model provisioning, and trusted signing are satisfied. Do not publish a binary while any gate remains open. See the [detailed current evidence](docs/evaluation/current-status.md).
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
