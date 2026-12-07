# Windows review package 47729808776

Run: [Windows source and package review](https://github.com/Unjuno/lightbrowse/actions/runs/47729808776)  
PR: [#1](https://github.com/Unjuno/lightbrowse/pull/1)  
PR head: `ebc4ccf5ea281d1b6173fe09791acef964171622`  
Workflow checkout (merge ref): `f72fe1e934e8bc499c01dbea046fd14811dbd877`

## Results

- The locked Windows source suite passed **750 tests**.
- The unsigned Windows review package built successfully: **592 files / 589,282,874 bytes**.
- `main.exe` SHA-256: `2f733170850d3865ca2ab63ff4c70099fc3b96e6bf02e586da2416c678a8c4aa`.
- Authenticode status: **NotSigned**.
- The pinned Qt 6.140.0 WebEngine SDK was hash-verified and staged. Matching Qt WebEngine and Qt/PySide source materials were generated for the package review.
- The package inventory contains **90** indexed license and notice materials. This confirms inventory consistency only; it does not establish legal redistribution or relinking clearance.
- The exact packaged executable ran a **20-second** `--no-microphone` startup probe on the default blank page, exited normally (code 0), and produced no sampled process-owned network endpoints or files in the monitored roots. The probe did not exercise microphone capture, ASR/D1 inference, model download, browsing, transient sockets, TLS contents, or unmonitored storage.

## Temporary workflow artifacts

These are review artifacts, not durable release downloads:

| Artifact | Size | SHA-256 | Expires |
| --- | ---: | --- | --- |
| `lightbrowse-windows-review-47729808776` | 589,507,745 bytes | `0bf89a516f18ff8f23d18792cd6e568e079427bab34e559c75d775a6e3c364e5` | 2026-12-14 |
| `lightbrowse-corresponding-source-47729808776` | 711,894,356 bytes | `27e702cc749d5556310e243b472bbb815a6d91caf76feb54a514755ccf3ef996` | 2027-01-06 |
| `lightbrowse-windows-audit-47729808776` | 749,849 bytes | `a159b22998d96e5e939b036d362ed1055f6718f585149515d09e84d718422613` | 2027-01-06 |

The compact audit summary and privacy probe were inspected. Artifacts are available from the workflow link above while retained. The source companion is not durably hosted, and this workflow did not validate public distribution terms or apply a trusted signature. Human-spoken acceptance, active-use privacy, model provisioning on a clean machine, complete third-party clearance, durable corresponding-source delivery, and trusted signing remain open. **This package is not approved for public distribution.**
