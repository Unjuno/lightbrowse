# Fresh browser and recovery acceptance, 2026-12-06

## Browser acceptance v66

Frozen 50-case manifest: [browser-release-held-out-v66.json](browser-release-held-out-v66.json)  
SHA-256: `f8bb5076e280f503a5988c0d31772c716e1f233dcadf6b035d3c3497256b2cf7`  
Result: [browser-release-held-out-v66-results.json](browser-release-held-out-v66-results.json)  
SHA-256: `63d0699941a88239a6a82bbf0de52f03e745742a5e4c6cc064e13c9487f9cedd`

The manifest was frozen from clean source revision `0d1744e5298ce1604f21cdc96f5d8c689f1d9e45` before model execution. The set contains 36 local and 14 public tasks across 12 categories. The D1 decision model ran each task; the independent page-state evaluator accepted **50/50**: local **36/36**, public **14/14**. False completions and invalid model traces were both zero. No public form was submitted.

## Wrong-page recovery v39

Frozen 30-case manifest: [recovery-held-out-v39.json](recovery-held-out-v39.json)  
SHA-256: `60e34852f5c5f635d9f5111918a1f9c326fe303984e8197727b5a7ee39b634f4`  
Result: [recovery-held-out-v39-results.json](recovery-held-out-v39-results.json)  
SHA-256: `d3387d935c9673e663bba726fdc897bd1e61600119f8ad40b2cbf43de23991a2`

The manifest was frozen from clean source revision `dfec09cc6b3a1d81fe63c3ec31c4d3feeff385db` before model execution. The evaluator injected a wrong-link navigation for every task. D1 recovered and independently met the target contract in **30/30**. Invalid injected faults, same-observation repeated actions, invalid model traces, and false completions were all zero.

These results satisfy the stated browser and recovery numerical gates for these frozen task sets. They do not establish human speech accuracy, exact-package active-use privacy, legal redistribution clearance, trusted signing, or public release readiness.
