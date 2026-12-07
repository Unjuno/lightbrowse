# System architecture overview

This page describes the current source layout and intended runtime boundaries. The [system specification](../specification.md) is normative; this diagram is a navigation aid, not evidence that every release gate has passed. Current implementation gaps are listed in [release status](../evaluation/current-status.md).

## Runtime flow

```mermaid
flowchart LR
  Mic[Microphone] --> VAD[Voice activity detection\nlightbrowse/speech.py]
  VAD --> ASR[Japanese / English ASR\nlightbrowse/speech.py]
  ASR --> UI[Editable transcript and controls\nlightbrowse/app.py]
  UI --> Intent[D1 intent decision\nlightbrowse/d1_decision.py]
  Intent -->|approved request| Loop[Bounded observe-decide-act loop\nlightbrowse/agent_loop.py]
  Loop --> Offers[Typed action candidates\nlightbrowse/browser_actions.py]
  Offers --> D1[D1 Omni typed choice\nlightbrowse/d1_decision.py]
  D1 --> Validate[Validate type, target, observation freshness]
  Validate --> Browser[Qt WebEngine observation and executor\nlightbrowse/qt_browser.py]
  Browser --> Loop
  Loop --> Verify[Independent goal check\nlightbrowse/live_goal_verifier.py]
  Verify -->|not achieved| Loop
  Verify -->|achieved or user needed| UI
  Setup[Consent and local asset provisioning\nscripts/setup_windows_models.py] --> Models[Local model store]
  Models --> ASR
  Models --> D1
```

## Component ownership

| Component | Source | Owns | Must not own |
| --- | --- | --- | --- |
| Desktop window and task lifecycle | `lightbrowse/app.py` | UI state, microphone lifecycle, workers, D1 server startup, and Qt-thread bridging | Selecting a page target or treating model completion as proof |
| Speech pipeline | `lightbrowse/speech.py` | VAD, language detection, local ASR, Japanese cross-check, transient audio handoff | Browser actions or persisted raw audio |
| Decision adapter | `lightbrowse/d1_decision.py` | D1 request construction, typed-choice parsing, and bounded action planning | Inventing or executing actions absent from the offered choices |
| D1-backed verification | `lightbrowse/d1_verifiers.py` | Typed goal recheck and comparison of approved dictated values with live page state | Replacing independent page-state goal contracts or choosing browser actions |
| Action catalog and loop | `lightbrowse/browser_actions.py`, `lightbrowse/agent_loop.py` | Exposing available actions, validating freshness/budgets, requesting one decision per observation | Deterministic task-specific route selection or completion claims |
| Browser adapter | `lightbrowse/qt_browser.py` | Off-the-record Qt profile, fresh page observations, target re-resolution, typed action execution | Model policy or goal interpretation |
| Completion verifier | `lightbrowse/live_goal_verifier.py`, `lightbrowse/goal_contracts.py` | Independent checks against observed URL, page, form, media, or scroll state | Deciding which action to try next |
| Model provisioning | `lightbrowse/provisioning.py`, `lightbrowse/model_assets.py`, `scripts/setup_windows_models.py` | Pinned asset acquisition, hash verification, license acceptance, and model-store placement | Silent acceptance of third-party model terms |
| Evaluation | `scripts/`, `lightbrowse/voice_evaluation.py`, `lightbrowse/voice_fixtures.py` | Frozen inputs, independent scorers, sanitized reports, and regression harnesses | Counting a model's own success claim as independent evidence |

## Decision cycle and state boundaries

The browser loop is a sequence of single-action decisions. Each observation has a fresh identity. D1 returns one currently offered typed action; the adapter validates the output and the browser rechecks target freshness before dispatch. The system then observes again and verifies the declared goal independently. A rejected or stale action can trigger a new model decision from the new state; no-progress and time/action budgets stop the loop with an explicit non-success state.

Microphone audio is transient input to local VAD/ASR and, for eligible requests, D1's intent and spoken-value checks. It is not part of browser observations or persistent task logs. The browser uses an off-the-record Qt profile. The local model server is loopback-only and serves D1; the ASR models load from the local model store. Model downloads are a separate, user-accepted setup operation.

## Evaluation architecture

- `scripts/run_local_browser_evaluation.py` exercises text-goal browser tasks through the D1 loop and independent task contracts.
- `scripts/score_browser_holdout.py` scores frozen browser and recovery traces.
- `scripts/record_voice_holdout.py` and `scripts/freeze_voice_holdout.py` collect and freeze consented human audio metadata outside Git.
- `lightbrowse/voice_fixtures.py` binds positive speech prompt IDs to independent expected page-state evidence; `scripts/run_voice_holdout.py` executes held-out audio through ASR, D1, and local browser fixtures; `scripts/score_voice_holdout.py` checks the evidence and rejects false completion.
- The end-to-end runner is implemented, but no qualifying human held-out set has been collected or scored. The voice contracts and scorer do not count as acceptance without those human recordings.

Keep raw recordings, consent data, model weights, and full run traces outside the repository. The active gate ledger and exact remaining release work are maintained in [current release status](../evaluation/current-status.md).
