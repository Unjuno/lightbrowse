# Windows package review 47629292412

Run: [Windows source and package review](https://github.com/Unjuno/lightbrowse/actions/runs/47629292412)

PR head: `6d791b5f016def307485b21546ea4e6aadcef39c`

Built checkout: `c56e32a37eb159d4675e59b19badb8225b98ee1b`

## Verification

- The locked source suite passed **737 tests**.
- Windows package build, Qt WebEngine render smoke, clean-folder launch, and per-user install/launch/uninstall passed.
- The packaged empty-model-store first-run smoke passed: D1 reached the unavailable state, the install action remained enabled, the microphone stayed paused, and the page remained `about:blank`. It downloaded no models and used only the intentionally unavailable loopback endpoint.
- Package inventory: **592 files / 589,168,608 bytes**.
- `main.exe` SHA-256: `3e67830dee9d46df4bae883ea1c2a9be735fcc842620411c77c7dd020a7417d7`.
- Authenticode: **NotSigned**.
- The 20-second exact-package privacy probe disabled the microphone and observed no process-owned TCP/UDP endpoints or files under its monitored roots. This does not cover active listening, inference, model downloads, browsing, transient traffic, or unmonitored storage.

## Corresponding-source artifact

The workflow staged eight pinned Qt/PySide source archives, the exact first-party checkout, and 90 indexed license/notice files. The bundle is associated with the executable hash above.

- Bundle SHA-256: `82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3`
- GitHub artifact: `lightbrowse-corresponding-source-47629292412`, ID `15979234004`, 711,761,236 bytes, expires **2027-01-05**.
- Windows package artifact: ID `15979900484`, 589,393,478 bytes, expires **2026-12-13**.
- Compact audit artifact: ID `15980005119`, 749,850 bytes, expires **2027-01-05**.

The review verifies package construction and the first-run UI state; it does not clear distribution terms, provide durable source hosting, validate Qt recipient relinking, establish active-use privacy, meet held-out human speech thresholds, or provide a trusted signature. The package is not approved for public distribution.
