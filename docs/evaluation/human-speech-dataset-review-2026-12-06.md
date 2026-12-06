# Human speech dataset review (2026-12-06)

## Scope

The release target includes at least 100 held-out Japanese and English human utterances with correct intent labels, at least 95% intent agreement, and under 1% unintended activations. Data must be used under terms that permit this product evaluation. This report does not change that threshold and does not claim it has been met.

## Sources reviewed

| Source | What it can establish | Terms and fit |
| --- | --- | --- |
| [Mozilla Common Voice Scripted Speech 27.0 Japanese](https://mozilladatacollective.com/datasets/cmu5xbhnf00fmnq07z9p3aa70) | Human Japanese read speech is useful for ASR and false-activation checks. | The current data card labels it CC0-1.0, but forbids re-hosting or re-sharing. It is read speech, not a labeled browser-command corpus; it cannot by itself establish positive command-intent accuracy. Keep audio and outputs local and retain only aggregate results. |
| [SLURP author repository](https://github.com/pswietojanski/slurp) | English spoken assistant requests and intent/slot labels could help test speech-to-intent behavior. | Text is CC BY 4.0, but audio is CC BY-NC 4.0. The non-commercial restriction is not a suitable basis for claiming release-grade product evaluation rights; do not use its audio for the public-release acceptance score without written permission for this use. It is also a home-assistant domain, not browser operation. |
| [Fluent Speech Commands official page and license](https://fluent.ai/fluent-speech-commands-a-dataset-for-spoken-language-understanding-research/) | English spoken commands with speaker-disjoint splits and multiple phrasings. | The provider states the dataset is for academic research only and prohibits commercial testing, benchmarking, or product development. Exclude it from Lightbrowse product evaluation. |
| [NII Speech Resources Consortium](https://www.nii.ac.jp/dsc/idr/en/speech/) and [Japanese Mobile Phone Speech Data, 474 hours](https://catalog.elra.info/en-us/repository/browse/ELRA-S0451/) | Japanese speech includes interactive, in-car, and home command categories. | Access is governed by corpus-specific ordering and license terms; the Consortium states use is limited to non-commercial research. Do not download or score it for release acceptance unless the actual agreement explicitly permits this project and use. |
| [Meta Fair-Speech](https://ai.meta.com/datasets/speech-fairness-dataset/) | 26,471 human voice-assistant commands from 593 U.S. participants; useful for English ASR/model fairness diagnostics. | Its [license](https://ai.meta.com/datasets/speech-fairness-downloads/) permits only robustness/fairness evaluation of AI/ML models in natural-language or speech applications, forbids use for other purposes and embedding/redistributing the data, and does not offer Japanese command coverage. Do not use it to claim the end-to-end Lightbrowse release gate without a clear fit to those terms. |
| [FutureBeeAI Japanese Wake Words & Voice Commands](https://www.futurebeeai.com/dataset/wake-words-and-commands-dataset/wake-words-and-commands-japanese-japan) | Commercial Japanese human command recordings from 50+ native speakers, with a stated free sample. | The vendor's [sample policy](https://www.futurebeeai.com/policies/ai-ethics-responsible-policy) restricts samples to short-term dataset evaluation before purchase and prohibits research, internal testing, model training, or commercial activity. The [standard purchased-data policy](https://www.futurebeeai.com/policies/ai-data-license-agreement) permits internal product development/testing but forbids redistribution. Do not download/use the sample for Lightbrowse acceptance; a product-use license would be needed. |

## Current project evidence

- TTS through the in-memory source pipeline passed 6/6 targeted JP/EN browser requests, and an additional source-level physical-speaker/microphone smoke was only a few targeted trials. These are integration regressions, not human-command acceptance.
- Japanese Common Voice has been used for false-activation regression. Passing again on the same exposed recordings is not a held-out result and does not demonstrate positive command accuracy.
- The exact-source unsigned Windows review package is now documented in [Windows review 47612790383](../packaging/windows-review-47612790383.md). Separately, the latest current-source physical USB-microphone diagnostic detected input and reached D1, but D1 requested clarification without acting. This still does not identify whether the transcript or D1 choice caused the mismatch; see [the physical mic report](current-source-physical-speaker-mic-smoke-2026-12-06.md). No waveform or transcript was retained.

## Evaluation handling

1. Keep any downloaded audio, transcripts, and per-utterance outputs outside Git and outside the distributable package.
2. Freeze the exact source revision, data-card/license snapshot, dataset revision, manifest hashes, speaker-disjoint split, and success labels before measuring.
3. Score positive intent match, required entities, independently verified browser outcome, false activation on non-command speech, ASR errors, and abstentions separately. Report denominators; do not count repeated replay of exposed clips as new samples.
4. Do not call the bilingual human-speech gate passed until at least 100 held-out human utterances per stated scope have valid use rights and meet the thresholds.

## Result

The public sources reviewed here do not provide a clearly release-appropriate, bilingual, human-recorded browser-command set that directly satisfies the acceptance requirement. Common Voice is usable for limited ASR/negative regression but is not a command-intent benchmark. Meta Fair-Speech is a possible English model-fairness diagnostic only under a narrow purpose license; FutureBeeAI's free sample is limited to pre-purchase quality evaluation and cannot be used for product testing. Other command-oriented candidates have non-commercial/research-only restrictions or require corpus-specific permission. No restricted sample was downloaded or used. Synthetic replay remains useful for development but cannot substitute for this human-speech gate.
