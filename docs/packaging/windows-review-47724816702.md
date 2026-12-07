# Windows review 47724816702

Date: 2026-12-07 UTC. This is an unsigned CI review build, not a public release.

## Build and verification

- Pull request head: `fca6c87f862d27650ef8f0575cc6a98c1bdef199`.
- Workflow checkout: merge commit `05e0cb73eb112a02004f8e462fd89dda9448e3bc`.
- [Workflow run](https://github.com/Unjuno/lightbrowse/actions/runs/47724816702) completed successfully.
- The locked Windows source suite passed **750 tests**.
- The pinned Nuitka Windows review build, Qt WebEngine runtime staging, hash-pinned Qt/PySide source staging, packaged startup checks, package inventory, and corresponding-source bundle steps completed successfully.
- The package inventory included **594 files**, **115 native PE files**, **90 indexed license/notice files**, **37 Python components**, and **60 Python license references**. The 90 license/notice files passed the workflow's path/size/hash verification.
- `main.exe` SHA-256: `e01a0cce1c58a312cac399f0c75b08ac5b382a5684c74c7f6d3086a67fa40db2`. The native binary audit found 25 unsigned PE files; this remains an unsigned review package.
- Exact-package startup probe ran for 20 seconds on `about:blank`, with the microphone disabled and an empty isolated model store. It observed **0 process-owned TCP endpoints**, **0 files under the monitored application/model/temp roots after close**, and a normal exit (code 0). This does not cover active browsing, microphone/ASR/D1 use, model download, or unmonitored storage.

## Temporary artifacts

Artifacts are GitHub Actions artifacts, not durable release downloads:

| Artifact | Size | SHA-256 digest | Expiration |
| --- | ---: | --- | --- |
| [Package audit](https://github.com/Unjuno/lightbrowse/actions/runs/47724816702/artifacts/16019137874) | 749,853 bytes | `3d2f0c79573262ef24be95bc427a9177f4c7263777908efbebc2af9641edc8ac` | 2027-01-06 |
| [Corresponding-source bundle](https://github.com/Unjuno/lightbrowse/actions/runs/47724816702/artifacts/16019023107) | 711,894,356 bytes | `151f021c2e0d9e082dca5df7b793223bb5c035970554a775178b152afaaa673f` | 2027-01-06 |
| [Unsigned review package](https://github.com/Unjuno/lightbrowse/actions/runs/47724816702/artifacts/16018963213) | 589,498,529 bytes | `7ea1118973d564d421e0cfe82de8a743822cb992bb1601b4f1fb87ee5bdd63d7` | 2026-12-14 |

## Open release gates

This CI run does not establish human-spoken bilingual acceptance, exact-package active-use privacy, D1 first-run provisioning and license acceptance, full third-party redistribution/relink clearance, a durable source offer, or trusted code signing. Distribution remains **NOT CLEARED**.
