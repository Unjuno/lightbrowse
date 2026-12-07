# Current-source bilingual voice path smoke (2026-12-06)

Measured product source: `ebc2a4f91b7737d914cd436cc8411a41f84a6f58` on Windows 11. This is a development smoke only; it is not the human-speech release evaluation.

## In-memory synthetic WAV path

Four previously generated SAPI WAVs were replayed in memory through the current continuous listener, production routed ASR, local D1 decision, browser boundary, and independent local fixture verification.

| Language | Input | Outcome | Browser actions | Independent check |
| --- | --- | --- | ---: | --- |
| English | Synthetic Python downloads command | Pass | 1 click | Exact local destination verified |
| Japanese | Synthetic Python downloads command | Pass | 1 click | Exact local destination verified |
| English | Synthetic conversational greeting | Pass | 0 | Ignored; listening continued |
| Japanese | Synthetic conversational greeting | Pass | 0 | Ignored; listening continued |

All four runs exited normally and left zero files in the monitored isolated roaming AppData, LocalAppData, and TEMP/TMP roots. The 250 ms process-tree sampler saw one loopback TCP connection to `127.0.0.1:9932` during the English positive case and no sampled TCP or UDP endpoint in the other three runs. The D1 server is a separate process; brief connections can be missed. This is not a complete network audit.

Transcript-free audit reports are outside Git under `D:/CodexData/Lightbrowse/active-voice-final-ebc2a4f-*.json`:

- English positive: SHA-256 `cc2fcdf9fb440a48591978e4c7aa3f953165477f3831a95a58799a91fa4d1cbd`
- Japanese positive: SHA-256 `939cd6d05229e6e077f8ecf612779fbce7a7b4250a36ee995f25d0a64ce9f447`
- English negative: SHA-256 `4b08347454c10c717548eb8f5b9242312504d3ac58517b3e1ef73999c7322f2b`
- Japanese negative: SHA-256 `d7268d45e4540aeaa4bbb9ddc60c7640a1221184ed535a5c03bd2887ba47c54e`

## Physical microphone / speaker route diagnostic

Also exercised the Windows SAPI speaker output through the selected USB Condenser Microphone input. At SAPI volume 35 and 70, the generated English positive command was classified as “not a browser request”; no browser action ran. The observed microphone RMS was 2.5% and 2.7%, respectively. The second diagnostic's D1 score strongly preferred `not_browser_request` (0.906), and the recognized synthetic text did not match the instruction. This identifies an acoustic/ASR setup limitation on this machine; it is **not** a human-speech sample or a success for the positive command. Both logs remain outside the repository under `D:/CodexData/Lightbrowse/real-mic-tts-en-*.log`.

No real human utterance was included in this run. The existing evaluation set review found no rights-cleared bilingual human browser-command corpus. Therefore the required 100 held-out human utterances, semantic accuracy >=95%, and false activation <1% remain unmeasured and open. Synthetic samples must not be counted toward those thresholds. Exact packaged active-listening privacy also remains unverified.
