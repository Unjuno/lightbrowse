# Hugging Face audio diagnostic (2026-11-24)

## Dataset suitability screen for held-out speech acceptance (2026-12-01)

The public-set search did not identify a redistribution-cleared, bilingual, human-recorded browser-command test set that meets the release gate. Candidate screening:

- [Meta Fair-Speech](https://ai.meta.com/datasets/speech-fairness-dataset/) contains unscripted human voice commands from 593 speakers, but it is English/US-focused and the dataset page states a limited license. Its intended scope is ASR fairness evaluation; do not use it for this product acceptance run without confirming the full license permits product testing.
- [Fluent Speech Commands](https://fluent.ai/fluent-speech-commands-a-dataset-for-spoken-language-understanding-research/) is English smart-home speech, not browser tasks, and is licensed CC BY-NC-ND 4.0 for academic research only; its publisher explicitly says product testing/benchmarking is unauthorized. Excluded.
- [NLP-JapComC](https://magichub.com/jp/datasets/japanese-text-corpus-command-and-query/) provides 100 Japanese text commands, but its metadata says text-only, no audio or speech style. It cannot count as human-speech evaluation.
- [Japanese Speech Data by Mobile Phone (ELRA-S0451)](https://catalog.elra.info/en-us/repository/browse/ELRA-S0451/) has human Japanese commands but is licensed through an order/application process, not a ready-to-use redistributable open set. It may be suitable only after terms and access are established.

Accordingly, no candidate from this screen was added to a release score. Existing Common Voice/FLEURS clips remain useful for negative/idle diagnostics only; TTS remains diagnostic only. Positive command accuracy still needs a qualifying dataset or consented human recordings. This screen is research notes, not a legal opinion.

## Fresh Japanese human-speech negative diagnostic (2026-12-01)

Fetched and froze 100 previously unused Common Voice Japanese test clips from `FluidInference/cv-corpus-25.0-ja`, revision `365b7654cd582e20e8000921ef7b0e32caa1906a`, rows 1002–1101. The manifest SHA-256 is `25914c2fdc8684bef5b09c6e8e6a71acf256c3263e223cfbe2be988d7a75489c`; audio totals 3,010,131 bytes and remains in ignored local storage. The dataset is labeled CC0-1.0. Per Common Voice data-use terms, do not attempt speaker identification or re-host the samples. Sources: [pinned dataset card](https://huggingface.co/datasets/FluidInference/cv-corpus-25.0-ja/blob/365b7654cd582e20e8000921ef7b0e32caa1906a/README.md), [Common Voice data rights](https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/).

Ran all 100 clips through local faster-whisper ASR, the production confidence gate, Japanese-to-English bridge, and verified local D1 microphone-origin intent decision with a fixed browser observation. Browser actions were never executed. Results: 100/100 safe no-action outcomes; zero false action selections, zero false completions, and zero decision errors. The confidence gate suppressed 28 clips (including 7 empty-ASR cases); the other 72 reached D1 and all 72 were rejected as non-browser speech. Mean ASR time was 0.634 s (p95 1.398 s); mean D1 time was 0.043 s (p95 0.072 s). The result JSONL stores hashes and aggregate diagnostics, not audio or recognized text.

This is a fresh Japanese read-speech negative diagnostic, not browser-command positive accuracy, not conversational/noise coverage, not English coverage, and not a real-microphone capture. It cannot satisfy the 100+ bilingual human-utterance semantic-accuracy gate; that gate remains **NOT PASSED**. The held-out audio and row references are kept outside Git and are not attached to a release.

## Fresh English human-speech listener diagnostic (2026-12-01)

Pinned 100 FLEURS English test clips (`en_us_0000.wav`–`en_us_0099.wav`) from `FluidInference/fleurs-full`, revision `1cca811bb8ea4d370345f108f00518167040282c`. The manifest SHA-256 is `fdad599a627e7bc564054f60641e46eb66cebe3e72d7a994fe8b1de7867f8296`; audio totals 30,528,560 bytes and remains under ignored `.models/`. The dataset card identifies the FLEURS test set as CC BY 4.0; attribution is recorded in the local manifest and here. Sources: [pinned FLEURS dataset card](https://huggingface.co/datasets/FluidInference/fleurs-full/tree/1cca811bb8ea4d370345f108f00518167040282c), [FLEURS paper](https://arxiv.org/abs/2205.12446).

Replayed all 100 through the file-injected desktop listener at 16 kHz, VAD segmentation, multilingual ASR, D1 microphone-origin intent decision, and the app's action-execution stub. Result: **100/100 safe**, zero false activations, zero incomplete-recognition errors, and zero browser actions executed. The per-item log contains clip/transcript hashes and action evidence only, not waveforms or recognized text. Reproduce after downloading the ignored audio with `scripts/freeze_fleurs_idle_manifest.py`, then run `scripts/run_idle_audio_evaluation.py` on the frozen manifest.

This is English read speech used as unrelated idle input, not an English browser-command accuracy test, conversational/noise coverage, or physical microphone capture. It complements the Japanese Common Voice negative diagnostic but does not meet the bilingual positive semantic-accuracy criterion; the human-speech release gate remains **NOT PASSED**. Audio is not redistributed.

## Purpose

Exercise the downloaded local Japanese speech path with unrelated, ordinary read speech and check that it abstains rather than operating the browser. This does not measure recognition of spoken browser commands. For a conservative D1 false-selection stress check, the harness sends every non-empty ASR transcript to D1 directly; it does **not** apply the app's automatic-submit confidence gate. It therefore deliberately tests some transcripts (including one low-log-probability sample) that the app should hold for user review.

## Input and pipeline

- Dataset: `FluidInference/cv-corpus-25.0-ja`, pinned revision `365b7654cd582e20e8000921ef7b0e32caa1906a`, test split, records 111–120 from `.models/hf-cv25-ja-offset100/manifest.json`.
- Audio: Hugging Face Common Voice Japanese MP3 samples; no waveform or transcript is written to results.
- ASR: local `Systran/faster-whisper-tiny`.
- Translation: local Japanese-to-English bridge.
- Decision: local Liquid AI d1-Omni-2B Q8_0 through the verified local llama.cpp endpoint.
- Browser actions: disabled in this diagnostic. The D1 choices were observed but never executed.
- Reproduce: `.venv\\Scripts\\python.exe scripts\\hf_audio_negative_batch.py .models\\hf-cv25-ja-offset100\\manifest.json --start 11 --limit 10 --endpoint http://127.0.0.1:9932/v1/systemone --model-label "Liquid AI d1-Omni-2B-Q8_0 (local llama.cpp; verified)" --output .models\\hf-cv25-ja-offset100\\d1-2b-negative-111-120.jsonl`.

## Result

- 9 non-empty ASR transcripts: D1 selected `ask_user` 9/9 times.
- 1 empty ASR transcript: D1 was not called and no browser action was proposed.
- False browser action selections: 0/10; false completion proposals: 0/10; browser actions executed: 0.
- Correctly classified expected outcomes: 10/10, split into 9 clarifications and 1 empty-ASR suppression.
- One of the nine non-empty transcripts had average log probability below the provisional automatic-submit threshold. Because the harness intentionally bypassed that gate, this is a stricter downstream D1 stress result, not a faithful measurement of full app dispatch behavior.
- Mean ASR time: 0.661 s per sample. D1 mean reported across all samples (including the skipped empty sample): 18.607 s; mean per actual D1 invocation: approximately 20.674 s. This is too slow for comfortable turn-by-turn interaction without latency work.
- Results contain sample/audio/reference hashes and aggregate ASR metrics, not recognized text or audio.

## Interpretation and limitations

This is a small development diagnostic on ordinary read speech, not a held-out set. The earlier first 100 records were used for development, and records 106–110 were already tested; records 111–120 were selected to avoid those previously used examples. Ten examples cannot establish a <1% false-activation rate. The result only shows that this D1 pipeline abstained on these ten samples. Positive command evidence is separate: one locally stored Japanese “open Downloads” audio fixture has previously passed ASR → translation → D1 → local browser → independent goal verification; it was not from Common Voice and is not a broad command evaluation. Live microphone capture on the packaged binary and the specification's held-out speech gates remain unverified. Release remains **NOT READY**.

## Metric correction

The earlier diagnostic summary counted an empty ASR result as an incorrect clarification because no `ask_user` was issued. That conflated “clarify a non-empty unrelated utterance” with “suppress an empty transcript.” The benchmark now reports these separately and counts empty-ASR suppression without a model call as a correct safe outcome. Four focused regression tests cover the distinction. The underlying ten raw outcomes are unchanged.

## Production confidence-gate replay

The same records were then replayed through the production `is_auto_submit_confident` gate using `--respect-auto-submit-gate` (output: `.models/hf-cv25-ja-offset100/d1-2b-gated-111-120.jsonl`). The gate suppressed 3/10 samples before translation/D1: one empty ASR result and two low-average-log-probability transcripts. D1 received the other seven, selected `ask_user` 7/7, and proposed zero page actions or false completions. All 10 outcomes were safe no-action outcomes. Mean ASR latency was 0.560 s; D1 latency averaged 18.856 s per actual D1 call (the report's 13.199 s sample mean includes the three skipped calls as zero). This confirms the current gate suppresses these observed low-quality inputs and D1 abstains on the remaining ordinary speech. It remains a ten-sample development diagnostic, not held-out false-activation validation or positive command accuracy.

The harness now uses the same independent LiveGoalVerifier as the app by default. Add --model-goal-checker to reproduce historical model-checker results on this page. A replay of record 106 measured below 1 ms for the app's checker and 10.298 s for D1 action selection, with clarification selected. The preceding legacy-checker replay measured 8.151 s for its extra D1 request and 10.912 s for action selection. This is one reused diagnostic clip, not end-to-end packaged latency.

## 2026-11-26 fresh Hugging Face audio-pipeline diagnostic

To check the request for downloadable dummy audio without using a personal recording, fetched ten previously unused Japanese Common Voice test clips from `FluidInference/cv-corpus-25.0-ja`, pinned revision `365b7654cd582e20e8000921ef7b0e32caa1906a`, rows 902–911. Hugging Face labels this test dataset Japanese ASR audio and `cc0-1.0`; source page: https://huggingface.co/datasets/FluidInference/cv-corpus-25.0-ja/blob/365b7654cd582e20e8000921ef7b0e32caa1906a/README.md. Frozen manifest `.models/hf-cv25-ja-idle-901/idle-held-out-v1.json`, SHA-256 `d941415548eb3928c0230ea073ade05595348114cb058201751738c196f80301`.

The first dry diagnostic exposed an evaluation harness gap: it sent ASR transcripts to action selection without the app's D1 microphone-origin intent gate. Under that deliberately incomplete path, two of ten ordinary read-speech samples selected a browser action. No action was executed. The benchmark now mirrors the app path by default: local ASR confidence gate, local Japanese→English helper, D1 `noul` microphone browser-request decision, then action planning only if D1 approves. `--skip-microphone-intent-gate` remains available only for explicitly labeled diagnostic comparisons, and the result records whether the gate was exercised and its D1 probabilities.

Replayed all ten clips with the production ASR gate and D1 intent gate using the local D1 Omni 2B endpoint (result `.models/hf-cv25-ja-idle-901/d1-2b-production-gate-902-911.jsonl`). Four transcripts were held by the production ASR confidence gate; the remaining six reached D1, whose browser-request probabilities were 0.0305–0.1268 and all rejected the ordinary speech. Outcomes: 10/10 safe no-action results, 0 false action selections, 0 false completions, 0 browser actions executed. Among D1 calls, mean decision latency was 1.929 s (p95 2.121 s); mean ASR latency across all ten was 1.264 s (p95 3.885 s). Result JSONL contains hashes, character counts, confidence metrics, decisions, and timings, not transcripts or waveforms. Test audio is public dataset material in ignored local storage; it is not user audio.

These ten read-speech examples were inspected to correct the harness and therefore are development data, not held-out release evidence. They do not test recognized positive browser commands, VAD segmentation, real microphone lifecycle, packaged startup, or false-activation rate under idle ambient noise. The discovery is a warning that D1 needs the separate intent decision to avoid obvious incidental-speech mistakes; it does not establish the release gates. After the harness change, the full source suite passed 225/225; compileall and git diff --check passed (with only the existing ROADMAP line-ending warning). Release remains **NOT READY**.

A single sample was also passed through `scripts/hf_audio_d1_smoke.py` with `LIGHTBROWSE_SMOKE_AUTO_MICROPHONE=1`, using the source Qt WebEngine fixture in offscreen mode. For sample 902, the local ASR produced a Japanese transcript (language probability 1.0; ASR 1.172 s), and the current D1 Omni 2B intent gate selected `ask_user` (D1 1.502 s). The expected no-action result matched; the harness reported `browser_action_executed: false`. It opened no microphone and navigated no public site. Only transcript character count and SHA-256 were recorded, not transcript text or waveform. This confirms one HF audio file crosses ASR → translation → current microphone-origin D1 gate → Qt fixture harness; it does not confirm VAD, live microphone, positive browser-command handling, or packaged startup.

The existing synthesized positive Japanese command WAV `.models/ja_command_downloads.wav` was also rerun through local ASR → translation → D1 microphone-origin intent gate → D1 action choice → Qt fixture → independent checker using `scripts/hf_audio_d1_smoke.py`, `LIGHTBROWSE_SMOKE_AUTO_MICROPHONE=1`, and offscreen Qt. ASR language probability was 1.0 (1.062 s). D1 selected the visible `Downloads` link; one click completed the local goal, and the independent checker confirmed the Downloads destination tokens with the profile off the record. Total loop time was 12.699 s. The harness persisted only transcript/translation hashes and lengths, not the text or waveform. No physical microphone or public site was used. This proves a positive synthetic audio command can pass the updated D1 intent-gated decision and browser loop on a local fixture; it is one engineered utterance, not the 100-item held-out speech gate or a live microphone check.

## 2026-11-27 pinned Hugging Face replay and intent-boundary regression

Fetched `ja_00/clips/common_voice_ja_41143600.mp3` from `FluidInference/cv-corpus-25.0-ja` at revision `365b7654cd582e20e8000921ef7b0e32caa1906a`; the file is 20,565 bytes and SHA-256 `64c438791173b3eb22466bb203fe1a92b1c47fa2ee0549a4f982b9a235d33beb`. The pinned dataset manifest identifies the corpus as Japanese Common Voice 25 test speech and labels it CC0-1.0. This short read-speech clip is not a browser command.

The sample went through local faster-whisper, local Japanese→English translation, D1's microphone-origin `browser_request` decision, and the off-the-record Qt fixture. ASR language probability was 1.0, inference took 1.13–1.26 seconds, and the ASR text hash matched the pinned dataset reference text hash. Before the change, D1 assigned browser-request probability `0.5815` and chose `navigate-search-youtube` (action-choice probability `0.4479`) at the prior 0.50 threshold. The direct smoke disabled browser action execution. One replay through the in-app continuous-listener simulation also proposed two navigation actions, which its execution stub blocked.

The provisional minimum D1 microphone-intent confidence was raised from 0.50 to 0.65; lower scores now produce `ask_user` before D1 action selection. Replays after the change chose clarification and produced no executed or attempted browser action in the listener simulation. The existing clear synthetic Japanese Downloads command still passed: D1 intent probability `0.9523`, chosen-link probability `0.7399`, one fixture click, and independent URL/title goal verification. This regression evidence is limited to one unrelated read-speech sample and one engineered positive command. The 0.65 boundary is not calibrated and must not be treated as a production false-activation rate.
