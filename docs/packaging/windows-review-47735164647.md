# Windows review package 47735164647

Run: [Windows source and package review](https://github.com/Unjuno/lightbrowse/actions/runs/47735164647)  
PR: [#1](https://github.com/Unjuno/lightbrowse/pull/1)  
PR head: `3a9afc9664d61d87e106e22ded5cacd2eae49365`  
Audit source commit: `a94c7c0ee8fe3bcadbfad080f7a47a6dbe958280`

## Results

- The locked Windows source suite passed **750 tests**.
- The unsigned review package built successfully: **592 files / 589,282,874 bytes**.
- `main.exe` SHA-256: `bac8b1a555f183f2d82d7f48cb9be03b38c2e1636b35453f53ce29d9d1cd5571`; Authenticode is **NotSigned**.
- The workflow passed the packaged render/JavaScript smoke, clean-folder launch, empty-model-store first-run UI smoke, isolated per-user install and installed launch, Start Menu shortcut creation, uninstall, model-store preservation, and uninstaller guard checks.
- The empty-model-store smoke exercised the setup prompt and paused-microphone state only. It did not accept the model license, download D1, or run clean-profile inference.
- The inventory contains **90** indexed license and notice materials; this establishes inventory consistency, not legal redistribution or relinking clearance.
- The exact-package 20-second privacy probe used `about:blank` with the microphone disabled. It observed no sampled process-owned endpoints or files in monitored roots and exited normally. It is not an active-use privacy audit.

## Temporary workflow artifacts

| Artifact | Size | SHA-256 | Expires |
| --- | ---: | --- | --- |
| `lightbrowse-windows-review-47735164647` | 589,507,745 bytes | `ddb19cc6727c5af052e830724413abea081fc593c3b9352f44756560afd69846` | 2026-12-14 |
| `lightbrowse-corresponding-source-47735164647` | 711,904,596 bytes | `b0cea94ab0abb8f000758fde20f30fad6760df58155d942af4e945a9df9733d0` | 2027-01-06 |
| `lightbrowse-windows-audit-47735164647` | 749,847 bytes | `5c65b6941bf7d94895c0fa34191711e75b8b723a10da4c4f2f8ad70d21999fb7` | 2027-01-06 |

The source and audit archives are temporary review artifacts, not a durable recipient source offer. Active-use privacy, model-license acceptance and provisioning, complete third-party clearance, recipient relinking/replacement and installation-information obligations, durable source delivery, and trusted signing remain open. **This package is not approved for public distribution.**
