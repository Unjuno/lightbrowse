# Windows review package 47612790383

## Build identity

- Source commit: `8a9796bb9f97da2577b142b76081ede77ad9584c`
- Workflow: [47612790383](https://github.com/Unjuno/lightbrowse/actions/runs/47612790383), completed successfully on 2026-12-06.
- Locked source suite passed; local discovery on this commit also passed **725 tests**, with `compileall` successful.
- Package inventory: **592 files / 589,126,440 bytes**.
- `main.exe` SHA-256: `f0d277554cdeb3bc17419c13a83194fac10cfdc345b569a52e800fdff1df7b77`.
- Authenticode: **NotSigned**. This remains an unsigned review build, not a public release artifact.

## Windows package checks

The workflow staged the pinned Qt 6.140.0 WebEngine SDK and its copyright/source materials, then passed the staged-package WebEngine/JavaScript/render smoke. It also passed a clean-folder launch, isolated per-user installation and launch, Start Menu shortcut creation, uninstall, model-store preservation, and safe refusal to uninstall an unverified directory.

The manual-dispatch run staged corresponding-source assets for Qt WebEngine (`82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3`), PySide (`099c1a597cf33c1b000e11cf68a0b82d216fb802bf81726efc720394f10c7751`), and Qt modules. The workflow hash-checked these files before upload. Their artifact retention is temporary, so the source archives must be retained or made available according to the applicable distribution terms before a release.

The downloaded compact audit artifact is at `D:/CodexData/Lightbrowse/audit-47612790383/`. I independently ran the repository verifier against its license-material folder and package index: **90 files, 37 Python components, and 60 Python license references** matched. The workflow itself also passed this check.

## Privacy probe limits

The exact package was observed for 20 seconds with microphone input disabled and isolated app-data/temp roots. It exited normally, created **0** files in the monitored roots or model store, and established **0** sampled process-owned endpoints. This establishes idle startup behavior only. It does not evaluate active listening, model download, D1 inference, page navigation, brief sockets, UDP destinations, TLS content, or storage outside the monitored roots. The earlier failed package SAPI/microphone attempt is documented separately and has not been superseded by an active microphone run of this package.

## Release status

This is an exact-source Windows build and packaging pass, not release approval. Human command speech acceptance, exact-package active-microphone privacy, complete redistribution clearance, a trusted signature, and final release review remain open.
