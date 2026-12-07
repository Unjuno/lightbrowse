# Windows review package 47740547049

Run: [Windows source and package review](https://github.com/Unjuno/lightbrowse/actions/runs/47740547049)  
PR: [#1](https://github.com/Unjuno/lightbrowse/pull/1)  
PR head: `0f121341283c68302ae34893d3adab65aea65e23`  
Audited checkout (GitHub PR merge revision): `68447e2b0e1494e98ce062a2fadb8c9f7ed1d717`

## Results

- The locked Windows source suite passed **750 tests**.
- The unsigned review package built successfully: **592 files / 589,282,874 bytes**.
- `main.exe` SHA-256: `f00cf249ee01295474813de274e19f93e39a126023c4db0f20ec1d457cf2a8e6`; Authenticode is **NotSigned**.
- The workflow passed packaged Qt WebEngine/JavaScript/render smoke checks, clean-folder launch, empty-model-store first-run UI smoke, isolated per-user install and installed launch, Start Menu shortcut creation, uninstall, model-store preservation, and uninstaller guard checks.
- The first-run smoke exercised the setup prompt with the microphone disabled. It did not accept model terms, download D1, or run inference. Model/runtime assets are not bundled.
- The exact-package 20-second privacy probe used `about:blank` with `--no-microphone`. It observed no sampled process-owned TCP/UDP endpoints and no files in monitored app/model/temp roots. It did not exercise active listening, ASR/D1 inference, model downloads, arbitrary browsing, transient connections, TLS payloads, or unmonitored storage.
- The build logs include Chromium GPU shared-context warnings under the workflow's headless GPU-disabled configuration; the packaged render/JavaScript smoke still passed. This does not establish rendering on physical GPU drivers.
- The inventory and staged Qt/PySide source materials were hash-checked. This is an inventory result, not legal clearance or a durable source offer.

## Temporary workflow artifacts

| Artifact | Size | SHA-256 | Expires |
| --- | ---: | --- | --- |
| `lightbrowse-windows-review-47740547049` | 589,507,745 bytes | `d19802a9e1397312330cd86ce1bc4799209e4ef56f851bf226397942d4ed8277` | 2026-12-14 |
| `lightbrowse-corresponding-source-47740547049` | 711,914,836 bytes | `ef87ecee88d17a9401ff7afddef64cffb4cfe140e3f926fa319112c5da54c5d0` | 2027-01-06 |
| `lightbrowse-windows-audit-47740547049` | 749,853 bytes | `938ea4c2c6e4f77c5358337058ff3e78b5c69024d94b61e9277847ff7b58d443` | 2027-01-06 |

The workflow artifacts are temporary review outputs. Active-use privacy, clean-profile model download/inference, D1 license acceptance, complete third-party redistribution/relink clearance, durable corresponding-source delivery, and trusted signing remain open. **This package is not approved for public distribution.**
