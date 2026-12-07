# Current release status

**Release status: NOT READY.** This page is the short, maintained view of the release gates. Detailed run-by-run evidence is preserved in [status history](status-history.md); frozen manifests and results remain beside the tools and reports that use them.

## Release gates

| Gate | Current evidence | Status |
| --- | --- | --- |
| Browser tasks | Frozen browser set v66: 50/50 across 12 categories (36/36 local, 14/14 public), with zero false completions and invalid traces. | Numeric target met for this bounded set; see [fresh browser and recovery report](current-source-fresh-browser-recovery-2026-12-06.md). |
| Recovery | Frozen recovery set v39: 30/30 deliberate wrong-page recoveries, with zero false completions, invalid traces, invalid faults, or repeated same-observation actions. | Numeric target met for this bounded set; same [evaluation report](current-source-fresh-browser-recovery-2026-12-06.md). |
| Japanese and English human speech | No qualifying held-out bilingual human-command set with cleared use terms is available. Synthetic/TTS and targeted microphone runs are development evidence only. | **Open**; do not report a human speech pass rate. See the [dataset review](human-speech-dataset-review-2026-12-06.md) and [source review](speech-data-source-review-2026-12-06.md). |
| Exact-package privacy | Latest package startup probe disabled the microphone and used a blank page; it did not cover active listening, inference, model download, arbitrary browsing, or all storage/network paths. | **Open**; see the [latest package report](../packaging/windows-review-47743190570.md). |
| Windows install and model setup | Workflow 47743190570 passed 750 locked tests, clean-folder launch, per-user install/launch/uninstall, and an empty-store setup-screen smoke. That smoke did not accept model terms, download D1, or run inference. | Review package built, but clean-profile model provisioning is **open**. |
| Distribution terms and source delivery | Package license inventory and source materials were checked for the review build, but component-specific redistribution/relink obligations and durable corresponding-source delivery are not cleared. D1 requires a separate explicit license acceptance. | **Open**; see the [license review](../packaging/license-review.md) and [corresponding-source report](../packaging/corresponding-source-bundle.md). |
| Code signing | The latest review executable is unsigned (`Authenticode: NotSigned`); no trusted signing identity is configured. | **Open**; see the [signing policy](../packaging/code-signing-policy.md). |

## Latest Windows review build

Workflow [47743190570](https://github.com/Unjuno/lightbrowse/actions/runs/47743190570) passed for PR head `920c6dd` and produced a 592-file unsigned package. The locked suite passed 750 tests. Its package, source companion, and audit artifacts are temporary CI outputs, not durable release delivery. Exact hashes, sizes, smoke-test scope, and limitations are recorded in the [detailed report](../packaging/windows-review-47743190570.md).

## How to use the evidence

- Treat the frozen v66 browser and v39 recovery results as acceptance evidence only for their documented cases and conditions; they do not prove unrestricted web coverage.
- Use the dated evaluation reports and the [script index](../../scripts/README.md) to reproduce a result. Do not overwrite a frozen manifest or count a previously exposed regression replay as fresh acceptance.
- Use [status history](status-history.md) for dated investigation notes. This page and [the roadmap](../../ROADMAP.md) are the maintained summaries.
