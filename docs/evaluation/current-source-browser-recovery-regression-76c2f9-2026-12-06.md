# Current-source browser and recovery regression (2026-12-06)

## Scope

Replayed the existing v65 browser manifest and v38 recovery manifest against the source containing the spoken-value handoff fix. These manifests were already used for acceptance and tuning; this is a current-source regression check, **not** a fresh held-out acceptance run.

- Product code commit: `76c2f9c38bc6a9db849fa6a123dd017792d683bb`.
- Evaluated clean source revision: `74379619f4f21c03717357140c808802d7a6d6b0` (documentation-only commit after the product fix).
- Model: local D1 Omni 2B Q8_0, CPU, hierarchical strategy; text-injected benchmark tasks.
- Browser input manifest SHA-256: `0a7c1206647a0a8e02e9da018f13b81ee08fbe0f33ba0e2a2efe954de388bde5`.
- Recovery input manifest SHA-256: `984b706b9fd585a14257c827415d6a9431e75f688647b94f28b0f04c5cf7eb6c`.

## Results

| Suite | Cases | Passed | Independent failures | Invalid traces/faults | False completions |
|---|---:|---:|---:|---:|---:|
| Browser v65 | 50 | 50 | 0 | 0 invalid D1 traces | 0 |
| Recovery v38 | 30 | 30 | 0 | 0 invalid faults, 0 repeated same-observation actions, 0 invalid D1 traces | 0 |

The frozen scorer passed both suites. Browser results: `D:/CodexData/Lightbrowse/browser-v65-regression-76c2f9-20261206.json`, SHA-256 `e60e1809dc0af5877c3f7ab83ccf4cfa60b3d9b5230a43ca85c8485f74091cc3`. Recovery results: `D:/CodexData/Lightbrowse/recovery-v38-regression-76c2f9-20261206.json`, SHA-256 `56e9599e4f1c9321eb676615dc3be7a125fab5834881a68bfdd9928106f5ad15`.

## Interpretation

This confirms the spoken-value handoff fix did not regress these previously measured text-driven browser/recovery cases. It does not replace a new untouched acceptance set, prove coverage of arbitrary websites, or satisfy any speech or release-packaging gate. Public benchmark actions remained constrained by their frozen read-only policy; no public form was submitted.
