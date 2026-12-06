# Windows review package 47703592182

This is a review-build record for source commit `aa927afd5bffecd3cc8b33da7db513ab8a1128b6` (PR #1), not a public release.

## Result

GitHub Actions workflow [47703592182](https://github.com/Unjuno/lightbrowse/actions/runs/47703592182) completed successfully on 2026-12-06. The locked source suite, pinned Windows build, Qt WebEngine staging, hash-verified Qt/PySide source preparation, exact-package startup network/storage probe, package inventory, and corresponding-source bundle creation all passed.

The workflow produced these temporary artifacts:

| Artifact | Compressed size | SHA-256 | Expires |
| --- | ---: | --- | --- |
| `lightbrowse-windows-review-47703592182` | 589,503,649 bytes | `8ab81f4b96d26404e989b9e7f4fa4a76c591d4eaea923c1da810eedaf2124fcc` | 2026-12-13 |
| `lightbrowse-windows-audit-47703592182` | 749,849 bytes | `02c82080c8e4dd07f142be8739b1c96b659ad26c29e73f1f662e0f7751cbd6af` | 2027-01-05 |
| `lightbrowse-corresponding-source-47703592182` | 711,873,876 bytes | `2a356b78ef615692095dc7e8955843db0f4efc22f26024bf06cc89b52c5ccd4` | 2027-01-05 |

These are GitHub artifact archive sizes and digests from the Actions artifact API. They are not the unpacked executable size or executable hash. The artifacts expire and therefore do not constitute durable release hosting.

## Scope and remaining gates

The workflow labels the executable **unsigned**. This proves that the changed source can be built and reviewed in the pinned Windows CI environment, not that the application is ready to publish. Human-spoken Japanese/English acceptance, exact-package active-use privacy, first-run model provisioning and inference, third-party redistribution/relink clearance, durable source delivery, trusted signing, and the broader browser/recovery acceptance gate remain separate and open. The startup probe is not evidence for microphone-active sessions or model setup.

Do not distribute this artifact as a release. Consult [current evidence](../evaluation/current-status.md) and the [license review](license-review.md) for the release decision.
