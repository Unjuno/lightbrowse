# Lightbrowse handoff for Gemini

Updated: 2026-12-06. This is an implementation handoff, not a claim that Lightbrowse is release-ready.

## Goal

Build a lightweight, single-window desktop browser that accepts natural Japanese and English speech hands-free. The local D1 decision model must choose each browser action from the current observation. The browser executes only that typed choice, observes the result again, and stops only when an independent goal verifier confirms success or asks the user for clarification. Typed instructions remain available for development and recovery. The project is not a YouTube-only controller.

## Current evidence

- Browser acceptance v65: **50/50** on its frozen set (36 local, 14 public; 12 categories), zero false completions and invalid traces; evaluated on source `ebc2a4f`.
- Recovery acceptance v38: **30/30** on its frozen set, zero invalid faults, repeated same-observation actions, invalid traces, and false completions; evaluated on source `ebc2a4f`.
- Latest Windows verification [47629292412](https://github.com/Unjuno/lightbrowse/actions/runs/47629292412) passed **737 tests**, package build, clean install, and the packaged empty-model-store first-run smoke for checkout `c56e32a37eb159d4675e59b19badb8225b98ee1b`. The review package is unsigned; full report: [Windows review 47629292412](packaging/windows-review-47629292412.md).
- Exact-source Windows review [47612790383](https://github.com/Unjuno/lightbrowse/actions/runs/47612790383) passed package build/audit, browser rendering, clean-folder launch, per-user installation/launch/uninstall, Start Menu, model-store preservation, and license-material checks for source `8a9796bb9f97da2577b142b76081ede77ad9584c`. The review executable is **unsigned**.
- Current branch-head code commit `8d5b7472e186c758a90d20a409314751ca4fde38` passed locked tests and the Windows package/privacy-review workflow [47620943392](https://github.com/Unjuno/lightbrowse/actions/runs/47620943392). The uploaded review inventory reports 592 files / 589,152,736 bytes and executable SHA-256 `b7e9706dc730a71fe1bdb3cc76ef501a842b6ac31f081c2b7649f5375b39c07d`. It remains **unsigned and not approved for public distribution**; corresponding-source bundles were not staged on this PR run. The 20-second privacy probe had the microphone disabled, observed no endpoints or files, and does not cover active microphone/inference/model-download use.
- Newer PR workflow [47622173221](https://github.com/Unjuno/lightbrowse/actions/runs/47622173221) completed successfully for the same product code, passed **730 source tests**, and passed packaged render, clean-folder launch, per-user install/launch/uninstall, model-store preservation, and uninstall guard. Its 592-file review package is still unsigned; Qt corresponding-source bundles were not staged, and its 20-second privacy probe disabled the microphone. See [the detailed package report](packaging/windows-review-47622173221.md).
- A repeatable hash-pinned source companion builder now assembles the eight Qt/PySide source archives and exact package notices, recording both the source revision and executable hash. The 701 MB review bundle was independently verified outside Git, but it is not published as a durable project-controlled offer and the relink/install path remains unverified; see [source bundle preparation](packaging/corresponding-source-bundle.md).
- Structural follow-up now makes pinned Qt/PySide source staging unconditional in the Windows package workflow and builds the companion from that run's exact checkout (`git archive`), package notices, and `main.exe` hash. The artifact is set for upload on all successful review runs; local source tests cover this wiring, but Windows CI has not run with this workflow change yet. Its temporary 30-day retention is not durable release hosting.
- That CI path is now verified by Windows run [47626428320](https://github.com/Unjuno/lightbrowse/actions/runs/47626428320): 734 tests passed and the corresponding-source ZIP uploaded successfully (8 Qt/PySide source archives, exact first-party checkout, 90 license/notice files). The bundle SHA-256 is `2b76f5bd19df3bfadf7e417467162e61dc1419e0e3b2876c9d1eb1cfd4394526`, tied to package executable SHA-256 `720fb664cf94271b77f2d67813a34271788153801f6e8b2d181f4f27bc40d4d0`. The artifact is temporary through 2027-01-05, so durable release hosting and legal/relink checks remain open. Details: [Windows review report](packaging/windows-review-47626428320.md).
- Structural first-run state fix: when local D1 startup fails (including an empty model store), the app now clears the ready flag and changes the visible D1 status from `loading` to `unavailable; check local model setup`. The packaged first-run smoke passed in review 47629292412 with an empty model store, visible/enabled setup action, paused microphone, and blank page, without model downloads or non-loopback requests.
- A new isolated model store was provisioned from scratch and the production local-D1 path was exercised with six text-injected cases: Japanese/English navigation, Japanese form entry, injected-failure recovery, English scrolling, and unrelated Japanese speech (ignored, zero browser actions). All intended goal checks passed and choices carried D1 provenance. See [fresh model-store report](evaluation/current-source-fresh-model-provision-2026-12-06.md). This is not acoustic/physical-microphone evidence or a held-out gate.
- The fresh store also passed four generated-WAV routed-ASR/D1 regressions (JP/EN navigation succeeded; JP/EN conversational speech was ignored with zero browser actions). A physical USB-mic/SAPI route was verified: English navigation passed hands-free, unrelated JP/EN speech caused zero actions, and Japanese navigation passed with transcript review. Five repeats of the same Japanese hands-free prompt yielded four navigations and one clarification; do not count this repeated prompt as acceptance. The first Windows-default-input attempt was below threshold (0.2% RMS). Fixed the TTS smoke harness to use the app's configured external ASR store by default; the focused harness suite (5) and voice-evaluation suite (52) pass. See the same [fresh model-store report](evaluation/current-source-fresh-model-provision-2026-12-06.md).
- A local comparison showed llama.cpp 12651 defaults to random seed and temperature 0.80. Fixed seed 42 / temperature 0 made identical generated Japanese WAV input produce identical D1 choices and succeed 3/3, but three physical microphone captures under those settings still split into success, ignored, and clarification. Product settings are unchanged; this is diagnostic evidence, not a quality pass. If you test deterministic sampling, continue to measure real captured input and freeze disjoint acceptance cases; do not treat it as a replacement for ASR/voice work.
- Current source `0fe9b8f` post-ASR transcript simulation passed six structural smoke cases through local D1, Qt WebEngine, and the independent verifier: Japanese and English navigation, form entry, form-entry recovery after an injected transient failure, English scrolling, and unrelated Japanese speech (zero actions). This is text-injection evidence only; it does not assess acoustic ASR or microphone performance. See [the run report](evaluation/current-source-transcript-simulation-0fe9b8f-2026-12-06.md).
- Physical microphone acceptance is **not met**. USB-mic TTS tests verify English hands-free navigation and zero-action JP/EN conversational rejection, but the Japanese hands-free positive asked for clarification; the earlier physical dictation test also exposed an exact-value verification mismatch. No raw audio or transcript was saved.

These are bounded acceptance/regression checks, not proof of arbitrary-site reliability or voice release acceptance. The detailed source-of-truth status is [current-status.md](evaluation/current-status.md), and product requirements are in [specification.md](specification.md).

## Architecture entry points

| Component | Source |
| --- | --- |
| Qt application, UI, microphone lifecycle and wiring | `lightbrowse/app.py` |
| VAD/audio capture and speech preprocessing | `lightbrowse/speech.py` |
| D1 Omni typed-choice adapter and action validation | `lightbrowse/d1_decision.py` |
| Browser action enumeration and typed action contracts | `lightbrowse/browser_actions.py` |
| Observe → decide → execute → observe loop and recovery | `lightbrowse/agent_loop.py` |
| Qt WebEngine observation/execution | `lightbrowse/qt_browser.py` |
| Independent goal contracts/verifier | `lightbrowse/goal_contracts.py`, `lightbrowse/live_goal_verifier.py` |
| Model/runtime setup and consent/provisioning | `lightbrowse/provisioning.py`, `lightbrowse/model_assets.py`, `lightbrowse/asr_assets.py`, `scripts/setup_windows_models.py` |
| Acceptance utilities | `scripts/score_browser_holdout.py`, `scripts/create_recovery_holdout_v38.py`, `scripts/score_voice_holdout.py` |

Start with `docs/specification.md` for invariants, action/observation contracts, privacy expectations, and release thresholds. `AGENTS.md` describes repository workflows; follow it together with project-level test and security requirements.

## Non-negotiable behavior

1. D1 decides the action. Deterministic code may enumerate choices, validate freshness/schema, execute the selected action, and independently verify the goal. It must not silently replace a missing, malformed, or ambiguous D1 decision with a task-specific rule.
2. Take a fresh observation after each action. Bind element IDs and coordinates to that observation; reject stale targets.
3. The independent verifier, not D1's `finish` choice, determines success.
4. Keep audio local and transient. Never store raw audio, credentials, or unrestricted form contents in routine traces. Keep transcript diagnostics content-free unless a user explicitly opts in.
5. Keep the frozen v65/v38 manifests and result files unchanged. Any tuning that touches decision behavior needs newly frozen, disjoint acceptance cases.
6. A failed or uncertain speech request must ask for correction/clarification and perform no browser action. A visible transcript and microphone pause control are required.

## Release work still open

0. **Keep the release gate open for speech/form correctness.** A synthetic English form command collapsed “Big Buck” into “BigBuck”; the app first claimed completion for the resulting exact-field mismatch. Repeating the same D1 audio check did not catch it. The current source compares pinned faster-whisper-small and faster-whisper-base hypotheses and preserves Latin word boundaries in consensus. These are two sizes of the same Whisper model family, so this is a useful disagreement check, not statistically independent evidence. On the reproduced USB-mic case, the models now disagree, so hands-free mode asks for clarification and makes zero browser changes. This fixes the exposed case only; shared recognizer errors and held-out human accuracy remain unmeasured. Review the added model download size/startup cost and run the full multilingual and no-command evaluations. Evidence: [synthetic form dictation evaluation](evaluation/current-source-synthetic-form-dictation-2026-12-06.md#follow-up-correlated-audio-approval-caused-false-completion).
1. Fix and independently measure the physical mic → ASR → D1 → action path. The latest smoke reached D1 but clarified instead of acting; do not call this an acoustic or voice pass.
2. Meet the specification's held-out bilingual human positive-command and separate negative-speech gates using data whose terms permit the intended evaluation. TTS and read-speech corpora are development/regression evidence only.
3. Audit active listening, inference, browsing, network endpoints, and storage on the exact final package with the microphone enabled.
4. Verify clean-profile first-run model consent and download/setup; current local model caches are not proof of a fresh install.
5. Complete binary/component license applicability, durable Qt/Chromium corresponding-source and recipient replacement/relink information, Microsoft runtime terms, and D1/runtime distribution terms.
6. Obtain trusted Windows signing. The current review package is `NotSigned`.
7. Build and rerun all acceptance/release checks on the exact same final artifact before publishing.

Do not weaken the thresholds in `specification.md` or describe a review package as a public release.

## Optimization handoff

The user prioritizes completing and preserving the system structure before deeper optimization. Treat this repository state as the structural baseline for a later Google/Gemini optimization pass. Preserve the model-led action boundary, fresh observation after each action, independent goal verification, and fail-closed voice handling. Any latency or model change must be measured against the frozen gates and then a new disjoint evaluation set; do not substitute rules for D1 or mark the release ready from these targeted regressions.

## Useful local checks

From the repository root on Windows:

```powershell
.\.venv\Scripts\python -m unittest discover -v
git diff --check
```

The documented release workflow and individual benchmark commands live in `docs/evaluation/current-status.md`, `docs/packaging-windows.md`, and the referenced `scripts/`. Use generated/in-memory speech for repeatable development checks. For physical mic checks, report only stage/status and aggregate level by default; do not print or persist recognized text.

## Repository/review context

- Repository: `Unjuno/lightbrowse`
- Working branch at handoff: `codex/search-phrase-fix-20261205`
- Last committed branch head: `753166c1c9d5f46736e85876ef473f43cbaaecf4` (`ci: stage corresponding sources for Windows reviews`). The Windows review report documents build checkout `29398c2e8743cfc524cb85ae8ef0d1ff7751fb12` and its verified artifacts.
- Latest Windows review run: [47620943392](https://github.com/Unjuno/lightbrowse/actions/runs/47620943392); earlier checked-in review report: [windows-review-47612790383.md](packaging/windows-review-47612790383.md)
- Human dataset terms review: [human-speech-dataset-review-2026-12-06.md](evaluation/human-speech-dataset-review-2026-12-06.md)
- Latest physical mic diagnostic: [current-source-physical-speaker-mic-smoke-2026-12-06.md](evaluation/current-source-physical-speaker-mic-smoke-2026-12-06.md)
