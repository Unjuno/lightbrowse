# Windows review build 47642567662

Date: 2026-12-06. Successful unsigned review build for PR head `2a5165b`; the workflow built merge commit `e06c93481138be48fdb56e382fbab0689b4a80c2`. This is a review artifact, not a public release.

## Verified

- Locked Windows source suite: **746 tests passed**.
- Standalone package build and WebEngine/JavaScript/render smoke passed, including clean-folder startup, empty-model-store first-run UI, per-user install/launch/uninstall, model-store preservation, and uninstaller guard.
- Package: **592 files**, **589,205,414 bytes**. `main.exe` SHA-256: `256e80ae6330f883d34e493fa5e9bf71f6ac7277a6aa1d9d79e3ec85bd68c529`.
- Authenticode: **NotSigned**.
- Qt 6.140.0 WebEngine SDK and notices were staged and hash-verified. The package inventory includes **90** license/notice materials.
- Exact corresponding-source archive: **711,802,196 bytes**, tied by the workflow to the package executable and checkout. The artifact expires **2027-01-05**; it is temporary, not a durable source offer.
- Review package artifact: **589,430,284 bytes**, expires **2026-12-13**. The audit artifact expires **2027-01-05**.
- The packaged setup UI now exposes cancellation. Model provisioning runs as a child process tree and retry remains available after cancellation. Setup staging is cleaned while resumable model-cache files are preserved.

Artifacts: [Windows review workflow](https://github.com/Unjuno/lightbrowse/actions/runs/47642567662), [package audit](https://github.com/Unjuno/lightbrowse/actions/runs/47642567662), [corresponding source](https://github.com/Unjuno/lightbrowse/actions/runs/47642567662).

## Exact-package privacy probe limits

The package was observed for 20 seconds with the microphone disabled on its blank default page. The probe exited normally (code 0), sampled no process-owned TCP/UDP endpoints, and found no files in the monitored app-data, model-store, or temporary roots. It did **not** exercise microphone capture, ASR/D1 inference, model provisioning/download, or user-supplied browsing; transient connections and storage outside the monitored roots are also outside its coverage. This is not active-use privacy clearance.

The CI rendering environment can report graphics-context errors under virtualization; the packaged render and JavaScript smoke passed. Hardware-accelerated rendering remains unverified on physical GPUs.

## Still open

Human Japanese/English command acceptance, exact-package active-microphone privacy, packaged clean-profile model download and inference, component-specific redistribution/relink clearance, a durable corresponding-source offer, and trusted signing remain open. The package is a review artifact, not distribution approval.
