# Current-source Japanese and English synthetic speech regression

Ran the production continuous-listener path on product source `04d4d51bae51841887e002501801d8f4a32f41e9`, using generated Japanese and English WAVs replayed into the in-memory microphone stream. The run exercised routed ASR, D1, the browser action boundary, and an independent local page-state verifier.

| Locale | Input | Outcome | Selected / executed browser actions | Elapsed |
| --- | --- | --- | --- | ---: |
| Japanese | Python Downloads request | Goal independently verified | 1 click / 1 click | 16.7 s |
| English | Python Downloads request | Goal independently verified | 1 click / 1 click | 11.6 s |
| Japanese | Conversational greeting | Ignored as a non-request | 0 / 0 | 11.7 s |
| English | Conversational greeting | Ignored as a non-request | 0 / 0 | 8.1 s |

Both negative inputs had zero selected and executed browser actions. Inputs had sufficient level for the test harness (16.7–34.0% RMS). This confirms that the latest Japanese Reazon-first routing still reaches the voice-to-browser path on these known synthetic examples and preserves the two conversational no-action cases.

This is a repeated synthetic smoke, not new held-out human speech. It does not estimate the 95% human semantic accuracy or under-1% false-activation thresholds, does not include environmental noise or varied speakers, and does not test the packaged executable. Audio files and a transcript-free result record are stored outside Git. Result JSON SHA-256: `361cec8e2fad17e5a6ef80ee4cd5fc5d1ff4b31ce9aac6aca85ec4af676b5fac` at `D:/CodexData/Lightbrowse/voice-route-current-04d4d51/current-source-synthetic-audio-regression.json`.

## Current-source storage and endpoint sampling

Repeated the Japanese and English synthetic positive paths under isolated roaming AppData, LocalAppData, and TEMP/TMP roots while sampling the Python process tree's TCP/UDP endpoints every 250 ms. Both runs exited 0, independently verified the requested page transition, and recorded zero files in all three monitored roots before, during, and after. Each recorded only one established TCP sample to the local D1 endpoint `127.0.0.1:9932`; no UDP endpoint was observed. The separate D1 server is outside the sampled process tree; short-lived connections could be missed. This is source-tree evidence and does not cover the packaged executable, human voice, model installation/download, arbitrary browsing, or every storage/network path.

- Japanese audit: `D:/CodexData/Lightbrowse/voice-route-current-04d4d51/ja-active-privacy-audit.json`; SHA-256 `05f91a243d12d1473749451530849ea1b0cea1c16c52fdfd51f24015923007c2`
- English audit: `D:/CodexData/Lightbrowse/voice-route-current-04d4d51/en-active-privacy-audit.json`; SHA-256 `0b438faca3ee73291e585877aea2c641912f721a92ac0ee85c9c44e8db5e657d`
