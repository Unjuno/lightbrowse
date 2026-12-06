# Windows package review 47626428320

Run: [Windows source and package review](https://github.com/Unjuno/lightbrowse/actions/runs/47626428320)  
Built checkout: `29398c2e8743cfc524cb85ae8ef0d1ff7751fb12`  
Workflow branch head: `753166c1c9d5f46736e85876ef473f43cbaaecf4`

## Verification

- The locked source suite passed: **734 tests**.
- Windows package build and packaged WebEngine rendering passed.
- Clean-folder launch, per-user install/launch/uninstall, Start Menu shortcut, model-store preservation, and uninstaller guard passed.
- Package inventory: **592 files / 589,152,736 bytes**.
- `main.exe` SHA-256: `720fb664cf94271b77f2d67813a34271788153801f6e8b2d181f4f27bc40d4d0`.
- Authenticode: **NotSigned**.
- Package license inventory verification passed for the staged package materials.
- The 20-second exact-package privacy probe ran with microphone disabled: no sampled TCP/UDP endpoints, files under monitored roots, or model-store files; the process exited normally. Active microphone, model download, inference, browser traffic, and other listed probe exclusions remain untested.

## Corresponding-source artifact

The workflow staged and hash-checked all eight pinned Qt WebEngine, PySide6, and Qt module source archives on this pull-request run. It generated a source bundle containing those archives, the exact checkout's first-party `git archive`, and the package's **90** indexed license/notice materials. The bundle metadata associates it with the checkout above and the exact `main.exe` hash above.

- Bundle size: **711,740,546 bytes**
- Bundle SHA-256: `2b76f5bd19df3bfadf7e417467162e61dc1419e0e3b2876c9d1eb1cfd4394526`
- GitHub Actions artifact: `lightbrowse-corresponding-source-47626428320` (artifact ID `15978084245`)
- GitHub artifact wrapper SHA-256: `6a833fd8e39e3947dd46cbfad0543b0efbf60a5bc36dfe477c9b0de30c6fb2a4`
- Artifact retention expires **2027-01-05**; this is temporary review delivery, not a durable release source offer.

The Windows review artifact is `lightbrowse-windows-review-47626428320` (ID `15978278061`, 589,377,606 bytes, expires **2026-12-13**). The audit artifact is `lightbrowse-windows-audit-47626428320` (ID `15978243166`, 749,851 bytes, expires **2027-01-05**). Artifact wrapper digests and expirations are available from the GitHub Actions run metadata.

This run verifies the structural CI path and package behavior. It does **not** clear distribution terms, provide durable source hosting, test recipient Qt relinking/replacement and installation instructions, assess active-microphone privacy, satisfy held-out human speech gates, or sign the executable. Public release remains **NOT READY**.
