# Lightbrowse implementation roadmap

The normative requirements and release gates are in [`docs/specification.md`](docs/specification.md). This roadmap sequences that full scope; later milestones do not replace earlier acceptance requirements.

Current release status is **NOT READY**. See [`docs/evaluation/current-status.md`](docs/evaluation/current-status.md) and the live gate table in [`docs/specification.md`](docs/specification.md#10-evaluation-requirements) for evidence and open gates.

### Release work status — 2026-12-01

| Gate | Latest result | Status |
| --- | --- | --- |
| Held-out browser evaluation | v16: 36/36 local (100%), 13/14 public (92.9%), 8 categories; zero false completion and invalid model traces. One public page was blocked by Cloudflare and counts as a failure. | Pass for this bounded set |
| Held-out recovery evaluation | v6: 30/30 (100%); zero false completion, invalid traces, invalid faults, or no-progress repeats. | Pass for this bounded fault set |
| Browser actions beyond link selection | Live development smokes: YouTube playback/retry, five local form/editor/media fixtures, and public-page scrolling passed. These are exposed cases and do not add held-out benchmark trials. | Partial; broaden held-out task classes |
| Windows review package | CI run 46490993233 for `55b262b`: 483 source tests; 597 files / 638,871,183 bytes; clean-folder and per-user install/launch/uninstall passed. Exact package opened offline on `about:blank`; 20-second no-microphone probe saw zero established TCP sockets and zero files in monitored isolated paths. `main.exe` is unsigned. | Review build pass; release open |
| Human bilingual speech | No qualifying held-out human command recordings or results. TTS and synthetic microphone regressions are development-only. | Open |
| Exact-package privacy | The startup-only probe is bounded; microphone, ASR/D1, model setup, arbitrary browsing/downloads, transient/UDP connections and complete persistence paths remain unmeasured. | Open |
| Third-party licensing and notices | First-party Apache-2.0 is documented; Qt/Chromium corresponding source, relinking/installation information, binary crosswalk, native notices and model/runtime distribution terms have not been cleared. | Open |
| Trusted signing | Current candidate reports `NotSigned`; no trusted signing identity/service is configured. | Open |

The next engineering work is to preserve the frozen browser/recovery scores, expand independent representative task coverage, and complete repeatable exact-package privacy/install checks. Public release still requires the human bilingual speech gate, full distribution review, final-candidate privacy scope, and trusted signing. Do not publish a binary while any gate remains open.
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
