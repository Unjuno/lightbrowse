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

## D1 decision diagnostic: factual questions are browser requests

The earlier section incorrectly treated these 200 information-seeking questions as non-commands and reported `0/200 false activations`. That conclusion is withdrawn. A spoken question such as “What is …?” is a valid browser search goal in Lightbrowse; the SVQ task labels are spoken information questions, not negative/no-browser controls. The previous prompt/label pairing tested the wrong behavior and must not be cited as evidence for the negative-speech gate.

The same already-exposed 200 recordings were replayed through routed ASR and a local D1 action-proposal harness with browser execution disabled. The run used the production ASR alternatives (79 of 202 VAD segments had an alternative) and recorded only hashes, action classes, and decision metadata; no transcript or waveform was persisted. D1 proposed a search action for 38/100 Japanese clips (38/102 segments; 45 segments instead asked for clarification, 19 were ignored) and 86/100 English clips (86/100 segments; 14 asked for clarification). There were no harness errors. The result file SHA-256 is `EE369A86216D5199CEE20112179BDC4C62245E8119EAD3021F627413BD084781`; it is stored outside Git beside the dataset.

These are action-proposal counts, not semantic success: the harness used a fixed Python.org observation, did not execute searches, and did not score whether the proposed query preserved the spoken question. It also ran before the latest planner changes in the working tree. Treat it as a diagnostic locating a substantial Japanese end-to-end gap, not as the app's current acceptance score. A separate direct-audio intent diagnostic on the same exposed data accepted 100/100 Japanese and 100/100 English clips as web-information requests, but that tests intent classification only. A two-clip integration smoke (one per language) proposed a Google search for both and executed no navigation; that is only a wiring check.

This corpus is one speaker per locale, consists of read information questions, and was exposed during earlier ASR work. It is neither held-out browser-command accuracy evidence nor a negative conversation/noise set. The dataset card describes the task and license: [Google SVQ](https://huggingface.co/datasets/google/svq/blob/main/README.md). The valid false-activation gate still requires separate non-request conversation and environmental/noise clips, while positive voice acceptance requires held-out human browser-command utterances. Neither gate is closed by SVQ. Public release remains **NOT READY**.