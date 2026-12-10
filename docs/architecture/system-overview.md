# System architecture overview

This page describes the current source layout and intended runtime boundaries. The [system specification](../specification.md) is normative; this diagram is a navigation aid, not evidence that every release gate has passed. Current implementation gaps are listed in [release status](../evaluation/current-status.md).

## Runtime flow

```mermaid
flowchart LR
  Mic[Microphone] --> VAD[Voice activity detection\nlightbrowse/speech.py]
  VAD --> ASR[Japanese / English ASR\nlightbrowse/speech.py]
  ASR --> UI[Editable transcript and controls\nlightbrowse/app.py]
  UI --> Worker[Browser-goal and asset workers\nlightbrowse/app_workers.py]
  Worker --> Intent[D1 intent decision\nlightbrowse/d1_decision.py]
  Intent -->|approved request| Loop[Bounded observe-decide-act loop\nlightbrowse/agent_loop.py]
  Loop --> Offers[Typed action candidates\nlightbrowse/browser_actions.py]
  Offers --> Planner[D1 decision preparation\nlightbrowse/d1_decision.py]
  Planner --> D1[D1 action-family and exact-action selection\nlightbrowse/d1_action_selection.py]
  D1 --> Finalizer[Validate dictated values and visual references\nlightbrowse/d1_action_finalizer.py]
  Finalizer --> Validate[Validate type, target, observation freshness]
  Validate --> Browser[Qt WebEngine adapter\nlightbrowse/qt_browser.py]
  Browser --> PageJS[Bounded page-side observation scripts\nlightbrowse/qt_page_scripts.py]
  Browser --> Loop
  Loop --> Verify[Independent goal check\nlightbrowse/goal_state_verifier.py]
  Verify -->|not achieved| Loop
  Verify -->|achieved or user needed| UI
  Setup[Consent and local asset provisioning\nscripts/setup_windows_models.py] --> Models[Local model store]
  Models --> ASR
  Models --> D1
  D1Server[Local D1 server lifecycle\nlightbrowse/model_server.py] --> D1
```

## Component ownership

| Component | Source | Owns | Must not own |
| --- | --- | --- | --- |
| Desktop window and task lifecycle | `lightbrowse/app.py` | UI state, microphone lifecycle, and Qt-thread bridging | Owning background task logic, local server process policy, selecting a page target, or treating model completion as proof |
| Background task workers | `lightbrowse/app_workers.py` | D1-backed bounded browser loop, Qt request bridge, spoken-field verification, and local asset provisioning task | Direct widget access, page observation/execution, or deciding the goal is complete without the verifier |
| Local D1 server lifecycle | `lightbrowse/model_server.py` | Loopback endpoint configuration, runtime selection, cross-process startup lock, server lifecycle, and loaded-model identity check | Prompt construction, page interpretation, or selecting browser actions |
| Speech pipeline | `lightbrowse/speech.py` | VAD, language detection, local ASR, Japanese cross-check, transient audio handoff | Browser actions or persisted raw audio |
| ASR asset resolution | `lightbrowse/asr_assets.py` | Selecting the pinned English and Japanese ASR snapshots and rejecting incomplete stores | Downloading assets, accepting licenses, or silently substituting an unpinned model |
| D1 asset identity | `lightbrowse/model_assets.py` | Resolving the supported D1 model/projector filenames and checking artifact size/hash | Downloading weights, accepting terms, or starting the inference process |
| D1 request construction | `lightbrowse/d1_requests.py` | Bounded page/action context, screenshot/audio attachment, candidate diversity, URL redaction, and spoken-value preflight requests | Calling the model, selecting a browser action, or deciding task completion |
| Decision preparation | `lightbrowse/d1_decision.py` | Preparing the current observation, offered action set, recovery context, and voice-approval context for a single decision | Request transport, response-contract validation, post-selection speech/visual checks, or inventing actions absent from the offered choices |
| D1 action selection | `lightbrowse/d1_action_selection.py` | Asking D1 to choose an offered operation family and exact action, then mapping the validated choice ID back to that action | Preparing browser actions, executing actions, or deciding task completion |
| Voice decision prompts | `lightbrowse/d1_voice_prompts.py` | Maintaining the bilingual continuous-microphone intent and transcript-fidelity questions | Calling D1, approving requests, interpreting page state, or dispatching browser actions |
| Transcript value comparison | `lightbrowse/d1_transcript_values.py` | Exact comparison of proposed form/search/URL values with the recognized request and its alternatives | Approving audio fidelity or choosing/dispatching a browser action |
| Screenshot target confirmation | `lightbrowse/d1_visual_confirmation.py` | Detecting visual references and asking D1 to confirm a proposed screenshot-referenced click before returning it | Choosing the original browser action, dispatching clicks, or declaring task completion |
| Selected-action checks | `lightbrowse/d1_action_finalizer.py` | Checking dictated values against the original audio and applying post-selection checks before returning an action | Choosing the browser action, changing the user's goal, or executing an action |
| Decision-call trace | `lightbrowse/d1_trace.py` | One-shot attachment of the original audio to an action choice and privacy-filtered request/response provenance rows | Intent classification, action selection, or persisting raw audio |
| D1 response contract | `lightbrowse/d1_protocol.py` | Typed choice values and validation of `choice` / `noul` answers against offered options | Sending requests, retrying with a guessed answer, or selecting a browser action |
| Local model transport | `lightbrowse/d1_transport.py` | Loopback endpoint validation, bounded HTTP response reads, redirect blocking, and transport errors | Prompt construction, page interpretation, or selecting actions |
| D1-backed verification | `lightbrowse/d1_verifiers.py` | Typed goal recheck and comparison of approved dictated values with live page state | Replacing independent page-state goal contracts or choosing browser actions |
| Loop data contracts and state policy | `lightbrowse/agent_loop_types.py` | Typed observations/actions/results, action validation, stable state fingerprints, and repeat-action identities | Calling the browser, deciding the next action, or mutating task state |
| Action catalog and loop driver | `lightbrowse/browser_actions.py`, `lightbrowse/agent_loop.py` | Exposing page/browser actions, enforcing loop budgets, and requesting one decision per observation | Deterministic task-specific route selection or completion claims |
| Browser adapter | `lightbrowse/qt_browser.py` | Off-the-record Qt profile, Qt page lifecycle, screenshot capture, fresh observations, target re-resolution, and typed action execution | Model policy or goal interpretation |
| Page-side observation scripts | `lightbrowse/qt_page_scripts.py` | Fixed JavaScript used to collect bounded DOM/accessibility/media state and resolve visible or same-origin targets | Model prompts, action selection, arbitrary user/page script execution, or task completion |
| Goal-language parsing | `lightbrowse/goal_language.py` | Extracting explicit URL, search query, field value, media intent, and navigation facts from the user's request | Selecting an action or claiming goal completion |
| Completion verifier | `lightbrowse/goal_state_verifier.py`, `lightbrowse/goal_contracts.py` | Independent checks against observed URL, page, form, media, or scroll state | Deciding which action to try next |
| Legacy goal API | `lightbrowse/live_goal_verifier.py` | Re-exporting the language parsers and state verifier for compatibility with existing external scripts | Runtime components importing the compatibility facade instead of `goal_language.py` or `goal_state_verifier.py` |
| Model provisioning | `lightbrowse/provisioning.py`, `scripts/setup_windows_models.py` and download tools | Ordered, pinned asset acquisition, license acceptance, and model-store placement | Silent acceptance of third-party model terms or model identity resolution |
| Download consent disclosure | `lightbrowse/asset_terms.py` | One shared disclosure for the pinned D1, Whisper, ReazonSpeech, and llama.cpp assets in the desktop UI and CLI setup | Granting legal clearance for redistributing packaged binaries or deciding user eligibility |
| Optional translation adapter | `lightbrowse/translation.py` | Local Japanese-to-English translation when an explicitly injected translator is configured | Replacing the original Japanese request as source of truth; the desktop app does not currently provision or enable this adapter by default |
| Evaluation | `scripts/`, `lightbrowse/voice_evaluation.py`, `lightbrowse/voice_fixtures.py` | Frozen inputs, independent scorers, sanitized reports, and regression harnesses | Counting a model's own success claim as independent evidence |
| Transcript injection and diagnostics | `lightbrowse/transcript_simulation.py`, `lightbrowse/evaluation_diagnostics.py` | Explicitly labeled post-ASR simulation for downstream regression and bounded error summaries | Claiming microphone/ASR evidence from injected text or persisting unrestricted page/error content |

