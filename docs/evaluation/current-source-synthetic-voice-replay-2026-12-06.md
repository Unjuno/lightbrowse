# Current-source synthetic voice replay regression (2026-12-06)

Replayed four previously generated SAPI WAVs through the current production continuous-listener callback, routed ASR, local D1, browser action boundary, and independent goal verifier on source commit `5a22acef8ecf8244c8a2de6be9e3ffbca94e221a`. The WAVs stayed outside the repository and were not regenerated or saved by the run.

| Language | Kind | Result | Browser actions | Independent result | Time |
| --- | --- | --- | --- | --- | ---: |
| English | Positive: open Python downloads | Pass | 1 click | Exact local fixture destination verified | 41.8 s |
| Japanese | Positive: open Python downloads | Pass | 1 click | Exact local fixture destination verified | 132.6 s |
| English | Negative: conversational greeting | Pass | 0 | D1 classified as non-browser request | 7.9 s |
| Japanese | Negative: conversational greeting | Pass | 0 | D1 classified as non-browser request | 8.7 s |

Replay source files and SHA-256:

- `D:\CodexData\Lightbrowse\synthetic-voice-smokes-20261205\en-downloads.wav` — `935a246d77f3815f2d74738a2cbaa9a76dd1f38e5f2c60e5800ec7c27c02a98a`
- `D:\CodexData\Lightbrowse\synthetic-voice-smokes-20261205\ja-downloads.wav` — `6a14f3346bfcb5aef94a28d61a0dff86a4fd2787bd24362cf47190e0df647e20`
- `D:\CodexData\Lightbrowse\synthetic-voice-smokes-20261205\en-negative.wav` — `f2bc271ca4e33bac198ff8dc59e4543fec79b03f988526d16b2287df7f3df925`
- `D:\CodexData\Lightbrowse\synthetic-voice-smokes-20261205\ja-negative.wav` — `c814ae209cd61c2f6c51b7ca9b246a2629c9dbefc3d55e501b78a8fdfb590c5d`

The English command transcript and Japanese command transcript matched their intended prompts; the Japanese greeting ASR returned only `こんにちは`, and D1 still made no browser request. The negative cases executed zero actions. The positive cases each navigated one link and passed the independent fixture URL check. No browser operation was made against a live external account or site.

An initial attempt with the harness's 100-second default expired while the ASR model was still warming up and before the injected WAV produced a nonzero input level. It was discarded, not counted. Re-running with a 300-second allowance reached the input and passed; this demonstrates why replay startup time must be kept separate from command-path timing when interpreting the smoke. The reported elapsed times include cold ASR initialization and must not be presented as utterance-response latency.

This is four synthetic regression cases, not held-out human-speech evidence and not a benchmark. It does not meet the bilingual human-command threshold or prove exact-package privacy. Audio and ASR/model assets are not included in Git. Release remains **NOT READY**.

## Replay on observation-stall fix (source 97472fa)

Replayed the same four WAV fixtures after the browser observation-stall fix on source commit `97472fad7b74687076c6a6d1b3a4a771beb3e154`. English and Japanese positive requests each selected one link and passed the independent Python downloads fixture URL check. Both conversational greetings were classified as non-browser requests with zero selected or executed actions. All four runs observed input levels above the 1% minimum.

| Language | Kind | Result | Actions | Independent result | Time from audio |
| --- | --- | --- | ---: | --- | ---: |
| English | Positive: open Python downloads | Pass | 1 click | Fixture URL verified | 8.5 s |
| Japanese | Positive: open Python downloads | Pass | 1 click | Fixture URL verified | 31.6 s |
| English | Negative: conversational greeting | Pass | 0 | Ignored; listening continues | 5.7 s |
| Japanese | Negative: conversational greeting | Pass | 0 | Ignored; listening continues | 5.9 s |

Runs used the production-routed ASR and local D1 decision path. The WAV data was replayed in memory and remained outside Git. This repeats known synthetic examples and must not be counted as new holdout samples or human-speech acceptance; the human Japanese/English accuracy and false-activation gate remains open. The run does show that the current observation retry/fallback change did not break these four synthetic paths.

## Replay timing and stability follow-up

The smoke harness now separates listener/model startup from time measured after the first injected audio frame. Startup has its own 300-second limit; the existing 100-second task limit starts at the audio frame (or SAPI playback launch), and a negative idle result is timed from the end of the input. A Japanese positive replay passed with 1.6 seconds of startup and 11.5 seconds from first audio to independent destination verification. After the negative-case DOM read was removed, English and Japanese conversational WAVs passed in 6.7 and 20.7 seconds, respectively, with no action and no goal completion.

An English positive replay recognized its intended text but the browser UI did not return an observation/action result before the task deadline. A prior run of the same English WAV on this source had passed, so the latest result is recorded as an end-to-end stability failure, not as an ASR semantic error. The harness fix has focused coverage (`tests.test_live_tts_microphone_smoke` and `tests.test_voice_evaluation`: 54 tests passed). A full-suite rerun ended with **705 tests, 2 Qt WebEngine observation timeouts**; both affected cases passed when rerun individually. Thus the focused audio harness tests pass, but that full-suite run is not green and the intermittent Qt integration timeout remains open.
