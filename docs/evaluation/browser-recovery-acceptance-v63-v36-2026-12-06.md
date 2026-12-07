# Browser and recovery acceptance, 2026-12-06

## Frozen holdouts

Browser v63 contains 50 tasks in 12 categories (36 local, 14 public). It was frozen from clean source `d0c8067` before execution. Manifest SHA-256: `40872359a28052a8038eb9a3a9167f8cce48f6c030f78840e6fd12616f355735`.

Recovery v36 contains 30 wrong-page recovery tasks. It was frozen from clean source `be34723` before execution. Manifest SHA-256: `6c29416dc0f8d6c4e9c3795a27f61274c4f8226eab5253c9c4131445e3f612d9`.

Both used the local D1 Omni 2B Q8_0 model, current D1 runtime at `127.0.0.1:9932`, and independent page-state verification. No task was manually scored or changed after freezing.

## First run before the wait-action fix

On source `be34723`, browser v63 scored **35/36 local (97.2%)** and **13/14 public (92.9%)**, with **0 false completions** and **0 invalid model traces**. The scorer's release thresholds passed. The misses were one local text task that remained in a blank loading state and one YouTube task that stayed on the search results page.

Recovery v36 scored **30/30 (100%)**, with **0 invalid injected faults, 0 repeated actions on the same observation, 0 invalid model traces, and 0 false completions**. The recovery threshold passed.

Exact result files are [browser v63](browser-release-held-out-v63-results.json) and [recovery v36](recovery-held-out-v36-results.json). SHA-256 values are `d8d63fd74db0320fb72676ec210111eff4ad126039b25a57cbf7aed10b467e03` and `41cb77322c7d8a4fc286d039854e29f59c9f8ac9c23a7bd67c0ce0f1b464b648` respectively.

## Current-source regression after wait-action fix

The wait action now observes an active navigation until it finishes instead of sleeping for a fixed short interval. The fix is in commit `a734471`; the full source suite passed **712 tests and 134 subtests**. The v63 media task also passed on the regression replay, unlike its first run.

The same exposed manifests were replayed against clean source `a734471` as regression checks, not as new held-out acceptance. Browser results were **35/36 local (97.2%)**, **13/14 public (92.9%)**, with **0 false completions**. Two cases failed before any model action: a local Qt JavaScript observation timeout and a public starting-page load failure after three retries. The score tool marks these as invalid model traces and therefore reports `passed: false`; neither was counted as a browser success. The successful repeat on v63 media is diagnostic only.

Recovery results were **28/30 (93.3%)**, with **0 same-observation repeats** and **0 false completions**. Two cases failed while the harness was setting up the local page/wrong-page injection, before model recovery. They remain uncompleted and are not replaced by later retries. The stricter score tool reports invalid setup faults/traces for those two cases and `passed: false`.

Current-source regression files are [browser](browser-release-held-out-v63-a734471-regression-results.json) (SHA-256 `c9a32b5e9d3962d373e20ba5b34c42c04fc93fe8be249cdfb4a884835341dab9`) and [recovery](recovery-held-out-v36-a734471-regression-results.json) (SHA-256 `5b11b2d43ffd869467c15f449211e3e1e62de931b70ffc22f9339edd916a223a`). The prior held-out thresholds are met numerically, but the current-source regression run still contains setup failures; freeze another pair before claiming a clean current-source acceptance.

## Gate state

The browser and recovery thresholds have passed on the first frozen run. The post-fix regression retains the required success rates and zero false completions, but has setup errors requiring a fresh acceptance run. Human-spoken Japanese/English acceptance, exact-package active-use privacy, durable Qt/Chromium corresponding-source and relinking delivery, model-license scope for the intended release audience, Microsoft runtime redistribution, and trusted Windows signing are still open. This is not a cleared public release.
