# Current-source FLEURS read-speech negative regression (2026-12-05)

Replayed the previously used, frozen FLEURS test split through the product's routed ASR, production microphone-origin intent/fidelity decision, and local D1 Omni 2B Q8_0 endpoint after the Japanese ASR routing update. Product source was `8264107c01041d3caa11e1008a5e9177582b15b5`.

| Locale | Human clips | ASR accepted segments | D1 audio-review segments | Held segments | False activation clips | D1 failures |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 50 | 51 | 0 | 2 | 0 | 0 |
| Japanese | 50 | 4 | 56 | 5 | 0 | 0 |
| **Total** | **100** | **55** | **56** | **7** | **0** | **0** |

D1 made 111 decisions across production-length segments; each returned `ignore`. The evaluation harness executed no browser actions. There were no ASR or D1 errors. The Japanese pipeline sent most segments to D1 because Reazon and Whisper disagreed; this is safe on this sample but has a latency cost. The low-confidence segments were held without dispatch and are counted separately from D1-ignored clips.

This is a regression replay of a previously exposed human **read-speech** set (Google FLEURS test, dataset revision `70bb2e84b976b7e960aa89f1c648e09c59f894dd`, CC BY 4.0). It is not new held-out acceptance evidence, spontaneous conversation, environmental noise, or positive browser-command accuracy. It does not satisfy the 100+ held-out human command criterion and does not establish the under-1% false-activation rate for arbitrary speech.

Raw audio and transcript text were not saved by the evaluator. The original audio files and frozen selection manifest remain outside Git under `D:/CodexData/Lightbrowse/fleurs-human-negative-20261205/`. The transcript-free result is `D:/CodexData/Lightbrowse/fleurs-human-negative-20261205/human-read-speech-negative-current-8264107.json`, SHA-256 `4ef1ffb7cb3e109035bbfd000803589dfb39635d2b8b2919d814b70c5e74de6f`.
