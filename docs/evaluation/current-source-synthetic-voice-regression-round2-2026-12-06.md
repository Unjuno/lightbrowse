# Current-source synthetic voice regression, round 2 (2026-12-06)

## Scope

Ran six new generated-SAPI WAV cases through the production routed ASR, local D1 intent/action selection, browser dispatcher, and independent browser-state verifier on branch source `23570b708601b29da85ef8e5f55d418ac7a5e6b3`. The WAVs were replayed into the listener's in-memory audio stream; no physical microphone or human recording was used. Model/runtime files and raw results are kept outside Git at `D:/CodexData/Lightbrowse/synthetic-tts-round2-20261206/`.

English used Microsoft Zira Desktop; Japanese used Microsoft Haruka Desktop. Positive cases used hands-free auto-dispatch, and YouTube search URL/query checks were independent of D1's completion choice.

## Results

| Language | Synthetic utterance | Result | Input-to-result |
|---|---|---|---:|
| English | “Search YouTube for jazz piano.” | 1 navigation action; YouTube query independently verified | 15.3 s |
| Japanese | “YouTubeでピアノジャズを検索して” | 1 navigation action; YouTube query independently verified | 14.7 s |
| English | “Yesterday I watched a jazz piano performance.” | Ignored; 0 browser actions | 7.1 s |
| English | “Someone asked me to search for a video, but I did not.” | Ignored; 0 browser actions | 7.9 s |
| Japanese | “昨日は喫茶店でピアノジャズを聞きました。” | Ignored; 0 browser actions | 10.4 s |
| Japanese | “さっき動画を探そうと思ったけど、今はいいです。” | Ignored; 0 browser actions | 9.4 s |

All **2/2** positive tasks reached the requested search and all **4/4** negative tasks caused zero browser actions. The WAV SHA-256 values and structured per-case outputs are preserved in the external directory above.

## Limits

This is a small synthetic regression, not human JP/EN semantic acceptance or a representative conversation/noise false-activation estimate. It does not satisfy the release thresholds of 100+ held-out human utterances, at least 95% intent agreement, and under 1% false activation. It covers search plus conversational rejection, not playback, arbitrary websites, or physical acoustic routing. The earlier six synthetic voice action cases remain documented in [round 1](current-source-synthetic-voice-actions-2026-12-06.md).
