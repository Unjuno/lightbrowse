# Evaluation data index

This directory contains versioned, sanitized evaluation inputs and selected result summaries. It does not contain participant recordings, consent records, or full run traces.

## What belongs here

- `*-held-out-v*.json` and `*-release-held-out-v*.json` are frozen task manifests. Keep each version immutable; create a new version for new acceptance cases.
- `*-results.json` files are sanitized score summaries tied to a specific manifest and source revision. They are evidence for that run, not reusable acceptance inputs.
- `dependency-audit-*.json` and `windows-package-*.json` are dated package or dependency snapshots. They apply only to the exact package/run named in the file or status ledger.
- `*-current-*.json` files are explicitly labeled regression snapshots, not fresh held-out acceptance results.

## Selecting current evidence

Use [`../current-status.md`](../current-status.md) as the authoritative pointer to the latest acceptance runs and their exact revisions. This directory intentionally preserves older manifests for reproducibility; the highest version number alone does not mean a manifest is the current accepted set.

The latest browser and recovery acceptance manifests may be generated or frozen outside this repository to preserve evaluation independence. Do not copy private recordings, transcripts, consent logs, or full traces into Git. See the [voice collection protocol](../voice-collection-protocol.md) and [evaluation index](../README.md).

## Handling rules

- Do not edit a frozen manifest or its recorded score in place.
- Do not treat a result file without its source revision, manifest identity, and independent verifier outcome as an acceptance result.
- Keep task generation, tuning inputs, and held-out evaluation inputs separate.
- Keep package evidence scoped to the exact executable hash and workflow run; a newer package invalidates neither older evidence nor the need to review the new package.
