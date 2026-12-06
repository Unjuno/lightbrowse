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

The public sources reviewed here do not provide a clearly release-appropriate, bilingual, human-recorded browser-command set that directly satisfies the acceptance requirement. Common Voice is usable for limited ASR/negative regression but is not a command-intent benchmark; the command-oriented candidates have non-commercial or research-only restrictions or require a corpus-specific agreement. Synthetic replay remains useful for development but cannot substitute for this human-speech gate.
