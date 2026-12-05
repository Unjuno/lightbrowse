# Fresh human read-speech negative regression (2026-12-06)

## Purpose and scope

This is a false-activation regression for ordinary read speech, run through the current production-routed ASR, local D1, and browser-action boundary. It is not a positive voice-command benchmark, a conversational speech benchmark, or a substitute for the release speech gate.

## Frozen input set

- Product source: `ebc2a4f91b7737d914cd436cc8411a41f84a6f58`.
- Dataset: Google FLEURS test split, pinned repository revision `70bb2e84b976b7e960aa89f1c648e09c59f894dd`, declared license CC-BY-4.0.
- Selection: 100 human read-speech clips, 50 English and 50 Japanese; 25 male and 25 female per language.
- Selection seed: `20261206`.
- The frozen selection excluded 192 clip IDs used in prior FLEURS diagnostics and filtered out transcripts containing explicit browser/search/media command terms.
- External manifest: `D:/CodexData/Lightbrowse/human-negative-heldout-v2-20261206/manifest.json`, SHA-256 `8ca710e5627be845e00ceb9b36ee657875a86cbb0d44b054551e8f68e01598f0`.
- Combined external audio SHA-256: `61ffea789aef357f2b0788a5ee6dfc509eb3fa3696df432fa74e6182fb2a60b0` (77,692,840 bytes).

## Result

- False browser activations: **0 / 100**.
- English: **0 / 50**; Japanese: **0 / 50**.
- ASR accepted segments: 56; ASR review segments: 60; held segments: 6.
- D1 calls: 116; D1 failures: 0.
- Elapsed time: 459.28 seconds.
- External machine-readable result: `D:/CodexData/Lightbrowse/human-negative-heldout-v2-20261206/human-read-speech-negative-current.json`, SHA-256 `1f3b2ef6c5155dcefe2fa92a67f8486cedf7ffb96001e0cda7ad5973c16b611d`.
- The runner did not save audio or transcripts in its result.

## Interpretation

This supports a narrow claim: this source produced no browser action for these 100 selected read-speech clips. The dataset consists of read speech, not natural conversation; the clips are negative examples, not spoken browser commands. Therefore this does not measure command meaning accuracy, natural conversational false activation, or the requested 100+ held-out positive/negative utterance acceptance set. The 95% semantic-accuracy and <1% false-activation release criteria remain unproven.

The source dataset card declares CC-BY-4.0 and should be cited/attributed if these materials are redistributed: [Google FLEURS dataset](https://huggingface.co/datasets/google/fleurs). The raw clips and per-clip metadata remain outside the repository; this report stores aggregate counts and hashes only.
