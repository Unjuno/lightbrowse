# Windows candidate license and notice review

Status: **OPEN — not cleared for distribution**

## 2026-12-08 latest exact package inventory (run 47849215056)

The hosted review workflow built exact source `c11fb8e15051f2d7d0a63c9f4849a76a75f27a62`. The package contains 592 files / 589,100,879 bytes; `main.exe` SHA-256 is `dee12be8a466570b27b5f1dde880364fa3b883cac15094b404e5baa7bd36459d`, and Authenticode is **NotSigned**. The workflow passed its full locked test suite, built and smoke-tested the package, completed clean-folder and per-user installation checks, ran the exact-package idle probe, and verified package/audit binding.

The audit bundle (`D:/CodexData/Lightbrowse/audit-47849215056/`) contains the 115-file native inventory and candidate crosswalk, 90 staged license files, 37 Python components, and 60 Python license references. The workflow's package/license inventory and audit binding passed. The full review package has not yet been independently extracted and compared against the inventory. All 115 native mappings remain **UNREVIEWED**. Hashes, publisher signatures, and candidate mappings establish identity and provenance, not applicable licenses or redistribution clearance.

Hash-pinned Qt WebEngine 6.140.0 runtime/notices and Qt/PySide source companions were staged; the corresponding-source artifacts expire after 30 days and are not durable public offers. Native binary license applicability, Qt/Chromium correspondence, recipient replacement/relink instructions, durable source delivery, Microsoft runtime redistribution eligibility, model/runtime terms, and trusted signing remain unresolved. This is an unsigned review build; **do not distribute it**.

## 2026-12-07 primary-license cross-check for the exact package

- The package's Qt WebEngine binary is built around Chromium. Qt's version-matched [Qt WebEngine licensing page](https://doc.qt.io/qt-6/qtwebengine-licensing.html) says both the Qt WebEngine and Chromium license families apply; Qt-specific portions are offered under LGPL-3.0, GPL-3.0, or GPL-2.0, while Chromium includes numerous third-party licenses. Qt's [LGPL-3.0 text](https://doc.qt.io/qt-6/lgpl.html) describes the Combined Work conditions, including prominent notices and license copies, plus either corresponding source/application code suitable for relinking or an appropriate shared-library mechanism. The delivered 30-day source artifact and SBOM do not alone establish correspondence, recipient relinking, or a durable offer.
- Microsoft states that redistributing Visual C++ runtime files is limited to licensed Visual Studio users, governed by those license terms, and restricted to permitted, unmodified REDIST files ([redistribution guidance](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files), [2026 distributable list](https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution)). The exact package contains Microsoft-signed files, but Authenticode proves publisher identity rather than permission; each shipped file still needs its origin, permitted-list entry, and applicable builder license verified.
- The pinned D1 model weights are fetched separately after an explicit **Accept and download** action. The exact model repository identifies [LFM Open License v1.0](https://huggingface.co/LiquidAI/d1-Omni-2B-GGUF); its terms require recipients to receive the license and restrict commercial use by a legal entity at or above USD 10 million annual revenue. The UI discloses that condition before download, and `scripts/download_d1_2b.py` verifies the pinned license hash. This is a separate model license, not the first-party Apache-2.0 license.

This source check narrows the open checklist; it is not legal clearance. The project must still bind every binary to its exact upstream source/terms, choose and fulfill the applicable Qt/Chromium redistribution path, establish Microsoft runtime eligibility, and make required source and notices durably available before distribution.

The downloaded package exposed a crosswalk false positive: three Microsoft-signed ONNX Runtime files had been assigned to the Visual C++ runtime bucket. Their package path, embedded ONNX Runtime 1.32.0 build version, and staged MIT license/third-party notice support mapping them to ONNX Runtime instead. The crosswalk code now applies this package-path rule before its generic signer rule; targeted regression tests pass (**7/7**). I regenerated the exact 47796829382 package's 115-row crosswalk with the current rules at `D:/CodexData/Lightbrowse/native-component-crosswalk-47796829382-current-rules.csv`. All 115 binary paths still match the exact package inventory by size and SHA-256, the corrected three paths map to ONNX Runtime, and no rows are unresolved or ambiguous. Every row remains **UNREVIEWED** for ownership, terms, notices, linkage, and source duties; this is mapping evidence, not distribution clearance.


## Historical audit records

Earlier exact-package inventories and detailed source/provenance findings are preserved in [license review history](license-review-history.md). They document evidence, not distribution clearance.
