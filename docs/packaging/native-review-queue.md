# Native package review queue

This is a technical review queue for the exact Windows review package below. It is not legal advice or distribution clearance. Every native-file row remains **UNREVIEWED** until a reviewer checks the exact packaged file, its owning component, applicable terms, notices, source duties, and redistribution eligibility.

## Bound package and evidence

| Item | Evidence |
| --- | --- |
| Workflow | [Windows review run 47898310743](https://github.com/Unjuno/lightbrowse/actions/runs/47898310743), manually dispatched on 2026-12-08 |
| Source commit | `564ab3bb948e03b30e183176238a00feb7343efa` |
| Package executable | `main.exe`, SHA-256 `80fbfd9f0558f384816522f1158540a976e9812f9252074acccc3493a0792588` |
| Package inventory | 592 files; SHA-256 `027000c81ce79068f00c283c281ad37187176c113f99fda3391282e457a21c2d` |
| Native PE inventory | 115 rows; CSV SHA-256 `aebabc5e1d7c6dd075b30ad4aa685a09512bd465ba5ee5a2ffae875cd7af6541` |
| Candidate crosswalk | CSV SHA-256 `7c05e9e104d67fc3e3da65fa93ba0d8b1eaf59199312892e30a0488a8d4d27d3`; all 115 rows say `UNREVIEWED` |
| Python component manifest | `components.json`, SHA-256 `21ad079f294c6cff59c39d5954a00747cd5443080f8787d034f32a6c185af5fc` |
| Audit artifact | `lightbrowse-windows-audit-47898310743`, GitHub artifact ID `16096926006`; local copy used for this queue: `D:\CodexData\Lightbrowse\audit-47898310743\` |

The package, audit, and Qt/PySide corresponding-source artifacts are temporary GitHub Actions artifacts, not a durable source offer. Their exact contents must be retained or reacquired and re-hashed before relying on them later. The package artifact expires 2026-12-14; the audit and source companion expire 2027-01-06.

## Candidate file groups

Counts below are generated candidate labels from the crosswalk, not confirmed ownership or license conclusions.

| Candidate label | Files | Review focus |
| --- | ---: | --- |
| Qt for Python | 36 | Identify each binding/plugin module; select and satisfy the applicable license path; confirm binding/source correspondence and relinking requirements. |
| Python runtime | 24 | Confirm each signed extension is part of the pinned CPython runtime; identify embedded third-party code, notices, and corresponding-source obligations. |
| Qt / Chromium WebEngine | 20 | Map Qt libraries to the exact Qt and Chromium SBOM/SPDX records; inspect each notice, source archive, build correspondence, and applicable license option. |
| NumPy | 14 | Map every DLL/PYD to the packaged NumPy build and its bundled native dependencies; verify all applicable notices. |
| Microsoft Windows runtime | 6 | Identify the precise redistributable component and version; verify the redistribution grant and required notices for the packaged files. |
| ONNX Runtime | 4 | Confirm the exact wheel payload, bundled third-party libraries, component notices, and applicable source duties. |
| ctranslate2 | 2 | Confirm wheel payload ownership and notices, including any bundled runtime libraries. |
| Other individually mapped candidates | 9 | Review cffi, hf-xet, Intel runtime, Lightbrowse entry point, PortAudio/sounddevice, PyYAML, sherpa-onnx, tokenizers, and webrtcvad-wheels against their exact files and distribution records. |

The generated crosswalk has **51 rows with no license-expression candidate** (24 Python runtime, 20 Qt/Chromium WebEngine, 6 Microsoft runtime, and 1 Intel runtime) and **7 rows with no notice path** (6 Microsoft runtime and 1 Intel runtime). A populated candidate expression or notice path is only a lead; it does not prove that the candidate applies to the exact binary.

### Known crosswalk correction

In this exact run, `libcrypto-3.dll` and `libssl-3.dll` were attributed to the general Python runtime because the generator preferred the Python Software Foundation signature. Python 3.14.10 documents the PSF License Version 2 for Python itself and that OpenSSL 3 uses Apache-2.0; the exact audit package also contains the pinned OpenSSL 3.5.9 notice at `licenses/Native/openssl-3.5.9/LICENSE.txt` ([Python 3.14 license and third-party notices](https://docs.python.org/3.14/license.html)). The current worktree now records `PSF-2.0` for CPython and maps those two Python-signed DLLs to the supplemental OpenSSL record with an `Apache-2.0` candidate expression. This remains candidate metadata, not a per-file legal determination: bundled third-party code still needs review. Focused tests pass, but the old exact-package crosswalk is unchanged; these corrections only count after a newly built package produces a matching crosswalk and inventory.

## Per-file review record

For each of the 115 rows, preserve the package-relative path and SHA-256 from the bound inventory and record:

1. Verified owner/component and exact version/build, with a source reference.
2. Actual license expression(s), including bundled dependencies and any alternatives used for this distribution.
3. Required notices and their exact packaged paths.
4. Corresponding-source location, archive hash, build/configuration correspondence, and recipient relinking/install information where applicable.
5. Redistribution eligibility and unresolved legal questions; do not turn a candidate mapping into a pass automatically.
6. Reviewer, date, evidence link, and disposition for the exact package hash.

Close this queue only when all rows have a reviewed disposition, all required materials are present and bound to the exact package, and any legal questions have an authorized answer. A subsequent package with a different inventory hash needs a new file-to-component review.
