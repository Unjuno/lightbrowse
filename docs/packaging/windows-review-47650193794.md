# Windows review build 47650193794

Date: 2026-12-06. Successful Windows review build for PR head `d8c8fbcd0e93cb9da9894a667bf082713708a1f6`; the exact workflow checkout/package source commit was `94f6e727e217bd27204f4c1278f4c83d3d023cc6`. This is a review artifact, not a public release.

## Verified

- Locked source suite: **748 tests passed**. Dependency-lock and installed-package checks passed.
- Packaged WebEngine/render smoke, clean-folder launch, empty-model-store first-run UI smoke, per-user install/launch/uninstall, license-material checks, and corresponding-source staging passed. The first-run UI smoke did not download or run models.
- The package contains **592 files** totaling **589,205,414 bytes**. `main.exe` SHA-256: `2b93f5cadf96df3b292649df7dc35e6f0a707ff731be760f7c50b2ede322fed1`.
- Authenticode is **NotSigned**.
- Qt WebEngine 6.140.0 and Qt/PySide corresponding-source inputs were hash-verified and staged. The audit indexes 90 notice/license materials and 115 native PE files; inventory consistency does not establish legal applicability.
- Corresponding-source artifact `15988467311`: **711,822,676 bytes**, expires **2027-01-05**. It contains the exact first-party checkout, pinned Qt/PySide sources, and package notices; temporary CI hosting is not a durable recipient source offer.
- Review-package artifact `15988801011`: **589,430,284 bytes**, expires **2026-12-13**. Audit artifact `15988044079`: **749,849 bytes**, expires **2027-01-05**.

Artifacts: [Windows review workflow](https://github.com/Unjuno/lightbrowse/actions/runs/47650193794), [package audit](https://github.com/Unjuno/lightbrowse/actions/runs/47650193794), and [corresponding source](https://github.com/Unjuno/lightbrowse/actions/runs/47650193794).

## Exact-package privacy probe limits

The package was observed for 20 seconds on its default page with the microphone explicitly disabled. It exited normally with code 0; no sampled process-owned TCP/UDP-local endpoints or files appeared in the isolated monitored app-data, model-store, or temporary roots. The probe did **not** exercise active microphone capture, ASR/D1 inference, first-run model provisioning/download, browsing, transient TCP, UDP remote destinations, TLS contents, or storage outside the monitored roots. It is not active-use privacy clearance or proof of the clean-profile model path.

## Still open

Held-out human Japanese/English speech acceptance, exact-package active-microphone privacy, packaged clean-profile model download and inference, component-specific redistribution/relink clearance, a durable corresponding-source offer, and trusted signing remain open. The package is a review artifact, not distribution approval.
