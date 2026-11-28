# Windows packaging notes

The latest existing Windows review build predates the bilingual ASR router and quiet-speech normalization. Current source uses faster-whisper-small for language detection/English and ReazonSpeech K2 v2 for Japanese via `sherpa-onnx`; all weights remain outside the executable and are provisioned separately. This new native dependency has not been packaged or verified in a fresh build. The **standalone development build** is not a release artifact: the D1 weights, multimodal projector, local inference runtime, and ASR models are excluded. Japanese and English goals go directly to D1; the experimental translation bridge is not part of the default path. The pinned D1 Omni 2B weights use LFM Open License v1.0, which permits redistribution subject to its license/notice terms and limits commercial use for legal entities at or above USD 10 million annual revenue. This conditional model license is not a general project license; the package-wide dependency and notice review is still incomplete. The current build still uses unsupported MSVC 14.43; do not promote it to release.

**2026-11-28 current source build attempt:** `scripts/build_windows.ps1` was run with a clean external output directory and stopped at its configured toolchain check: installed MSVC `14.43.34808`, required `14.44` or newer. No candidate was produced. Visual Studio Installer offered 17.14.45, but its elevated update did not complete; the installer window may still be open. No elevation was bypassed. The prior review candidates documented below predate the current voice pipeline and cannot be represented as builds of this source.

## Build

