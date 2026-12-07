# Lightbrowse structural baseline and optimization handoff

Updated: 2026-12-07. This document describes the current implementation baseline. It is not a release approval or a claim of arbitrary-site reliability.

## Product goal

Lightbrowse is a lightweight, single-window desktop browser operated through natural Japanese or English speech. The user states a goal; local D1 Omni chooses the next action from the current browser observation; Lightbrowse validates and executes only that typed choice, observes again, and ends only when an independent verifier confirms the goal or requests clarification. Text injection remains available for deterministic development and evaluation. Speech is hands-free while enabled, with visible transcript/review and an immediate pause control. The product is a general browser, not a YouTube-only controller.

## Structural baseline

| Layer | Responsibility | Entry point |
| --- | --- | --- |
| Desktop UI and lifecycle | Qt window, settings, microphone state, transcript/review, cancellation | `lightbrowse/app.py` |
| Background work | Model setup and browser-goal workers; queued UI/browser request bridge | `lightbrowse/workers.py` |
| Model/runtime lifecycle | Writable model-store resolution, runtime discovery, local inference-server lifecycle | `lightbrowse/model_runtime.py` |
| Audio capture and preprocessing | Local microphone capture, VAD and speech preparation | `lightbrowse/speech.py` |
| Speech recognition | Local Japanese/English ASR routing and transcript quality checks | `lightbrowse/speech.py`, `lightbrowse/app.py` |
| Decision model protocol | D1 request construction, offered-choice parsing, and observation-bound choice helpers | `lightbrowse/d1_protocol.py` |
| Decision model transport | Loopback-only `/v1/systemone` HTTP client and bounded response handling | `lightbrowse/d1_client.py` |
| Decision verification | Independent goal and original-audio field-value checks | `lightbrowse/d1_verification.py` |
| Decision planner | One-step D1 action selection and trace finalization | `lightbrowse/d1_planner.py` |
| Action contract | Enumerate browser-level and page-level actions against one observation | `lightbrowse/browser_actions.py` |
| Agent loop | Observe → D1 decision → validate → execute → fresh observation → recovery | `lightbrowse/agent_loop.py` |
| Page-side scripts | Fixed DOM observation and frame traversal payloads | `lightbrowse/browser_scripts.py` |
| Browser adapter | Qt WebEngine lifecycle, observation dispatch, screenshot and typed-action execution | `lightbrowse/qt_browser.py` |
| Independent completion | Verify observable postconditions, separately from D1's `finish` choice | `lightbrowse/goal_contracts.py`, `lightbrowse/live_goal_verifier.py` |
| Models and setup | Model inventory, consent, download/provisioning, local runtime | `lightbrowse/model_assets.py`, `lightbrowse/asr_assets.py`, `lightbrowse/provisioning.py`, `scripts/setup_windows_models.py` |
| Evaluation | Frozen browser/recovery/voice manifests and scoring tools | `scripts/score_browser_holdout.py`, `scripts/create_recovery_holdout_v39.py`, `scripts/score_voice_holdout.py`, `scripts/validate_browser_holdout_manifest.py` |

The stable `lightbrowse.d1_decision` import path remains as a compatibility facade for the split decision modules. The principal architecture and behavior contract is [`specification.md`](specification.md), with the engine/profile decision recorded in [`architecture/browser-engine.md`](architecture/browser-engine.md). Windows packaging and privacy evidence are indexed in [`evaluation/current-status.md`](evaluation/current-status.md) and [`packaging-windows.md`](packaging-windows.md).

## Current measured baseline

