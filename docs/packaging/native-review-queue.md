# Native package review queue

This is a technical review queue for the exact Windows review package below. It is not legal advice or distribution clearance. Every native-file row remains **UNREVIEWED** until a reviewer checks the exact packaged file, its owning component, applicable terms, notices, source duties, and redistribution eligibility.

## Bound package and evidence

| Item | Evidence |
| --- | --- |
| Workflow | [Windows review run 47937307817](https://github.com/Unjuno/lightbrowse/actions/runs/47937307817), PR build completed 2026-12-08 |
| Source commit | `1638e2266a22ab76dc15897493ec542b2ebcfcae` |
| Package executable | `main.exe`, SHA-256 `f6aec569cb4641bc7dfbc6b5017d718f0cb281d6884e12978e7d9bd2c384d98f` |
| Package inventory | 592 files / 589,119,939 bytes; CSV SHA-256 `9b6223182fd97ea2e5e6fd0f88fbeba524facccda7fe9859ba8c06cd2f2c4ad0` |
| Native PE inventory | 115 rows; CSV SHA-256 `90932145192142293ad8286c9f8097889bdace1dc2393c068ab2a3f8f20634e7` |
| Candidate crosswalk | CSV SHA-256 `e4afcebd3729cf161d9f717c68489db66edd41ae888577fd24adcbc753560bd6`; all 115 rows say `UNREVIEWED` |
| License-material index | 90 files; CSV SHA-256 `24b90362301ad99feb8ee36d7cd6b89bce7da6c5fd00a83e7f5e93d0420bf7c0` |
| Python component manifest | `components.json`, SHA-256 `ae544b36642a673d465c66812f35c912ba3be42509e76d2c55ffad8695f7cc61`; 37 components, no missing license files or expressions |
| Audit artifact | `lightbrowse-windows-audit-47937307817`, GitHub artifact ID `16113572713`; local copy used for this queue: `D:\CodexData\Lightbrowse\run-47937307817-audit\` |
| Package artifact | `lightbrowse-windows-review-47937307817`, artifact ID `16114235226`; expires 2026-12-14 22:56 UTC |
| Corresponding-source artifact | Not staged by this PR workflow run |

The package and audit artifacts are temporary GitHub Actions artifacts, not a durable source offer. Their exact contents must be retained or reacquired and re-hashed before relying on them later. The package artifact expires 2026-12-14; the audit expires 2027-01-06.

**Binding limitation:** this queue is bound to the latest CI-generated package inventory, not an independently extracted ZIP. The latest package artifact was not downloaded for file-by-file verification. Compared with the prior independently matched package from run [47905406774](https://github.com/Unjuno/lightbrowse/actions/runs/47905406774), the CI inventory differs only at `main.exe`; the native crosswalk agrees with the prior regenerated SPDX candidate crosswalk for all native rows, while carrying the current `main.exe` hash. This comparison corroborates continuity of the audit inputs, not integrity of the latest ZIP. All candidate rows remain unreviewed.

The prior package artifact from run 47905406774 was independently matched against its inventory: **592/592** files, zero missing/extra/mismatched files; all **90/90** license-material files matched their indexed hashes. Its ZIP SHA-256 was `9de905f7d89acb1a9e164339f75dc1553ce3aecf8ca059cdaf3041e818ed9061`. That verifies the prior artifact only; it does not establish integrity or legal clearance for the current package.

### Regenerated crosswalk from package-specific Qt SPDX

The current CI crosswalk uses the package's versioned `licenses/QtWebEngine/SPDX/qtwebengine-6.140.0.spdx.json` for matching Qt WebEngine file/package records. It adds candidate expressions for `qt6webenginecore.dll`, `qt6webenginewidgets.dll`, and `QtWebEngineProcess.exe`; the crosswalk has 115 rows, 91 with an expression and 24 without one. Every row remains **UNREVIEWED**. A row-by-row comparison with the prior regenerated SPDX candidate crosswalk found only the expected `main.exe` hash difference.

The Qt-generated SPDX file identifies the Qt Build System as its creator and supplies those exact file/package records. Its related Qt Chromium SPDX record warns that licensing/copyright information might be incomplete. These expressions are therefore stronger traceable leads for three binaries, not a complete dependency inventory, applicability determination, or permission to redistribute. The 24 blank-expression rows and 7 blank-notice-path rows remain open; all native rows still require review.

### Exact files still missing candidate data

The following paths are taken from the regenerated crosswalk bound to this package's inventory. Their candidate labels are generated leads only.

| Missing field | Exact package paths |
| --- | --- |
| License-expression candidate (Qt; 17) | `qt6core.dll`, `qt6gui.dll`, `qt6network.dll`, `qt6opengl.dll`, `qt6pdf.dll`, `qt6positioning.dll`, `qt6printsupport.dll`, `qt6qml.dll`, `qt6qmlmeta.dll`, `qt6qmlmodels.dll`, `qt6qmlworkerscript.dll`, `qt6quick.dll`, `qt6quickwidgets.dll`, `qt6svg.dll`, `qt6test.dll`, `qt6webchannel.dll`, `qt6widgets.dll` |
| License-expression candidate (Microsoft; 6) | `msvcp140.dll`, `msvcp140_1.dll`, `msvcp140_2.dll`, `numpy.libs/msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll`, `vcruntime140.dll`, `vcruntime140_1.dll` |
| License-expression candidate (Intel; 1) | `libiomp5md.dll` |
| Notice path (Microsoft; 6) | `msvcp140.dll`, `msvcp140_1.dll`, `msvcp140_2.dll`, `numpy.libs/msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll`, `vcruntime140.dll`, `vcruntime140_1.dll` |
| Notice path (Intel; 1) | `libiomp5md.dll` |

The 17 Qt paths need exact module ownership and applicable Qt licensing/source evidence; the 6 Microsoft paths need exact redistributable provenance and permission/notice evidence; the Intel path needs package/version and license-notice provenance. Do not fill these fields from publisher signatures alone.

## Candidate file groups

Counts below are generated candidate labels from the crosswalk, not confirmed ownership or license conclusions.

| Candidate label | Files | Review focus |
| --- | ---: | --- |
| Qt for Python | 36 | Identify each binding/plugin module; select and satisfy the applicable license path; confirm binding/source correspondence and relinking requirements. |
| Python runtime | 22 | Confirm each signed extension is part of the pinned CPython runtime; identify embedded third-party code, notices, and corresponding-source obligations. |
| Qt / Chromium WebEngine | 20 | Map Qt libraries to the exact Qt and Chromium SBOM/SPDX records; inspect each notice, source archive, build correspondence, and applicable license option. |
| OpenSSL | 2 | Confirm CPython's `libcrypto-3.dll` and `libssl-3.dll` are the pinned OpenSSL 3.5.9 build and that the staged notice covers the exact payload. |
| NumPy | 14 | Map every DLL/PYD to the packaged NumPy build and its bundled native dependencies; verify all applicable notices. |
| Microsoft Windows runtime | 6 | Identify the precise redistributable component and version; verify the redistribution grant and required notices for the packaged files. |
| ONNX Runtime | 4 | Confirm the exact wheel payload, bundled third-party libraries, component notices, and applicable source duties. |
| ctranslate2 | 2 | Confirm wheel payload ownership and notices, including any bundled runtime libraries. |
| Other individually mapped candidates | 9 | Review cffi, hf-xet, Intel runtime, Lightbrowse entry point, PortAudio/sounddevice, PyYAML, sherpa-onnx, tokenizers, and webrtcvad-wheels against their exact files and distribution records. |

The crosswalk embedded in the CI audit has **27 rows with no license-expression candidate** (20 Qt/Chromium WebEngine, 6 Microsoft runtime, and 1 Intel runtime) and **7 rows with no notice path** (6 Microsoft runtime and 1 Intel runtime). The regenerated crosswalk above, based on the Qt-generated SPDX candidates, has 24 rows without an expression; this leaves 17 Qt/Chromium rows without one, alongside 6 Microsoft runtime and 1 Intel runtime rows. Compared with run 47898310743, all 22 remaining CPython runtime files now have a `PSF-2.0` candidate and both OpenSSL DLLs are mapped to the separately staged `Apache-2.0` candidate. A populated candidate expression or notice path is only a lead; it does not prove that the candidate applies to the exact binary.

### Known crosswalk correction

In the previous exact run, `libcrypto-3.dll` and `libssl-3.dll` were attributed to the general Python runtime because the generator preferred the Python Software Foundation signature. The crosswalk change is now present in run 47905406774's package-bound audit: those two files map to the pinned OpenSSL 3.5.9 notice and `Apache-2.0` candidate, while the 22 remaining CPython files map to `PSF-2.0`. Python 3.14.10 documents the PSF License Version 2 for Python itself and that OpenSSL 3 uses Apache-2.0 ([Python 3.14 license and third-party notices](https://docs.python.org/3.14/license.html)). This remains candidate metadata, not a per-file legal determination: bundled third-party code still needs review. All 115 rows remain unreviewed.

## Per-file review record

For each of the 115 rows, preserve the package-relative path and SHA-256 from the bound inventory and record:

1. Verified owner/component and exact version/build, with a source reference.
2. Actual license expression(s), including bundled dependencies and any alternatives used for this distribution.
3. Required notices and their exact packaged paths.
4. Corresponding-source location, archive hash, build/configuration correspondence, and recipient relinking/install information where applicable.
5. Redistribution eligibility and unresolved legal questions; do not turn a candidate mapping into a pass automatically.
6. Reviewer, date, evidence link, and disposition for the exact package hash.

Close this queue only when all rows have a reviewed disposition, all required materials are present and bound to the exact package, and any legal questions have an authorized answer. A subsequent package with a different inventory hash needs a new file-to-component review.