From a clean checkout in PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock-win.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-build-win.txt
.\scripts\build_windows.ps1
```

The script pins Nuitka 4.4 and asks Nuitka to fetch its external dependency-analysis helper into the local user cache when needed. By default it builds a standalone folder at `Lightbrowse.dist\`. Set `$env:LIGHTBROWSE_BUILD_OUTPUT` to an absolute output directory when the workspace drive lacks room for compiler intermediates and the package; the same `.dist` folder is produced there. It does not copy model assets or user data into that folder. Do not distribute this folder until the dependency and model license inventory, notices, microphone permissions, clean-machine install, offline/no-upload behavior, and all acceptance gates in `docs/specification.md` have been reviewed.

## Provisioning an external local model store

The standalone build defaults the model store to `%LOCALAPPDATA%\Lightbrowse\models`, outside `Lightbrowse.dist`, and can be overridden with `LIGHTBROWSE_MODELS_DIR`. It contains `d1-omni-2b/` and ASR assets under `asr/`; the local llama.cpp runtime is installed separately. The app's **Install local AI models** control presents D1's license conditions before any download, then asks whether to install CPU or optional Vulkan GPU inference. CPU is the default. Vulkan installs the CPU fallback too. At runtime, auto selection prefers Vulkan when a device is detected and falls back to CPU if Vulkan fails to start. The Vulkan build is a pre-release and remains optional. Setup runs the hash/revision-pinned tools from the `setup/` directory bundled beside `main.exe`. The latest staged build was launched with an already provisioned model store; the first-run install control and clean-account setup have not been verified. From a source checkout, you can also provision manually:

```powershell
$env:LIGHTBROWSE_MODELS_DIR = 'D:\LightbrowseModels'
.\.venv\Scripts\python.exe scripts\setup_windows_models.py --model-dir $env:LIGHTBROWSE_MODELS_DIR
# Optional preview GPU runtime (also installs the CPU fallback):
.\.venv\Scripts\python.exe scripts\setup_windows_models.py --model-dir $env:LIGHTBROWSE_MODELS_DIR --backend vulkan
```

The runtime installer verifies the archive SHA-256 before installing into a new directory and preserves existing installations. CPU uses ggml-org llama.cpp build b12651 (SHA-256 `b2d794fa7587aba29f654d717ff9b73e31caeabf50a7766692903008bbe0855d`). Optional Vulkan uses b12774 (SHA-256 `d29a16265d26ef7598209caaf1a544cbfa6abe2858c24b0ce4ae6bff87a76f22`), which upstream labels a pre-release. The current hardware smoke used the Windows x64 Vulkan artifact on an RTX 4060 and the application manager started it successfully on a separate local port. This does not establish support for other GPU vendors or clean-machine driver configurations. Runtime and model assets are excluded from the standalone folder and must not be redistributed until their licenses and notices are cleared. See the [ggml-org b12774 release](https://github.com/ggml-org/llama.cpp/releases/tag/b12774).

The combined setup now prints the D1 Omni LFM Open License v1.0 conditions and requires the user to type `ACCEPT` before it starts any download. Declining returns without running a downloader. For a non-interactive setup, `--accept-d1-license` must be supplied explicitly after reviewing the linked license. This is a consent check for the model terms; it does not itself satisfy release licensing or notice requirements.

## Smoke check

Run `Lightbrowse.dist\main.exe --no-microphone` from PowerShell for a UI-only smoke test. Earlier staged builds displayed `D1 and translation are ready`; the current source status label is `D1 model ready`. The source app's in-memory test path also passed four synthetic SAPI-to-USB-microphone checks through the production bilingual ASR router, hands-free listener, local D1, and isolated form fixture: one positive and one unrelated-speech negative in Japanese and English. These cases are synthetic development smokes, not human-speech or held-out performance evidence. A clean Windows account with separately provisioned models remains unverified.

The Windows CI review build runs the packaged executable with `--packaged-smoke-test`. This mode opens the actual application window, uses a self-contained local HTML page, and checks that the bundled Qt WebEngine renders it and executes JavaScript. It does not start the microphone, model server, or network requests. It is a packaging/startup smoke test, not a clean-user installation test and not a substitute for the release gates in `docs/specification.md`.

The Nuitka configuration explicitly includes `faster_whisper`, `sherpa_onnx`, `sherpa_onnx_core`, model/package data, `filelock`, and Hugging Face Hub code/data. The earlier PyAV inclusion applied to pre-PCM development builds. The generated standalone folder includes native Qt, Chromium, CTranslate2, sherpa-onnx, audio, and Python dependencies, so its file-level license notices and transitive dependency inventory must be generated and reviewed before distribution. The PySide deployment tool's `dumpbin` advisory is recorded as a build-environment limitation; do not infer that every Qt plugin is present solely from a successful compiler exit.

### Native components observed in the November 26 Windows build

This list comes from the generated distribution, with Python wheel versions taken from the Windows lock file. Review the upstream notices and corresponding source obligations for each shipped binary before assembling the public package.

| Observed binaries | Component or source package |
| --- | --- |
| `qt6webenginecore.dll`, `qt6webenginewidgets.dll`, `QtWebEngineProcess.exe` | Qt WebEngine / Chromium, PySide6 WebEngine 6.12.0.140 |
| `av.libs/avcodec-*.dll`, `av.libs/avformat-*.dll` | FFmpeg libraries bundled with PyAV 18.1.1. Review the Windows wheel build configuration, bundled codec libraries, and corresponding source. |
| `_sounddevice_data/portaudio-binaries/libportaudio64bit*.dll` | PortAudio binaries bundled with sounddevice 0.5.6, including the ASIO variant |
| `numpy.libs/libscipy_openblas64_*.dll` | OpenBLAS bundled with NumPy 2.4.6 |
| `ctranslate2.dll`, `ctranslate2/_ext.pyd` | CTranslate2 4.9.1 |
| `python311.dll`, `libcrypto-3.dll`, `libssl-3.dll`, `vcruntime140*.dll` | CPython, OpenSSL, and Microsoft runtime binaries. Identify exact binary versions and origins when preparing notices. |

### Visual C++ runtime provenance

The three packaged msvcp140 DLLs (msvcp140.dll, msvcp140_1.dll, msvcp140_2.dll) match the Visual Studio 2022 Community x64 Microsoft.VC143.CRT files under VC/Redist/MSVC/14.42.34433 by SHA-256. Microsoft lists unmodified files under VC/Redist as distributable subject to the applicable Visual Studio license terms and listed exclusions. The build's versions and hashes are in the local notice-review records.

Microsoft's lifecycle FAQ lists July 14, 2026 as the support end date for the 14.42 release line. Before public distribution, build with a supported runtime and repeat the package inventory and clean-machine launch.

- [Visual Studio 2022 redistribution list](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution#visual-c-runtime-files)
- [Microsoft C++ runtime support lifecycle](https://learn.microsoft.com/en-us/lifecycle/faq/visual-c-faq)

### Qt WebEngine and PyAV provenance

The pinned PySide6-WebEngine 6.12.0.140 build reports Qt 6.12.0, WebEngine 6.140.0, Chromium 140.0.7339.225, and Chromium security patch version 152.0.7977.83 through its runtime APIs. The official wheel listing identifies open-source licensing options. The Qt licensing documentation also identifies Chromium's separate third-party obligations. The published correspondence discussion does not establish the exact native source, build options, and complete notice files for this Windows wheel. Verify those materials against the binary before redistributing it, or rebuild and validate a package from a traceable set of sources.

- [Official PySide6-WebEngine wheel listing](https://pypi.org/project/PySide6-WebEngine/6.12.0.140/)
- [Qt WebEngine licensing](https://doc.qt.io/qtforpython-6/overviews/qtwebengine-licensing.html)
- [Qt for Python release notes](https://www.qt.io/blog/qt-for-python-release-6.12-is-here)
- [Open Qt Forum correspondence request](https://forum.qt.io/topic/165231/corresponding-source-code-and-third-party-notices-for-pyside6-webengine-pdf-6-12-0-140-windows-wheels/4)

The local notice-review directory now contains the PyAV 18.1.1 wheel license and author files. Its runtime reports libavcodec 62.28.103 and libavformat 62.12.103. The FFmpeg source revision, build options and accompanying notices remain to be matched to the bundled DLLs.

The PyAV v18.1.1 dependency manifest names the upstream pyav-ffmpeg 8.1.3-1 release, and the installed binding reports FFmpeg 8.1.3. Calling avcodec_configuration and avcodec_license directly on the packaged DLL returned x264 and x265 enabled, no enable-gpl flag, and LGPL version 3 or later. FFmpeg's upstream documentation describes standard x264 and x265 integration as requiring GPL-compatible licensing. The DLL's string alone cannot resolve the terms of its dependency builds or vendor patches. Before redistribution, match the seven packaged DLLs to the vendor release, inspect the pinned dependency sources and patches, and include the corresponding license materials.

- [PyAV v18.1.1 FFmpeg dependency manifest](https://github.com/PyAV-Org/PyAV/blob/v18.1.1/scripts/ffmpeg-latest.json)
- [PyAV FFmpeg 8.1.3-1 release](https://github.com/PyAV-Org/pyav-ffmpeg/releases/tag/8.1.3-1)
- [FFmpeg codec integration and licensing documentation](https://ffmpeg.org/general.html#External-libraries)

The 8.1.3-1 vendor recipe pins FFmpeg 8.1.3, x264 commit b35605ace3ddf7c1a5d67a2eb553f034aef41d55, and x265 4.3. Its configure patch moves both libraries from FFmpeg's GPL-dependent list to the version-3 list. This explains the observed configuration and LGPL version string. Both renamed codec DLLs are present in the recovery build. The configure patch establishes build provenance but does not establish distribution rights. Resolve the applicable terms for the codec builds or use an ASR dependency build that excludes these encoders and re-run the audio and packaged startup checks.

- [Pinned vendor source archives and hashes](https://github.com/PyAV-Org/pyav-ffmpeg/blob/8.1.3-1/scripts/pkg.py)
- [Vendor FFmpeg configure patch](https://github.com/PyAV-Org/pyav-ffmpeg/blob/8.1.3-1/patches/ffmpeg.patch)
- [VideoLAN x264 licensing](https://www.videolan.org/developers/x264.html)

The live ASR adapter passes an in-memory float32 PCM array to faster-whisper. An offline test decoded the existing Japanese WAV fixture with Python's wave module, disabled faster-whisper's PyAV decoding path with a fail-on-call mock, and recognized the intended Downloads term using the locally cached base model. The mock received zero calls. This supports excluding the video encoders from an ASR dependency build. Stock faster-whisper 1.2.1 imports PyAV during initialization, so simply omitting the PyAV binaries would break the current package. The standalone build has not yet been changed.

The PyPI Windows x64 CPython 3.11 wheel for PyAV 16.1.0 also contains both x264 and x265 DLLs. Its inspected SHA-256 is 273a3e32de64819e4a1cd96341824299fe06f70c46f2288b5dc4173944f0fd62. The download was for archive inspection only. No dependency pin or installed package was changed.

- [PyAV 16.1.0 release files](https://pypi.org/project/av/16.1.0/#files)

A temporary copy of faster-whisper 1.2.1 with its eager PyAV import removed recognized the Downloads term from the same offline PCM fixture while an import finder rejected all PyAV imports. The installed environment and packaging pins were preserved. The experiment did not exercise encoded-file decoding. A maintained package variant would need to keep lazy PyAV imports for that optional path, update dependency metadata, and verify the packaged application separately.

The Windows build script now stages the pinned faster-whisper 1.2.1 source with lazy file-decoder imports, excludes the PyAV package from Nuitka, and checks the standalone file tree for PyAV and FFmpeg DLLs. This change applies to the ASR dependency only. The Chromium media code is part of Qt WebEngine and retains its own notice and corresponding-source requirements. The normal development environment still supports the PyAV-based file evaluation tools. The staged source is beside the build under .models, and the original faster-whisper wheel license is in the local notice-review directory.

### History build candidate

The Windows history candidate contains 504 files totaling 715,206,845 bytes. The development build directory `D:/CodexData/Lightbrowse/build-20261126-pcm-history/` contains `package-inventory.json` with relative paths, sizes and SHA-256 hashes. The distribution contains the Qt WebEngine process and core DLL. The inventory found no PyAV package or standalone FFmpeg, x264 or x265 binaries. This inventory verifies package contents. Clean-account startup, model provisioning and a successful spoken browser task remain open for this candidate.

The packaged `Qt6WebEngineCore.dll` matches the installed PySide6-WebEngine 6.12.0.140 wheel DLL byte for byte (SHA-256 `54488cfc8fea4057377302cec5a1fb1100fb4bc4231cd7e60f43e4fcff28e89e`). The wheel's installed RECORD lists only `LicenseRef-Qt-Commercial.txt` among files named license, notice or copyright. The standalone tree contains no files with those names. Qt's documentation describes both open-source licensing options and Chromium attributions. This establishes which wheel needs to be traced and which notice materials are missing from the standalone build. Obtain the exact wheel's corresponding source and applicable notices, or build from traceable sources, before packaging the public release.

- [Qt WebEngine licensing](https://doc.qt.io/qtforpython-6/overviews/qtwebengine-licensing.html)
- [Qt 6.12 third-party license index](https://doc.qt.io/qt-6/licenses-used-in-qt.html)

The upstream 6.140.0 final source is identifiable, but its Chromium version evidence conflicts with the installed wheel. The Windows x64 wheel was uploaded on 2026-10-08, before the standalone final release announcement on 2026-11-13. The final tag resolves to commit `e081473af432e2b09d17caa3ca3bffd45992a0bd` and declares Chromium 140.0.7339.264 with security patches through 157.0.8103.50. The wheel reports 140.0.7339.225 with patches through 152.0.7977.83. The beta2 and RC tags share the wheel's patch level but declare baseline 140.0.7339.264. None of these tags is established as corresponding source for the candidate DLL. The official final tarball's published SHA-256 is `82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3`; this identifies a candidate input for a source rebuild.

- [PySide6-WebEngine 6.12.0.140 wheel listing](https://pypi.org/project/PySide6-WebEngine/6.12.0.140/#files)
- [Qt WebEngine 6.140.0 release announcement](https://lists.qt-project.org/pipermail/announce/2026-November/000691.html)
- [Qt WebEngine Chromium version at the final tag](https://code.qt.io/cgit/qt/qtwebengine.git/plain/CHROMIUM_VERSION?h=v6.140.0)
- [Qt WebEngine final source archive checksum](https://download.qt.io/official_releases/qtwebengine/6.140/6.140.0/src/qtwebengine-everywhere-src-6.140.0.tar.xz.sha256)

Qt's installer repository also has a standalone Windows x64 MSVC 2022 build of WebEngine 6.140.0 against Qt 6.12.0. The installer metadata identifies build `6.12.0-0-202611110526` and the Qt WebEngine archive separately from the WebView plug-in and debug symbols. This provides a vendor binary candidate for a compatibility and provenance comparison with the older wheel. Check its DLL, resources, and notices together before any substitution in the application package.

- [Qt installer Windows x64 package metadata](https://download.qt.io/online/qtsdkrepository/windows_x86/extensions/qtwebengine/6120/61400/msvc2022_64/Updates.xml)

The downloaded Windows x64 SDK archive matched the installer repository's SHA-1 checksum. The local archive SHA-256 is `42cb94baf8f9d29a9e8f5710baab6ee036dc32d23053953257aac8fd9a22f39f`. Its WebEngine Core DLL SHA-256 is `def684cc67d09354153593ea92cb7157440d5b735ba5c2546e88695983c815f6`, distinct from the wheel DLL. The archive contains Qt and Chromium SBOMs. The Windows SBOM names the final source commit `e081473af432e2b09d17caa3ca3bffd45992a0bd`, but its WebEngine Core file SHA-1 (`0ddc91df0120b4c958ba928e46f629376692c93f`) differs from the extracted file (`584612f711d04c3db580a704dc1f54c35e28d1af`). The reason for the discrepancy is unverified. Keep the archive and SBOM as vendor provenance evidence and avoid using the SBOM as proof of file-level identity. No SDK files have been substituted into the application.

Windows validated the SDK Core DLL's Authenticode signature from The Qt Company Oy. MSVC dumpbin verified that the SDK's Core and Widgets DLLs export all 544 and 48 C++ symbols, respectively, imported by the matching PySide6 extensions in the current Lightbrowse candidate. This checks named symbol availability for those two direct dependencies. Runtime compatibility, transitive dependencies, paired process/resources and the SBOM checksum discrepancy remain open.

An isolated source-process smoke used a copy of PySide6 and Shiboken, with the SDK's Core and Widgets DLLs, helper process, resources, and Chromium locales. It confirmed at runtime that Chromium was 140.0.7339.264 with patches through 157.0.8103.50. The offscreen Qt view loaded local HTML and returned the expected heading text via JavaScript. The normal virtual environment and packaged distribution were left intact. This verifies basic local rendering and JavaScript with the SDK combination.

The full suite with that SDK combination ran 159 tests in 142.027 seconds and reported 1 failure and 19 errors. The failures included page JavaScript response timeouts across browser integration tests and an empty title in the ephemeral storage fixture. The iframe test passed alone offscreen, while the full offscreen suite produced repeated errors and hit a 45-second watchdog. This mixed SDK and wheel build remains experimental and has not been adopted as the package runtime.

Moving the SDK helper executable alongside the SDK DLLs in the isolated PySide6 directory and pointing `QTWEBENGINEPROCESS_PATH` at that local copy resolved the integration failures in the next run. The full suite passed 159/159 in 20.513 s. With that same configuration, the public MDN scroll diagnostic used D1 to select one scroll-to-top action from a starting offset of 20,066 px. The independent verifier observed 0 px after 17.215 s. This used a text request on the development host. The verified configuration is a candidate for packaging and still needs a standalone launch and voice-task check.

A separate standalone development candidate is staged under `D:/CodexData/Lightbrowse/build-20261126-pcm-history-qt-sdk/Lightbrowse.dist/`. Its Core DLL, Widgets DLL, and helper executable are colocated, with the corresponding Chromium resources and locales from the same Qt SDK archive. SHA-256 comparison against the SDK verified 13 binaries/resources and 53 locale files. Comparison with the original 504-file candidate found 62 content changes confined to those replacements. The staged inventory is `package-inventory.json` beside the distribution. This uses the existing application executable. Standalone startup and voice execution have yet to be verified for this candidate.

Three unmodified vendor SPDX documents are staged beside the SDK candidate under `notice-materials/qtwebengine/`. The Chromium document contains 144 package entries and 135 extracted license entries. Its SHA-1 matches the external document reference in Qt's primary build SBOM. These documents support the notices review. Source archive verification and the completeness check for the final package's license texts remain outstanding.

Under `notice-materials/python-wheels/`, 23 original notice files were copied from the pinned Windows installations of NumPy (17 files), faster-whisper, filelock, Hugging Face Hub, sounddevice, webrtcvad-wheels, and cffi. Each copy was checked against the installed file by SHA-256, and paths relative to each wheel's metadata directory were preserved. CTranslate2, SentencePiece and Tokenizers did not have separate notice files in the inspected wheel metadata directories. Obtain the corresponding upstream texts and check bundled native components, including PortAudio. This staging directory is a review input outside the standalone application tree.

The upstream project LICENSE files for the three missing wheel notices are now staged under `notice-materials/upstream/`. The files were retrieved from the commits resolved by the pinned release tags. This covers the top-level project licenses. Third-party native or Rust dependencies in the wheels still need review.

| Project | Release commit | Staged license SHA-256 |
| --- | --- | --- |
| [CTranslate2 4.9.1](https://github.com/OpenNMT/CTranslate2/blob/88e735ac42a2a97c7c10daec4e7ce9db49edf562/LICENSE) | `88e735ac42a2a97c7c10daec4e7ce9db49edf562` | `54aa79d9fe3c09e67a16dcd95b9e88676405a6ec174efda31036983cf7672ecb` |
| [SentencePiece 0.2.3](https://github.com/google/sentencepiece/blob/eafd99cf3b8bfa5101c2c5f42aab2cc39947938d/LICENSE) | `eafd99cf3b8bfa5101c2c5f42aab2cc39947938d` | `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30` |
| [Tokenizers 0.23.3](https://github.com/huggingface/tokenizers/blob/301277072263fb3830eb66eec7e47adadf76f1dc/LICENSE) | `301277072263fb3830eb66eec7e47adadf76f1dc` | `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4` |

Both packaged Windows x64 PortAudio DLLs match the files in the sounddevice 0.5.6 release's PortAudio-binaries submodule at `bf2681cd2c6c88c2ad83341049b2420d805d5353`. The build recipe uses PortAudio v19.7.0 and downloads the Steinberg SDK only for the ASIO variant. The PortAudio LICENSE.txt is staged under `notice-materials/upstream/portaudio-19.7.0/`. The development environment loaded the standard DLL by default. The ASIO variant also remains in the candidate and has its own third-party terms to resolve before distributing that variant.

- [PortAudio binaries build recipe](https://github.com/spatialaudio/portaudio-binaries/blob/bf2681cd2c6c88c2ad83341049b2420d805d5353/.github/workflows/build-libs.yml)
- [PortAudio v19.7.0 license](https://github.com/PortAudio/portaudio/blob/v19.7.0/LICENSE.txt)

The Windows build configuration now excludes the optional ASIO variant and checks that the standard PortAudio DLL is present. This applies to newly built standalone packages. Leave the third-party `SD_ENABLE_ASIO` opt-in unset when starting the standalone app. The previous Qt SDK overlay candidate predates this build change.

The standard-PortAudio build completed successfully. To reproduce the Qt SDK overlay, use PowerShell 7 to run `scripts/stage_windows_webengine_sdk.ps1` with `-Distribution` pointing to the original Lightbrowse.dist directory, `-SdkArchive` pointing to the checked Qt installer archive, and `-Destination` pointing to a new directory. The script pins the archive hash, checks locale names, verifies each replacement and generates a SHA-256 inventory. Its output matched the previous manual overlay inventory byte for byte. A second run produced `D:/CodexData/Lightbrowse/build-20261126-pcm-standard-portaudio-qt-sdk/Lightbrowse.dist/` with the official WebEngine files and exactly one standard PortAudio DLL. Packaged launch and microphone use remain to be verified.

The Qt WebEngine SDK notice staging now includes the four GPL/LGPL text files from the exact commit named in the SDK's build SBOM. The unchanged files are under `notice-materials/qtwebengine/source-license-texts/`. Confirm the applicable notices for the complete package separately, including Qt modules from other wheels.

- [Qt WebEngine license files at the SDK source commit](https://code.qt.io/cgit/qt/qtwebengine.git/tree/LICENSES?h=e081473af432e2b09d17caa3ca3bffd45992a0bd)

The official Qt WebEngine 6.140.0 source archive has now been downloaded and verified against its published SHA-256. Its Chromium version file agrees with the official SDK runtime (140.0.7339.264, patches through 157.0.8103.50). The latest SDK candidate's separate `notice-materials/` review directory contains the archive's 12 top-level license texts and Chromium LICENSE. The four previously fetched GPL/LGPL texts match the archive copies byte for byte. Previously staged wheel and upstream notices were also copied into that review directory and independently hash-checked. The source archive is retained under `D:/CodexData/Lightbrowse/qt-official-sdk-review/`. The SDK SBOM's file-hash discrepancy and the package-wide notices review remain open.

The YouTube-search SDK candidate's `qt-native-origin.csv` records the version and SHA-256 of all 20 top-level Qt DLLs. Eighteen matched their installed wheel files: 14 PySide6 Essentials, three Addons, and one Qt PDF wheel. The remaining two are the checked official WebEngine SDK replacements. Static imports show that the packaged Qt PDF DLL is used by the `qpdf.dll` image-format plugin. Its provenance and notices must be reviewed separately from the two WebEngine DLLs.

The public-form Windows candidate built successfully and was staged with the official WebEngine SDK at `D:/CodexData/Lightbrowse/build-20261126-public-form-qt-sdk/`. The staging script verified all 66 SDK inputs and created the package inventory. The review directory carries 48 previously staged notice files, compared byte for byte against their earlier copies. The latest source then passed 171 tests against the same SDK engine setup. That suite includes the D1 startup/shutdown race fix, which was added after the public-form build started. Packaged startup and a clean-account voice task remain open.

The voice-session candidate subsequently built and staged at `D:/CodexData/Lightbrowse/build-20261126-voice-session-qt-sdk/`. The inventory lists 503 files, including the 66 checked Qt SDK files and the standard PortAudio variant. Its separate review directory contains the existing notice materials. This candidate incorporates the pause-session invalidation and D1 process shutdown fixes. A fresh standalone startup, real microphone task and final notice review are still open.

The later voice-volume SDK candidate's entire 503-file tree was independently rechecked against its length and SHA-256 inventory at `D:/CodexData/Lightbrowse/build-20261126-voice-volume-qt-sdk/`. The current source suite also passed 179/179 with the official Qt SDK in the isolated Python environment, including the editor-routing regression. The editor-routing standalone build has been started separately; the 503-file inventory applies to the earlier voice-volume candidate.

The editor-routing candidate was staged at D:/CodexData/Lightbrowse/build-20261126-editor-routing-qt-sdk/. Staging verified 66 Qt SDK inputs and generated the inventory for its 503-file payload. The standard PortAudio variant is the only PortAudio DLL. All 48 carried-forward notice files were independently hash-compared. Clean-account packaged startup, microphone operation, and final notice review remain open.

The editor-routing candidate's python311.dll (3.11.9), libcrypto-3.dll (3.0.13), and libssl-3.dll (3.0.13) match the corresponding installed CPython binaries by SHA-256. The CPython installer license and the three package hashes are staged under notice-materials/cpython-3.11.9/. This establishes local binary provenance. The complete distribution notice review and security support review remain open.

Runtime refresh is required before publication of the editor-routing candidate. It bundles Python 3.11.9 and OpenSSL 3.0.13. Python 3.11.9 was the final 3.11 Windows installer and later security updates are source releases. Python 3.13.16 Windows binaries moved to OpenSSL 3.5 LTS. Test the pinned dependencies and current Nuitka build on a patched Windows Python 3.13 runtime, then recheck the package inventory, notices, and smoke tests. The local 3.13.14 installation is useful for compatibility testing and still reports OpenSSL 3.0.21.

- [CPython security release and OpenSSL update](https://blog.python.org/2026/10/python-31022-31117/)
- [OpenSSL 3.0 release notes](https://mirror.openssl-library.org/news/openssl-3.0-notes/index.html)

In a separate Windows x64 virtual environment using CPython 3.13.14, the existing dependency lock and Nuitka 4.1.1 installed successfully, pip check found no broken requirements, and the full source suite passed 179 tests in 19.752 s with the official Qt WebEngine SDK overlay. This establishes source compatibility on 3.13.14. The build script still targets 3.11; the final patched 3.13 interpreter and standalone package have not been verified.

Python 3.13.18 includes further security fixes and has no official Windows installer. Python 3.14.10 has an official Windows x64 installer and is the next compatibility target. A Windows x64 CPython 3.14 wheel-only resolver dry run succeeded for all third-party pins in requirements-lock-win.txt. The project editable install was omitted from that probe because pyproject.toml currently caps Python below 3.14. The 3.14.10 installer was downloaded to D:/CodexData/Lightbrowse/python-3.14.10-amd64.exe and matched the published SHA-256 and valid Python Software Foundation Authenticode signature. The execution policy rejected the installer launch. Python 3.14 runtime compatibility and packaging remain unverified.

- [Python 3.13.18 release](https://www.python.org/downloads/release/python-31318/)
- [Python 3.14.10 release](https://www.python.org/downloads/release/python-31410/)

For an isolated build compatibility run, create a virtual environment outside the checkout, install both Windows requirements files into it, set LIGHTBROWSE_BUILD_OUTPUT to a new directory, and invoke scripts/build_windows.ps1 with -VirtualEnvironment set to that environment's root. The script accepts Python 3.11 and 3.13. The default still resolves .venv under the checkout. A Python 3.13.14 build is a compatibility check and does not satisfy the runtime refresh requirement.

The Python 3.13.14 Microsoft Store compatibility build reached native linking, then failed when the linker attempted to open the protected WindowsApps Python libs directory (AccessDenied on the directory, followed by missing python313). No standalone executable was produced. Use a standard Python installation accessible to the compiler for the next build; the 179 passing source tests do not cover this link step.

The build script now detects Microsoft Store Python using the selected interpreter's base prefix and stops before invoking Nuitka. The failure was verified with the existing Store-backed virtual environment. The standard local Python 3.11 environment passed the same runtime detection.

Project metadata and the standalone build script now admit CPython 3.14 for compatibility testing. The metadata range and PowerShell syntax were checked locally. This does not establish runtime or standalone compatibility on 3.14.10 until the verified installer is run and the suite and build succeed.

The editor-routing notice review now includes 12 license/notice files from the installed wheel RECORD entries for hf-xet, protobuf, ONNX Runtime, Pillow, PyYAML, PySide6 variants, and shiboken6. Each staged file was checked against its recorded SHA-256. ONNX Runtime includes both LICENSE and ThirdPartyNotices.txt. The Qt wheel license entries collected here are commercial reference files and do not establish the open-source notice or corresponding-source obligations. The files are staged under notice-materials/wheel-record-review/ for review and are not part of the runnable payload.

A native wheel cross-check for the editor-routing payload matched nine binaries byte for byte to wheel RECORD SHA-256 values: one hf-xet, one protobuf, three ONNX Runtime, and five shiboken6 files (including four Microsoft C++ runtime copies under shiboken6). The path/hash table is staged as notice-materials/native-wheel-record-crosscheck.csv. Pillow and PyYAML had no native payload files at identical wheel paths in this check. This report is scoped to these path matches and does not attribute the compiled Python code or replace the package-wide review.

A second check matched all six renamed Pillow and PyYAML extension files by digest regardless of filename, including the Pillow AVIF and WebP extensions. Their wheel RECORD paths and payload hashes are in notice-materials/renamed-wheel-binaries.txt. Codec and other native third-party notices still need to be checked against the contents of those wheels.

The existing candidate's Pillow wheel reports AVIF, WebP, JPEG, JPEG 2000, and TIFF support. Lightbrowse renders pages and captures image observations through Qt without importing Pillow. The next standalone build excludes PIL and rejects Pillow package paths in its output. The source suite passed all 181 tests in 20.951 s with PIL imports blocked and the official Qt WebEngine SDK active. A rebuilt standalone artifact is required to verify the exclusion and runtime behavior.

A source desktop check with PIL imports blocked also passed on the actual file-backed voice path: audio held for review, corrected command stayed pending, D1 chose one action after explicit submission, the intended field verified, and the other prefilled field remained unchanged. This exercises image/DOM observation and D1 through the app. The new standalone build uses the existing Python 3.11 environment for compatibility only and is staged separately under D:/CodexData/Lightbrowse/build-20261126-no-pillow/.

The no-Pillow compatibility build completed and was staged with 66 verified Qt WebEngine SDK files at D:/CodexData/Lightbrowse/build-20261126-no-pillow-qt-sdk/. All 498 final files matched the package inventory by size and SHA-256, with no PIL or PyAV package paths. This is a Python 3.11 development artifact; packaged launch and microphone operation are unverified and the release runtime still needs to be updated.

Comparing the no-Pillow SDK candidate against the editor-routing candidate showed that the five PIL extensions were the only removed paths. All shared files except main.exe remained byte-identical. The new candidate's separate review directory contains 61 carried-forward notice and provenance files checked by SHA-256. The Pillow notice and prior aggregate native cross-check reports were omitted from the copied review set. These materials still require final release review.

### Current-source standalone smoke candidate (2026-11-26)

Built the current checkout with `scripts/build_windows.ps1` to `D:/CodexData/Lightbrowse/build-20261126-release-candidate-current/Lightbrowse.dist/`. Nuitka completed successfully despite a warning that the Visual Studio Windows SDK was unavailable to it. The distribution contains 498 files totaling 696,624,317 bytes; `main.exe` SHA-256 is `E675823AFE00C45FB8AF550B9739FDD4F7D6DFAB650D15659FA0D4C6B801479F`. The inventory contained Qt WebEngine and standard PortAudio. It contained no PyAV/FFmpeg/x264/x265 or ASIO DLLs.

The executable was launched with `--no-microphone`, the existing ignored local model directory, and the local D1 endpoint. Accessibility inspection confirmed the native `Lightbrowse` window, Python.org page title and URL, and “D1 and translation are ready”. This verifies a current-source standalone startup and page-load smoke only. It does not verify a clean-machine install, packaged microphone/ASR path, bundled models, a no-network D1 setup, notices, or license compliance. Models/runtime are deliberately external, and this candidate is not a public release artifact. The inspection process was stopped after the smoke test.

### CPython 3.14.10 compatibility candidate (2026-11-26)

The pinned Windows runtime and build requirements installed into a clean CPython 3.14.10 environment; `pip check` found no broken requirements, and the source suite passed **214/214** on the default Windows Qt platform. Nuitka produced `D:/CodexData/Lightbrowse/build-20261126-py31410-current/Lightbrowse.dist/` (500 files; 692,190,293 bytes). The executable SHA-256 is `062B01687AE14F86DE3B28B458464AE452C3CFF55A3DD5A476388D17DE165CAB`.

This candidate is not promoted to a release build. Its executable launch was not verified because the execution policy rejected the attempted `Start-Process` launch. The build also reports Python 3.14 as experimental and the Windows SDK as unavailable. The runtime folder contains no license/notice files, and the executable is unsigned. See `docs/evaluation/current-status.md` for the complete inventory and test record. Do not use this compatibility result to claim clean-machine or distributable-package readiness.

### Official Qt WebEngine SDK staged candidate (2026-11-26)

The hash-checked official Qt WebEngine 6.140.0 Windows x64 SDK was staged over the Python 3.14.10 standalone folder with `scripts/stage_windows_webengine_sdk.ps1`. The result is at `D:/CodexData/Lightbrowse/build-20261126-py31410-qt-sdk-stage/Lightbrowse.dist/`; it contains 501 files and totals 692,935,853 bytes. Its inventory SHA-256 is `E942A29C0EA3E872C7045D6AFC2839E9180438DBD3A66761ADFA3CB4D3720D88`. The Qt WebEngine Core DLL SHA-256 is `DEF684CC67D09354153593EA92CB7157440D5B735BA5C2546E88695983C815F6`. The first-party Apache-2.0 `LICENSE` is included in the staged tree.

The SDK SPDX SBOM's Core DLL SHA-1 (`0ddc91df0120b4c958ba928e46f629376692c93f`) still differs from the extracted DLL's SHA-1 (`584612f711d04c3db580a704dc1f54c35e28d1af`). No third-party license/notice files have been assembled into this candidate. It has not been launched, signed, or tested on a clean machine. It is a provenance-improved development candidate only, not a public release package.

Future builds now copy the first-party root `LICENSE` into the generated standalone folder and fail if a conflicting license is already present. The build script verifies the copied file's SHA-256. This does not generate or replace the still-missing third-party notices.

The first build using that behavior completed on CPython 3.14.10. Its `main.exe` SHA-256 is `9F0FB15583715D219545A989E3FE41BF0D709C119397A34BA90D392FC60D5CF1`. The Qt-staged candidate is at `D:/CodexData/Lightbrowse/build-20261126-apache-current-qt-sdk-stage/Lightbrowse.dist/` and contains 501 files totaling 692,935,853 bytes; inventory SHA-256 `7539D2664196A8F405BB3A449B4B6538E4797983AA7135186812002E332C92AE`. An independent inventory check found no file mismatches. `main.exe` remains unsigned, the staged folder still has no third-party notices, and the UI was not launched. This is not a release artifact.

### Qt WebEngine license and SBOM materials in candidate (2026-11-26)

Updated `scripts/stage_windows_webengine_sdk.ps1` to require both the SHA-256-pinned Qt WebEngine 6.140.0 Windows SDK archive and its matching SHA-256-pinned source archive. The staging step copies the source's Qt/Chromium top-level license files and `LICENSES/`, and all seven SDK SPDX/CycloneDX SBOM documents into `Lightbrowse.dist/licenses/QtWebEngine/`. It compares every copied license/SBOM file path and hash to the verified archives before writing the package inventory. A README in that directory says these are review/attribution materials and do not themselves clear distribution. PowerShell parser validation passed. The reproduced output at `D:/CodexData/Lightbrowse/build-20261126-qt-notices-verified/Lightbrowse.dist/` contains 525 files / 697,588,252 bytes; its external `package-inventory.json` SHA-256 is `3CFD931D8B0C400FC778FBA6666A03AE0B72448A0029D37D19C22A043AF9B2DC`, with 0 mismatches in an independent walk. The Qt WebEngine Core Authenticode signature validates and names The Qt Company Oy.

This closes the prior “no Qt/Chromium license texts or SBOM in the runnable tree” gap, but does not establish that notices are complete or that LGPL corresponding-source/relink requirements are satisfied. The package lacks a source offer/relink bundle, notices for every other native dependency, model/runtime terms/assets, clean-machine verification, and the target package startup remains unverified. `main.exe` is unsigned. Do not distribute this candidate.

### In-app model provisioning candidate (2026-11-26)

Added a standalone app control for **Install local AI models**. It presents the D1 Omni LFM Open License conditions and full license link before any model/runtime download; acceptance runs the four pinned setup scripts from a sibling `setup/` folder. The app displays progress, stores assets by default under `%LOCALAPPDATA%\Lightbrowse\models`, then reinitializes D1 and microphone input. `LIGHTBROWSE_MODELS_DIR` remains an override. The Windows build script copies each setup tool and verifies SHA-256; tests cover source/bundled script discovery and ordered in-process execution. It also leaves model asset bytes outside the app bundle.

Latest candidate: `D:/CodexData/Lightbrowse/build-20261126-inapp-setup-release-candidate/Lightbrowse.dist/` (527 files / 702,102,340 bytes), external inventory JSON SHA-256 `96EC6646776826F183F6DAD6E3683065C948B6F8C8C320C2B9A710F612CF6E35`. Independent hash/size check: 0 mismatches; all four setup scripts match source by SHA-256; Qt WebEngine Core signature is valid. The full source test suite passes **222/222**. Nuitka reported that the Windows SDK is unavailable in the build environment. The app executable is unsigned. The exact package UI was not launched; package startup and its full voice path are not verified.

This improves first-run usability, but does not establish a complete public installer or release readiness. Remaining gates include the held-out spoken-command acceptance set, public browser task score, clean Windows startup, package-wide privacy/network audit, complete dependency notices/corresponding-source review, and code signing policy. Do not distribute this candidate yet.

### Current loading-state release candidate (2026-11-26)

After the D1 loading-state improvement and 227 passing source tests, a fresh Windows standalone build was staged with the verified Qt WebEngine 6.140.0 SDK and its matching source archive. The staged candidate is `D:/CodexData/Lightbrowse/build-20261126-loading-state-qt-stage/Lightbrowse.dist/`. The staging step includes the Qt/Chromium license materials and vendor SBOMs and generated `package-inventory.json`; independent validation found 527 files / 702,102,852 bytes, SHA-256 `67a5f9a431a07b437a9b3e6b4c2df95fa63b2d96ebd8d2f4f463eba1400ca01c`, and zero inventory mismatches. The executable is unsigned, the exact staged package has not been launched, and Qt license materials do not satisfy other dependencies' notices or source/relink obligations. This is a review candidate only, not a release package.

### Current-source search-recovery candidate (2026-11-26)

Built the current source with the project CPython 3.11 environment using `scripts/build_windows.ps1`, then staged the hash-pinned Qt WebEngine 6.140.0 SDK and matching source archive with `scripts/stage_windows_webengine_sdk.ps1`. Candidate: `D:/CodexData/Lightbrowse/build-20261126-live-search-recovery-final-qt-sdk/Lightbrowse.dist/`. The distribution contains 527 files totaling 702,209,348 bytes. External inventory JSON: `D:/CodexData/Lightbrowse/build-20261126-live-search-recovery-final-qt-sdk/package-inventory.json`; SHA-256 `8D736D0C8C05523754DF0C386FB54B482F4638DC3DFE17F4B2784FCB9750DAE4`. An independent file walk verified all 527 sizes and SHA-256 hashes with zero mismatches and no unlisted files. The staged Qt script verified 13 SDK binaries/resources, 53 locales, 12 Qt/Chromium license texts, and 7 SPDX/SBOM documents. `main.exe` SHA-256 is `4ED5CD0683914ADA458909BF388A3B11C6C61E0A79D8F41F684F0EC3F3B6C034` and is unsigned. Nuitka emitted the Windows SDK advisory. The exact candidate was not launched; no clean-machine test was run. The CPython 3.11 build runtime has not been refreshed to the required patched release.

This is a review candidate, not a distributable release. Besides unresolved runtime freshness, startup, microphone and clean-install validation, the package still needs complete notices and corresponding-source/relink review, privacy/network audit, and a signing decision. The successful inventory check does not close any of those gates.

### Current-source search-recovery candidate (2026-11-27)

Built the current source after the sparse-search recovery and model-guidance changes with the project CPython 3.11 environment, then staged the hash-pinned Qt WebEngine 6.140.0 SDK and matching source archive. Candidate: `D:/CodexData/Lightbrowse/build-20261127-current-source-qt-sdk/Lightbrowse.dist/`. The candidate contains 527 files / 702,388,036 bytes. External inventory JSON: `D:/CodexData/Lightbrowse/build-20261127-current-source-qt-sdk/package-inventory.json`; SHA-256 `EFA3F2E5BD03250A032A829C7DA77FECD2AAEC2437507822FBEF610E772870C6`. Independent full inventory validation found zero size/hash mismatches and no unlisted files. The Qt staging step verified 13 SDK binaries/resources, 53 locales, 12 license texts, and 7 SPDX/SBOM files. `main.exe` SHA-256 is `01398D2BC05547E85DD0D584CF378B1AE7726DD53C861906ECC600B3A879168A` (72,184,320 bytes), unsigned. The bundle contains the first-party license and four setup scripts but excludes all model weights and the llama.cpp runtime. Nuitka reports the Windows SDK is unavailable. The exact candidate has not been launched or tested on a clean machine. It remains a review build, not a release artifact; unresolved functional evaluation, microphone, licensing/notice, privacy/network, clean-install, and signing gates still apply.

### Current-source trusted-click candidate (2026-11-27)

After correcting DOM-target clicks to dispatch a Qt pointer event instead of JavaScript `element.click()`, rebuilt with `scripts/build_windows.ps1` and staged the hash-pinned Qt WebEngine 6.140.0 SDK and matching source archive. Candidate: `D:/CodexData/Lightbrowse/build-20261127-trusted-dom-click-qt-sdk/Lightbrowse.dist/`. It contains 527 files / 702,386,500 bytes; `package-inventory.json` SHA-256 is `42DC14B4628B637D8808DEE9A3AA649E8EF0450E1ED43936E168B9156EDD2E47`. An independent full file walk verified all sizes and SHA-256 hashes with zero mismatches, missing entries, or unlisted files. Qt WebEngine Core has a valid Authenticode signature from The Qt Company Oy; `main.exe` SHA-256 is `953083E5489A4B01C29FE3D5C9EA4EE1B47EE4F7AB76C7DAA59413B8FAFFD81E` and is unsigned. Nuitka warned that the Windows SDK is unavailable. The candidate has not been launched or tested on a clean machine. This is a review build, not a release artifact; all functional acceptance, live microphone, package-wide licensing/privacy, clean-install, and signing gates remain applicable.

### Cancellation-fix package UI smoke (2026-11-27)

The cancellation-control fix was rebuilt and the official Qt WebEngine 6.140.0 SDK and matching source materials were staged at `D:/CodexData/Lightbrowse/build-20261127-cancel-ui-fix-qt-sdk-stage/Lightbrowse.dist/`. The executable hash is `B486EB15F3F8A0139C328E9DF151E2F1A157ACB0CB17D83AFF8C58C97327E8C0`; it is unsigned. The tree has 527 files / 702,457,422 bytes and inventory hash `3126E27F418E10055DE35751AB04BC03CA2E18474632A144C02D027F1689D5C6`.

The exact staged app was launched through the Windows UI. Python.org rendered, and direct navigation to `/downloads/` reached title `Download Python | Python.org`. The app showed microphone unavailable and reported that the local Japanese-to-English translation model is missing from the staged app's `.models` directory. The packaged voice-to-D1 flow remains unverified and unavailable in this run. No model installation or microphone activation was started. The build still uses the previously identified EOL MSVC toolchain without Windows SDK and the executable is unsigned. This is review evidence only; do not distribute it.

### Current-source release review candidate (2026-11-27)

Rebuilt the current checkout using `scripts/build_windows.ps1` with `LIGHTBROWSE_BUILD_OUTPUT=build/release-candidate-20261127`, then staged the existing hash-pinned Qt WebEngine 6.140.0 SDK and matching source archive into the new external review directory `D:/CodexData/Lightbrowse/build-20261127-release-review-qt-sdk/`. The build completed, with a warning that the Windows SDK is unavailable. The staged folder has 527 files / 702,403,908 bytes; an independent hash walk verified all 527 entries with zero missing, unlisted, or mismatched files. Its inventory JSON SHA-256 is `E871B228790E677E06451307011B40626A9EBE231FC26CEEC462C673CACED99C`. `main.exe` SHA-256 is `042AD5568E78F65E3276AE01D046C97C5450F235F718D0A014E7CF7904AF273C` and it is unsigned. Qt WebEngine Core 6.140.0.0 has a valid Authenticode signature from The Qt Company Oy. The payload has the first-party Apache-2.0 license and 24 Qt/Chromium license/SBOM files; it excludes D1, ASR, and translation weights and the `llama-server` runtime. The top-level MSVC runtime files include `msvcp140*.dll` 14.42.34438.0 and `vcruntime140*.dll` 14.38.33126.1; Qt/Python dependency-local runtime DLLs use other versions and require separate provenance review. The build still uses the EOL Visual Studio 2022 17.13 / MSVC 14.43 environment. The package was inventoried but not launched or clean-installed; it is not cleared for distribution.

### CPython 3.14 bilingual pipeline review candidate (2026-11-27)

Built with the isolated CPython 3.14.10 environment and staged the hash-pinned Qt WebEngine 6.140.0 SDK and matching source archive. Candidate: `D:/CodexData/Lightbrowse/build-20261127-voice-pipeline-py314-qt-sdk-stage/Lightbrowse.dist/`. The staged app contains 529 files; independent inventory validation found zero missing, extra, or mismatched files. Inventory SHA-256: `83967C73E772C246677BF7561B70A744E5C9FF5551A02DF5B188F7B18B2AF721`. `main.exe` SHA-256: `A41F56ED1A990502FB222CE4B6FA4F0BF935BC60A78BF4B429168D7B33232A7B`. The stage verified 13 SDK binaries/resources, 53 locales, 12 license texts, and 7 SPDX/SBOM files. This exact candidate launched with local D1 and translation models ready; its microphone opened at 44.1 kHz but showed 0% RMS in the speaker replay check. A typed natural-language correction entered `cat videos` in Python.org's search box through the packaged D1 and independently verified completion. Separately, generated single-voice English and Japanese WAVs passed the source in-memory listener/ASR/D1/fixture loop 2/2; these were not physical microphone tests. The complete source suite passed 312/312 on CPython 3.11 and 3.14.10. Nuitka 4.1.1 reports Python 3.14 support is experimental and warned that the Windows SDK is not registered in Visual Studio; the observed MSVC 14.43 toolchain is not supported. The executable is unsigned. Do not promote this build: clean-install, human-microphone, held-out task/speech, privacy/network, complete notices/corresponding-source, supported toolchain, and signing gates remain open.

### Nuitka 4.4 CPython 3.14 review candidate (2026-11-27)

Rebuilt with Nuitka 4.4 and imported the installed Visual Studio developer environment (Windows SDK 10.0.22621.0, MSVC 14.43.34808). Candidate: `D:/CodexData/Lightbrowse/build-20261127-vsdevcmd-rebuild-qt-sdk-stage/Lightbrowse.dist/`. It contains 529 files; inventory SHA-256 `79CDFFD2B75B1373E96E865073D2B0604083413AF243A5A7000B5B71A71EF630`; `main.exe` SHA-256 `3EA31471D82C224C8C91EAB613AA0753DA23E276F75A7B7524F1F21E02194CAC` (unsigned). An independent walk found zero missing, extra, size, or hash mismatches. SDK staging verified 13 Qt SDK binaries/resources, 53 locales, 12 license texts, and 7 SPDX/SBOM documents. The SDK registration warning no longer appears. The exact candidate launched with local models ready and rendered Python.org; it was not clean-installed. MSVC 14.43 remains unsupported. No distribution clearance is implied; held-out functionality, live microphone accuracy, clean install, privacy/network, complete dependency notices/source offer, supported toolchain, and signing remain open.

On the same candidate, generated English and Japanese WAV prompts were replayed through the physical speaker into the active USB microphone. ASR misrecognized both and the app held them for correction rather than acting. After manual correction, the packaged D1 selected a `type_text` action for each language and the independent checker confirmed the entered value in Python.org's search field; the search was not submitted. The input meter displayed 0% RMS after recognition. No audio or transcript log was saved. This confirms only the synthetic, manually corrected path on this machine; it does not satisfy the human microphone or held-out speech gates.
