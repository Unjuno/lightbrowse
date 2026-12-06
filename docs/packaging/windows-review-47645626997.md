# Windows review build 47645626997

Date: 2026-12-06. Successful Windows review build for PR head `4fcc7e2226b6dbfdd469a09065fef6873f1790e0`. The workflow built merge checkout `1fe3d3dfb8eb855457003b43922ab75004783eca`. This is a review artifact, not a public release.

## Verified

- Locked source suite: **748 tests passed**. Dependency-lock checks, installed-package checks, and Python compile checks also passed.
- Packaged WebEngine, JavaScript, and render smoke passed; clean-folder startup, empty-model-store first-run UI smoke, and per-user install/launch/uninstall checks passed. The first-run UI smoke does not download or run the models.
- The package contains **592 files** totaling **589,205,414 bytes**. `main.exe` SHA-256: `2eb478cf9f2c86733a1347e68a50b2b1b7f2339f1c07eebc7b1db7fc529bb3b3`.
- Authenticode is **NotSigned**.
- The hash-pinned Qt WebEngine SDK and corresponding-source inputs were staged. The package license inventory verified **90** notice/license files.
- Exact corresponding-source bundle: **711,812,436 bytes**, with the exact first-party merge checkout, pinned Qt/PySide source archives, and package notices. The artifact expires **2027-01-05**; this is temporary CI hosting, not a durable source offer.
- Review package artifact: **589,430,284 bytes**, expires **2026-12-13**. The compact audit artifact expires **2027-01-05**.
- The packaged setup-child dispatch is covered by tests: it launches only a pinned setup script and rejects arbitrary script names before execution.

Artifacts: [Windows review workflow](https://github.com/Unjuno/lightbrowse/actions/runs/47645626997), [package audit](https://github.com/Unjuno/lightbrowse/actions/runs/47645626997), [corresponding source](https://github.com/Unjuno/lightbrowse/actions/runs/47645626997).

## Exact-package privacy probe limits

The package was observed for 20 seconds on its default page with the microphone explicitly disabled. It exited normally with code 0, no sampled process-owned TCP/UDP endpoints were reported, and no files appeared in the isolated monitored app-data, model-store, and temporary roots. It did **not** exercise active microphone capture, ASR/D1 inference, first-run model provisioning/download, or user-supplied browsing. Transient connections, UDP remote destinations, TLS contents, and storage outside the monitored roots were also outside the probe. This is not active-use privacy clearance or proof of the clean-profile model path.

## Still open

Held-out human Japanese/English command acceptance, exact-package active-microphone privacy, packaged clean-profile model download and inference, component-specific redistribution/relink clearance, a durable corresponding-source offer, and trusted signing remain open. The package is a review artifact, not distribution approval.
