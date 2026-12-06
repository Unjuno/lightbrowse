# Windows review build 47696582360

Date: 2026-12-07 JST. Successful Windows review for PR head `4b44f6ba66068a3e053b323fe5877cc91ac9623c`; the exact pull-request merge checkout and package source is `038f063c8df3d47b82f5fa0145562f7476c2df5c`. This is a review build, not a public release.

## Verified

- Locked Windows source suite: **750 tests passed**.
- The unsigned review package built successfully; packaged render smoke, clean-folder launch, empty-model-store UI smoke, per-user install/launch/uninstall, license inventory, hash-pinned Qt WebEngine staging, and exact corresponding-source bundle creation/upload passed.
- Package inventory: **592 files / 589,206,074 bytes**. `main.exe` SHA-256: `9ff34ed20323418d95a9675e28b3dd05f28f5eb8eef42d920e071de647007ff4`. Authenticode: **NotSigned**.
- The package inventory contains `setup\download_asr.py` with SHA-256 `71b358be13fa757c3ddfe0c1ae9f3b847be3582edddd320c844b9537ecce0698`, matching the current source file exactly. The ASR completeness check is present in this review package.
- The audit indexes **90** license/notice materials and **115** native PE files. Inventory and corresponding-source presence do not by themselves clear redistribution or relinking obligations.
- Corresponding-source artifact: **711,853,396 bytes**, expires **2027-01-05**. Review-package artifact: **589,430,945 bytes**, expires **2026-12-13**. These are temporary CI artifacts, not durable source delivery.
- Workflow: [Windows source and package review](https://github.com/Unjuno/lightbrowse/actions/runs/47696582360).

## Privacy probe limits

The packaged 20-second probe used `--no-microphone`, opened the default page, and exited normally. It sampled no process-owned TCP/UDP-local endpoints and found no files in the monitored model/temp roots. It does not cover active microphone capture, ASR/D1 inference, model download, browsing, transient connections, remote UDP destinations, TLS contents, or unmonitored storage. It is not active-use privacy clearance.

## Still open

Held-out human Japanese/English speech acceptance, active-use package privacy, packaged consent/download/inference on a clean profile, component-specific redistribution/relink clearance, durable corresponding-source delivery, and trusted signing remain open. The package is unsigned and is not approved for public distribution.

