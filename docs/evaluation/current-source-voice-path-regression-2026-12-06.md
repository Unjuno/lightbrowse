# Current-source voice-path regression (2026-12-06)

Product source: `dfed2e253da9e94f1f80947924f8d979d4fb7370`.

## Changes

- The microphone decision context now distinguishes an explicit browser request from a bare phrase or spoken statement that could be used as a search query. This keeps the existing confidence thresholds unchanged.
- The negative-speech evaluator now uses the same language-routed ASR and decision context as the application: Whisper-small for language detection, followed by the pinned ReazonSpeech K2 Japanese recognizer for Japanese speech.
- The YouTube voice smoke boundary now permits a safe multi-step search: clicking the single visible searchbox, entering only the exact frozen query, submitting only when the current field matches that query, or selecting the exact YouTube search navigation action. Other fields, other text, stale observations, and unrelated navigation remain rejected.

## Japanese Common Voice read-speech diagnostic

Used 50 clips from the Japanese Common Voice 25.0 test split, with one clip per pseudonymous dataset contributor. Common Voice provides this corpus under CC0-1.0; its terms prohibit speaker re-identification and re-hosting. The audio, manifest, and results remain outside the repository at `D:/CodexData/Lightbrowse/commonvoice-ja-negative-20261206/`; no audio or transcript is included in Git. The repository mirror and license metadata are available in the [dataset card](https://huggingface.co/datasets/FluidInference/cv-corpus-25.0-ja/blob/365b7654cd582e20e8000921ef7b0e32caa1906a/manifest.json) and [Mozilla dataset terms](https://commonvoice.mozilla.org/en/terms).

The first diagnostic found one unintended `type_text` action among 50 read-speech clips. The corrected model context abstained on that exposed example. Replaying all 50 clips after the adjustment produced **0 false activations / 50 clips**, with 48 clips containing VAD speech, 53 recognized speech segments, 10 confidence-gate suppressions, 43 D1 decisions, and 0 D1 errors. No browser actions were executed by the evaluator. The manifest SHA-256 is `fe84689c07a08b27ac7f13ebc438a5b0ac853eba9c975b4921bfa4fb46f14218`; the regression result SHA-256 is `c6e716b393b5682da418f0de0aee55d0333c942a8cbc35b9a79921b96407b6a4`.

This set was inspected to diagnose one failure and was then replayed after tuning, so the final 0/50 is a **regression result, not held-out acceptance**. It is a convenience sample of read speech rather than spontaneous conversation or browser requests. It does not establish the positive-command semantic accuracy or conversational false-activation rate required for release.

## Synthetic Japanese and English end-to-end browser actions

Generated SAPI WAVs were replayed through the production in-memory listener, language-routed ASR, D1, browser action boundary, and independent page-state verifier. The microphone device was not opened. Together these six fixed regression tasks cover search/navigation and field dictation in both languages.

| Language | Task | Result | Browser actions | Independent check | Elapsed |
|---|---|---|---|---|---:|
| English | YouTube search | Passed | Click searchbox, then navigate | Exact results URL and query | 13.5 s |
| Japanese | YouTube search | Passed | Navigate | Exact results URL and query | 14.5 s |
| English | Link navigation | Passed | Click | Expected destination URL | 8.9 s |
| Japanese | Link navigation | Passed | Click | Expected destination URL | 10.4 s |
| English | Form dictation | Passed | Click, then type text | Exact field value | 10.2 s |
| Japanese | Form dictation | Passed | Type text | Exact field value | 10.0 s |

WAVs and transcript-free summaries remain outside Git. The YouTube search WAVs are at `D:/CodexData/Lightbrowse/tts-voice-gate-regression-20261206/`: English SHA-256 `5106bfc5b130d5ad70eb52f252d93401997449370dae2f26bc29a92ec169a043`, Japanese `84896f638217b41d9721dd86df425c6e062a518cd0843f668d817ad85f037487`. The other four WAVs are at `D:/CodexData/Lightbrowse/synthetic-voice-search-v1-20261206/`: English navigation `cf7548f64a91bd840bcb78ba1e903effc78dbea39af447417ba76d29ecb0174b`, Japanese navigation `b710eb462ded2a12f6aa6fe3d6a86635b467a7cbd3f7c3a66f6a3cef817f0d8b`, English form `aef9b78c94613a51973f8f10fcc55ca8876633b170cc5b73a297871c4326c9c7`, and Japanese form `712b7372e8626bd9882a6b26c58f4681e0ff799f35dcc54ff7ae231fbc3d0485`. All six fixed synthetic prompts are functional regressions only; they are not human-speech acceptance data.

## Verification and release status

- Full local suite: **725 passed, 134 subtests passed**.
- Windows workflow [47608308339](https://github.com/Unjuno/lightbrowse/actions/runs/47608308339) was cancelled when GitHub prioritized the newer PR merge check. The current PR check [47609693551](https://github.com/Unjuno/lightbrowse/actions/runs/47609693551) and a manual review build with source-companion staging [47609736355](https://github.com/Unjuno/lightbrowse/actions/runs/47609736355) are running for the updated PR head.
- Browser/recovery acceptance remains separately recorded as 50/50 browser tasks and 30/30 recovery tasks in [the fresh evaluation report](current-source-fresh-browser-recovery-2026-12-06.md).
- Bilingual human browser-command acceptance, exact-package active-listening privacy, full redistribution/source clearance, and trusted signing remain open. This work does not make the package publicly releasable.
