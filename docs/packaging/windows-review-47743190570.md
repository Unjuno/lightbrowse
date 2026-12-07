# Windows review package 47743190570

Run: [Windows source and package review](https://github.com/Unjuno/lightbrowse/actions/runs/47743190570)  
PR: [#1](https://github.com/Unjuno/lightbrowse/pull/1)  
PR head: `920c6dd86f5b4fec528ca2811b0af090c5ddcf68`  
Audited checkout (GitHub PR merge revision): `f84488104522c4a2e6bc6c03f38cf980a975402d`

## Results

- The locked Windows source suite passed **750 tests**.
- The unsigned review package built successfully: **592 files / 589,282,874 bytes**.
- `main.exe` SHA-256: `0687530eccf1715e76d29f3f2e035ad5eb639121b17dbd4ff0ef6e50e36545da`; Authenticode is **NotSigned**.
- Hash-verified Qt WebEngine SDK runtime, notices, PySide/Qt source archives, and the corresponding-source bundle were produced successfully.
- The package workflow passed its packaged rendering and JavaScript checks, clean-folder launch, empty-model-store first-run screen, per-user install/launch/uninstall, shortcut, and uninstaller checks.
- The first-run screen was reviewed without accepting D1 terms, downloading the model, or running inference. Model/runtime assets are not bundled.
- The exact-package 20-second privacy probe opened the default blank page with `--no-microphone`. It observed no sampled process-owned TCP/UDP endpoints and no files in the monitored application/model/temp roots. It did not exercise active audio, ASR/D1 inference, model download, arbitrary browsing, transient connections, TLS contents, or unmonitored storage.
- Hash inventories and source materials are integrity evidence, not legal clearance or durable corresponding-source delivery.

## Temporary workflow artifacts

| Artifact | Size | SHA-256 | Expires |
| --- | ---: | --- | --- |
| `lightbrowse-windows-review-47743190570` | 589,507,745 bytes | `c7cc54e5ae4e7836840c3abef86c537f02c6c786995561c1fc55325f5d49fbfa` | 2026-12-14 |
| `lightbrowse-corresponding-source-47743190570` | 711,925,076 bytes | `481898beb4871a412422a90bcf9a91bdcda4d45c12dbce78f3640901c46609fd` | 2027-01-06 |
| `lightbrowse-windows-audit-47743190570` | 749,851 bytes | `f39e0f203e96bf3fda9c4634934a7de3fb5b06fd9d0fb4711dc2a3bb69e2e14c` | 2027-01-06 |
| `lightbrowse-package-build-logs-47743190570` | 99,623 bytes | `258cdd0903e401b57cbbd9dba16ea7f7f91d239f309a1aa38fa21c5fcbd357ef` | 2027-03-07 |

The package is an unsigned review build, not a public release. Active-use privacy, clean-profile model download/inference, model-term acceptance, complete third-party redistribution/relink clearance, durable corresponding-source delivery, and trusted signing remain open. **Not approved for public distribution.**
