# Documentation index

Use these files as the maintained entry points. Dated reports preserve historical evidence and are not interchangeable with the latest status.

## Start here

- [Product/system specification](specification.md): scope, architecture invariants, and acceptance gates.
- [Repository layout](repository-layout.md): where source, tools, evidence, and local outputs belong.
- [Current evidence and open gates](evaluation/current-status.md): newest results first, followed by dated history.
- [Implementation roadmap](../ROADMAP.md): milestones and release state.
- [Architecture decision: browser engine](architecture/browser-engine.md).
- [Gemini handoff](handoff-to-gemini.md): structural baseline; performance optimization is explicitly deferred.
- [Windows packaging overview](packaging-windows.md).

## Evaluation

- [Browser/recovery and speech evidence log](evaluation/current-status.md).
- [Human speech data eligibility review](evaluation/human-speech-dataset-review-2026-12-06.md).
- [Speech prompt sets](evaluation/japanese-voice-recording-prompts.md) and [English prompts](evaluation/english-voice-recording-prompts.md).
- [YouTube search/playback development report](evaluation/youtube-search-playback-dev-2026-12-06.md).
- Other dated `evaluation/*.md` files are run reports; consult `current-status.md` before citing historical results as current.

## Windows distribution

- [License and notice review](packaging/license-review.md).
- [Privacy review](packaging/privacy-review.md).
- [Corresponding source bundle](packaging/corresponding-source-bundle.md).
- [Code signing policy](packaging/code-signing-policy.md).
- [Latest detailed Windows package report](packaging/windows-review-47703592182.md). The newer workflow run [47707913434](https://github.com/Unjuno/lightbrowse/actions/runs/47707913434) rebuilt the unsigned review package after documentation updates; its CI result is summarized in the [roadmap](../ROADMAP.md).
- [Fresh external model-store provisioning review](packaging/fresh-model-store-review-2026-12-07.md).
- Previous package report and [2026-12-07 microphone follow-up](packaging/windows-review-47655657366.md#2026-12-07-exact-package-microphone-follow-up).
- Earlier `windows-review-<run-id>.md` files are per-build audit snapshots. Keep them for provenance; do not use them to override newer results.

