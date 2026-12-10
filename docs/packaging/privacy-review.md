# Privacy and network review

**Status: NOT CLEARED for release.** This page summarizes the latest evidence. Dated package probes and source reviews are preserved in [privacy review history](privacy-review-history.md).

## Latest completed package probe

Manual Windows run [48190570417](https://github.com/Unjuno/lightbrowse/actions/runs/48190570417) passed a 20-second exact-package startup probe with `--no-microphone`. It exited normally and the audit sampled no process-owned TCP connections or UDP-local endpoints, no remaining child processes, and no files in the monitored app, model, and temporary roots. This package binds `main.exe` SHA-256 `d1b667effdd74ba486a2fc4d27f2ada82295db455b3c8110efb66faae6b66777` and inventory SHA-256 `9cf66e915145910554610167ea7fd228165448222efa136209f2ba8a4f8a77c5`. Its 589,254,641-byte ZIP artifact has GitHub digest `afdd91f80dfd647e7361d0765a5b5770e59eeb028420629fff2e6658315f539c`, but the ZIP was not independently downloaded and compared with the CI inventory. The run's source commit is branch head `00f0b6b610fe651c1c7c17696cd81fdd2af24338`; the paired PR package run `48190516486` used the same Git tree and also passed the idle probe.

This is idle-startup evidence only. It does not cover active microphone listening, ASR/D1 inference, model provisioning, normal page interaction, downloads, brief network connections, UDP destinations, TLS contents, detached processes, or storage outside the monitored roots. The package was unsigned. ZIP/inventory verification establishes artifact integrity only; it does not expand the probe scope or clear distribution. See [current release status](../evaluation/current-status.md) and [Windows review history](windows-review-history.md) for exact identities and limits.

## Active-use evidence

The most recent documented active-use package probe is older: run [47951532461](https://github.com/Unjuno/lightbrowse/actions/runs/47951532461). It exercised one synthetic spoken YouTube search through the packaged microphone/ASR/D1/browser path. The search reached the expected results page, but the generated pause command was not acted on. The app exited normally and wrote no files in the isolated monitored roots. Sampling observed HTTPS connections and a loopback D1 connection; the D1 server itself was outside the sampled process tree.

That result demonstrates one bounded synthetic path on an older executable. It is not human speech acceptance, does not identify all network destinations or payloads, and does not establish behavior for the current package.

On current source commit `c5d4556`, a new isolated audit replayed one generated Japanese and one generated English PCM WAV through the production listener, routed ASR, D1, and a local navigation fixture. Both runs exited normally and independently verified the expected fixture destination. The isolated roaming AppData, LocalAppData, and TEMP/TMP roots were empty before, during, and after. The Japanese run sampled one process-tree TCP connection to the separate local D1 service at `127.0.0.1:9932`; the English run sampled none. Audio and reports are outside Git under `D:/CodexData/Temp/lightbrowse-source-voice-audit-20261209/`; identities and limits are in [privacy history](privacy-review-history.md#2026-12-09-current-source-bilingual-synthetic-voice-audit).

This is generated speech replay, not physical microphone capture, human accuracy, packaged-app behavior, public browsing, or broad privacy clearance. Socket sampling was every 250 ms and cannot rule out brief connections, traffic outside the process tree, UDP remote destinations, payload contents, or writes outside the isolated roots. The D1 service was pre-existing and outside the audited process tree.

## Data and persistence boundaries

The documented design runs speech recognition locally, sends D1 requests to a local loopback service, fetches model/runtime assets from Hugging Face and GitHub after user-initiated setup, and makes ordinary web requests to sites selected by the user. Browser session data is intended to remain off the record; model assets persist separately in the configured model store. These are design/source findings, not a complete runtime guarantee. Dated source inspection and package observations are in [the history](privacy-review-history.md).

## Remaining checks

- Capture the exact release candidate during active listening, local ASR/D1 inference, model provisioning, normal browsing, and downloads; inspect network destinations and storage beyond the current narrow process/root sampling.
- Review third-party runtime telemetry and update behavior for the exact package.
- Confirm browsing session data is removed at shutdown while model assets remain only in the documented model store.
- Repeat the relevant privacy checks against the exact signed release build.

Do not describe the product as privacy-cleared until those checks pass. A passing idle probe or source scan alone is insufficient.
