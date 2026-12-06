# Windows review build 47594291489

Run: https://github.com/Unjuno/lightbrowse/actions/runs/47594291489  
Source: `e7643dec123b4433ff6d4507cc30718a805a5453`

## Checks completed

- Locked source suite: **714 passed**.
- Unsigned Windows package built: **592 files / 589,112,917 bytes**.
- `main.exe` SHA-256: `511fba36310d54878ddc5386789ccdef6d18ab4ba318d08a1e46cff68e07fa1f`; Authenticode: **NotSigned**.
- The 20-second exact-package startup probe used `--no-microphone`, opened the default page, and closed normally (exit 0). The sampler found no endpoints or files in the monitored roots. It does not cover active listening, ASR/D1, model downloads, normal site browsing, transient traffic, TLS contents, other processes, or unmonitored storage.
- Independently verified the staged license inventory: **90 license files, 37 Python components, 60 license references**, all indexed size/hash checks passed.
- The run prepared Qt WebEngine 6.140.0, Qt/PySide corresponding-source archives, and notices. Reported source-archive hashes include Qt WebEngine `82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3`, PySide6 `099c1a597cf33c1b000e11cf68a0b82d216fb802bf81726efc720394f10c7751`, and QtBase `a951bd163c7b80fc6b8c88d7668fb56abf91c152373e13c10666763238131307`.

Compact audit artifact: ID `15964626036`, SHA-256 `b40636854e3c14fe4d31d264a01030792c902da6e9a3be7320546eb3416814cc`.  
Qt/PySide source companion: ID `15963644066`, SHA-256 `3a7d6523b9f82fb7ee31a25dcdfdd5de4282d1116ded3dd4e61e54784ff4bd1b`, 695,838,843 bytes. Both artifacts expire **2027-01-05**; the source companion is not a durable corresponding-source offer. The large source artifact was not downloaded locally because the transfer did not make useful progress; its CI manifest records the source archive hashes.

This is a successful unsigned review build, not release clearance. Human-spoken bilingual acceptance, active-use exact-package privacy, durable source/relink delivery, component-specific redistribution review, and trusted signing remain open.
