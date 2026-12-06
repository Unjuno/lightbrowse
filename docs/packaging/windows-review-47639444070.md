# Windows review build 47639444070

Date: 2026-12-06. Successful unsigned review build for PR head `da7e3e1`; Windows CI checked out merge commit `7d53b2fefadee54af4f48fa48b5cb97b18765f2d`. This is not a public release.

## Verified

- Locked Windows source suite: **741 tests passed** in 72.569 seconds.
- Packaged WebEngine/JavaScript/render smoke passed before and after SDK staging; clean-folder launch, empty-model-store setup UI, per-user install/launch/uninstall, model-store preservation, and uninstaller guard all passed.
- Package: **592 files**, **589,172,192 bytes**. `main.exe` SHA-256: `6b934cd9225a27eec505f33d1731aa5a1527fcc4072420106b9a11863c8b8d18`.
- Authenticode: **NotSigned**.
- Qt 6.140.0 WebEngine SDK and notices were staged and hash-verified. The package inventory indexes **90** license/notice files.
- Exact corresponding-source archive: **711,781,716 bytes**, tied by the workflow to the package executable and checkout. The CI artifact expires **2027-01-05**; it is temporary, not a durable source offer.
- Review package artifact: **589,397,062 bytes**, expires **2026-12-13**. Compact audit artifact expires **2027-01-05**.

Artifacts: [Windows review workflow](https://github.com/Unjuno/lightbrowse/actions/runs/47639444070), [package audit](https://github.com/Unjuno/lightbrowse/actions/runs/47639444070), [corresponding source](https://github.com/Unjuno/lightbrowse/actions/runs/47639444070).

## Exact-package privacy probe limits

The package was observed for 20 seconds with the microphone disabled and on its blank default page. The probe exited normally (code 0), sampled zero process-owned TCP/UDP endpoints, and found zero files in the isolated app-data, model-store, and temporary roots. It did **not** exercise microphone capture, ASR/D1 inference, model provisioning/download, or user-supplied browsing; transient network connections and storage outside the monitored roots are also outside its coverage. This is not active-use privacy clearance.

The CI rendering smoke emitted graphics-context creation errors on the hosted virtualized runner and fell back to GLES2; the packaged render/JavaScript smoke nevertheless passed. Hardware-accelerated rendering remains unverified by this run.

## Still open

Human Japanese/English command acceptance, exact-package active-microphone privacy, packaged clean-profile model download and inference, component-specific redistribution/relink clearance, a durable corresponding-source offer, and trusted signing remain open. The package is a review artifact, not distribution approval.