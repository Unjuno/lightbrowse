# Windows candidate license and notice review

Status: **OPEN — not cleared for distribution**

The latest PR package candidate is run [47937307817](https://github.com/Unjuno/lightbrowse/actions/runs/47937307817); its audit record is below. The latest package ZIP independently matched file-for-file remains [47905406774](https://github.com/Unjuno/lightbrowse/actions/runs/47905406774). The native review queue now follows run 47937307817's CI-generated inventory, while clearly recording that the new ZIP has not been independently extracted and matched. See the [release status](../evaluation/current-status.md) for the gate summary.

## 2026-12-08 latest PR package candidate (run 47937307817)

GitHub Actions run [47937307817](https://github.com/Unjuno/lightbrowse/actions/runs/47937307817) succeeded for PR head `4f85f5b8ab3ab39ae59dda6fd7b96e49a0e4d882`; its package report binds to merge/source commit `1638e2266a22ab76dc15897493ec542b2ebcfcae`. The locked Windows suite, process-tree regression, unsigned package build, WebEngine/runtime staging, packaged rendering smoke, clean-folder launch, per-user install/launch/uninstall, and package inventory passed. Qt/PySide corresponding-source staging was skipped.

- Package inventory: 592 files / 589,119,939 bytes; CSV SHA-256 `9b6223182fd97ea2e5e6fd0f88fbeba524facccda7fe9859ba8c06cd2f2c4ad0`.
- `main.exe`: SHA-256 `f6aec569cb4641bc7dfbc6b5017d718f0cb281d6884e12978e7d9bd2c384d98f`; Authenticode **NotSigned**.
- Native PE inventory: 115 rows; CSV SHA-256 `90932145192142293ad8286c9f8097889bdace1dc2393c068ab2a3f8f20634e7`.
- Generated crosswalk: 115 rows; CSV SHA-256 `e4afcebd3729cf161d9f717c68489db66edd41ae888577fd24adcbc753560bd6`; 24 license-expression candidates and 7 notice paths are blank; all rows remain **UNREVIEWED**.
- License-material index: 90 files; CSV SHA-256 `24b90362301ad99feb8ee36d7cd6b89bce7da6c5fd00a83e7f5e93d0420bf7c0`.
- Package artifact `16114235226` expires **2026-12-14 22:56 UTC**; audit artifact `16113572713` expires **2027-01-06 22:56 UTC**. The package artifact was not independently extracted and matched.

The exact-package 20-second probe used `--no-microphone`, exited normally, and observed no sampled endpoints, child processes, or monitored-root files. This does not cover active listening, ASR/D1, model download, browsing, or user text. Audit files are at `D:/CodexData/Lightbrowse/run-47937307817-audit/`. This unsigned candidate audit does not supersede the older independently matched package binding, provide legal clearance, or close the source-offer, active-use privacy, or signing gates.

## 2026-12-08 previous PR package candidate (run 47926504479)

GitHub Actions run [47926504479](https://github.com/Unjuno/lightbrowse/actions/runs/47926504479) succeeded for PR head `41e9b160a3217c3b1d217b80b4212191cc9f3e96`; the workflow built merge/source commit `899e60b98113ad7177810bd8367994b8c1206c0a`. The full locked source suite, process-tree privacy regression, unsigned Windows package build, WebEngine/runtime staging, startup probe, and package inventory passed. The run skipped Qt/PySide corresponding-source staging.

- Package inventory: 592 files / 589,119,939 bytes; CSV SHA-256 `caf5bcfa6748284836c473b02c769c953cbf8b6391cc0b015294cae3018e79ef`.
- `main.exe`: SHA-256 `ffc297f62e923dac76bbcdfb0c6f4e9ab7db70c9cb1ffae86d6dd70924c52995`; Authenticode **NotSigned**.
- Native PE inventory: 115 rows; CSV SHA-256 `f680883e7044486f13a5f640785d03de31ac1f00d05c4ac9882835093e0fb087`.
- Generated crosswalk: 115 rows; CSV SHA-256 `4d5971ab5f26f41df65f2511fe17adf10581bd156ab7da9c0f4374cca5fa25c6`; 24 expression candidates and 7 notice paths are blank; all rows are **UNREVIEWED**.
- License-material index: 90 files; CSV SHA-256 `24b90362301ad99feb8ee36d7cd6b89bce7da6c5fd00a83e7f5e93d0420bf7c0`.
- Package artifact `16108552719` expires **2026-12-14 22:00 UTC**; audit artifact `16109186188` expires **2027-01-06 21:59 UTC**. The package artifact was not independently extracted and matched.

The identity-bound 20-second probe used `--no-microphone` and exited normally. It does not exercise active listening, ASR/D1, model download, browsing, or user text, so it does not establish the active-use privacy gate. Audit files are at `D:/CodexData/Lightbrowse/run-47926504479-artifacts/`. This PR candidate supersedes the 47923148188 PR package, but does not supersede the independently matched package or clear any license, active-use privacy, source-offer, or signing gate.

## 2026-12-08 previous PR package candidate (run 47923148188)

GitHub Actions run [47923148188](https://github.com/Unjuno/lightbrowse/actions/runs/47923148188) succeeded for PR head `f6b8e2a96417a0983498be98e45f31c9940df9e0`; the workflow built merge/source commit `933951c1da8bb2ba2ca60101dca74616d703544d`. The full locked source suite, process-tree privacy regression, unsigned Windows package build, WebEngine/runtime staging, startup probe, and package inventory passed. The run did not stage Qt/PySide corresponding-source materials.

- Package inventory: 592 files / 589,119,939 bytes; CSV SHA-256 `104bfb47484674dc3fa9d994bab3da1d287c557c951e3abece7001e257804ec0`.
- `main.exe`: SHA-256 `5812babc0c6108b15f92a1de055f26a50413ed650bfde6666ee1a5ecf332dc5a`; Authenticode **NotSigned**.
- Native PE inventory: 115 rows; CSV SHA-256 `ef809524fe57e72145e040aac78bd1282f28d4fb5cd5cf7b4243c79a58b61c28`.
- Generated crosswalk: 115 rows; CSV SHA-256 `5b543961ffd3e3c25a111b4942c85b8477196747b973df0e828723b5bcf75e64`; 24 expression candidates and 7 notice paths are blank; all rows are **UNREVIEWED**.
- License-material index: 90 files; CSV SHA-256 `24b90362301ad99feb8ee36d7cd6b89bce7da6c5fd00a83e7f5e93d0420bf7c0`.
- Package artifact `16107911817`; audit artifact `16105889443`. The package artifact is 589 MB and was not independently extracted and compared file-by-file.

The identity-bound 20-second `--no-microphone` probe reports no sampled endpoints, remaining child processes, or monitored-root files, but it explicitly does not sample microphone use, model download, D1 inference, or browsing; it is not a complete privacy audit. The audit bundle is at `D:/CodexData/Lightbrowse/run-47923148188-artifacts/`. This PR candidate supersedes the 47918360529 PR package, but does not supersede the independently matched package or clear any license, active-use privacy, source-offer, or signing gate.

## 2026-12-08 previous PR package candidate (run 47918360529)

GitHub Actions run [47918360529](https://github.com/Unjuno/lightbrowse/actions/runs/47918360529) succeeded for PR head `be26e023a714ddce4024d15a9f8a88c0504e985d`; the workflow built merge/source commit `d3ccdbb92a8c17f0f6b25ccea3939b5a3b255017`. The full locked source suite, process-tree regression, unsigned Windows package build, WebEngine/runtime staging, startup/render and clean-user install/uninstall smoke, package inventory, and 20-second idle probe passed. This is the newest PR candidate package audit, not an independently extracted or fully privacy-verified release package.

- Package inventory: 592 files / 589,119,939 bytes; CSV SHA-256 `87f6ef29b9c8843df2d9cafe2cc02f571820937e291837dd387a3f88b30f7d79`.
- `main.exe`: SHA-256 `0aa41de9d838e32b45cbf2d13de8d25dbb6fc0e6d6d5fbbe0703e0834f4479dc`; Authenticode **NotSigned**.
- Native PE inventory: 115 rows; CSV SHA-256 `4f7e9e07780ffaef0a25cc47242353d2a09d7ffcc369742d3c2186e1ae9cbeba`.
- Generated crosswalk: 115 rows; CSV SHA-256 `752d34ef7cd651d3b781e7eddfaa8c26fc886c4ac3d5d48c0efbcf64899e59ed`; 91 candidate expressions and 24 blanks, with all rows **UNREVIEWED**.
- License-material index: 90 files; CSV SHA-256 `24b90362301ad99feb8ee36d7cd6b89bce7da6c5fd00a83e7f5e93d0420bf7c0`.
- Package artifact `16103459563` expires **2026-12-14 21:16 UTC**; audit artifact `16105118677` expires **2027-01-06 21:16 UTC**. This PR run did not stage the Qt/PySide corresponding-source companion.

The identity-bound `--no-microphone` probe reports no sampled endpoints, remaining child processes, or monitored-root files, but explicitly sets `privacy_gate_passed` to false. It exercises neither continuous listening nor ASR/D1, model download, browsing, or user text. I downloaded the audit artifact, but did not independently extract the 589 MB package artifact to compare all files against its inventory. For an independently matched package and per-file queue, see the earlier exact branch-head package run [47905406774](https://github.com/Unjuno/lightbrowse/actions/runs/47905406774) and the [native review queue](native-review-queue.md). This new candidate audit does not supersede that queue's exact-package binding and does not clear any license or distribution gate.

## 2026-12-08 latest exact branch-head package and source companion (run 47905406774)

The manually dispatched Windows review workflow completed successfully on source commit `0c2d3b7f98ddfadf8afb75d5220ef8ff17cd216c`. Hosted locked tests, process-tree regression, package build, Qt WebEngine/render checks, clean-folder and per-user install/launch/uninstall checks, package inventory, and the exact-package idle probe passed. The package contains 592 files / 589,119,939 bytes; `main.exe` SHA-256 is `a22ed617aa1ab7c30dc416b341fd39265bea52079ceac7b38b199178db56a57a`, Authenticode **NotSigned**. The 20-second `--no-microphone` probe exited 0 with no sampled endpoints, child processes, or monitored-root files. It does not exercise active listening, ASR/D1, provisioning, or browsing.

The exact package's inventory and audit report record:

- Package inventory CSV SHA-256: `033df94c03bfa803c9748609b086b8f866e4c7219752460d1dec2bb0bcda7657`.
- Native PE inventory CSV SHA-256: `e8028131edaeeddd2960866fecfe23de830b5c503dd85ebe425a1d8ba80fadd0`.
- Candidate crosswalk CSV SHA-256: `7a0494914e4a0faf0316d889495270bc56726a46e913a985ca4569d60ec110cc`.
- License-material index: 90 files; CSV SHA-256 `24b90362301ad99feb8ee36d7cd6b89bce7da6c5fd00a83e7f5e93d0420bf7c0`.
- Python manifest: 37 distributions, zero missing license files or candidate expressions.

The crosswalk still has 115 native rows and all remain **UNREVIEWED**. It has 27 rows without a candidate expression (20 Qt/Chromium, 6 Microsoft runtime, 1 Intel) and 7 without a notice path (6 Microsoft, 1 Intel). The generator now maps the two `libcrypto-3.dll` / `libssl-3.dll` entries to the pinned OpenSSL 3.5.9 `Apache-2.0` candidate and the remaining CPython 3.14.10 runtime files to a `PSF-2.0` candidate. These are traceable classification candidates, not legal determinations or redistribution clearance.

Artifact IDs and retention: audit artifact `16098362686` (`lightbrowse-windows-audit-47905406774`), package artifact `16099782406` (`lightbrowse-windows-review-47905406774`), and corresponding-source artifact `16100175994` (`lightbrowse-qt-module-source-companion-47905406774`). The package expires **2026-12-14 20:11 UTC**; audit and source companion expire **2027-01-06 20:10 UTC**. Their temporary nature means the source companion is not a durable source offer. Audit files were downloaded to `D:/CodexData/Lightbrowse/audit-47905406774/`.

I downloaded and extracted the complete package outside Git, then independently verified all **592/592** packaged files and their total size (**589,119,939 bytes**) against the CI inventory: no missing, extra, or mismatched files. All **90/90** license-material files matched the inventory and license index hashes; the verification also found 37 Python components with 60 license references and no missing license files or expressions. The artifact ZIP SHA-256 is `9de905f7d89acb1a9e164339f75dc1553ce3aecf8ca059cdaf3041e818ed9061`. The package-level audit-binding verifier confirmed the executable hash, source commit, workflow run, inventory digest, and privacy-report identity. Its result explicitly sets `privacy_gate_passed` to false: matching the idle-probe report's identity does not validate the probe's activity coverage or clear the active-use privacy gate. Independent package integrity is now established; license applicability and redistribution are not.

The workflow staged the hash-verified Qt WebEngine 6.140.0, PySide6 and Qt 6.12.0 source archives listed in the previous exact branch-head review below. This run supersedes its package identity and expiry timestamps; it does not resolve source-offer, per-file license, Microsoft runtime eligibility, model-term, active-use privacy, or signing gates.

## 2026-12-08 exact branch-head package and source companion (run 47898310743)

The manually dispatched Windows review workflow ran on branch head/source commit `564ab3bb948e03b30e183176238a00feb7343efa`. The locked suite and process-tree regression passed; the unsigned 592-file package built, passed WebEngine/render and clean-folder/per-user install smoke checks, and completed the exact-package inventory. It is 589,119,823 bytes; `main.exe` SHA-256 is `80fbfd9f0558f384816522f1158540a976e9812f9252074acccc3493a0792588`, Authenticode **NotSigned**. The 20-second `--no-microphone` probe exited normally with no sampled endpoints, child processes, or monitored-root files. It does not exercise active listening, ASR/D1, provisioning, or browsing.

Unlike the PR/push runs, this manual run prepared and uploaded the corresponding-source companion. The workflow verified these source archive hashes:

- Qt WebEngine 6.140.0: `82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3`.
- PySide6 6.12.0: `099c1a597cf33c1b000e11cf68a0b82d216fb802bf81726efc720394f10c7751`.
- Qt Base, Declarative, ImageFormats, SVG, Positioning, and WebChannel 6.12.0: `a951bd163c7b80fc6b8c88d7668fb56abf91c152373e13c10666763238131307`, `311f3a2603e1973bb59baef9dfa740a376de713157d4782ee043681e889c9260`, `0943132b5db8de6b6a7f1d162682173e8763c7ed94e80fd39113292845f67762`, `e4ab39534ec97987b1b9b60ef7f4d3253d5912a69f8c713a01753174a4029331`, `b060d410fac7413b05a0e7938bbf3325f7ad08d7df14af3956270f0696e76763`, and `9afdfb64855b33c1cc16a4fdce69a556876f0d5b9df79d88de7306ffa2dca327`.

The source companion is GitHub Actions artifact `16095462855` (695,838,843 bytes; archive SHA-256 `da540ff0a2f7f63e06c662e2b05d14fd173765249fcb47b50296014fdd33354a`), expiring **2027-01-06 19:19:40 UTC**. The package artifact expires **2026-12-14 19:19:47 UTC**. The audit artifact `16096926006` expires **2027-01-06 19:19:39 UTC**. These temporary artifacts are not a durable source offer or a public distribution path. The audit indexes 90 license-material files and 115 native candidate rows; all 115 remain **UNREVIEWED**. The package artifact was not independently extracted and matched file-by-file; its inventory alone is not independent package verification.

The [native package review queue](native-review-queue.md) records the exact inventory and crosswalk hashes, groups candidate files by generated component label, and lists the evidence still required per file. The group names are leads only; the entire crosswalk remains unreviewed.

## 2026-12-08 independently matched package (run 47849215056)

The hosted review workflow built exact source `c11fb8e15051f2d7d0a63c9f4849a76a75f27a62`. The package contains 592 files / 589,100,879 bytes; `main.exe` SHA-256 is `dee12be8a466570b27b5f1dde880364fa3b883cac15094b404e5baa7bd36459d`, and Authenticode is **NotSigned**. The workflow passed its full locked test suite, built and smoke-tested the package, completed clean-folder and per-user installation checks, ran the exact-package idle probe, and verified package/audit binding.

The audit bundle (`D:/CodexData/Lightbrowse/audit-47849215056/`) contains the 115-file native inventory and candidate crosswalk, 90 staged license files, 37 Python components, and 60 Python license references. I downloaded and extracted the full review package outside Git and independently matched its **592/592** files, total size (**589,100,879 bytes**), and SHA-256 values against the CI inventory; missing, extra, and mismatched files were all zero. I also independently matched all **90/90** license-material files to the indexed sizes and hashes. The workflow's package/license inventory and audit binding passed. All 115 native mappings remain **UNREVIEWED**. Hashes, publisher signatures, and candidate mappings establish identity and provenance, not applicable licenses or redistribution clearance.

Hash-pinned Qt WebEngine 6.140.0 runtime/notices and Qt/PySide source companions were staged; the corresponding-source artifacts expire after 30 days and are not durable public offers. Native binary license applicability, Qt/Chromium correspondence, recipient replacement/relink instructions, durable source delivery, Microsoft runtime redistribution eligibility, model/runtime terms, and trusted signing remain unresolved. This is an unsigned review build; **do not distribute it**.

## 2026-12-07 primary-license cross-check for the exact package

- The package's Qt WebEngine binary is built around Chromium. Qt's version-matched [Qt WebEngine licensing page](https://doc.qt.io/qt-6/qtwebengine-licensing.html) says both the Qt WebEngine and Chromium license families apply; Qt-specific portions are offered under LGPL-3.0, GPL-3.0, or GPL-2.0, while Chromium includes numerous third-party licenses. Qt's [LGPL-3.0 text](https://doc.qt.io/qt-6/lgpl.html) describes the Combined Work conditions, including prominent notices and license copies, plus either corresponding source/application code suitable for relinking or an appropriate shared-library mechanism. The delivered 30-day source artifact and SBOM do not alone establish correspondence, recipient relinking, or a durable offer.
- Microsoft states that redistributing Visual C++ runtime files is limited to licensed Visual Studio users, governed by those license terms, and restricted to permitted, unmodified REDIST files ([redistribution guidance](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files), [2026 distributable list](https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution)). The exact package contains Microsoft-signed files, but Authenticode proves publisher identity rather than permission; each shipped file still needs its origin, permitted-list entry, and applicable builder license verified.
- The pinned D1 model weights are fetched separately after an explicit **Accept and download** action. The exact model repository identifies [LFM Open License v1.0](https://huggingface.co/LiquidAI/d1-Omni-2B-GGUF); its terms require recipients to receive the license and restrict commercial use by a legal entity at or above USD 10 million annual revenue. The UI discloses that condition before download, and `scripts/download_d1_2b.py` verifies the pinned license hash. This is a separate model license, not the first-party Apache-2.0 license.

This source check narrows the open checklist; it is not legal clearance. The project must still bind every binary to its exact upstream source/terms, choose and fulfill the applicable Qt/Chromium redistribution path, establish Microsoft runtime eligibility, and make required source and notices durably available before distribution.

The downloaded package exposed a crosswalk false positive: three Microsoft-signed ONNX Runtime files had been assigned to the Visual C++ runtime bucket. Their package path, embedded ONNX Runtime 1.32.0 build version, and staged MIT license/third-party notice support mapping them to ONNX Runtime instead. The crosswalk code now applies this package-path rule before its generic signer rule; targeted regression tests pass (**7/7**). I regenerated the exact 47796829382 package's 115-row crosswalk with the current rules at `D:/CodexData/Lightbrowse/native-component-crosswalk-47796829382-current-rules.csv`. All 115 binary paths still match the exact package inventory by size and SHA-256, the corrected three paths map to ONNX Runtime, and no rows are unresolved or ambiguous. Every row remains **UNREVIEWED** for ownership, terms, notices, linkage, and source duties; this is mapping evidence, not distribution clearance.


## Historical audit records

Earlier exact-package inventories and detailed source/provenance findings are preserved in [license review history](license-review-history.md). They document evidence, not distribution clearance.
