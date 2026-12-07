# Evaluation evidence index

Use this page to find the current release decision and the frozen evidence behind it. Historical runs remain available for provenance, but only the explicitly named current acceptance manifests count toward release gates.

## Current decision

- [Current status and release gates](current-status.md) is the single maintained summary of measured results, open gates, and release readiness.
- [Status history](status-history.md) is the chronological investigation log. It is not the current source of truth when it conflicts with `current-status.md`.
- [Specification](../specification.md) defines the acceptance thresholds and what qualifies as a valid measurement.

## Frozen browser and recovery sets

| Evidence | Frozen inputs | Scored results | Meaning |
| --- | --- | --- | --- |
| Browser acceptance v66 | [manifest](browser-release-held-out-v66.json) | [results](browser-release-held-out-v66-results.json) | Current held-out browser task set; check `current-status.md` before interpreting as a passing gate. |
| Recovery acceptance v39 | [manifest](recovery-held-out-v39.json) | [results](recovery-held-out-v39-results.json) | Current held-out recovery set; check `current-status.md` for the frozen threshold and status. |
| Older browser/recovery versions | `browser-release-held-out-v*.json`, `recovery-held-out-v*.json` | Matching `*-results.json` files where present | Historical or development evidence. Do not replace or relabel these files. |

Generators for frozen sets live in `scripts/` and are indexed in [the script guide](../../scripts/README.md). A newer generator or result does not become an acceptance set automatically; acceptance requires a documented freeze, exposure review, and independent scoring.

## Speech evidence and data eligibility

- [Human speech dataset eligibility review](human-speech-dataset-review-2026-12-06.md) and [follow-up source search](speech-data-source-review-2026-12-06.md) document whether existing data can satisfy the human-spoken acceptance gate.
- [Japanese recording prompts](japanese-voice-recording-prompts.md) and [English recording prompts](english-voice-recording-prompts.md) are collection materials, not evaluation results.
- `current-source-*`, `*-smoke-*`, `*-regression-*`, and `human-negative-*` documents are scoped diagnostic reports. They do not establish held-out human-speech acceptance unless the current status explicitly says so.
- Raw recordings and transcripts that identify speakers must remain outside this repository unless consent, license, and storage rules explicitly allow inclusion.

## Evidence maintenance rules

1. Update `current-status.md` when a release gate changes; include the exact run, commit, manifest, and result links.
2. Keep frozen manifests and result files immutable. Create a new version for a new evaluation and record what was exposed during tuning.
3. Label diagnostic, synthetic, replayed, and human-spoken evidence distinctly. Do not combine their denominators.
4. Keep detailed dated reports alongside their evidence. This index and the current status page are navigation aids, not replacements for the underlying artifacts.
