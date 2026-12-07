# Documentation index

Use these files as the maintained entry points. Dated reports preserve historical evidence and are not interchangeable with the latest status.

## Start here

- [Product/system specification](specification.md): scope, architecture invariants, and acceptance gates.
- [Development setup](development-setup.md): environment, model provisioning, evaluation commands, and local diagnostics.
- [Repository layout](repository-layout.md): where source, tools, evidence, and local outputs belong.
- [Current evidence and open gates](evaluation/current-status.md): concise live release-gate summary.
- [Evaluation history](evaluation/status-history.md): preserved chronological investigation record.
- [Implementation roadmap](../ROADMAP.md): milestones and release state.
- [Architecture decision: browser engine](architecture/browser-engine.md).
- [Gemini handoff](handoff-to-gemini.md): structural baseline; performance optimization is explicitly deferred.
- [Windows packaging overview](packaging-windows.md).

## Evaluation

- [Evaluation evidence index](evaluation/README.md): current gates, frozen sets, speech evidence, and retention rules.
- [Browser/recovery and speech current status](evaluation/current-status.md).
- [Human speech data eligibility review](evaluation/human-speech-dataset-review-2026-12-06.md).
- [Human speech data-source review](evaluation/speech-data-source-review-2026-12-06.md), including the 2026-12-07 source and license follow-ups.
- [Speech prompt sets](evaluation/japanese-voice-recording-prompts.md) and [English prompts](evaluation/english-voice-recording-prompts.md).
- [YouTube search/playback development report](evaluation/youtube-search-playback-dev-2026-12-06.md).
- Other dated `evaluation/*.md` files are run reports; consult `current-status.md` before citing historical results as current.

## Windows distribution

- [License and notice review](packaging/license-review.md).
- [Privacy review](packaging/privacy-review.md).
- [Corresponding source bundle](packaging/corresponding-source-bundle.md).
- [Code signing policy](packaging/code-signing-policy.md).
- [Latest completed detailed Windows package report](packaging/windows-review-47743190570.md): 750 locked tests, clean-folder and per-user install checks, and unsigned package review passed; active privacy, model setup, legal clearance, durable source delivery, and signing remain open.
- The latest package workflow [47743190570](https://github.com/Unjuno/lightbrowse/actions/runs/47743190570) is documented in that report. Earlier per-build evidence remains in the dated reports below.
- [Fresh external model-store provisioning review](packaging/fresh-model-store-review-2026-12-07.md).
- Previous package report and [2026-12-07 microphone follow-up](packaging/windows-review-47655657366.md#2026-12-07-exact-package-microphone-follow-up).
- Earlier `windows-review-<run-id>.md` files are per-build audit snapshots. Keep them for provenance; do not use them to override newer results.

