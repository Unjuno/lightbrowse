# Windows review build 47647449942

Date: 2026-12-06. Successful Windows review build for PR head `b0b5a546c4648ad9f6122d5105baf006ec3de3a5`. The workflow built merge checkout `83e04cc19dcdd4ecc5c694370b19913fd0aa7e66`. This is a review artifact, not a public release.

## Verified

- Locked source suite: **748 tests passed**. Dependency lock and installed-package checks passed.
- Packaged WebEngine/render smoke, clean-folder startup, empty-model-store first-run UI smoke, and per-user install/launch/uninstall passed. The first-run UI smoke did not download or run models.
- The package contains **592 files** totaling **589,205,414 bytes**. `main.exe` SHA-256: `6847ad2d858011e620d07abe46630fa52a2c35c008221ce53ed72d43fe192875`.
- Authenticode is **NotSigned**.
- Qt WebEngine 6.140.0 runtime and Qt/PySide corresponding-source inputs were hash-verified and staged. The package inventory has 90 notice/license files.
- Corresponding-source artifact: **711,812,436 bytes**, expires **2027-01-05**. It contains the exact first-party merge checkout and pinned Qt/PySide sources and notices; temporary CI hosting is not a durable recipient source offer.
- Review package artifact: **589,430,284 bytes**, expires **2026-12-13**. Audit artifact: **749,847 bytes**, expires **2027-01-05**.

Artifacts: [Windows review workflow](https://github.com/Unjuno/lightbrowse/actions/runs/47647449942), [package audit](https://github.com/Unjuno/lightbrowse/actions/runs/47647449942), [corresponding source](https://github.com/Unjuno/lightbrowse/actions/runs/47647449942).

## Exact-package privacy probe limits

The package was observed for 20 seconds on its default page with the microphone explicitly disabled. It exited normally with code 0, no sampled process-owned TCP/UDP endpoints were reported, and no files appeared in the isolated monitored app-data, model-store, and temporary roots. It did **not** exercise active microphone capture, ASR/D1 inference, first-run model provisioning/download, or user-supplied browsing. Transient connections, UDP remote destinations, TLS contents, and storage outside the monitored roots were outside the probe. This is not active-use privacy clearance or proof of the clean-profile model path.

## Still open

Held-out human Japanese/English command acceptance, exact-package active-microphone privacy, packaged clean-profile model download and inference, component-specific redistribution/relink clearance, a durable corresponding-source offer, and trusted signing remain open. The package is a review artifact, not distribution approval.