- Browser holdout v66: **50/50** (36 local, 14 public), across 12 categories; zero false completions and invalid traces.
- Recovery holdout v39: **30/30** deliberate injected recovery cases; zero invalid faults, repeated same-observation actions, invalid traces, or false completions.
- These are bounded frozen sets. They do not show arbitrary-web reliability, and the holdouts must not be tuned against or overwritten.
- A fresh isolated model store passed six text-injected production-loop tasks (Japanese/English navigation, Japanese form entry, injected-failure recovery, English scroll, and unrelated Japanese speech with zero actions). See [`current-source-fresh-model-provision-2026-12-06.md`](evaluation/current-source-fresh-model-provision-2026-12-06.md). Text injection is not acoustic evidence.
- Physical speaker-to-microphone checks are mixed. Two targeted synthetic hands-free YouTube search prompts (one English, one Japanese) each reached the independently verified results URL through the selected physical speaker and USB microphone. Other Japanese prompts have asked for clarification, and Japanese repeat behavior has varied. JP/EN conversational speech tests made zero browser actions. These targeted runs do not satisfy human-speech acceptance.
- Earlier complete Windows corresponding-source review: workflow [47626428320](https://github.com/Unjuno/lightbrowse/actions/runs/47626428320), 734 tests passed and the exact-checkout Qt/PySide source companion uploaded. That artifact expires 2027-01-05. It is not a durable source offer or a signed public package.
- Latest detailed completed Windows package/source audit: workflow [47703592182](https://github.com/Unjuno/lightbrowse/actions/runs/47703592182), with a documentation-only package rebuild in [47707913434](https://github.com/Unjuno/lightbrowse/actions/runs/47707913434). Both produced unsigned review artifacts; the detailed report is [here](packaging/windows-review-47703592182.md), and temporary CI artifacts are not durable public delivery.
- Current source commit `94312a518cbf9b5c4986f9cccc572cd040aa4c4e` has **750 passing local source tests**, **73 passing Qt browser integration tests**, and a wheel audit confirming the extracted `browser_scripts.py` ships beside `qt_browser.py`. Windows review workflow [47723069921](https://github.com/Unjuno/lightbrowse/actions/runs/47723069921) is in progress; no package result is claimed yet.
- `scripts/download_asr.py` verifies both pinned multilingual snapshots before reporting success. Clean-profile model setup and inference in the exact package remain unverified.
- Performance optimization is deferred to Gemini. Focus future changes on structural correctness and the remaining release gates.
- 2026-12-07 exact-package follow-up: a separate pinned faster-whisper-base verifier snapshot was missing from the isolated first-setup model store. It was downloaded and resolved alongside the pinned small and Japanese snapshots in an external development model store; this does **not** show that the packaged first-run installer obtains it. The exact review package started with D1 ready and reached microphone-listening state after its external model store was configured. During a physical speaker-to-microphone attempt the package stayed at 0.2% RMS and no request was detected; selecting the USB WASAPI device in the UI was possible, but the app was then closed before a valid acoustic end-to-end result. The package process and loopback `127.0.0.1:9932` listener were stopped/absent afterward. This is a setup/device-selection diagnostic, not speech acceptance or active-use privacy clearance. Details: [`windows-review-47655657366.md`](packaging/windows-review-47655657366.md).
- Multi-field voice-form verification keeps incomplete forms in an intermediate state, validates selected options against the original audio before dispatch, and includes the selected label in the audio-backed postcondition.

The authoritative, timestamped evidence and open blockers are in [`evaluation/current-status.md`](evaluation/current-status.md). Do not copy older counts from historical reports as current values.

## Non-negotiable system invariants

1. **D1 chooses.** Deterministic code may enumerate and validate available actions, enforce schemas/freshness, execute a selected action, and verify outcomes. It must not silently pick a target or substitute a rule-based intent decision when D1 is missing, malformed, or ambiguous.
2. **Observe after every action.** Targets and coordinates are bound to the current observation. Reject stale IDs and stale screenshots; never reuse them without asking D1 against a fresh observation.
3. **Independent completion.** The verifier—not D1's `finish` choice—decides whether the user goal was achieved. Unobservable outcomes remain unverified.
4. **Fail closed on uncertain speech.** Low-quality, conflicting, incidental, or unclear speech must be shown or clarified and cause no page action. Keep audio transient and local; do not persist raw audio, credentials, or unrestricted form/page contents.
5. **No hidden side effects.** Model download requires visible consent; cancellation must prevent queued decisions from executing; closing or pausing releases microphone capture.
6. **Evaluation integrity.** Preserve frozen manifests and results. Tune only on development cases. Changes to decision behavior require a newly frozen, disjoint acceptance set.

## Structural work versus later optimization

This handoff is for a later Gemini optimization pass after the current structural baseline is accepted. Keep structural changes separate from latency/model tuning where possible. Optimization may measure and improve startup, ASR, D1 inference, observation extraction, memory, and packaging size, but it must:

- preserve all invariants above and the user-facing general-browser goal;
- record a before/after end-to-end measurement with hardware, model/runtime versions, task set, repetitions, and latency breakdown;
- replay regression suites and evaluate any decision-affecting change on a new disjoint holdout;
- report quality, latency, memory, and package size separately; never trade away the stated acceptance gates silently;
- make no public release claim from source-level tests, TTS, or repeated prompts.

Do not change model sampling, ASR routing, thresholds, action policy, or evaluation manifests merely to make a benchmark faster or greener. Propose the measured tradeoff and retain a reversible baseline.

## Release gates still open

Structural browser and recovery checks currently pass their frozen numeric gates. Public release remains blocked until all the following are resolved on the same final artifact:

1. **Human speech:** at least 100 held-out human positive commands (50 Japanese and 50 English, two consenting speakers per language, all frozen prompts represented) with at least 95% semantic command success overall and per language; separately, at least 100 human non-command clips with false activation below 1% and zero action for unknown/empty speech. No qualifying held-out positive set has been scored.
2. **Exact-package active privacy:** audit microphone-enabled listening, local inference, browsing, model setup/download, network endpoints, and persistent storage on the packaged candidate. Prior short package probes had the microphone disabled or did not exercise the full path.
3. **First-run setup:** verify clean-profile consent, model download/cancel/retry, setup failure display, and local execution using the exact package. A populated development cache is not evidence of a clean first run.
4. **Redistribution and source:** finish component applicability and notice review; provide durable Qt/Chromium corresponding-source, relink/install instructions and recipient replacement information; clear model/runtime terms. Temporary CI artifacts are not durable delivery.
5. **Signing:** obtain a trusted Authenticode signing identity and verify the final package signature. Current review packages are unsigned.
6. **Final candidate:** freeze one build, rerun acceptance, privacy, install, source/notice and signature checks against that exact artifact before publication.

Do not lower these gates or describe a review artifact as a public release. The user has stated that Gemini will handle later optimization; the project should first keep this structural contract and evidence current.
