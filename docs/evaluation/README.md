
# Evaluation documents

## Reading order

1. Start with [current release status](current-status.md) for the active gate decision and latest evidence.
2. Use the protocol and data index below to reproduce a particular check.
3. Consult [historical evaluation log](history.md) for dated runs and superseded results. It is provenance, not a second status ledger.

- [Current release status](current-status.md) — concise release decision, latest gate evidence, and open blockers. Treat this as the status ledger.
- [Historical evaluation log](history.md) — preserved run-by-run records; historical scores are not fresh acceptance results.
- [Voice collection protocol](voice-collection-protocol.md) — consent, private storage, and the positive/negative human speech set.
- [Japanese voice prompts](japanese-voice-recording-prompts.md) and [English voice prompts](english-voice-recording-prompts.md) — fixed task prompts and expected observations.
- [Voice dataset assessment](voice-dataset-assessment.md) and [dataset review](voice-dataset-review.md) — corpus suitability and rights findings.
- [Speech data suitability](speech-data-suitability.md) — reviewed sources and usage boundaries.
- [Voice smoke notes](voice-smokes-2026-12-01.md) — synthetic development regressions, not human acceptance.
Machine-readable evaluation artifacts are grouped under [`data/`](data/): versioned browser and recovery manifests, sanitized score summaries, and package/dependency audit snapshots. Their numbered versions are historical inputs, not necessarily current acceptance sets. Use the current status ledger to identify the latest run and its gate state; full result traces remain outside Git. Historical run-by-run detail belongs in [history](history.md), and historical generators are in [`scripts/archive/holdout_generators/`](../../scripts/archive/holdout_generators/).

## Evaluation entry points

- `scripts/run_local_browser_evaluation.py` runs the browser suite.
- `scripts/audit_browser_holdout_disjointness.py` compares a proposed browser or recovery manifest with prior manifest roots before model execution.
- `scripts/score_browser_holdout.py` scores browser and recovery results, counts completion claims from both the status and boolean fields, and rejects inconsistent or unknown result statuses.
- `scripts/record_voice_holdout.py`, `scripts/freeze_voice_holdout.py`, `scripts/run_voice_holdout.py`, and `scripts/score_voice_holdout.py` collect, freeze, execute, and score human speech metadata/audio held outside Git. The runner executes positive cases only against loopback fixtures, hashes input audio before inference, and writes sanitized result rows only.
- `lightbrowse/voice_fixtures.py` defines the 50 fixed Japanese/English browser-state contracts consumed by the holdout scorer; it does not execute browser tasks.
- `scripts/run_idle_audio_evaluation.py` evaluates non-command audio only; it is not the positive human voice acceptance runner.
- `scripts/voice_window_smoke.py` replays one development audio file through the source-tree app; the holdout runner composes it after validating the frozen manifest and external audio root.

After recording and freezing a consented human set outside the repository, execute it with:

```powershell
.\.venv\Scripts\python.exe scripts\run_voice_holdout.py <data-root>\held-out-manifest.json <data-root> <results-outside-repo.json>
.\.venv\Scripts\python.exe scripts\score_voice_holdout.py <data-root>\held-out-manifest.json <results-outside-repo.json>
```

The runner refuses non-human records, changed or duplicate clips, path escapes, and existing output files. It uses only local browser fixtures for positive tasks and does not persist transcripts or copy audio. Synthetic TTS remains a development check and is ineligible for the frozen human acceptance score.

Human audio, consent logs, frozen result JSON, and detailed run traces belong outside the repository unless a document explicitly identifies a public, licensed fixture.
