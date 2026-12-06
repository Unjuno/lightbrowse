# Windows review build 47653752132

Date: 2026-12-06. Successful Windows review for PR head `14b02653c8db56cda142cb40d5a4af1536609f0d`; the exact Windows workflow checkout and package source is `5b964214ff1a175e02b7874dda583ba09c9fecb6`. This is a review build, not a public release.

## Verified

- Locked Windows source suite: **748 tests passed**.
- The packaged WebEngine/render smoke, clean-folder launch, empty-model-store first-run UI smoke, per-user install/launch/uninstall, license-material checks, and exact corresponding-source bundle generation/upload passed.
- The package contains **592 files / 589,205,414 bytes**. `main.exe` SHA-256: `40347acd99b21bd603a1e8ef227ed56696403398d64acdad262bf2d3cf13cc59`.
- Authenticode is **NotSigned**.
- The audit indexes 90 notice/license materials and 115 native PE files. I independently checked all 90 indexed license/material paths, sizes, and SHA-256 values: **90/90 matched**. This verifies integrity, not license applicability or redistribution rights.
- Exact corresponding-source artifact `15990196942`: **711,832,916 bytes**, expires **2027-01-05**. It includes the exact first-party checkout, eight pinned Qt/PySide/Qt module source archives, and package notices.
- Review package artifact `15990052823`: **589,430,284 bytes**, expires **2026-12-13**. Audit artifact `15990355500`: **749,845 bytes**, expires **2027-01-05**.

Artifacts: [Windows workflow](https://github.com/Unjuno/lightbrowse/actions/runs/47653752132), [review package](https://github.com/Unjuno/lightbrowse/actions/runs/47653752132), [audit and corresponding source](https://github.com/Unjuno/lightbrowse/actions/runs/47653752132).

## Exact-package privacy probe limits

The 20-second exact-package probe disabled the microphone, used the default page, and closed normally. It sampled no process-owned TCP/UDP-local endpoints and found no files in the monitored isolated application/model/temp roots. It does **not** cover active microphone capture, ASR/D1 inference, model download, browsing, transient connections, UDP remote destinations, TLS contents, or storage outside the monitored roots. It is not active-use privacy clearance or proof of clean-profile model provisioning.

## Still open

Held-out human Japanese/English speech acceptance, exact-package active-microphone privacy, packaged clean-profile model download and inference, component-specific redistribution/relink clearance, a durable corresponding-source offer, and trusted signing remain open. The package is unsigned and is not approved for public distribution.
