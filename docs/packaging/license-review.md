# Windows candidate license and notice review

Status: **OPEN — not cleared for distribution**

Reviewed: 2026-11-28
Latest manually staged inventory candidate remains `D:/CodexData/Lightbrowse/build-20261127-vsdevcmd-rebuild-qt-sdk-stage/Lightbrowse.dist/` (529 files; inventory SHA-256 `79CDFFD2B75B1373E96E865073D2B0604083413AF243A5A7000B5B71A71EF630`; `main.exe` SHA-256 `3EA31471D82C224C8C91EAB613AA0753DA23E276F75A7B7524F1F21E02194CAC`, unsigned); it predates the current source. An independent inventory walk found 0 mismatches and 0 missing/unlisted entries. The staging script verified 13 Qt SDK binaries/resources, 53 locales, 12 license texts, and 7 SPDX/SBOM files. That candidate launched with pre-provisioned local models and rendered Python.org, but has not been clean-installed. The current-source build was also verified in Windows CI run [46128430581](https://github.com/Unjuno/lightbrowse/actions/runs/46128430581): an unsigned standalone folder compiled and passed a copied-folder local Qt WebEngine/JavaScript smoke; the executable did not leave the hosted runner. That run does not refresh the manual inventory or license/SBOM audit. A local build attempt stopped before compilation because installed MSVC 14.43.34808 is below the required 14.44. The new source build script is configured to require MSVC 14.44 or newer. No package-wide legal clearance is implied.

This is an engineering inventory of the current candidate and the upstream terms located so far. It is not a complete legal review. Do not treat the package as a public release until all shipped files have traceable source/license records and the required notices are assembled and checked.

## Findings

| Component | Evidence in the current project | Distribution consequence / remaining work |
| --- | --- | --- |
| Qt for Python and Qt WebEngine | Python package metadata declares `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. Qt's WebEngine documentation says distribution must comply with both Qt WebEngine and Chromium licenses; it describes Qt-specific WebEngine code under LGPLv3, GPLv3, or GPLv2 and lists Chromium third-party terms. | The staged candidate replaces the wheel's WebEngine Core, Widgets, process, resources, and locales with files from the hash-checked official Qt WebEngine 6.140.0 Windows x64 SDK archive. Authenticode validation succeeds for Core, Widgets, and `QtWebEngineProcess.exe`, signed by The Qt Company Oy. For Core and Widgets, removing the appended certificate table and clearing the PE checksum/security-directory fields reproduces the SDK SPDX SHA-1 values exactly. The matching source archive also matches its published SHA-256. The candidate now includes the Qt/Chromium license texts and SDK SBOM documents. Corresponding-source/relink instructions and verification of applicable LGPL distribution obligations remain open. |
| Chromium in Qt WebEngine | Qt's WebEngine page identifies Chromium as the source of most functionality and requires its third-party license obligations to be followed. The official SDK archive and its SPDX/CycloneDX files are staged with the package. | The candidate includes the Chromium license files, common license texts, and SBOM mappings/extracted license data. A dependency-by-dependency review of the SBOM against the shipped SDK build and required attributions remains open; the bundled materials alone do not prove a complete notice set. |
| D1 Omni 2B weights | The pinned model card and `LICENSE` identify LFM Open License v1.0. Its text conditions commercial use by a legal entity on annual revenue remaining below USD 10 million, and also contains redistribution, notice, and patent terms. | Keep the weights outside the general-purpose binary until their terms are resolved and visibly disclosed. This model license is distinct from the application source license and is not an OSI-approved license. A software release that downloads these weights still needs to surface their conditions to users. |
| Local inference runtime | The project pins a Windows CPU `llama.cpp` build; upstream repository license is MIT. | If the runtime is distributed, include its copyright and license notice and inventory all bundled native libraries. The current Python 3.14 candidate inventory does not contain the runtime. |
| English/multilingual ASR | The default pinned `Systran/faster-whisper-small` model card declares MIT; the optional faster-whisper-base model also declares MIT. The `faster-whisper` dependency declares MIT. | Keep model files outside the executable and provision from pinned revisions. Preserve software/model notices and record hashes for the final supported revisions. The current standalone candidate predates the new small-model default and excludes ASR assets. |
| Japanese ASR | `reazon-research/reazonspeech-k2-v2` declares Apache-2.0 at pinned revision `291488c8151be24d7da4bf7af26e533fad96e407`; its downloaded files are provisioned separately from the binary. | Add the Apache-2.0 license and attribution to user-facing third-party notices and inventory model hashes before distribution. The dataset/model card's license statement is evidence for this weight snapshot, not blanket clearance for all ReazonSpeech datasets or derivatives. |
| Japanese ASR runtime | `sherpa-onnx` and `sherpa-onnx-core` are pinned at 2.0.3 and declare Apache-2.0. The official project documents CPU wheels for Windows x64. | Include both package notices and inventory all shipped native DLLs. The latest app package has not been rebuilt with this dependency, so native-binary attribution and behavior in the staged app remain unverified. |
| Current Windows dependency metadata (source environment) | The locked runtime dependency metadata checked against the installed wheel and PyPI release records identifies `ctranslate2` 4.9.1 as MIT, `av` 18.1.1 as BSD-3-Clause, and `sherpa-onnx-core` 2.0.3 as Apache-2.0; `onnxruntime` 1.32.0 declares MIT and `sounddevice` 0.5.6 declares MIT. PyAV is a development extra rather than a runtime project dependency. | These package-level declarations are discovery evidence only, not a complete inventory of bundled native DLLs or transitive licenses. The current source package has not been rebuilt and audited after adding/routing the Japanese ASR runtime. Preserve the exact wheel artifacts, inspect native payloads and their notices, and include appropriate notices in any candidate. |
| Japanese-to-English model | The optional `Helsinki-NLP/opus-mt-ja-en` utility declares Apache-2.0. | The current application path no longer uses or provisions this model by default because a live Japanese goal was mistranslated and failed while the original Japanese succeeded. If the experimental utility is distributed later, preserve its license and attribution and record the pinned revision. |
| Build tool | Nuitka 4.1.1 metadata declares AGPLv3; the upstream repository separately publishes a Runtime Library Exception as additional permission under AGPLv3 section 7. | Confirm the exact pinned 4.1.1 source archive includes the exception and determine from the generated binary/report which Nuitka runtime files are present. Retain the applicable notices with the build records. This is not a conclusion that the application source must use AGPL; the exact exception scope for the artifact still needs a release review. |
| First-party application | Added the canonical Apache License 2.0 text as root `LICENSE`; `pyproject.toml` declares SPDX `Apache-2.0`, and README scopes it to first-party source files. `scripts/build_windows.ps1` now copies the license into the standalone folder and compares its SHA-256 with the source copy. | This resolves the project-code license choice and ensures future Windows builds carry its text. It does not resolve third-party distribution. Qt/Chromium source and notices, model terms, native binary provenance, complete package notices, and clean-install verification remain open. |

## Current candidate inspection

The latest current-source staged inventory is 527 files / 702,403,908 bytes and has package-inventory file SHA-256 `E871B228790E677E06451307011B40626A9EBE231FC26CEEC462C673CACED99C`; an independent scan found all 527 files match with 0 mismatches and 0 unlisted files. In addition to the first-party `LICENSE`, it carries the matching Qt WebEngine source's top-level Qt/Chromium license files and common license texts, plus all seven official SDK SPDX/CycloneDX documents under `licenses/QtWebEngine/`. Four model setup scripts are bundled beside `main.exe` for the in-app model provisioning flow. The SDK archive and matching source archive are both pinned by SHA-256 in the staging script. The candidate contains no D1 GGUF weights, multimodal projector, ASR weights, translation weights, llama.cpp runtime, PyAV/FFmpeg, x264/x265, or ASIO binaries; users provision model/runtime assets locally through the UI after reviewing the D1 license terms. The build uses the project CPython 3.11 environment and is not the patched-runtime release candidate. A current host audit found its build toolchain is Visual Studio 2022 17.13.2 / MSVC 14.43.34808 (EOL), and the candidate's top-level `msvcp140*.dll` are 14.42.34438.0 while its `vcruntime140*.dll` are 14.38.33126.1 (both require support/provenance review); the candidate must be rebuilt with supported native tools and a compatible supported runtime before promotion. `main.exe` remains unsigned and launch of this exact candidate is unverified. Bundled Qt license text and SBOMs are attribution evidence, not legal clearance: Qt/Chromium source/relink information, coverage of every shipped dependency, model/runtime notices, and package-wide obligations remain open.

Metadata-only package license fields are discovery aids, not proof of the license for every native binary. The staged WebEngine files come directly from the official SDK archive; Core and Widgets SBOM hashes were independently matched after normalizing the valid Authenticode signature. The package now contains the upstream source's Qt/Chromium license texts and SDK SBOM files, but the necessary corresponding source/relink offer and a complete native dependency audit are still open. This candidate is not cleared for distribution.

## Primary source references

- [PyPI metadata for PyAV 18.1.1](https://pypi.org/project/av/18.1.1/)
- [PyPI metadata for CTranslate2 4.9.1](https://pypi.org/project/ctranslate2/4.9.1/)
- [PyPI metadata for sherpa-onnx-core 2.0.3](https://pypi.org/project/sherpa-onnx-core/2.0.3/)
- [PyPI metadata for ONNX Runtime 1.32.0](https://pypi.org/project/onnxruntime/1.32.0/)
- [PyPI metadata for sounddevice 0.5.6](https://pypi.org/project/sounddevice/0.5.6/)

- [Qt WebEngine licensing](https://doc.qt.io/qtforpython-6/overviews/qtwebengine-licensing.html)
- [Systran faster-whisper-small model card](https://huggingface.co/Systran/faster-whisper-small)
- [ReazonSpeech K2 v2 model card at the pinned revision](https://huggingface.co/reazon-research/reazonspeech-k2-v2/tree/291488c8151be24d7da4bf7af26e533fad96e407)
- [sherpa-onnx official Windows CPU install guidance](https://github.com/k2-fsa/sherpa/blob/master/docs/source/onnx/python/install.rst)
- [sherpa-onnx Apache-2.0 source license](https://github.com/k2-fsa/sherpa-onnx/blob/master/LICENSE)

## 2026-11-28 ASR route and license review

The source now defaults to the pinned faster-whisper-small multilingual model for language detection and English ASR, then routes Japanese to the pinned ReazonSpeech K2 v2 model through sherpa-onnx. The model cards identify the Whisper weights as MIT and the Reazon weights as Apache-2.0; sherpa-onnx and its core package declare Apache-2.0. Official sherpa guidance documents CPU wheels for Windows x64. These terms are permissive for the components, but the new dependency's Windows native files have not yet been reviewed in a Lightbrowse package, and the model/revision notices and hashes are not yet in a finished third-party notices bundle. Do not treat this initial upstream license lookup as distribution clearance.
- [Qt 6 licensing](https://doc.qt.io/qt-6/licensing.html)
- [Qt for Python third-party licenses](https://doc.qt.io/qtforpython-6/licenses.html)
- [Microsoft PE format and Authenticode hash exclusions](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format)
- [D1 Omni 2B model card](https://huggingface.co/LiquidAI/d1-Omni-2B)
- [D1 Omni 2B license](https://huggingface.co/LiquidAI/d1-Omni-2B/blob/main/LICENSE)
- [llama.cpp license](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE)
- [faster-whisper base model card](https://huggingface.co/Systran/faster-whisper-base)
- [OPUS-MT Japanese to English model card](https://huggingface.co/Helsinki-NLP/opus-mt-ja-en)
- [Nuitka license and runtime-exception references](https://github.com/Nuitka/Nuitka#license)
- [Nuitka Runtime Library Exception](https://github.com/Nuitka/Nuitka/blob/develop/LICENSE-RUNTIME.txt)
- [Nuitka AGPL license](https://github.com/Nuitka/Nuitka/blob/develop/LICENSE.txt)
- [Microsoft Visual C++ support lifecycle](https://learn.microsoft.com/en-us/lifecycle/faq/visual-c-faq)

## 2026-11-26 loading-state candidate status update

The current candidate is `D:/CodexData/Lightbrowse/build-20261126-loading-state-qt-stage/Lightbrowse.dist/`, with 527 files, 702,102,852 bytes, and package-inventory SHA-256 `67a5f9a431a07b437a9b3e6b4c2df95fa63b2d96ebd8d2f4f463eba1400ca01c`. The signed Qt WebEngine Core file validates as The Qt Company Oy. The staging script verified the copied Qt SDK/source license materials and seven SDK SPDX/SBOM files; an independent inventory scan found zero mismatches. `main.exe` is unsigned. The candidate has not been launched, and no clean-machine installation has been checked.

This does not clear distribution. Qt/Chromium corresponding-source and relinking obligations, notices for every other shipped native dependency, model/runtime terms, privacy/network review, signing, and a clean Windows install remain open. The package is not a release artifact.

## 2026-11-26 current-source candidate supersedes package inventory

The newer current-source candidate is `D:/CodexData/Lightbrowse/build-20261126-live-search-recovery-final-qt-sdk/Lightbrowse.dist/`. It contains 527 files / 702,209,348 bytes; its package inventory SHA-256 is `8D736D0C8C05523754DF0C386FB54B482F4638DC3DFE17F4B2784FCB9750DAE4`. Independent size/hash comparison found 0 mismatches and 0 unlisted files. The Qt staging script verified the hash-pinned SDK and matching source materials, 13 SDK binaries/resources, 53 locales, 12 license texts, and 7 SPDX/SBOM files. Its `main.exe` is unsigned. This is a CPython 3.11 review build, not the patched-runtime release build, and the exact binary has not been launched or tested on a clean machine. Licensing and release blockers above remain open.

## 2026-11-27 latest-source candidate inventory

Rebuilt the current checkout after the sparse-search/recovery updates with the project CPython 3.11 environment, then staged the hash-pinned Qt WebEngine 6.140.0 SDK and matching source archive. Candidate: `D:/CodexData/Lightbrowse/build-20261127-current-source-qt-sdk/Lightbrowse.dist/`. It contains 527 files / 702,388,036 bytes; its package inventory SHA-256 is `EFA3F2E5BD03250A032A829C7DA77FECD2AAEC2437507822FBEF610E772870C6`. An independent full walk found 0 size/hash mismatches and 0 unlisted files. The staging script verified 13 SDK binaries/resources, 53 locales, 12 license texts, and 7 SPDX/SBOM files. `main.exe` SHA-256 is `01398D2BC05547E85DD0D584CF378B1AE7726DD53C861906ECC600B3A879168A` (72,184,320 bytes) and is unsigned. The distribution contains the first-party Apache-2.0 license and four setup scripts but no D1 weights or llama.cpp runtime. Nuitka reports that the Visual Studio Windows SDK is unavailable to it. The exact candidate was not launched or tested on a clean machine. This inventory does not clear Qt/Chromium corresponding-source and relink duties, the complete native dependency notice set, model/runtime terms, package privacy/network behavior, or signing. It remains a review build only.

## 2026-11-27 primary-source license/toolchain follow-up

Rechecked primary upstream license material. The published D1 Omni 2B `LICENSE` is LFM Open License v1.0; its redistribution clause requires passing the license to recipients and retaining applicable attribution notices, while its commercial-use section contains a USD 10 million annual-revenue threshold. This confirms that model download/redistribution must be disclosed and reviewed separately from the Apache-2.0 first-party source license. The model license remains a non-OSI model license; the project does not claim it is cleared for every user or use.

Nuitka's upstream repository identifies AGPL-3.0 and provides a distinct Runtime Library Exception as additional permission under AGPLv3 section 7. The project now pins Nuitka 4.4; this review has not yet mapped its generated runtime files to the exact pinned source notices. Keep that issue open until the packaged output and pinned source archive are compared.

Microsoft's current C++ lifecycle table lists MSVC 14.44 (Visual Studio 2022 17.14) support through 2032-01-13, while 14.42 ends 2026-07-14. The candidate's observed MSVC 14.43 toolset is not listed in that supported table, so the existing build-toolchain concern remains. No system toolchain was installed or changed during this review.

## 2026-11-27 CPython 3.14 candidate update

An earlier CPython 3.14 review candidate was built with Nuitka 4.1.1; it has been superseded by the Nuitka 4.4 build identified at the top of this document. The current candidate contains the first-party license plus staged Qt WebEngine/Chromium license texts and SDK SBOM documents, but this is not evidence of complete notices or satisfaction of corresponding-source/relink duties. The bundled application remains unsigned; the bundle excludes local model weights and the inference runtime, which are separately downloaded and subject to their own terms. The current build emitted the Visual Studio Windows SDK registration warning and used the unsupported MSVC 14.43 toolchain. Distribution remains **not cleared**.

## 2026-11-28 upstream license scope confirmation

Rechecked the primary Qt and model sources while preparing the current release review. Qt's WebEngine licensing page says WebEngine incorporates Chromium into `QtWebEngineCore` and distribution must meet both Qt WebEngine and Chromium third-party terms. Qt for Python describes PySide6 as available under LGPLv3/GPLv3 or commercial terms; Qt's LGPL guide explains the application-code and relinking conditions for the LGPL route. Therefore, copying license files or SBOMs into the package alone does not establish that the package satisfies its source, replacement/relink, and notice obligations. The current-source binary has not been rebuilt or audited under the supported toolchain, and those obligations remain open.

The official llama.cpp source declares MIT, while the selected D1 Omni 2B model is separately labeled LFM Open License v1.0 and is not covered by the project's Apache-2.0 license. Model weights and runtime are intentionally downloaded separately after the app presents the model terms. This is a useful separation for packaging, but it does not make the model license equivalent to an OSI-approved open-source license or clear distribution for every user. Keep the product source, Qt/Chromium, native Python dependencies, model weights, and inference runtime as separate license records. **No distribution clearance is inferred from this upstream review.**

Primary sources checked:

- [Qt WebEngine licensing](https://doc.qt.io/qtforpython-6/overviews/qtwebengine-licensing.html)
- [Qt for Python licensing overview](https://doc.qt.io/qtforpython-6.10/index.html)
- [Qt LGPL guide](https://doc.qt.io/qtforpython-6/overviews/qtdoc-lgpl.html)
- [Qt third-party license and SBOM information](https://doc.qt.io/qt-6/licenses-used-in-qt.html)
- [llama.cpp MIT license](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE)
- [D1 Omni 2B model card](https://huggingface.co/LiquidAI/d1-Omni-2B)
- [Pinned D1 Omni 2B GGUF license](https://huggingface.co/LiquidAI/d1-Omni-2B-GGUF/blob/36707287af55fc9ab03e34bda6a6cc82075499b1/LICENSE)
