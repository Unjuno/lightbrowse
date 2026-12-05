# SVQ human spoken-query ASR diagnostic (2026-12-05)

## Scope

Ran the current local routed ASR and its hands-free eligibility gate on 200 real human recordings from Google's Simple Voice Questions dataset: 100 Japanese ja-JP samples and 100 English en-US samples. The audio contains short spoken information questions recorded from supplied text, not browser commands. This is an ASR and spoken-query diagnostic only. It does not measure browser-goal semantics, search result quality, arbitrary voice commands, noisy-room behavior, or the release acceptance threshold.

The samples were selected deterministically from one speaker per locale, with no tuning on the selected utterances. The source dataset is an undivided evaluation collection; this small speaker subset is not a representative language-wide sample. The initial no-normalization run exposed this selection, so the set is now a regression/development diagnostic, not an untouched release holdout.

## Result

The second run used the production speech-level normalization and routed ASR. It recorded hashes and metrics only; no transcript text or audio was written to the report.

| Locale | Samples | Corpus CER | Exact normalized transcript | Language routed correctly | ASR direct-eligible | Routed to D1 audio review |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Japanese ja-JP | 100 | 16.57% | 24/100 | 100/100 | 22/100 | 78/100 |
| English en-US | 100 | 2.56% | 78/100 | 100/100 | 100/100 | 0/100 |

Mean routed-ASR time was 2.91 seconds for Japanese and 2.60 seconds for English; p95 was 3.15 and 2.85 seconds respectively. These are local CPU measurements on this machine. Exact transcript match is stricter than semantic match; this run did not judge whether non-exact transcripts retained the question's meaning. In particular, English's 100/100 auto-eligible count must not be interpreted as 100/100 semantic correctness.

`requires_review` does not itself stop the hands-free flow: Lightbrowse routes those transcripts and their original audio to D1 for an additional request/fidelity decision. This ASR-only benchmark did not run that D1 stage, so the actual hands-free action rate and D1 semantic accuracy are unknown. It shows that 78/100 Japanese samples require the slower audio-review path; 22/100 pass the ASR direct-acceptance gate, of which 19 had an exact normalized transcript and 3 did not. Measure D1's subsequent decisions on a separate command evaluation before changing the threshold.

## Development comparison

On a separate 40-sample Japanese development subset from the other two speakers in the downloaded clean ja-JP partition, isolated Reazon K2 had 6.69% corpus CER, 28/40 exact transcripts, and 0.10-second mean recognition time. Isolated Whisper had 16.86% corpus CER, 8/40 exact transcripts, and 2.58-second mean time. This comparison is small, uses only two speakers, and is development evidence. It is not enough to change the production router or release thresholds. The production router remains unchanged.

## Reproduction and provenance

- Dataset card: [google/svq](https://huggingface.co/datasets/google/svq)
- Dataset revision: `352536cc2f32758bc0ef5d02cc1ecf14b1bba599`
- The dataset README marks the dataset CC BY 4.0 and identifies the Wikipedia document indexes as separately CC BY-SA 3.0. The evaluation used only the speech audio and transcript truth fields; no Wikipedia index was downloaded. Attribute the dataset to Google/MSEB and cite the MSEB paper when redistributing derived materials.
- The 200-record selection manifest SHA-256 is `5d5d8435d11a775151d11ace93e68278c7854aee41cd90f51325d0470b000897`.
- The production-normalized report SHA-256 is `b28055ee25f55ced9d1da01894d51d75383b8fe689daf1d69189e011ca89d5129`.
- The manifest, recordings, and reports remain outside Git at `D:/CodexData/Lightbrowse/mseb-svq-human-speech-eval-20261205/`; they are not included in Lightbrowse or its release package.
- ASR evaluator source revision: `e6fd3cc8c175f05fea59302433dda788d2eac508`; report instrumentation changes are in the current working tree and record gate eligibility/review without storing transcript content.

This diagnostic does not meet the positive browser-command speech gate. Human command evaluation, semantic accuracy review, and false-activation evaluation remain open. Public release remains **NOT READY**.

## D1 non-command decision diagnostic

After the ASR-only measurement, all 200 clips were replayed through the production VAD, routed ASR, and D1 microphone-intent decision path. The local process arguments identify the loaded model as Liquid AI D1 Omni 2B Q8_0 with its matching multimodal projection file. Each clip's audio was presented to D1 for a browser-request decision against the same small Python.org observation; no browser action was enabled or executed. ASR transcripts and waveforms were not persisted.

| Locale | Clips | VAD segments | D1 decisions | False browser requests | Decision errors |
| --- | ---: | ---: | ---: | ---: | ---: |
| Japanese ja-JP | 100 | 102 | 102 | 0 | 0 |
| English en-US | 100 | 100 | 100 | 0 | 0 |
| Total | 200 | 202 | 202 | 0 | 0 |

Observed false browser requests were 0/200 (0% point estimate); mean D1 decision time was 0.139 seconds and p95 was 0.162 seconds. All clips were detected by VAD and none were suppressed by the ASR confidence gate, so this exercised D1's decision boundary on every segment. This zero-event sample is still too small to establish a population false-activation rate below 1% (the one-sided 95% upper bound is about 1.49%). The clips are read information questions, not conversation, ambient noise, or positive browser commands. The dataset selection was already exposed in the preceding ASR run, so this is a development/regression diagnostic, not a final untouched holdout. The harness never executed actions; the result measures D1's proposed decision only.

The manifest SHA-256 is `33be6e8b0866ea6bb61a4cae124133cc36f3e92a5f35f45af8cab3d4176b539b`; the private result file SHA-256 is `1299dec85c882569e2c85a3b723f4b14a3e5bc3d397ab3940d5468401c72f2e6`. Both are outside Git beside the recordings. These results add a useful negative-speech check but do not close the bilingual positive-command or full false-activation acceptance gates. Public release remains **NOT READY**.