## Decision cycle and state boundaries

The browser loop is a sequence of single-action decisions. Each observation has a fresh identity. D1 returns one currently offered typed action; the adapter validates the output and the browser rechecks target freshness before dispatch. The system then observes again and verifies the declared goal independently. A rejected or stale action can trigger a new model decision from the new state; no-progress and time/action budgets stop the loop with an explicit non-success state.

The source dependency direction follows these boundaries: `agent_loop_types.py` defines the shared action/observation contracts and allowlists; action generation, the loop driver, the Qt adapter, and goal verification consume those contracts. Runtime type consumers import `agent_loop_types.py` directly; only the loop worker imports `AgentLoop` from `agent_loop.py`. Goal parsers come from `goal_language.py`, and live state verification comes from `goal_state_verifier.py`; runtime code does not import the compatibility facade. Contract definitions must not import the action generator or loop driver. This keeps validation and adapter code from depending back on orchestration.

Microphone audio is transient input to local VAD/ASR and, for eligible requests, D1's intent and spoken-value checks. It is not part of browser observations or persistent task logs. The browser uses an off-the-record Qt profile. The local model server lifecycle is isolated in `lightbrowse/model_server.py`; it binds to loopback and serves D1. The ASR models load from the local model store. Model downloads are a separate, user-accepted setup operation.

## Evaluation architecture

- `scripts/run_local_browser_evaluation.py` exercises text-goal browser tasks through the D1 loop and independent task contracts.
- `scripts/score_browser_holdout.py` scores frozen browser and recovery traces.
- `scripts/record_voice_holdout.py` and `scripts/freeze_voice_holdout.py` collect and freeze consented human audio metadata outside Git.
- `lightbrowse/voice_fixtures.py` binds positive speech prompt IDs to independent expected page-state evidence; `scripts/run_voice_holdout.py` executes held-out audio through ASR, D1, and local browser fixtures; `scripts/score_voice_holdout.py` checks the evidence and rejects false completion.
- The end-to-end runner is implemented, but no qualifying human held-out set has been collected or scored. The voice contracts and scorer do not count as acceptance without those human recordings.

Keep raw recordings, consent data, model weights, and full run traces outside the repository. The active gate ledger and exact remaining release work are maintained in [current release status](../evaluation/current-status.md).
