# Windows candidate license and notice review

Status: **OPEN — not cleared for distribution**  
Reviewed: 2026-11-26  
Latest current-source review candidate: `D:/CodexData/Lightbrowse/build-20261126-live-search-recovery-final-qt-sdk/Lightbrowse.dist/` (527 files, 702,209,348 bytes; package inventory SHA-256 `8D736D0C8C05523754DF0C386FB54B482F4638DC3DFE17F4B2784FCB9750DAE4`; `main.exe` unsigned). An independent inventory walk found 0 mismatches and 0 unexpected files. The staging script verified Qt/Chromium SDK artifacts and notice materials. This is a CPython 3.11 review build, not a release-runtime build, and supersedes earlier paths only for current-source package-content assessment.

This is an engineering inventory of the current candidate and the upstream terms located so far. It is not a complete legal review. Do not treat the package as a public release until all shipped files have traceable source/license records and the required notices are assembled and checked.

## Findings

| Component | Evidence in the current project | Distribution consequence / remaining work |
| --- | --- | --- |
| Qt for Python and Qt WebEngine | Python package metadata declares `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. Qt's WebEngine documentation says distribution must comply with both Qt WebEngine and Chromium licenses; it describes Qt-specific WebEngine code under LGPLv3, GPLv3, or GPLv2 and lists Chromium third-party terms. | The staged candidate replaces the wheel's WebEngine Core, Widgets, process, resources, and locales with files from the hash-checked official Qt WebEngine 6.140.0 Windows x64 SDK archive. Authenticode validation succeeds for Core, Widgets, and `QtWebEngineProcess.exe`, signed by The Qt Company Oy. For Core and Widgets, removing the appended certificate table and clearing the PE checksum/security-directory fields reproduces the SDK SPDX SHA-1 values exactly. The matching source archive also matches its published SHA-256. The candidate now includes the Qt/Chromium license texts and SDK SBOM documents. Corresponding-source/relink instructions and verification of applicable LGPL distribution obligations remain open. |
| Chromium in Qt WebEngine | Qt's WebEngine page identifies Chromium as the source of most functionality and requires its third-party license obligations to be followed. The official SDK archive and its SPDX/CycloneDX files are staged with the package. | The candidate includes the Chromium license files, common license texts, and SBOM mappings/extracted license data. A dependency-by-dependency review of the SBOM against the shipped SDK build and required attributions remains open; the bundled materials alone do not prove a complete notice set. |
| D1 Omni 2B weights | The pinned model card and `LICENSE` identify LFM Open License v1.0. Its text conditions commercial use by a legal entity on annual revenue remaining below USD 10 million, and also contains redistribution, notice, and patent terms. | Keep the weights outside the general-purpose binary until their terms are resolved and visibly disclosed. This model license is distinct from the application source license and is not an OSI-approved license. A software release that downloads these weights still needs to surface their conditions to users. |
| Local inference runtime | The project pins a Windows CPU `llama.cpp` build; upstream repository license is MIT. | If the runtime is distributed, include its copyright and license notice and inventory all bundled native libraries. The current Python 3.14 candidate inventory does not contain the runtime. |
| ASR model | The configured `Systran/faster-whisper-base` model card declares MIT. The application dependency `faster-whisper` declares MIT. | Preserve both software and model attribution if bundled or downloaded by the installer; record exact revisions and file hashes before release. The current standalone candidate excludes model weights. |
| Japanese-to-English model | `Helsinki-NLP/opus-mt-ja-en` declares Apache-2.0. | Preserve the model's license and attribution if bundled or provisioned by the official setup flow; record the pinned revision. The current standalone candidate excludes model weights. |
| Build tool | Nuitka 4.1.1 metadata declares AGPLv3; upstream also publishes a separate runtime exception. It is used as a build-time tool and is not in the generated runtime inventory. | Verify the exact pinned release's runtime exception against generated output and include its terms if required by the chosen build/distribution arrangement. This finding does not by itself mean the application source must use AGPL. |
| First-party application | Added the canonical Apache License 2.0 text as root `LICENSE`; `pyproject.toml` declares SPDX `Apache-2.0`, and README scopes it to first-party source files. `scripts/build_windows.ps1` now copies the license into the standalone folder and compares its SHA-256 with the source copy. | This resolves the project-code license choice and ensures future Windows builds carry its text. It does not resolve third-party distribution. Qt/Chromium source and notices, model terms, native binary provenance, complete package notices, and clean-install verification remain open. |

## Current candidate inspection

The latest current-source staged inventory is 527 files / 702,209,348 bytes and has package-inventory SHA-256 `8D736D0C8C05523754DF0C386FB54B482F4638DC3DFE17F4B2784FCB9750DAE4`; an independent scan found all 527 files match with 0 mismatches and 0 unlisted files. In addition to the first-party `LICENSE`, it carries the matching Qt WebEngine source's top-level Qt/Chromium license files and common license texts, plus all seven official SDK SPDX/CycloneDX documents under `licenses/QtWebEngine/`. Four model setup scripts are bundled beside `main.exe` for the in-app model provisioning flow. The SDK archive and matching source archive are both pinned by SHA-256 in the staging script. The candidate contains no D1 GGUF weights, multimodal projector, ASR weights, translation weights, llama.cpp runtime, PyAV/FFmpeg, x264/x265, or ASIO binaries; users provision model/runtime assets locally through the UI after reviewing the D1 license terms. The build uses the project CPython 3.11 environment and is not the patched-runtime release candidate. `main.exe` remains unsigned and launch of this exact candidate is unverified. Bundled Qt license text and SBOMs are attribution evidence, not legal clearance: Qt/Chromium source/relink information, coverage of every shipped dependency, model/runtime notices, and package-wide obligations remain open.

Metadata-only package license fields are discovery aids, not proof of the license for every native binary. The staged WebEngine files come directly from the official SDK archive; Core and Widgets SBOM hashes were independently matched after normalizing the valid Authenticode signature. The package now contains the upstream source's Qt/Chromium license texts and SDK SBOM files, but the necessary corresponding source/relink offer and a complete native dependency audit are still open. This candidate is not cleared for distribution.

## Primary source references

- [Qt WebEngine licensing](https://doc.qt.io/qtforpython-6/overviews/qtwebengine-licensing.html)
- [Qt 6 licensing](https://doc.qt.io/qt-6/licensing.html)
- [Qt for Python third-party licenses](https://doc.qt.io/qtforpython-6/licenses.html)
- [Microsoft PE format and Authenticode hash exclusions](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format)
- [D1 Omni 2B model card](https://huggingface.co/LiquidAI/d1-Omni-2B)
- [D1 Omni 2B license](https://huggingface.co/LiquidAI/d1-Omni-2B/blob/main/LICENSE)
- [llama.cpp license](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE)
- [faster-whisper base model card](https://huggingface.co/Systran/faster-whisper-base)
- [OPUS-MT Japanese to English model card](https://huggingface.co/Helsinki-NLP/opus-mt-ja-en)
- [Nuitka license and runtime-exception references](https://github.com/Nuitka/Nuitka#license)

## 2026-11-26 loading-state candidate status update

The current candidate is `D:/CodexData/Lightbrowse/build-20261126-loading-state-qt-stage/Lightbrowse.dist/`, with 527 files, 702,102,852 bytes, and package-inventory SHA-256 `67a5f9a431a07b437a9b3e6b4c2df95fa63b2d96ebd8d2f4f463eba1400ca01c`. The signed Qt WebEngine Core file validates as The Qt Company Oy. The staging script verified the copied Qt SDK/source license materials and seven SDK SPDX/SBOM files; an independent inventory scan found zero mismatches. `main.exe` is unsigned. The candidate has not been launched, and no clean-machine installation has been checked.

This does not clear distribution. Qt/Chromium corresponding-source and relinking obligations, notices for every other shipped native dependency, model/runtime terms, privacy/network review, signing, and a clean Windows install remain open. The package is not a release artifact.

## 2026-11-26 current-source candidate supersedes package inventory

The newer current-source candidate is `D:/CodexData/Lightbrowse/build-20261126-live-search-recovery-final-qt-sdk/Lightbrowse.dist/`. It contains 527 files / 702,209,348 bytes; its package inventory SHA-256 is `8D736D0C8C05523754DF0C386FB54B482F4638DC3DFE17F4B2784FCB9750DAE4`. Independent size/hash comparison found 0 mismatches and 0 unlisted files. The Qt staging script verified the hash-pinned SDK and matching source materials, 13 SDK binaries/resources, 53 locales, 12 license texts, and 7 SPDX/SBOM files. Its `main.exe` is unsigned. This is a CPython 3.11 review build, not the patched-runtime release build, and the exact binary has not been launched or tested on a clean machine. Licensing and release blockers above remain open.
