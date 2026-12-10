# Active voice path source privacy smoke (2026-12-05)

## Result

Ran the production routed-ASR → D1 → browser loop on the current source tree with two generated WAV instructions replayed through the listener's in-memory input stream. The browser used its local navigation fixture; the goal verifier independently checked the exact Downloads destination.

| Language | Outcome | Elapsed | Audio SHA-256 | Sampled process-tree TCP |
| --- | --- | ---: | --- | --- |
| Japanese | Pass; one D1-selected click; independent destination check passed | 13.0 s | `6a14f3346bfcb5aef94a28d61a0dff86a4fd2787bd24362cf47190e0df647e20` | None observed |
| English | Pass; one D1-selected click; independent destination check passed | 9.2 s | `935a246d77f3815f2d74738a2cbaa9a76dd1f38e5f2c60e5800ec7c27c02a98a` | `127.0.0.1:9932` observed once; local D1 endpoint |

Both runs exited with code 0. No files appeared in the isolated roaming AppData, LocalAppData, or TEMP/TMP roots before, during, or after the smoke. The generated WAVs and JSON reports are outside Git. No transcript text is recorded in the harness output. The latest report files are `D:/CodexData/Lightbrowse/active-voice-source-audit-20261205/ja-final.json` and `en-final-v2.json`.

The repeatable harness is [audit_source_voice_smoke.ps1](../../scripts/audit_source_voice_smoke.ps1). It samples the Python process tree's TCP and UDP state every 250 ms and records only observed endpoints; a zero sample is not proof that no brief connection occurred. The separate, pre-existing D1 server is outside that process tree. These tests use synthetic audio, not a physical microphone or human speech, and run the source tree rather than the packaged executable. They demonstrate the local voice-to-browser path and its monitored storage behavior only; they do not pass the human-speech gate or clear exact-package, broader active-mode privacy, or public-release requirements.
