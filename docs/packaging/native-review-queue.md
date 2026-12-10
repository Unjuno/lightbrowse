# Native package review queue

This is a technical review queue for the exact Windows review package below. It is not legal advice or distribution clearance. Every native-file row remains **UNREVIEWED** until a reviewer checks the exact packaged file, its owning component, applicable terms, notices, source duties, and redistribution eligibility.

## Latest completed package and evidence

The latest completed package build is manual Windows run [48190570417](https://github.com/Unjuno/lightbrowse/actions/runs/48190570417), on branch head `00f0b6b610fe651c1c7c17696cd81fdd2af24338`. Its 594-file inventory binds `main.exe` SHA-256 `d1b667effdd74ba486a2fc4d27f2ada82295db455b3c8110efb66faae6b66777` and inventory CSV SHA-256 `9cf66e915145910554610167ea7fd228165448222efa136209f2ba8a4f8a77c5`. Package ZIP artifact `16231919927` is 589,254,641 bytes with GitHub digest `afdd91f80dfd647e7361d0765a5b5770e59eeb028420629fff2e6658315f539c`; its ZIP was not independently downloaded and compared to the inventory. This run staged Qt WebEngine runtime/notices and temporary Qt/PySide source candidates, which have not been independently checked or delivered to recipients. Its 115-row crosswalk CSV SHA-256 is `09b3992660fc3331ba4f949c2bbe98c5999e7d348cb73e0997129ffd9a202c29` and remains wholly **UNREVIEWED**, with 6 candidate license expressions and 6 candidate notice paths missing. This is technical provenance, not distribution clearance. The paired PR run [48190516486](https://github.com/Unjuno/lightbrowse/actions/runs/48190516486) used the identical Git tree but produced a separate package build without source-candidate staging.

The exact crosswalk snapshot is now preserved in [`data/native-component-crosswalk-48190570417.csv`](data/native-component-crosswalk-48190570417.csv), indexed by the [packaging evidence data README](data/README.md). Verify its SHA-256 before using it. It is a candidate mapping tied to this package inventory, not an approval; all rows remain **UNREVIEWED**.

The previous independently verified PR package was run [48184760753](https://github.com/Unjuno/lightbrowse/actions/runs/48184760753); its ZIP matched the CI inventory by path, size, and SHA-256. The detailed older package queue below is bound to run 48117139767 and must not be applied to the current package. Current identities are in the [Windows review history](windows-review-history.md#latest-completed-pr-package-review-2026-12-09-run-48190516486).

## Previous independently verified package (run 48117139767)

| Item | Evidence |
| --- | --- |
| Independently verified package workflow | [Windows review run 48117139767](https://github.com/Unjuno/lightbrowse/actions/runs/48117139767), completed 2026-12-09 |
| Source commit/tree | PR head `196f46eda9389b5dd82d944018ac46c57eb261b1`; merge commit `8a1449b3c8bd8efe1298a0652ccb9821669a47be` has the same tree |
| Package executable | `main.exe`, SHA-256 `e970b069744b890e8a8cf7ad4d99d2d2fe5a3966d49dd53b983adafab15db676`; Authenticode **NotSigned** |
| Package inventory | 594 files / 589,029,136 bytes; CSV SHA-256 `4267c06386ec216e43cd2525bcf7b2ab2ba13c09d3167d3a5e9cfa4d28ccfd64` |
| Native PE inventory | 115 rows; see exact-run external audit bundle below |
| Candidate crosswalk | 115 rows, all **UNREVIEWED**; CSV SHA-256 `07e16f81397c6fdfbd0eaf2fc9674ed38e85dc2ca16005ec6e13d3a9db357fb0` |
| Current candidate gaps | 6 rows without license-expression candidate, 6 without notice path, 0 without source reference |
| License-material index | 92 files; CSV SHA-256 `0d3cf3c61e90bc1b924b8391671cd98ac4f7ac766acf32aac1cbb132f8134454` |
| Python component manifest | 37 components and 60 license references, as recorded by the package-bound verifier |
| Audit artifact | `lightbrowse-windows-audit-48117139767`, GitHub artifact ID `16194209200`; digest `51bd231a335f898f091b952d8a55c781a22430af2cc5e4074ccff825eac7c97b`; expires 2027-01-07 |
| Package artifact | `lightbrowse-windows-review-48117139767`, GitHub artifact ID `16193108847`; 589,254,305 bytes; digest `bc18834cfe87d656ccdb7cd31f14b9c92695baeaad3bffd859bcec5b0a0d9e9c`; expires 2026-12-15 |
| Qt/PySide source candidates | Not staged by this push/PR workflow. The older manual source-candidate artifact is not tied to this package and is not a durable source offer. |
| Audit files | Downloaded outside Git to `D:/CodexData/Lightbrowse/audit-48117139767/`; inventory, probe, and candidate crosswalk file hashes are recorded in [evaluation history](../evaluation/history.md). |
| Package privacy probe | Isolated 20-second no-microphone startup, normal exit code 0; no sampled TCP/UDP-local endpoints, remaining child processes, or monitored-root files. It excludes active microphone/ASR/D1, provisioning/download, browsing, transient TCP, remote UDP, TLS contents, and unmonitored storage. |

The package artifact was independently downloaded on 2026-12-09. Its 589,254,305-byte ZIP matched GitHub's artifact digest exactly, and the 594 files below `lightbrowse-release-candidate/Lightbrowse.dist/` matched the CI inventory by path, byte count, and SHA-256 with zero missing, extra, or mismatched files. The inventory and archive digest are recorded above; reproducible verification uses [`verify_windows_package_artifact.py`](../../scripts/verify_windows_package_artifact.py). The verifier reads members directly from the ZIP without extracting or executing them. This confirms package-byte integrity only. The older source candidates are upstream archives whose hashes were checked by the staging script; exact binary/source correspondence has not been independently established. The audit and package are temporary GitHub Actions artifacts, not a durable source offer. This inventory and probe do not clear redistribution, active-use privacy, or signing.

## Official Microsoft redistributable snapshot (2026-12-08)

I downloaded the current x64 Visual C++ v14 redistributable from Microsoft's documented `https://aka.ms/vc14/vc_redist.x64.exe` link. It redirected to Microsoft's Visual Studio download host. The installer is 18,863,624 bytes, reports file/product version **14.52.37029.0**, has SHA-256 `9c02c9ed120f671b900e6b9471d890e3b2414117a7e53f4ae2e855466fa2b7c9`, and its Authenticode signature validates to Microsoft Corporation (certificate thumbprint `AB172913A2960A224809EE8A0C371CD47A079B72`). The local copy is outside Git at `D:\CodexData\Temp\lightbrowse-vc-redist-review\VC_redist.x64.exe`.

This installer is newer than the exact runtime members in the current package: the `msvcp140*.dll` files are 14.44.35211.0 and the `vcruntime140*.dll` files are 14.51.36247.0. Therefore the downloaded installer is **not** evidence of byte-for-byte provenance for the six package rows. Microsoft says the unmodified files in the applicable Visual Studio `VC\redist` tree may be redistributed only subject to that edition's license terms, and its current guidance limits runtime redistribution to licensed Visual Studio users ([redistribution guidance](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files), [Visual Studio 2026 distributable list](https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution)). The installer signature establishes publisher and file integrity only. The licensed build party, exact applicable terms, permitted-list membership for the shipped files, and required notice remain unresolved; all six rows stay **UNREVIEWED**.

## Previous completed package (run 48029010405)

That earlier package is recorded in the [evaluation history](../evaluation/history.md). It had the same file count and size, but a different executable and audit hash; do not substitute its package identity for this queue's current binding.

## Previous completed package (run 48021195288)

That earlier package is recorded in the [evaluation history](../evaluation/history.md). It had the same file count and size, but a different executable hash; do not substitute its package identity for this queue's current binding.

## Previous manually inspected package (run 47951532461)

| Item | Evidence |
| --- | --- |
| Workflow | [Windows review run 47951532461](https://github.com/Unjuno/lightbrowse/actions/runs/47951532461), manual build completed 2026-12-08 |
| Source commit | `40b900e87116c539cf1b09b8d7cd0d6383c6ea03` |
| Package executable | `main.exe`, SHA-256 `7673ee020b00d2ce7987b602f73b8316b665fa0c3fadc570a2b7049cf63b9bba` |
| Package inventory | 592 files / 589,119,939 bytes; CSV SHA-256 `f173f3cd8b5a58f066765f5eed2001fc34a4ff09ca88a2e2a1752045a3b67259` |
| Extracted package contents | 592/592 inventory entries matched relative path, byte count, and SHA-256; zero missing, extra, or mismatched files |
| Package ZIP | The outer ZIP bytes were not separately hashed; package-content verification is against the CI inventory |
| Native PE inventory | 115 rows; CSV SHA-256 `374c03ff10c3c6ee76d4d4e8ecd406e23005600b37a68d776e45de94d6404599` |
| Candidate crosswalk | CSV SHA-256 `19e5fbdae7b718e5e73f44ec6269de6b9e55e5b4fdc74d10d9847102b6e35862`; all 115 rows say `UNREVIEWED` |
| Latest regenerated source-module crosswalk | `D:\CodexData\Lightbrowse\native-component-crosswalk-47951532461-qt-module-sources.csv`; SHA-256 `468dde81f0aff712348f816c8f062ae788bf3605c22de6d784d53c267a6f34d1`; 115 rows, all `UNREVIEWED` |
| License-material index | 90 files; CSV SHA-256 `24b90362301ad99feb8ee36d7cd6b89bce7da6c5fd00a83e7f5e93d0420bf7c0` |
| Python component manifest | `components.json`, SHA-256 `ae544b36642a673d465c66812f35c912ba3be42509e76d2c55ffad8695f7cc61`; 37 components, no missing license files or expressions |
| Audit artifact | `lightbrowse-windows-audit-47951532461`, GitHub artifact ID `16120108289`; local copy: `D:\CodexData\Lightbrowse\run-47951532461-audit\` |
| Package artifact | `lightbrowse-windows-review-47951532461`, artifact ID `16119834149`; expires 2026-12-15 00:26 UTC |
| Corresponding-source artifact | `lightbrowse-qt-module-source-companion-47951532461`, artifact ID `16119717614`, 695,838,843 bytes; expires 2027-01-07 00:26 UTC |

The package, audit, and corresponding-source artifacts are temporary GitHub Actions artifacts, not a durable source offer. Preserve or reacquire and re-hash these files before relying on them later.

**Binding limitation:** the extracted package tree was independently compared with the CI inventory: all 592 relative paths, byte counts, and SHA-256 values matched, with no missing, extra, or mismatched files. The package inventory SHA-256 is `f173f3cd8b5a58f066765f5eed2001fc34a4ff09ca88a2e2a1752045a3b67259`; `main.exe` SHA-256 is `7673ee020b00d2ce7987b602f73b8316b665fa0c3fadc570a2b7049cf63b9bba`. The outer workflow ZIP bytes were not separately hashed, so this verifies the extracted payload against its CI inventory, not the archive container. Integrity does not establish legal clearance, notice completeness, or per-native-file review. All candidate rows remain unreviewed.

The prior package artifact from run 47905406774 was independently matched against its inventory: **592/592** files, zero missing/extra/mismatched files; all **90/90** license-material files matched their indexed hashes. Its ZIP SHA-256 was `9de905f7d89acb1a9e164339f75dc1553ce3aecf8ca059cdaf3041e818ed9061`. That verifies the prior artifact only; it does not establish integrity or legal clearance for the current package.

### Latest audit-bundle license-material integrity check (2026-12-08)

I checked the local `lightbrowse-license-materials/` directory from run 47951532461 against its package-provided index. All **90/90** indexed files matched their recorded byte counts and SHA-256 values, the directory contained exactly the indexed path set, and the Python component manifest matched SHA-256 `ae544b36642a673d465c66812f35c912ba3be42509e76d2c55ffad8695f7cc61`. Its manifest lists 37 Python distributions, with no missing candidate license files or expressions. The extracted package contents now match the CI inventory file-by-file, but this does not determine license applicability or clear redistribution. All 115 native candidates remain **UNREVIEWED**.

### Regenerated crosswalk from package-specific Qt SPDX

The current CI crosswalk uses the package's versioned `licenses/QtWebEngine/SPDX/qtwebengine-6.140.0.spdx.json` for matching Qt WebEngine file/package records. It adds candidate expressions for `qt6webenginecore.dll`, `qt6webenginewidgets.dll`, and `QtWebEngineProcess.exe`; the crosswalk has 115 rows, 91 with an expression and 24 without one. Every row remains **UNREVIEWED**. A row-by-row comparison with the prior regenerated SPDX candidate crosswalk found only the expected `main.exe` hash difference.

The Qt-generated SPDX file identifies the Qt Build System as its creator and supplies those exact file/package records. Its related Qt Chromium SPDX record warns that licensing/copyright information might be incomplete. These expressions are therefore stronger traceable leads for three binaries, not a complete dependency inventory, applicability determination, or permission to redistribute. This earlier generic crosswalk left 24 expression candidates and 7 notice paths blank; its lower notice-gap count resulted from grouping non-WebEngine Qt DLLs with WebEngine. The module-corrected inventory below supersedes it for source triage and reveals 24 notice-path candidates still missing. All native rows remain open for review.

### Qt module-source candidate correction (2026-12-08)

The prior generator grouped every Qt-signed library outside a `PySide6/` path as “Qt / Chromium WebEngine.” That was too broad: ordinary Qt Core, QML, PDF, Positioning, SVG, WebChannel, and Widgets libraries were not WebEngine binaries. The generator now maps the exact packaged DLL basenames to their Qt source-module candidates and records the already hash-verified Qt source archive URLs. It keeps each row **UNREVIEWED** and does not infer a license expression from the module name.

The regenerated crosswalk is outside Git at `D:\CodexData\Lightbrowse\native-component-crosswalk-47951532461-qt-module-sources.csv`, bound to the exact package inventory and native hashes above. Its SHA-256 is `468dde81f0aff712348f816c8f062ae788bf3605c22de6d784d53c267a6f34d1`. It has 115 rows: **24** lack a license-expression candidate, **7** lack a source reference, **24** lack a notice-path candidate, and all **115** remain `UNREVIEWED`. The missing Qt-source references are now populated; at the time this crosswalk was generated, source-reference gaps were the six Microsoft runtime DLLs and `libiomp5md.dll`. The later NumPy wheel match below identifies a source package for one of those six, but the old generated CSV remains unchanged. The notice-path count rose from 7 to 24 because the corrected module mapping no longer assigns the WebEngine notice bundle to unrelated Qt binaries without evidence that those notices apply. This improves source triage and exposes an earlier overbroad notice association; it does not verify exact binary/source build correspondence or clear redistribution.

### Missing candidate data in earlier Qt-module crosswalk snapshot

The following paths are taken from the earlier Qt-module crosswalk bound to this package's inventory; their candidate labels are generated leads only. The Microsoft source-reference gaps in this historical snapshot were superseded by the exact NuGet-member matches and regenerated crosswalk recorded below.

| Missing field | Exact package paths |
| --- | --- |
| License-expression candidate (Qt; 17) | `qt6core.dll`, `qt6gui.dll`, `qt6network.dll`, `qt6opengl.dll`, `qt6pdf.dll`, `qt6positioning.dll`, `qt6printsupport.dll`, `qt6qml.dll`, `qt6qmlmeta.dll`, `qt6qmlmodels.dll`, `qt6qmlworkerscript.dll`, `qt6quick.dll`, `qt6quickwidgets.dll`, `qt6svg.dll`, `qt6test.dll`, `qt6webchannel.dll`, `qt6widgets.dll` |
| License-expression candidate (Microsoft; 6) | `msvcp140.dll`, `msvcp140_1.dll`, `msvcp140_2.dll`, `numpy.libs/msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll`, `vcruntime140.dll`, `vcruntime140_1.dll` |
| License-expression candidate (Intel; 1) | `libiomp5md.dll` |
| Notice-path candidate (Qt; 17) | `qt6core.dll`, `qt6gui.dll`, `qt6network.dll`, `qt6opengl.dll`, `qt6pdf.dll`, `qt6positioning.dll`, `qt6printsupport.dll`, `qt6qml.dll`, `qt6qmlmeta.dll`, `qt6qmlmodels.dll`, `qt6qmlworkerscript.dll`, `qt6quick.dll`, `qt6quickwidgets.dll`, `qt6svg.dll`, `qt6test.dll`, `qt6webchannel.dll`, `qt6widgets.dll` |
| Upstream source reference (Microsoft; 6) | `msvcp140.dll`, `msvcp140_1.dll`, `msvcp140_2.dll`, `numpy.libs/msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll`, `vcruntime140.dll`, `vcruntime140_1.dll` |
| Upstream source reference (Intel; 1) | `libiomp5md.dll` |
| Notice path (Microsoft; 6) | `msvcp140.dll`, `msvcp140_1.dll`, `msvcp140_2.dll`, `numpy.libs/msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll`, `vcruntime140.dll`, `vcruntime140_1.dll` |
| Notice path (Intel; 1) | `libiomp5md.dll` |

The 17 Qt paths still need an applicable Qt license-expression and notice candidate plus exact binary/source build correspondence; a source URL alone is insufficient. The 6 Microsoft paths need exact redistributable provenance, permission, source references, and notices. The Intel path needs package/version, source, license, and notice provenance. Do not fill these fields from publisher signatures alone.

### Follow-up hash match for the Intel runtime (2026-12-08)

The `libiomp5md.dll` row in the run 47951532461 inventory is 1,614,192 bytes with SHA-256 `982233366b0afcda1e0f55a0b134097e35b779613f54ddb69e685e6cd06b755f`. I fetched the exact `intelopenmp.redist.win` 2025.3.0.640 package from the NuGet flat-container endpoint and matched the `runtimes/win-x64/native/libiomp5md.dll` payload byte-for-byte by size and SHA-256. The downloaded `.nupkg` SHA-256 was `a4212c4aec3e528864d56d8b0c87103cd5c21a888d1985124909a1f85624a449`. NuGet describes this package as the Intel OpenMP Runtime and links its [versioned package page](https://www.nuget.org/packages/intelopenmp.redist.win/2025.3.0.640).

The package contains Intel's October 2022 Simplified Software License and `third-party-programs.txt`; both are now staged as candidates in `licenses/python-runtime/intel-openmp-2025.3.0.640/`, and the generator only attaches them to a native row whose binary SHA-256 matches the pinned runtime. This identifies an exact package payload and supplies its accompanying terms/notices for review. It does **not** establish that the separate redistribution grant applies to this Lightbrowse distribution, that all listed third-party terms have been satisfied, or that this package is the dependency's original source in the build chain. Keep the crosswalk row **UNREVIEWED** until those questions are resolved.

### Follow-up exact match for NumPy's bundled MSVC runtime (2026-12-08)

The 575,056-byte `numpy.libs/msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll` in run 47951532461 has SHA-256 `a4c2229bdc2a2a630acdc095b4d86008e5c3e3bc7773174354f3da4f5beb9cde`. I downloaded the exact CPython 3.14 x64 NumPy 2.5.5 wheel recorded in `uv.lock`; its archive SHA-256 is `20145b11776d2f7570cd61351b156a51d3a341822282095baa819d87272bc710`. The wheel's DLL member matches the packaged DLL byte-for-byte. This establishes its NumPy wheel provenance. The DLL is a Microsoft runtime, so NumPy's wheel license does not substitute for Microsoft's Visual Studio redistribution terms or notices; those questions remain open. The crosswalk generator now records this exact wheel source while keeping the row **UNREVIEWED** and attaching no NumPy license expression to the nested Microsoft DLL. Regenerated the crosswalk against the extracted run 47951532461 package, package/native inventories, and exact component manifest. The updated 115-row CSV is outside Git at `D:\CodexData\Lightbrowse\run-47951532461-audit\lightbrowse-native-component-crosswalk-current-source-review.csv` (SHA-256 `398b9101f9d17164da61a85897577f0acc86a99767d4af39e8405ee4b075174c`). It has **7** missing expression candidates, **6** missing source references, and **7** missing notice paths; all 115 rows remain **UNREVIEWED**. The missing entries are the 6 Microsoft runtime and 1 Intel runtime rows. For Microsoft, the NumPy wheel source appears in its row, while five other files still have no exact source reference; all six lack license-expression and notice-path candidates. The official current x64 Redistributable installer is signed by Microsoft, but its DLL payload has not been matched to this package. Microsoft states that runtime redistribution is limited to licensed Visual Studio users and recommends central deployment for servicing ([redistribution guidance](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files)); no applicable distribution grant has yet been established for this package. These counts supersede the prior generated Qt module-source crosswalk below; the older file remains unchanged as historical evidence.

### Follow-up exact matches for Qt runtime DLLs (2026-12-08)

I downloaded the three hash-pinned Windows wheels already selected by `uv.lock`, verified each wheel archive against its lockfile SHA-256, and compared the DLL members with the exact native-file hashes from package 47951532461. All **17/17** Qt module DLLs previously missing candidate expressions/notices matched byte-for-byte:

| Exact PyPI wheel | Wheel SHA-256 | Matching packaged DLLs |
| --- | --- | --- |
| [PySide6 Essentials 6.12.0](https://pypi.org/project/PySide6_Essentials/6.12.0/) | `c9a95102aa23c1f86516a30d5a9be37552d324eee7e567eb7508973f1218cb42` | `Qt6Core`, `Qt6Gui`, `Qt6Network`, `Qt6OpenGL`, `Qt6PrintSupport`, `Qt6Qml`, `Qt6QmlMeta`, `Qt6QmlModels`, `Qt6QmlWorkerScript`, `Qt6Quick`, `Qt6QuickWidgets`, `Qt6Svg`, `Qt6Test`, `Qt6Widgets` |
| [PySide6 Addons 6.12.0](https://pypi.org/project/PySide6_Addons/6.12.0/) | `98d8d62010da6605344cee83e5c96fb846170a1f2d924523f10f5d92078b02b0` | `Qt6Positioning`, `Qt6WebChannel` |
| [PySide6 PDF 6.12.0.140](https://pypi.org/project/PySide6_PDF/6.12.0.140/) | `4971ba1a0ca15e7c29cfd808e9600aeb46b2305dad01456eb09fa3197166268e` | `Qt6Pdf` |

The crosswalk generator now associates those exact DLL hashes with the matching PySide wheel component and records the wheel digest as binary-provenance evidence; mismatched hashes keep the prior generic module candidate. This is an exact binary-to-distribution-wheel match, not a match to build source code. Qt documents LGPL/GPL and commercial Qt licensing options and says Qt for Python follows Qt's licensing approach ([Qt licensing](https://doc.qt.io/qt-6.12/licensing.html), [Qt for Python commercial use](https://doc.qt.io/qtforpython-6/commercial/index.html)). The precise option applicable to these distributed binaries, module-specific third-party notices, corresponding source/build inputs, LGPL replacement/relink path, and redistribution eligibility remain open. The previously generated crosswalk for run 47951532461 was not rewritten; a subsequent package workflow must include and verify the new candidate mapping and notice files. Keep all 115 native rows **UNREVIEWED**.

## Follow-up exact matches for Microsoft VC runtime package members (2026-12-08)

I downloaded two versioned `ThinkGeo.Dependency.MicrosoftVisualCRunTime140` NuGet packages and checked their DLL members against the exact Microsoft-signed files in run 47951532461. The 14.44.35211.0 `msvcp140.dll`, `msvcp140_1.dll`, and `msvcp140_2.dll` match the package version 15.0.0-beta002; the 14.51.36247.0 `vcruntime140.dll` and `vcruntime140_1.dll` match package version 15.1.0-beta001. The package SHA-256 values are `ee97416e387cb45dee09a00f36f00e32ae9025f8ec8cde3e8fb5f6b123133d1a` and `252e32463afe4f076186cefc4f95fbad0f28592a1c484c963d40cfaee182d000`, respectively. NuGet identifies these as unmodified Microsoft runtime binaries and states that redistribution is governed by the Microsoft Visual Studio 2026 Visual C++ v14 Redistributable terms ([14.44 package](https://www.nuget.org/packages/ThinkGeo.Dependency.MicrosoftVisualCRunTime140/15.0.0-beta002), [14.51 package](https://www.nuget.org/packages/ThinkGeo.Dependency.MicrosoftVisualCRunTime140/15.1.0-beta001)).

This is an exact match to package members and a versioned third-party distribution record; it is not a direct match to the official Microsoft redistributable installer or a verified source-build chain. The package metadata itself does not grant Lightbrowse redistribution rights. Microsoft says redistribution is limited to licensed Visual Studio users and to files permitted under the applicable terms ([Microsoft guidance](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files), [Visual Studio 2026 distributable code](https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution)). Eligibility, notices, and the exact applicable license remain open.

For the release disposition, record the Visual Studio edition/version and the licensed build party, verify that each shipped runtime file is an unmodified entry permitted by that edition's distributable-code list, and keep the applicable license terms with the package review. An exact hash match to a third-party NuGet package establishes payload identity only; it does not show that Lightbrowse's distributor satisfies Microsoft's redistribution conditions. Do not close these six rows by adding the NuGet package's MIT or other package-level license metadata.

I added exact-hash-only source references to the crosswalk generator and regenerated the candidate crosswalk from the extracted exact package, its CI inventories, and its component manifest. The new external CSV is `D:/CodexData/Lightbrowse/native-component-crosswalk-47951532461-microsoft-runtime-nuget-sources.csv` (SHA-256 `345a0c7b87391dd2d2bb36c3c498a9547b95da0e4ed038488ccab644f360db5f`). It has 115 rows, **7** missing license-expression candidates, **1** missing source reference (Intel), and **7** missing notice paths; all rows remain **UNREVIEWED**. The six Microsoft rows now have package-source references, but still lack license-expression candidates and notice paths. The NumPy-nested runtime row is matched to its exact wheel instead of either NuGet version.

## Candidate file groups

Counts below are generated candidate labels from the crosswalk, not confirmed ownership or license conclusions.

| Candidate label | Files | Review focus |
| --- | ---: | --- |
| Qt for Python | 36 | Identify each binding/plugin module; select and satisfy the applicable license path; confirm binding/source correspondence and relinking requirements. |
| Python runtime | 22 | Confirm each signed extension is part of the pinned CPython runtime; identify embedded third-party code, notices, and corresponding-source obligations. |
| Qt / Chromium WebEngine | 3 | Map the WebEngine libraries and helper to the exact Qt and Chromium SBOM/SPDX records; inspect notices, source/build correspondence, and applicable license options. |
| Qt Base | 7 | Verify exact Core/Gui/Network/OpenGL/PrintSupport/Test/Widgets binary-to-source builds and applicable Qt licensing. |
| Qt Declarative | 6 | Verify exact QML/Quick binary-to-source builds and applicable Qt licensing. |
| Qt PDF | 1 | Verify the PDF binary against the Qt WebEngine source build and applicable Qt licensing. |
| Qt Positioning | 1 | Verify exact binary-to-source build and applicable Qt licensing. |
| Qt SVG | 1 | Verify exact binary-to-source build and applicable Qt licensing. |
| Qt WebChannel | 1 | Verify exact binary-to-source build and applicable Qt licensing. |
| OpenSSL | 2 | Confirm CPython's `libcrypto-3.dll` and `libssl-3.dll` are the pinned OpenSSL 3.5.9 build and that the staged notice covers the exact payload. |
| NumPy | 14 | Map every DLL/PYD to the packaged NumPy build and its bundled native dependencies; verify all applicable notices. |
| Microsoft Windows runtime | 6 | Identify the precise redistributable component and version; verify the redistribution grant and required notices for the packaged files. |
| ONNX Runtime | 4 | Confirm the exact wheel payload, bundled third-party libraries, component notices, and applicable source duties. |
| ctranslate2 | 2 | Confirm wheel payload ownership and notices, including any bundled runtime libraries. |
| Other individually mapped candidates | 9 | Review cffi, hf-xet, Intel runtime, Lightbrowse entry point, PortAudio/sounddevice, PyYAML, sherpa-onnx, tokenizers, and webrtcvad-wheels against their exact files and distribution records. |

The crosswalk embedded in the CI audit has **27 rows with no license-expression candidate** (20 Qt-related, 6 Microsoft runtime, and 1 Intel runtime) and **7 rows with no notice path** (6 Microsoft runtime and 1 Intel runtime). The earlier regenerated Qt module-source crosswalk has 24 rows without an expression (17 Qt module DLLs, 6 Microsoft runtime DLLs, 1 Intel runtime DLL), 7 without a source reference (the Microsoft and Intel files), and 24 without a notice-path candidate (the 17 Qt modules plus the Microsoft and Intel files). The current source-review crosswalk recorded above has 7 rows without an expression, 1 without a source reference, and 7 without a notice path. The CI crosswalk's lower notice-gap count came from the overbroad Qt/WebEngine grouping and should not be treated as stronger evidence. Compared with run 47898310743, all 22 CPython runtime files now have a `PSF-2.0` candidate and both OpenSSL DLLs map to the separately staged `Apache-2.0` candidate. A populated candidate expression, source URL, or notice path is only a lead; it does not establish applicability to the exact binary.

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
