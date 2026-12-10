# Historical privacy and network evidence

This file preserves the dated probe records that were previously kept in [privacy-review.md](privacy-review.md). Use that page for the current summary and release decision. The archived status text and evidence retain their wording, source/package identities, and limitations; only the old page heading is marked as an archived record.

## 2026-12-09 latest manual package idle probe (run 48190570417)

Manual Windows run [48190570417](https://github.com/Unjuno/lightbrowse/actions/runs/48190570417) audited the package built from source commit `00f0b6b610fe651c1c7c17696cd81fdd2af24338`. `main.exe` SHA-256 is `d1b667effdd74ba486a2fc4d27f2ada82295db455b3c8110efb66faae6b66777`; the CI inventory SHA-256 is `9cf66e915145910554610167ea7fd228165448222efa136209f2ba8a4f8a77c5`. The 20-second `--no-microphone` probe exited normally with code 0 and found no sampled process-owned TCP sockets or UDP-local endpoints, no remaining child processes, and no files in monitored roots. The GitHub package artifact digest is recorded in the [Windows package history](windows-review-history.md); this ZIP was not independently downloaded and checked against its inventory.

This verifies only isolated idle startup and default-page behavior. It does not include microphone input, ASR/D1 inference, model provisioning, user page text, active browsing, brief network connections, UDP remote destinations, TLS contents, detached/reparented helpers, or storage outside monitored roots. The package remains unsigned and is not privacy-cleared.

## 2026-12-09 current-source bilingual synthetic voice audit

Ran `scripts/audit_source_voice_smoke.ps1` against source commit `c5d4556a688f8f35dc77021cc7e31dc6ef0f909f`, with a generated SAPI PCM WAV replayed through the production listener and routed ASR. D1 selected one navigation click for each request, and independent browser-state verification confirmed the local Downloads fixture destination. Both processes exited normally with no timeout, and `product_source_dirty` was false.

| Language | Generated voice | Result | Audio SHA-256 | Report SHA-256 |
| --- | --- | --- | --- | --- |
| Japanese | Microsoft Haruka Desktop | Verified local fixture destination; 43.0 s | `0545c5f1530ecd26f6c3d097d315378a980f9c7fb39d14add82b2ad053bd12aa` | `e7a36442b3123048a2290fe2f14e27991bfdc7491d0dd367295eee5c5fe75e03` |
| English | Microsoft Zira Desktop | Verified local fixture destination; 9.2 s | `f520724872d37a0fb53f20a2011917f17a565302a5cf37dd2c035f7d9c906bb0` | `35cdbe7ac40126e3ad71125364e171178c957d903054b076b1ad789238913384` |

Both runs recorded zero files before, during, and after in isolated roaming AppData, LocalAppData, and TEMP/TMP roots. The Japanese run sampled one process-tree TCP endpoint (`127.0.0.1:9932`), the pre-existing local D1 service; the English run sampled none. No UDP-local endpoint was sampled. WAVs and JSON reports are outside Git at `D:/CodexData/Temp/lightbrowse-source-voice-audit-20261209/`.

These are two synthetic prompts from one installed SAPI voice per language, replayed from files; they do not use a physical microphone, human speakers, public websites, or the packaged executable. They do not count toward held-out voice accuracy. Endpoint sampling was every 250 ms and only covered the smoke process tree; the separate D1 server, transient endpoints, UDP remote destinations, TLS/payload contents, unrelated processes, and storage outside the isolated roots were not observed. This is a narrow source-tree diagnostic, not general privacy clearance.

---

## Original dated review records

Status: preliminary source review plus limited exact-package idle and active-use probes; **not a release clearance**.

## Latest current-branch exact-package idle probe (run 48131335767)

Windows PR review run [48131335767](https://github.com/Unjuno/lightbrowse/actions/runs/48131335767) passed the source suite, process-tree regression, package build, and isolated 20-second `--no-microphone` probe. The exact package exited normally (code 0) without forced termination. The probe sampled no process-owned TCP connections or UDP-local endpoints, found no remaining child processes, and recorded no files before, during, or after in monitored roots. The report binds `main.exe` SHA-256 `ac46f5d8f5b123f23642e1364b92391098b4ab2e96a4445ee1341665369ec4fc` to package-inventory SHA-256 `243d4c485d12a231e6923452610244202a122cbcdf7461115140c239e884aa53`.

The process-tree fix uses creation timestamps to exclude earlier processes whose PID was reused. The result resolves the false `vctip.exe` child report from run [48127753903](https://github.com/Unjuno/lightbrowse/actions/runs/48127753903) for this new package. It remains a no-microphone idle-startup probe; active microphone/ASR/D1, model setup/download, page interaction, transient TCP or UDP remote endpoints, TLS contents, detached helpers, and storage outside monitored roots are not covered. The package is unsigned and has not been independently downloaded and inventory-compared. See [Windows review history](windows-review-history.md) for artifact identity and open release conditions.

## Previous exact-package idle probe attempt (run 48127753903)

Windows PR review run [48127753903](https://github.com/Unjuno/lightbrowse/actions/runs/48127753903) built the package and passed the source suite, but its 20-second `--no-microphone` probe failed the post-close child-process assertion on `vctip.exe`. Lightbrowse itself requested normal close, exited with code 0, and the probe sampled no TCP endpoints or monitored-root files. GitHub Actions later cleaned an orphan `vctip` process. A PID-reuse misattribution from the preceding build stage is suspected; the probe report was not uploaded, so its exact process-parent timestamps cannot be checked. The package inventory and review ZIP steps were skipped after the failed probe.

The process-tree matcher now compares process creation timestamps with the Lightbrowse root instance and includes a fixture for old orphan processes and root PID reuse. The fixture passes locally; this run's exact Windows probe has not yet validated the correction. See [Windows review history](windows-review-history.md) for the run and follow-up status.

## Previous successful current-branch exact-package idle probe (run 48117139767)

Windows PR review run [48117139767](https://github.com/Unjuno/lightbrowse/actions/runs/48117139767) built merge commit `8a1449b3c8bd8efe1298a0652ccb9821669a47be`, whose tree matches PR head `196f46eda9389b5dd82d944018ac46c57eb261b1`. The exact-package 20-second `--no-microphone` probe exited normally with code 0 and recorded no sampled process-owned TCP connections, UDP local endpoints, remaining child processes, or monitored-root files. Package artifact `16193108847` (589,254,305 bytes) has SHA-256 `bc18834cfe87d656ccdb7cd31f14b9c92695baeaad3bffd859bcec5b0a0d9e9c`; package inventory SHA-256: `4267c06386ec216e43cd2525bcf7b2ab2ba13c09d3167d3a5e9cfa4d28ccfd64`. The package executable is unsigned.

The probe excludes active microphone/ASR/D1 use, model setup/download, user page text, transient TCP connections, remote UDP endpoints, TLS contents, and storage outside monitored roots. It is bounded idle-startup evidence, not active-use privacy clearance. The full package artifact was independently checked against GitHub's published digest and all 594 inventory paths, sizes, and hashes; that verifies package bytes only.

## Previous current-branch exact-package idle probe (run 48089933050)

Windows review run [48089933050](https://github.com/Unjuno/lightbrowse/actions/runs/48089933050) built source commit `cba944a04250bfe625e200fad8a740ecbc2658e7`. The 594-file package inventory is 589,029,136 bytes; `main.exe` SHA-256 is `61595e6a6c4d6765cef1942213a1bd3ffe3c2bfc64bc39139fc385c378e1739b`. Its 20-second `--no-microphone` idle probe exited normally with code 0 and recorded no sampled process-owned TCP connections, UDP local endpoints, remaining child processes, or monitored-root files. Audit artifact digest: `6a0e3126aa1df8ccaddcba085617960f7fd65c5f3ea5b493204f29aa6bebdc16`; package inventory SHA-256: `67d9b3c51e0c18824783b6c15a7b66c389423ac2f6e18c96ea5d25a8126c68d9`.

On 2026-12-09, the full downloaded package artifact ZIP independently matched GitHub's published archive digest and all **594/594** package inventory entries by relative path, byte count, and SHA-256, with zero missing, extra, or mismatched files. Verification used [`verify_windows_package_artifact.py`](../../scripts/verify_windows_package_artifact.py) and did not extract or execute the package. This verifies delivered bytes only; it does not change the privacy scope below.

This probe excludes active microphone, model setup/download, D1 inference, user page text, transient TCP connections, remote UDP endpoints, TLS contents, and storage outside monitored roots. The full limitations are in the downloaded exact-run audit artifact; this is bounded idle-startup evidence only.

## Earlier current-branch exact-package idle probe (run 48075242485)

The current PR review workflow [48075242485](https://github.com/Unjuno/lightbrowse/actions/runs/48075242485) built workflow merge commit `f2eeed713927451a6ac0a2df1ded07e0d2bface3` from PR head `00028b36a9d4cb96e43dcc6e733d4d08e649dd04`. Its 594-file package inventory is 589,029,136 bytes; `main.exe` SHA-256 is `e9d899ef42964ae9103fbcd996185976fb289049d188b117b7bd17e67e5a89a0`. The workflow's 20-second `--no-microphone` idle probe exited normally with no sampled process-owned TCP connections, UDP local endpoints, remaining child processes, or files under monitored roots. Audit artifact digest: `e155140a0eb5910863b33713a71e55241b5494fd9eaa7ca94b1b0c7650acbd2d`; package inventory SHA-256: `5e87d035701a443b85eaa920afd14b4be0e72fbeb2793445c7c641428145f0df`.

The probe explicitly disabled microphone input and exercised only idle startup/default-page rendering. It does not cover active voice, ASR/D1 inference, setup/download, browsing, transient network connections, TLS contents, UDP remote destinations, or storage outside monitored roots. This remains idle-only evidence and does not establish privacy clearance. The older synthetic microphone-to-YouTube-search probe below applies to a different executable hash.

## Earlier completed exact-package idle probe (run 48059936461)

That earlier package, `main.exe` SHA-256 `f52d615c15da8a68b5a0a2e9a1b992a7fce48c031007bf00b70f7c52205f46d8`, was observed for 20 seconds with `--no-microphone`. It exited normally and the isolated probe sampled no process-owned TCP connections, UDP local endpoints, remaining child processes, or files in monitored roots. The probe explicitly excludes microphone input, model installation/download, D1 inference, and user-supplied page text. It also cannot capture brief connections between samples, UDP remote destinations, TLS contents, detached helpers, or storage outside monitored roots. This is idle-startup evidence only, not active-use privacy clearance. See [workflow run 48059936461](https://github.com/Unjuno/lightbrowse/actions/runs/48059936461), [current status](../evaluation/current-status.md), and the [package-bound audit details](native-review-queue.md#latest-completed-package-and-evidence).

The previous completed idle probe, run [48021195288](https://github.com/Unjuno/lightbrowse/actions/runs/48021195288), used a different executable hash. It remains in the evaluation history but does not identify this newer package.

The older active-use probe below used package run 47951532461. Its results remain useful for the behavior it observed, but are not evidence about the newer executable.

## Previous exact-package active listening and browsing probe (run 47951532461)

Ran the exact extracted Windows review package from workflow [47951532461](https://github.com/Unjuno/lightbrowse/actions/runs/47951532461), with `main.exe` SHA-256 `7673ee020b00d2ce7987b602f73b8316b665fa0c3fadc570a2b7049cf63b9bba`. The app ran from isolated `APPDATA`, `LOCALAPPDATA`, and temporary roots; model assets were supplied from an already populated external store. It entered microphone-listening state and reported D1 ready. No Windows microphone permission prompt appeared.

Using generated speech played through the selected physical speaker and captured by the USB microphone, one YouTube search command was recognized and accepted by D1. The packaged app opened YouTube results for “cat videos” and independently verified the resulting page state. YouTube then played a sponsored video ad automatically. A generated “pause the video” prompt was classified as not a browser request, so the video was not paused; the app was closed normally to stop playback. The app process exited, no child process remained, and no files appeared under the isolated monitored roots. No audio file was saved. These are package-level synthetic voice and one-site diagnostics, not human speech acceptance.

A 100 ms process-tree TCP sampling window during the 35-second interaction observed remote HTTPS connections and one loopback connection to the pre-existing D1 server on `127.0.0.1:9932`. This confirms that active browsing produced network traffic; the sample did not resolve remote IPs to hostnames or inspect TLS contents. UDP remote destinations, brief connections between samples, DNS payloads, other processes, and storage outside the isolated roots were not measured. The external D1 server was outside the app process tree and its own network activity was not audited. The app itself wrote no files to the monitored roots during this short run.

This improves active-use evidence for this exact package but is not a complete privacy clearance: it covers one synthetic search, not model provisioning, varied browsing/form submission/download behavior, packet contents, all network destinations, or persistence outside the monitored locations. The package remains unsigned and other release gates remain open. Audit working directory: `D:/CodexData/Lightbrowse/package-active-privacy-20261208/`.

## 2026-12-08 latest Windows exact-package idle probe (run 47951532461)

The hosted Windows review built the 592-file package for source commit `40b900e87116c539cf1b09b8d7cd0d6383c6ea03`; `main.exe` SHA-256 is `7673ee020b00d2ce7987b602f73b8316b665fa0c3fadc570a2b7049cf63b9bba`. The identity-bound 20-second probe with `--no-microphone` exited normally (0) and recorded no sampled process-owned TCP/UDP-local endpoints, child processes, or files in monitored roots. Audit JSON: `D:/CodexData/Lightbrowse/run-47951532461-audit/lightbrowse-package-privacy-probe.json`.

This remains an idle-startup probe only; it does not cover listening, ASR/D1, provisioning, browsing, transient network activity, or unmonitored storage. The package received a composite range-based integrity check; the full outer ZIP was not downloaded and hashed. Do not treat the idle result as active-use privacy clearance. See the [workflow run](https://github.com/Unjuno/lightbrowse/actions/runs/47951532461) and [current status](../evaluation/current-status.md).

## 2026-12-08 previous PR exact-package idle probe (run 47862420667)

The hosted workflow built PR merge ref `3b304f3a35edd5a9c8508b6f56840bec4abd850e` (head `387c7f510f3cedbe18c6114f6a90130378a5e8f2`). The package contains 592 files / 589,100,879 bytes; `main.exe` SHA-256 is `d29c3a6f0c2436c80700c2de33035a532e9dc7f59a66f4c9083523759ae42941`. The identity-bound 20-second probe with `--no-microphone` exited normally (0) and recorded no sampled process-owned TCP/UDP-local endpoints, child processes, or files in monitored roots. Audit JSON: `D:/CodexData/Lightbrowse/audit-47862420667/lightbrowse-package-privacy-probe.json`.

This remains an idle-startup probe only; it does not cover listening, ASR/D1, provisioning, browsing, transient network activity, or unmonitored storage. The full 589 MB package was not fully downloaded for independent comparison. Do not treat the idle result as active-use privacy clearance. See the [workflow run](https://github.com/Unjuno/lightbrowse/actions/runs/47862420667) and [current status](../evaluation/current-status.md).

## 2026-12-08 previous exact-package idle probe (run 47849215056)

The hosted workflow built exact source `c11fb8e15051f2d7d0a63c9f4849a76a75f27a62`; the package contains 592 files / 589,100,879 bytes and `main.exe` SHA-256 `dee12be8a466570b27b5f1dde880364fa3b883cac15094b404e5baa7bd36459d`. The exact artifact was independently downloaded and all 592 package paths, sizes, and hashes matched its delivered inventory. The 20-second probe with `--no-microphone` exited normally and found no sampled process TCP/UDP-local endpoints, surviving child processes, or files under the isolated monitored roots.

This remains an idle-startup probe only; it does not cover listening, ASR/D1, provisioning, browsing, transient network activity, or unmonitored storage. An attempt to launch the extracted review executable interactively from the external audit directory was rejected by the execution environment policy, so no active-use package probe was performed. Do not treat the idle result as active-use privacy clearance. See the [workflow run](https://github.com/Unjuno/lightbrowse/actions/runs/47849215056) and [current status](../evaluation/current-status.md).

## 2026-12-07 latest exact-source CI package idle probe (run 47796829382)

The hosted Windows workflow built exact source `249532939a980aced20ddba093ebfa99a18d85ea`; the package summary reports a 592-file / 589,030,223-byte unsigned package and `main.exe` SHA-256 `73e346ab8d43657870d4b3b96e01712a72abd4f153762a9f113bd13df4cfed23`. An independent local comparison matched all 592 extracted files to the delivered inventory by relative path, size, and SHA-256. The exact executable ran for 20 seconds with `--no-microphone`, closed normally with exit code 0, and the identity-bound report recorded no sampled process endpoints or files under the isolated monitored roots. Audit materials are outside Git at `D:/CodexData/Lightbrowse/audit-47796829382/`; see the [workflow run](https://github.com/Unjuno/lightbrowse/actions/runs/47796829382) and [current release status](../evaluation/current-status.md).

This is an idle startup probe only. It does not exercise listening, ASR/D1, provisioning, browsing, transient connections, UDP destinations, TLS payloads, other processes, or unmonitored storage; it is not active-use privacy clearance.

## 2026-12-07 exact-source CI package idle probe (run 47784410884)

The hosted Windows workflow built exact source `7059dc750a08ce420291c5f7f65096a008da21cd`; the package summary reports a 592-file / 589,019,983-byte unsigned package and `main.exe` SHA-256 `3810ecef642eca32103dde0716ac6bed3f96b70c33215e5399fb5da6cb5ffe96`. The 20-second probe ran the exact executable with `--no-microphone`; it closed normally with exit code 0 and recorded no sampled process-owned established TCP endpoints, UDP local endpoints, or files in its isolated monitored roots. The run, source revision, executable hash, and inventory hash agree.

The probe is limited to idle startup on the default page. It does not exercise microphone capture, ASR/D1, model provisioning, active browsing, transient sockets, UDP remote destinations, TLS contents, other processes, or persistence outside the monitored roots. It does not clear active-use privacy. The audit bundle is outside Git at `D:/CodexData/Lightbrowse/windows-audit-47784410884/`; the exact full review package is a separate 589 MB CI artifact. See the [workflow run](https://github.com/Unjuno/lightbrowse/actions/runs/47784410884) and the [current release status](../evaluation/current-status.md).

## 2026-12-07 latest exact CI package idle probe (run 47778003471)

The Windows workflow built exact source `d8428f3eeb1e6d078e6008c53fdf81ae45189c4a`; `main.exe` SHA-256 is `e3320b4d5312aac663ed8d0ac4731e389077218ac78386284ea0cf9b64b1d98e`. Its 20-second startup probe ran with `--no-microphone`, requested normal close, and exited with code 0. It sampled no process-owned established TCP endpoints or UDP local endpoints and found no files in the isolated monitored roots. The model-store count was zero. The privacy report run ID, source commit, executable hash, and full package inventory CSV hash all match the package summary; the workflow's binding verifier passed. Audit files are outside Git at `D:/CodexData/Lightbrowse/windows-audit-47778003471/`.

This is only an idle startup probe. It does not observe continuous listening, ASR/D1 inference, model acquisition, page traffic, transient sockets, UDP remote destinations, TLS contents, other processes, or unmonitored persistence. Active-use privacy remains **NOT CLEARED**.

## 2026-12-07 active-use diagnostic and provenance finding

The 90-second active package report for workflow `47743190570` records an enabled microphone, but the selected USB microphone was not verified and the maximum sampled signal was only 0.2% RMS. The app stayed on `about:blank`, did not reach the Python Downloads page, and left a one-byte D1 server lock file after exit. It used a pre-existing 7.7 GB model store whose metadata did not change. No audio or transcript was recorded. This is a failed diagnostic, not a privacy pass or task-completion result.

The reported executable SHA-256 matches the CI package summary, but the report says source commit `920c6dd86f5b4fec528ca2811b0af090c5ddcf68` while that same workflow's package summary says `f84488104522c4a2e6bc6c03f38cf980a975402d`. Treat its source attribution as invalid. The updated Windows review workflow now stamps the privacy JSON with the byte-exact full-package inventory CSV hash and runs `scripts/verify_package_audit_binding.py`. Run `47773299671` exercised this code on a new package; source commit, workflow ID, executable, package files, and report all matched. This improves report binding only; the probe still disables the microphone and does not establish active-use privacy.

A separate fresh-store provisioning report initially found ASR model files but recorded `installed_in_clean_store: false` for the pinned llama.cpp runtime. A later inspection of that same external store found the expected CPU runtime executable, the matching archive marker (`b2d794fa…`), and the pinned llama.cpp license hash; `llama-server.exe --version` returned build `b12651`. The multilingual base/small and Japanese ASR snapshots each contained all required files. This reconciles the old report with the current store contents, but is not a rerun of provisioning or the packaged first-run path. The D1 weights/projector are absent from this store, so full model installation and subsequent local operation remain unverified.

The source tree now uses a per-session Windows named mutex for D1 startup serialization instead of creating a one-byte file in the system temporary directory. The multi-process regression test confirms competing processes still serialize and the Windows path leaves no lock file. The change is included in the new Windows package, but active D1 startup was not part of its no-microphone probe, so lock behavior has only been tested on the source path. The POSIX implementation still uses a persistent advisory-lock file because unlinking a cross-process lock file while waiters may hold its inode can split synchronization across inodes.

## 2026-12-07 exact CI package idle probe (run 47773299671)

The Windows review workflow built source `a4f9f2e27f97df23715272fc7597aea670007c01`; `main.exe` SHA-256 is `95fb3934322caab780f146ea72d2f69be4d5a0f42f8c07499ad1db53496bfca0`. Its 20-second startup probe ran with the microphone disabled, requested a normal close, and exited with code 0. It sampled zero process-owned endpoints and found no files before/during/after under its isolated monitored roots; the model-store file count was zero. The report's run ID, source commit, executable hash, and complete package-inventory CSV SHA-256 were compared by the workflow verifier and agree with the package summary.

This is a narrow idle/startup check only. It does not cover live listening, ASR/D1 inference, model downloads, browsing/page-resource traffic, transient TCP, UDP remote destinations, TLS contents, other processes, or unmonitored storage. Active-use privacy remains **NOT CLEARED**.

## 2026-12-05 current-source synthetic audio regression

On clean product source `06cbe7dcdccdafe0321256319d017dbe9e0c0278`, replayed four generated PCM WAV fixtures through the production ASR router, hands-free D1 decision path, browser dispatcher, and independent local-page verifier. Japanese and English positive navigation each performed one click and reached the downloads fixture; Japanese and English conversational negatives were ignored with no browser actions. The harness kept audio in memory and emitted no waveform or transcript. This is source-tree synthetic regression evidence, not a human-speaker test and not a privacy audit of the packaged executable.

The source-level scan remains scoped to first-party code. The application sends D1 requests to the configured loopback server, fetches user-selected web pages normally, and provisions pinned models/runtime from Hugging Face and GitHub. Exact-package Windows review [47454143795](https://github.com/Unjuno/lightbrowse/actions/runs/47454143795) passed. Its privacy probe disables the microphone and therefore cannot establish active-use privacy. Exact-package capture during microphone use, ASR/D1 inference, model provisioning, and ordinary browsing remains open.

The physical speaker-to-USB-microphone synthetic regression for the same source revision completed after that review: two positive navigation prompts were independently verified and two conversational negatives produced no browser action. The report is `D:/CodexData/Lightbrowse/physical-mic-synthetic-regression-20261205.json` (SHA-256 `7aa03fd61ba62e6440f9acd0b80eb3b9086b77826e6b9d0911549162ba39c1a9`); no audio or transcript was saved. It is source-app evidence, not an exact-package network/storage capture.

## Current source data-flow review (2026-12-04, app code `0ccb8f6`)

Reviewed the current audio, D1, model provisioning, and browser-profile code in `0ccb8f6ad16633a2038ebbd64981179530463856`. This is a source-level inventory; it supplements but does not replace active-mode capture on the exact Windows package.

| Data or action | Observed path | Persistence / recipient |
|---|---|---|
| Microphone frames | `ContinuousVoiceListener` buffers bounded 30 ms frames in memory (queue capacity 1,000), applies VAD, and locally runs Whisper/Reazon ASR. | The application code keeps the waveform in memory for the segment; it makes an in-memory WAV only for D1 audio checks. No app-level audio file writer was found in `lightbrowse/`. |
| Spoken request and page observation | D1 request is sent to a validated `http://127.0.0.1:<port>/v1/systemone` endpoint. The bundled local llama server is started with its host constrained to loopback. The HTTP opener disables proxy use and rejects redirects. | Local D1 process only, after model provisioning. The request includes the spoken text and relevant observed page state; audio may be attached for microphone-origin intent/fidelity/field verification. No hosted inference endpoint is configured in the default path. |
| Browser session | `create_off_the_record_profile` sets `NoCache` and `NoPersistentCookies`. | Persistent browser cache and cookies are disabled. This does not prevent a visited website from receiving normal page/resource requests or user-initiated downloads. |
| Model/runtime setup | Pinned ASR and D1 assets are downloaded from Hugging Face; the llama.cpp Windows runtime is downloaded from GitHub Releases and its license from `raw.githubusercontent.com`. | Files are deliberately stored under the configured model root, packaged Windows default `%LOCALAPPDATA%\Lightbrowse\models`. Downloads require external network access and are integrity/revision checked. The D1 license is shown before the D1 assets are downloaded. Hugging Face may redirect large files to its CDN; exact destinations require active network capture. |
| User browsing | Navigation/search uses the user-requested page and search provider. | External sites receive ordinary browser traffic, including page requests and any user-chosen form submissions/downloads. That is distinct from D1 inference. |

Source search found no application-level analytics/telemetry client or persistent transcript/audio logger. This statement is scoped to first-party `lightbrowse/` source inspection; it is not proof that every third-party runtime component is telemetry-free. The current exact-package Windows workflow's successful probe remains a 20-second default-page run with `--no-microphone`; it did not observe any of the active data paths above. Next technically available step is to run the exact package with deterministic local audio/model input and capture process-tree DNS/TCP/UDP plus isolated filesystem changes; until that exists, active-mode privacy remains **unverified**.

Exact-package Windows review for `0ccb8f6ad16633a2038ebbd64981179530463856` has since completed successfully in [run 47337410856](https://github.com/Unjuno/lightbrowse/actions/runs/47337410856): the 592-file unsigned package built, the pinned Qt WebEngine runtime and source materials were staged and hash-checked, and the 20-second isolated no-microphone probe passed. This adds clean-package/install evidence but leaves the active-mode limitations above unchanged. Package entry point SHA-256: `13e6ba5534d38c0d9de460c1a5ad4195640aa7ed2cc88669ea202d47f7cdf10`; Authenticode status: **NotSigned**.

## 2026-12-04 latest Windows candidate 47160961789

The exact Windows review workflow for source commit `94f0817657e1af8ea30eb38703bfd0ba07a71f56` built package executable `main.exe` SHA-256 `8c50bf3cca93b5ddc95f7f35eb3da452da7d1deb19ea1457f56a171f3109690e`. Its 20-second `--no-microphone` default-page probe exited normally with no sampled process-owned TCP endpoints, UDP local endpoints, or files in the isolated app/model/temp roots. The report is in audit artifact `15753588098`, downloaded to `D:/CodexData/Lightbrowse/windows-audit-47160961789/lightbrowse-package-privacy-probe.json`.

This only measures idle startup with the microphone disabled. It does not observe active listening, ASR/D1 inference, model acquisition, site/page-resource requests, downloads, short-lived sockets, UDP remote destinations, TLS contents, operating-system traffic, or persistence outside monitored locations. Exact-candidate active-audio and browsing network/storage capture is still required; this run is not full privacy clearance.

## 2026-12-04 exact Windows review package 47149888136

The exact CI package from source `f89d0063376eda96929c801a6fb4ffaae5158d3e` contains `main.exe` SHA-256 `9d059ee999b50f2b6a646559dc0f5fc8d93c1b75b77affc4a44db457f87f86dd` (Authenticode **NotSigned**). Its isolated 20-second default-page probe ran with the microphone disabled, closed normally, sampled no established endpoints, and found no files under the monitored isolated paths. The package artifact SHA-256 is `067c277530bcd2c1916e4ebf83fabf7918a561fee87fb3fbc5d2357af26abe29`; audit data is outside Git at `D:/CodexData/Lightbrowse/windows-audit-47149888136/`.

This only establishes idle startup behavior. It does not observe microphone capture, ASR/D1 inference, model downloads, arbitrary browsing, transient connections, UDP remote destinations, TLS contents, other processes, or unmonitored persistence. It is neither a full privacy review nor a live-microphone test; repeat broader tracing on the exact signed candidate before release.

## 2026-12-04 exact Windows review package 47143020093

The workflow built exact `main.exe` SHA-256 `acd74722536304e214489bcf0b5a9e5dbb27d7bbd0a1e331352b2a539afcb4bb` from source `bee231f66c8658d3bd116e534cc5eb948cef3af0`. Its 20-second isolated default-page probe ran with the microphone explicitly disabled, requested a normal close, and exited 0. Process sampling reported no established endpoints, and the monitored isolated AppData/model/temp paths contained no files before, during, or after. The machine-readable report is in audit artifact `lightbrowse-windows-audit-47143020093`, locally downloaded under `D:/CodexData/Lightbrowse/windows-audit-47143020093/`.

This probe deliberately omits microphone capture, ASR/D1 inference, model downloads, arbitrary browsing/site resources, TLS contents, transient sockets, UDP remote destinations, other processes, and unmonitored persistence locations. It is not an exact-package live-audio or comprehensive privacy result. Re-run privacy tracing on the final signed candidate; review remains open.

## 2026-12-03 exact Windows candidate 47079391786

The exact CI `main.exe` (`f6c0e20c6ef7a8eecfeb1ff2d7396233315073645b53c2f3708b043b142643fe`) ran for 20 seconds on the default page with `--no-microphone`, then exited normally (code 0). The isolated probe sampled no process-owned established TCP endpoints or local UDP endpoints and found no files in monitored AppData/model/temp roots before, during, or after. Its report is audit artifact `15705169355`, locally downloaded under `D:/CodexData/Lightbrowse/release-evidence-20261203-47079391786/lightbrowse-package-privacy-probe.json`.

This probe only covers idle startup. It does not include continuous microphone capture, ASR or D1 inference, downloading models, public-site resources, downloads, short-lived TCP, UDP remote destinations, TLS contents, other processes, or data outside the monitored roots. The separate source-app synthetic SAPI tests used no saved audio but do not substitute for package packet/storage tracing. Full privacy review on the exact release candidate remains open.

## 2026-12-03 exact Windows candidate 46988305773

The exact CI `main.exe` (`60b4d86528f05bbf13c85a5b7fa1b74d95b04c379037ab7d6f17d67040bdb1c4`) ran for 20 seconds on its default page with `--no-microphone`, then closed normally (exit 0). The audit sampled no process-owned established TCP connections or local UDP endpoints and found no files in the isolated AppData/model/temp roots before, during, or after. The report is in artifact `15663633361`, locally available at `D:/CodexData/Lightbrowse/audit-46988305773/lightbrowse-package-privacy-probe.json`.

This remains an idle no-microphone startup probe. It does not cover live mic use, ASR/D1 inference, model downloads, browsing or site resources, short-lived sockets, UDP remote destinations, TLS contents, other processes, or persistence outside monitored roots. Full privacy review on an exact signed candidate remains open.

An independent local review downloaded artifact `15662344135`, verified the full ZIP SHA-256 `63faa17bcda4f2eae621527b181dfc6ce0f70dc0a7c8c20b3ded5c2c38a872bb`, and matched all **592/592** extracted files to the CI path/size/SHA-256 inventory, including the exact `main.exe` hash above. Re-running that executable for 20 seconds under isolated AppData/LocalAppData/model/temp roots produced the same no-microphone offline-startup result (normal exit 0; zero sampled TCP and UDP endpoints; zero monitored files after close). The local machine-readable report is [windows-package-privacy-46988305773-local.json](../evaluation/data/windows-package-privacy-46988305773-local.json). The probe's coverage limits remain unchanged.

## 2026-12-03 exact Windows candidate 46979785577

The exact CI `main.exe` (`e35c353c1e9caaa596ed651393fc3076bc9b3f8344f39cf576e65957fc569f26`) ran on `about:blank` for 20 seconds with `--no-microphone`, closed normally (exit 0), and sampled no process-owned established TCP connections, no local UDP endpoints, and no files in the isolated AppData/model/temp roots before, during, or after. The report is audit artifact `15659508038` and is locally available at `D:/CodexData/Lightbrowse/audit-46979785577/lightbrowse-package-privacy-probe.json`.

This remains a narrow idle-start probe. It does not measure always-on microphone listening, ASR/D1 inference, model downloads, browser navigation/resources, user downloads, short-lived sockets, UDP remote destinations, TLS content, other OS processes, or persistence outside the isolated monitored roots. Repeat a broader capture on the final signed candidate; privacy is not cleared.

## 2026-12-02 exact-source Windows package startup probe (CI run 46872952908)

The 20-second probe on exact `main.exe` SHA-256 `716bfefe02665310d48f9deedc4712f703869994c21b6e0e6a2588f13798b148` ran with `--no-microphone` and the default page. It closed normally (exit code 0), sampled no process-owned established TCP or local UDP endpoints, and found no files in the isolated monitored app/model/temp roots before, during, or after. The raw summary is in audit artifact `15601871339`, downloaded at `D:/CodexData/Lightbrowse/audit-46872952908/lightbrowse-package-privacy-probe.json`.

This establishes only idle default-page startup for this unsigned review executable. It does not cover always-on listening, ASR/D1 inference, model downloads, external browsing, transient connections, UDP remote destinations, TLS contents, other processes, or unmonitored storage. It is not full privacy clearance and must be repeated with comprehensive tracing on the exact signed release candidate.

## 2026-12-02 exact-source Windows candidate 46686946138

The hosted audit of exact `main.exe` SHA-256 `a787a0ee5a392ca98c3bc25a13f760a4621df18dc2fc61c90c93e029c6d01b8d` ran for 20 seconds with the microphone disabled and the default page. It exited normally (code 0), with no sampled process-owned established TCP endpoints, local UDP endpoints, or files in the isolated app/model/temp roots before, during, or after. The report is in audit artifact `15513040896` and records the exact limits below.

This probe does not cover microphone capture, ASR or D1 inference, model setup/download, user-supplied text, public-site browsing, transient TCP, UDP remote destinations, TLS contents, other processes, or storage outside the monitored roots. It is only an idle-start smoke and does not meet the full runtime privacy/network/storage gate; repeat comprehensive tracing on the final signed candidate.

## 2026-12-01 source-app acoustic path smoke

The source app was exercised with generated SAPI prompts routed from a physical speaker to the USB Condenser Microphone, then through local ASR, loopback D1, a local fixture, and independent field-state verification. One English and one Japanese positive prompt completed; one conversational negative in each language was clarified with no browser action. The selected audio endpoints were local hardware/Windows audio devices; no audio recording or transcript file was written by the harness. With the default FxSound virtual output, the USB mic observed only 0.2% RMS and no ASR task started; explicit speaker selection produced 7.1–24.5% RMS input.

This is generated speech against the source app, not held-out human speech or the packaged executable. It does not capture packet-level traffic, inspect Windows system telemetry, or enumerate all persistence paths. It is not a full privacy/network audit and does not close this gate.

## Exact current unsigned package probe (2026-12-01, CI run 46633440046)

On exact `main.exe` SHA-256 `4c69958b894ea45b2813f9bfe7816559ca1d186b8745a50efa8ffe1321448156`, CI's 20-second `--no-microphone` startup probe exited normally. Process sampling found zero process-owned endpoints; isolated app, model, and temporary roots had zero files before, during, and after the probe. The report and exact package inventory are preserved outside Git at `D:/CodexData/Lightbrowse/audit-46633440046/`.

This does not establish full privacy behavior. It did not exercise microphone capture, ASR or D1 inference, model/runtime download, normal multi-site browsing, browser downloads, TLS/SNI or payload inspection, UDP remote destinations, or all Windows profile/telemetry paths. Repeat comprehensive tracing against the exact signed release candidate after these paths are covered.

## 2026-12-01 current-source package probe and Qt source companion

Workflow [46605514463](https://github.com/Unjuno/lightbrowse/actions/runs/46605514463) built source commit `501a52d0b116898f8daf3be934af3347fcadd2f1` and passed the locked suite and package checks. Exact review `main.exe` SHA-256: `0ee150be02723d9c642e42f005ab971ab536f098c9fc6d94f461a4177cf82797` (Authenticode `NotSigned`). Its 20-second `--no-microphone` probe closed normally with exit code 0, sampled no process-owned established TCP sockets or UDP local endpoints, and found no files in isolated app/model/temp roots before, during, or after. The full probe is in audit artifact `15466524546`; the 597-file package artifact is `15466079343`.

The same manual run staged the Qt WebEngine corresponding-source companion; the source archive independently hashes to the pinned `82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3`. It remains a temporary CI artifact. The probe itself disables the microphone and omits model setup/download, D1/ASR inference, and public browsing; it does not inspect TLS payloads, transient TCP, UDP remote destinations, other OS processes, or storage outside monitored roots. It is not a complete privacy audit or release clearance.

## 2026-12-01 application data-flow source trace

Reviewed the exact source paths used by the app, in addition to the limited package probe:

- The microphone starts at launch by default, with visible listening status and input level plus pause/resume and device selection controls. The listener uses a bounded in-memory queue (up to 30 seconds of audio frames); each VAD segment is normalized and sent to local ASR. No audio-file write is present in this capture/recognition path. The user explicitly requested always-on listening; the control remains visible.
- D1 receives the request text, current page state/screenshot when applicable, and the original segment as WAV in the HTTP request. `D1SystemOneClient` only accepts `http://127.0.0.1`/`localhost`, rewrites to loopback, and uses an opener that disables system proxies and refuses redirects. This constrains model inference traffic to the local server, but the body is plaintext on loopback and is accessible to other local processes with access to that port.
- The app loads ASR models with `local_files_only=True`; the Japanese-to-English bridge, D1, and ASR execution are local after setup. Model setup is initiated by the user and shows an explicit license acceptance dialog for D1. Setup downloads pinned assets from Hugging Face and llama.cpp release assets from GitHub. No remote inference or telemetry client was found in these source paths.
- The browser profile sets `NoCache` and `NoPersistentCookies`; ordinary web navigation still sends normal browser requests to the sites the user visits. This policy intentionally does not preserve cookies or login state.

These are static source findings, not full runtime measurement. They do not show every file or network effect of model provisioning, WebEngine, Windows, network drivers, or arbitrary websites. In particular, the shipped-package probe still has not run with the microphone enabled, local models installed, D1/ASR inference, external navigation, or an untrusted HTTPS page. The final privacy gate remains **OPEN** until an exact signed candidate is monitored through those flows, including full storage snapshots and network destinations/traffic sufficient to verify the declared data flow.

## 2026-12-01 current Windows package probe

Windows review workflow [46642797862](https://github.com/Unjuno/lightbrowse/actions/runs/46642797862) built exact `main.exe` SHA-256 `288f45613d7be799de475f4d910b0490b6a318f622d857733e7616760a3941f2` (Authenticode `NotSigned`). Its 20-second `--no-microphone` startup probe closed normally with exit code 0. The runner observed no process-owned established TCP sockets, no process-owned UDP local endpoints, and no files in isolated app/model/temp roots before, during, or after. The exact run report is audit artifact `15488166741`, also downloaded outside Git to `D:/CodexData/Lightbrowse/audit-46642797862/`.

This improves only the bounded, no-microphone startup case. It excludes listening, ASR/D1, model setup/download, external browsing, form submission, downloads, UDP destinations, TLS contents, transient TCP connections, other Windows processes, and storage outside the isolated roots. The full privacy gate remains **NOT CLEARED**; the package remains unsigned.

## Exact package from source-companion workflow (2026-12-01, run 46647774020)

Manual workflow [46647774020](https://github.com/Unjuno/lightbrowse/actions/runs/46647774020) built exact `main.exe` SHA-256 `a658ae4e74c4aaa91cb175204869f094807592306c259d3a139186fdbd89dbf9` (Authenticode `NotSigned`). Its 20-second `--no-microphone` startup probe exited normally (code 0), sampled zero process-owned established TCP endpoints and zero UDP local endpoints, and found no files in the isolated app/model/temp roots before, during, or after. The report is in temporary audit artifact `15491116232`, downloaded outside Git to `D:/CodexData/Lightbrowse/audit-46647774020/`.

This repeats the narrow idle-start case and does not cover microphone capture, ASR/D1, model provisioning, normal browsing, downloads, TLS/payloads, transient connections, OS-level telemetry, or all storage paths. Full privacy clearance remains **NOT CLEARED**.

Run [46586272512](https://github.com/Unjuno/lightbrowse/actions/runs/46586272512), source `be4142bac49f595e699e553ffc5cd7a8a8b6a8bb`, produced an unsigned package whose `main.exe` SHA-256 is `509269adf2538a6dd23e9b9b0498a8cf24925e019657d01b41adab215286c6b3`. Its exact-package 20-second `about:blank`, `--no-microphone` probe exited normally (code 0), observed no process-owned established TCP sockets or UDP local endpoints, and found no files in the isolated storage snapshots before, during, or after. The machine-readable report is in audit artifact `15458618533` at `D:/CodexData/Lightbrowse/audit-46586272512/`.

This sample disables the microphone, omits model provisioning/inference and user text, and does not capture UDP remote destinations, brief connections, TLS payloads, or other processes. It is not evidence about real use of listening, speech, model download, or arbitrary websites, and does not close the full privacy gate.

## 2026-12-01 latest Windows package probe

CI run [46578668145](https://github.com/Unjuno/lightbrowse/actions/runs/46578668145) on source `006514f2da334c985dd1e6ed9d2847d0e48c08e5` built a 597-file / 638,921,212-byte unsigned package. `main.exe` SHA-256 is `cd843132dd5012016a9fa8b2daf5b5f9535168e98332e0a2056fdcc49b624d5b` (`NotSigned`). The isolated 20-second `about:blank` probe used `--no-microphone`, exited normally with code 0, and reported empty TCP established endpoints, UDP local endpoints, and isolated AppData/model/temp snapshots before/during/after. The compact report, inventory, license materials, and native PE list are in artifact `15455470834`, downloaded to `D:/CodexData/Lightbrowse/audit-46578668145/`.

The same workflow passed the locked source suite, packaged smoke, clean-folder launch, isolated per-user install/launch/uninstall, Qt WebEngine notice staging, and installer safety checks. Probe limitations remain: no microphone, live browsing, forms/downloads, model provisioning, D1 inference, UDP remote destination capture, TLS content, non-process traffic, or storage outside the isolated roots. This confirms only an idle startup path and is not full privacy clearance.

## 2026-12-01 newest exact-package startup probe

Windows CI run [46559834898](https://github.com/Unjuno/lightbrowse/actions/runs/46559834898), source commit `49c26ca8626853c094c565b66ceddd95e7e848a0`, passed **504 source tests**, built a 597-file / 638,919,389-byte package, and passed Qt WebEngine hash staging, package smoke, clean-folder launch, per-user install/launch/uninstall, and safety checks. `main.exe` SHA-256 is `ee40ba84516c5494edae8cf25b3076bb6a3030f2b29533efcdb6821ae3872fa4`; Authenticode remains `NotSigned`. Exact-package 20-second `about:blank` probe ran with `--no-microphone`, exited normally (code 0), and recorded empty arrays for established TCP endpoints and isolated before/during/after AppData/model/temp files. Compact audit artifact [15446152703](https://github.com/Unjuno/lightbrowse/actions/runs/46559834898) contains the report and package inventory.

This does not evaluate live microphone capture, ASR/D1 inference, model installation/download, arbitrary browsing/forms, downloads, UDP/QUIC, TLS contents, non-process traffic, or storage outside the isolated roots. It is not full privacy clearance; full-featured flows and data-retention review remain open.

## 2026-12-01 latest-source exact-package probe

Run [46563855525](https://github.com/Unjuno/lightbrowse/actions/runs/46563855525) built source `f964092373bc35a59cf8bcfcab5fdac1468f4545` successfully after all **504 tests** passed. The exact packaged executable SHA-256 is `13f20095025a3c1fd59fea61816784a2fbc0fb1a207a18e0036f390a234c0b32`; it remains unsigned. The 20-second `about:blank` startup probe ran with `--no-microphone`, exited normally (code 0), sampled zero process-owned established TCP endpoints, and recorded empty arrays for isolated before/during/after storage snapshots. Machine-readable report and inventory are in compact artifact `15448332493`, retained at `D:/CodexData/Lightbrowse/audit-46563855525/`.

Downloaded full package artifact `15449336057` and independently extracted it. All **597/597** files matched the CI inventory's recorded size and SHA-256, with zero unlisted files. The packaged executable hash also matched the CI report and remains `NotSigned`. This checks artifact integrity only; it does not extend the no-microphone probe to normal microphone, inference, model provisioning, or browsing behavior.

An 8-second local probe against that exact executable also exercised the updated UDP-aware collector on `about:blank` with the microphone disabled. It exited normally (code 0), observed zero established TCP sockets, zero process-tree UDP local endpoints, and empty isolated storage snapshots before, during, and after. The report is `D:/CodexData/Lightbrowse/audit-46563855525-local-udp/privacy-report.json`. The probe still does not visit external sites, trace UDP remote destinations or packet contents, start inference/listening, provision models, or inspect storage outside the monitored roots. Windows CI validation of the collector change is pending.

This repeats only the bounded no-microphone startup probe. Listening, ASR/D1 inference, model provisioning/download, ordinary external browsing, form submission, file downloads, UDP/QUIC, TLS content, other process/OS traffic, and full storage retention remain untested; full privacy clearance remains open.

## 2026-12-01 current package audit

Windows CI run [46551443547](https://github.com/Unjuno/lightbrowse/actions/runs/46551443547) built source commit `0a2ee5b3bfca0f278a73235f028cddd789eae8a4`. Its 597-file package is 638,917,775 bytes; `main.exe` SHA-256 is `148cee4fa30c4fa231aa57d7a8f580316ac9e0ec40d88d3c575b4b89f815727b`, Authenticode `NotSigned`. The 20-second `about:blank` probe used `--no-microphone`, exited normally (code 0), recorded no process-owned established TCP endpoints and no files in isolated app-data, model-store, or temp snapshots. The compact audit artifact is `15442966889` and includes the machine-readable probe, 597-file inventory, license materials, and native PE inventory.

The same run passed 493 source tests, hash-verified Qt WebEngine staging, packaged WebEngine/JavaScript/render smoke, clean-folder launch, per-user install/launch/uninstall, and uninstaller safety checks. Probe limits: no microphone, model setup/download, D1 inference, user-entered text, arbitrary browsing/downloads, UDP/QUIC, TLS payload inspection, non-process network traffic, or storage outside the isolated roots. This is a bounded idle-start check, not full privacy clearance.

## 2026-12-01 latest-source exact-package startup probe

Windows CI run [46544747406](https://github.com/Unjuno/lightbrowse/actions/runs/46544747406) built source commit `01e7af240a0efad9d300a9cf7159995cc1de511a`. The 597-file package is 638,917,775 bytes; `main.exe` SHA-256 is `cd0f6a17e5ec46bb8313f4fbe575b47c75282b70b3c0d464b007c80d8e2bfd46`, Authenticode `NotSigned`. The exact packaged executable ran for 20 seconds on `about:blank` with `--no-microphone`, requested normal close, and exited with code 0. The probe recorded explicit empty arrays for process-owned established TCP endpoints and for before/during/after isolated roaming AppData, LocalAppData, model-store, and temp snapshots. The model store had zero files. Audit artifact `15438739309` includes the package inventory and machine-readable probe report.

The Windows workflow also passed the 493-test locked source suite, staged the hash-verified Qt WebEngine runtime, rendered/JavaScript smoke, clean-folder launch, and isolated per-user installation, launch, uninstall, and safety checks. The privacy result remains narrow: microphone listening, ASR/D1 inference, model setup/download, arbitrary browsing and downloads, UDP/QUIC, TLS contents, non-process Windows traffic, and storage outside the isolated roots were not assessed. Do not treat this startup probe as full privacy clearance.

## 2026-12-01 current exact-package no-microphone startup probe

Windows CI run [46512220965](https://github.com/Unjuno/lightbrowse/actions/runs/46512220965) built source commit `ee1bf81d28f0efd35ecc79d193d7c19435c69ce3`. Its 597-file package has `main.exe` SHA-256 `bc1a39da6a6b37dd81c6526516247452aa7d6aba517db464cb0dea52f9d7d352` and Authenticode `NotSigned`. The exact executable opened on `about:blank`, ran for 20 seconds with `--no-microphone`, closed normally (exit code 0), and the probe observed zero process-owned established TCP endpoints and zero files in the isolated app-data/model/temp roots. The full report is artifact `15425697114`, with local copy at `D:/CodexData/Lightbrowse/audit-46512220965/lightbrowse-package-privacy-probe.json`.

This verifies only the bounded idle startup path of this exact binary. No microphone, ASR/D1 inference, model download, arbitrary web page, or browser download was exercised; socket sampling misses short-lived connections, UDP/QUIC, TLS contents, and other processes. The full privacy gate remains **NOT CLEARED**.

## 2026-12-01 corrected package-snapshot probe

Windows CI run [46522512422](https://github.com/Unjuno/lightbrowse/actions/runs/46522512422) rebuilt the review package from source commit `0da8dff4b0ffe0df4715c8b93100b1dfd4348922`. The 597-file package is 638,912,655 bytes; `main.exe` SHA-256 is `3718d061ed1fb185c262fd2ef2c09e9c67e7a5677a3338ed9543bb17c47a4888` and Authenticode is `NotSigned`. The isolated 20-second `about:blank` run requested normal close and exited with code 0. The probe reported explicit empty arrays for established TCP endpoints and before/during/after snapshots of isolated AppData, LocalAppData, model-store, and temp roots. This exact run's report and inventory are artifact `lightbrowse-windows-audit-46522512422`.

This confirms the report distinguishes empty from missing measurements for the no-microphone startup case. It still does not cover microphone capture, ASR/D1 inference, model setup/download, arbitrary websites, downloads, brief TCP connections, UDP/QUIC, TLS contents, OS traffic, or storage locations outside the isolated roots; it is not full privacy clearance.

## 2026-12-01 exact-package limited startup probe

Windows CI run [46480308403](https://github.com/Unjuno/lightbrowse/actions/runs/46480308403) built source commit `a1671f6c138801e334658c5853445269df0a994c`. Its 597-file review package has `main.exe` SHA-256 `1a5408e83683ac2c1e1df3d5d0b9ee79d0d55b3240bf1167d6a7acfbde5c1559` and Authenticode `NotSigned`. In a fresh isolated profile, the exact executable ran for 20 seconds with `--no-microphone`, requested a normal close, and exited with code 0. The before/during/after file snapshots were empty for isolated roaming AppData, LocalAppData, model-store, and temporary roots.

The process-owned established-TCP sample observed four remote HTTPS addresses. The runner DNS cache associated them with `console.python.org`, `2p66nmmycsj3.statuspage.io`, `ajax.googleapis.com`, and one shared address with both `analytics.python.org` and `pypi.org`. This probe cannot attribute the shared address to one hostname or distinguish page resources from app behavior using TLS contents; it also misses short-lived sockets, UDP/QUIC, and other processes. No microphone, local inference, model download, or user-provided page text was involved. The report is artifact `15408898915` (`lightbrowse-windows-audit-46480308403`); the package artifact is `15409712192`.

This is bounded exact-binary startup evidence only. It does not clear the full privacy gate for hands-free listening, ASR/D1 inference, arbitrary browsing, downloads, TLS/SNI attribution, OS telemetry, or every storage path. Release remains **NOT CLEARED**.


## 2026-12-01 offline-start exact-package probe

Windows CI run [46490993233](https://github.com/Unjuno/lightbrowse/actions/runs/46490993233) built source commit `55b262ba8f6d7cdc9d759f6c03c30273f838f61a`. Its 597-file package is 638,871,183 bytes; `main.exe` SHA-256 is `5eff3e8b24a89b65a252e12c856176519554be68ee3788e45e6543e7ad62e0c6`, Authenticode `NotSigned`. The package passed the locked source suite (483 tests), staged Qt WebEngine and render smoke, clean-folder launch, isolated per-user install/launch/uninstall, and uninstaller safety checks.

The exact packaged app started on `about:blank`, ran for 20 seconds with the microphone disabled, requested normal close, and exited with code 0. The sampled process-owned established TCP endpoint list was empty. Isolated roaming/local/model/temp snapshots were empty before, during, and after; the model store had zero files. The audit report is artifact `lightbrowse-windows-audit-46490993233`.

This demonstrates no established TCP sockets during this bounded offline startup window and no files in the monitored isolated paths. The probe does not capture transient sockets, UDP/QUIC, TLS contents, OS processes/telemetry, microphone/ASR/D1 inference, model downloads, arbitrary browsing, or all possible persistence locations. Full exact-candidate privacy review remains open; release remains **NOT CLEARED**.
## 2026-12-01 follow-up probe and default-page finding

Windows CI run [46486201022](https://github.com/Unjuno/lightbrowse/actions/runs/46486201022) built source `c2f500f7b6934f271db96c8c7ed660ddb1f5cd95`. The 597-file unsigned package (`main.exe` SHA-256 `4cdb7739f8a26a43b3e0d14a5679ece2a5d204f5e44d4a0ce895b1a422a9e167`) opened and closed normally, exit code 0. The isolated roaming, local, model-store, and temporary file snapshots were all empty before, during, and after the 20-second run; the model-store file count after close was zero.

The probe observed four established process-owned TCP/443 endpoints whose DNS cache matches included `www.python.org`/`analytics.python.org`, `console.python.org`, `ajax.googleapis.com`, and `2p66nmmycsj3.statuspage.io`. The app's current default page was Python.org, so startup itself initiated external browsing requests. TLS contents were not captured, so the socket sample cannot establish whether each connection was first-party page content, analytics, or a separate app request. This is avoidable unsolicited startup traffic for a generic browser. The source now starts on `about:blank` and treats that exact built-in URL as safe navigation; the next Windows package run will verify startup traffic again. No microphone input, model installation/download, D1 inference, or user-supplied text was included in this run. This does not clear the broader final-package privacy gate.

Reviewed the application source and model setup scripts at commit `878ad61` on 2026-11-28. The review identifies the expected network and local-data paths. It does not cover the final standalone binary, Qt/Chromium internals, operating-system telemetry, or third-party webpage behavior.

## 2026-11-30 current-source recheck

Rechecked the relevant application paths in source commit `86675e9` (the application code is unchanged through the later documentation-only commits). The browser still creates a `QWebEngineProfile` with no HTTP cache and `NoPersistentCookies`. The D1 client accepts only HTTP loopback endpoints at `/v1/systemone`, disables proxy lookup, and rejects redirects; the current-source v8/recovery runs confirmed the same local D1 endpoint. The ASR adapter processes PCM in memory and provisions model files under the local model directory. The setup flow exposes the D1 license before downloads and pins the D1/ASR/runtime sources. The source search found only the expected browser and search navigation URLs, model/license downloads, and loopback inference path; no first-party analytics, telemetry, crash-upload, or transcript/audio upload endpoint was found.

The Windows package CI run `46297286490` is also only a local-rendering smoke: it deliberately disables microphone startup and uses a local HTML fixture, so it produced no realistic privacy/network capture. The source recheck does not establish what the final Qt/Chromium/native package or operating system may send, and the ordinary browser intentionally connects to websites and their embedded resources. The exact release-binary capture across first launch, idle listening, local inference, browsing, downloads, and shutdown remains open, as does a post-shutdown check for persisted browser data. Do not present the source design as a measured guarantee; release remains **NOT CLEARED**.

## Latest Windows package build scope (2026-11-30)

Windows review run [46378234657](https://github.com/Unjuno/lightbrowse/actions/runs/46378234657), source `8ab1a4a319ecaf549146aad63738bc603289dfc4`, built a 598-file unsigned package and passed local-render/JavaScript smoke, clean-folder copy launch, and fresh-account per-user install/launch/uninstall. These CI checks intentionally use packaged smoke mode and do not start microphone capture, D1/ASR inference, or external browsing. The source tree's application code is unchanged from the revision used for the latest browser/recovery gates; this package run does not add any new live-audio or privacy evidence. Full process/network capture and before/during/after storage inspection for the exact packaged build remain open; release remains **NOT CLEARED**.

## Current review build and evidence limits (2026-11-30)

The latest Windows review run is [46427161923](https://github.com/Unjuno/lightbrowse/actions/runs/46427161923), with source commit `616895f5a0c6a8ee290acd94238af9efcdb84010`; it passed the package smoke, clean-folder copy, per-user installation/launch/uninstall, and uninstaller safety checks. It is unsigned and does not perform live listening or real browsing during CI. Its inventory and exact executable hash are in [current-status](../evaluation/history.md#2026-11-30-windows-review-package-run-46427161923). The previous exact-binary probes establish only limited no-microphone startup/storage behavior and a separate short microphone/local-inference smoke; neither used the same packaged revision or captured network/storage during inference. Do not combine them into a claim that the latest package has passed end-to-end privacy review. A complete capture against the final signed candidate remains open.

## 2026-11-29 ONNX Runtime telemetry mitigation

The speech backends include ONNX-based runtime code. ONNX Runtime's own privacy documentation states that telemetry is enabled in its supported official builds by default and describes `ORT_DISABLE_TELEMETRY=1` as the opt-out, which must be present before runtime initialization. Lightbrowse now sets that variable during package initialization before application and speech modules can import or load an ONNX runtime. A subprocess regression confirmed the environment is set and `onnxruntime` has not yet been imported. This closes the identified application initialization-order gap; it does not measure or prove zero telemetry/network traffic in the final standalone package. The release binary still needs the network capture described below, including the separate sherpa-onnx runtime and other native components.

Primary source: [ONNX Runtime privacy and telemetry controls](https://github.com/microsoft/onnxruntime/blob/main/docs/Privacy.md).

## Exact Windows review-package runtime probe (2026-11-30)

Downloaded Windows CI artifact `15345047678` for source commit `0161014aaa032fc377e61c954a9bf20e029098ff`; the complete archive SHA-256 matches GitHub's published digest. All 595 package files match the uploaded size/SHA-256 inventory, with no missing or unlisted files. The exact packaged `main.exe --packaged-smoke-test` passed local WebEngine, JavaScript, and rendering checks.

Launched that exact `main.exe` normally for 15 seconds with `--no-microphone` and an empty isolated model-store directory, then closed its window normally. Process-level socket sampling observed five remote TCP endpoints, all on HTTPS port 443: `142.251.169.95`, `151.101.0.223`, `151.101.128.223`, `159.89.245.108`, and `3.164.143.73`. The browser's initial Python.org page and its embedded resources are expected to create network traffic, but this short sample did not attribute every endpoint to a hostname or inspect packet payloads. The isolated model store remained empty. No microphone, D1 inference, model downloads, or user-supplied page text were included in this probe.

This is useful exact-binary evidence, not a full packet capture or a claim that all traffic is limited to those addresses. It does not cover idle microphone listening, ASR/D1 inference, browsing multiple sites, downloads, OS traffic, or a full before/after scan of user-data locations. The broader final-package network and storage audit remains open; release remains **NOT CLEARED**.

## Exact-package isolated storage probe (2026-11-30)

Re-ran the exact `main.exe` from artifact `15345047678` visibly with `--no-microphone`, while pointing `LOCALAPPDATA`, `APPDATA`, and `LIGHTBROWSE_MODELS_DIR` at a fresh isolated directory tree. The ordinary browser window opened, ran for about 10 seconds, and accepted a normal window close. File snapshots before launch, during the open window, and after process exit showed zero files in the isolated AppData, LocalAppData, and model-store directories. The app process exited normally. This supports the intended no-persistent-browser-profile behavior for this exact no-microphone run; it does not cover arbitrary app-data paths, model setup/downloads, speech inference, Windows-wide telemetry, or every page/cache path. An earlier attempt to terminate a hidden GUI process was not used as normal-close evidence; the visible rerun above is the valid close test.

## Observed behavior

- The Qt WebEngine profile is off the record, uses no HTTP cache, and does not persist cookies. Browser session state is intended to disappear when the process exits. The application does not provide password storage or autofill.
- Speech recognition runs locally. The continuous listener sends no audio to an application server. The audio-derived transcript and temporary waveform can be passed to the local D1 process for intent, action, and transcription-fidelity decisions.
- D1 requests are restricted to an HTTP endpoint on `127.0.0.1` and `/v1/systemone`. The client disables environment proxies, rejects redirects, and verifies the model identity of the local service before use.
- No first-party analytics, telemetry, or crash-upload implementation was found in the application source during this scan. This is a static source finding, not a network-capture result.
- User-requested browsing connects to the selected website and any resources or services that website uses. Lightbrowse is not a network sandbox and does not prevent a visited site from observing its own traffic.
- Local model provisioning downloads pinned D1/ASR/runtime assets from Hugging Face and GitHub after the user starts installation and accepts the D1 model terms. Those files persist in the model store under the application data directory; they are not browser cookies or browsing history.

## Release checks still required

- Capture network activity from the exact signed-or-unsigned release candidate on a clean Windows profile, including first launch, idle listening, local D1 inference, browsing, downloads, and shutdown. Confirm that no unexpected external request contains transcripts, page text, screenshots, credentials, or audio.
- Inspect the final package and its bundled third-party components for their own telemetry, update checks, crash reporting, and retention behavior.
- Verify that browser data is absent after shutdown and that model files remain only in the documented model store.
- Repeat the privacy checks after any packaging, Qt, Chromium, ASR, or inference-runtime change.

Until those checks pass, describe the privacy properties as source-level design and current test evidence, not as a verified property of a released installer.

## Exact current-source Windows package probe (2026-12-04, CI 47285156740)

The package built from `3ea455aba2f70bc3349bb1febe83daaa8e670178` passed the 20-second default-page probe with the microphone disabled. It closed normally and the sampler observed zero process-owned established TCP endpoints, zero UDP local endpoints, and zero files in the isolated app-data, model-store, and temporary roots. The executable SHA-256 is `ad2f1b25bed4941f0d2977260f2f337566706fcdb4096d8f020326ca7814a797` and Authenticode is `NotSigned`.

This adds exact-current-package startup evidence only. It does not observe active microphone listening, ASR/D1 inference, model provisioning, arbitrary page/resource requests, brief sockets, UDP remote destinations, TLS contents, other processes, or storage outside the monitored roots. The active-mode privacy gate remains open; repeat broader capture on a signed final candidate.

## 2026-12-04 exact Windows candidate idle probe (run 47168088865)

Windows workflow [47168088865](https://github.com/Unjuno/lightbrowse/actions/runs/47168088865), source commit `88afbc8ca93a00a2d06c1e87812c4858631724c5`, passed the packaged startup/install review and a 20-second default-page probe with `--no-microphone`. The probe's application-window close path exited with code 0 without forced termination. It sampled zero process-owned established TCP endpoints and zero UDP local endpoints, and found zero files before, during, or after launch in the isolated app-data, model-store, and temporary roots. The compact report and package inventory were downloaded to `D:/CodexData/Lightbrowse/windows-audit-47168088865/`.

The package inventory reports 592 files / 588,850,261 bytes. `main.exe` SHA-256 is `8bbe28979351e2b06db88115b9210a4aa418e67e998c18a341c6dae53d9deb49`; Authenticode is **NotSigned**. Hash-verified Qt WebEngine SDK and Qt/PySide corresponding-source materials were staged. The probe sampled endpoints every 250 ms and did not inspect UDP remote destinations, brief TCP connections, TLS contents, unrelated processes, browser page resources beyond the default page, microphone input, ASR/D1 inference, or model download. This closes only the exact candidate's narrow no-microphone idle/startup check; it is not the full privacy, redistribution, or release gate.

## 2026-12-04 latest exact-package idle probe (run 47172762000)

After the in-app license notice change, Windows review [47172762000](https://github.com/Unjuno/lightbrowse/actions/runs/47172762000) on source `09ca57daaea212b7dac7a251d5490b08b1aa6736` again passed the 20-second `--no-microphone` default-page probe. It sampled zero process-owned established TCP endpoints and UDP local endpoints, observed zero files before/during/after in the isolated app/model/temp roots, and closed normally with exit code 0. `main.exe` SHA-256 is `6001ae588f0f952fddea12738d4533f1c1d244ef79a10403775cf9b5ac5d6ede`; Authenticode remains **NotSigned**. Audit material is at `D:/CodexData/Lightbrowse/windows-audit-47172762000/`. Scope remains idle/no-microphone only and does not establish active-mode privacy or complete release readiness.

## Exact current CI package: no-microphone idle and isolated-storage probe (2026-11-30)

Downloaded the review artifact from [CI run 46396123159](https://github.com/Unjuno/lightbrowse/actions/runs/46396123159), artifact `15369698499`, for source commit `ca60c5f8da68c579eee9ebf0c3ac960d4e4f1faf`. The CI inventory contains 598 files / 714,324,696 bytes; an independent local size/SHA-256 walk matched all 598 files with zero missing, mismatched, or unlisted entries. `main.exe` SHA-256 is `563e6f173e51a3af597f146e2018e6ea09f51cf6b2318001aeb8fc704f0e7096`; Authenticode status is `NotSigned`. The local inventory and summary are preserved at `D:/CodexData/Lightbrowse/review-download-46396123159/`.

Launched that exact executable normally for 25 seconds with `--no-microphone`, using fresh isolated `APPDATA`, `LOCALAPPDATA`, and model-store paths. The application window ran and was closed through its normal window-close path; process exit code was 0. Before launch and after close, the three isolated roots contained zero files. Five process-owned remote HTTPS/443 endpoints were observed: `151.101.0.223`, `151.101.64.223`, `3.164.143.73`, `142.250.21.95`, and `167.99.21.118`. Reverse DNS identifies the CloudFront host for `3.164.143.73` and a Google host for `142.250.21.95`; the other three had no PTR answer at the time of the check. Since the default page is Python.org and websites load embedded resources, the socket sample alone cannot attribute every endpoint. No TLS payload/SNI capture was made. No microphone input, model inference, model download, or user-entered text was involved. Metadata-only process samples and empty file snapshots are stored outside the repository at `D:/CodexData/Lightbrowse/privacy-audit-46396123159/normal-launch-no-mic.json`.

This is exact-current-package evidence for a short no-microphone idle/startup path only. It does not cover continuous microphone listening, ASR/D1 inference, model downloads, multiple user-selected sites, browser downloads, TLS payload/SNI, Windows-wide telemetry, or all filesystem locations. The complete privacy gate remains **NOT CLEARED**; repeat the audit against the signed release candidate after the remaining modes and paths are covered.

## Exact package live microphone and local inference smoke (2026-11-30)

Reopened the same exact `main.exe` visibly, confirmed its 44.1 kHz listener and local D1 readiness, and used the USB condenser microphone with short Windows SAPI TTS routed to the physical High Definition Audio speaker. The smoke exercised continuous capture, local ASR, D1 intent/action selection, page interaction, and independent goal verification. The English prompt reached `https://www.python.org/downloads/` and its page title was verified; one Japanese instruction was misrecognized and conservatively held for clarification, with no navigation. A separate underspecified Japanese request also produced a clarification rather than a guessed search. The microphone was paused and the app closed normally after the test. No audio file was created.

This adds exact-package evidence that local audio capture/inference did not require a model download and that the tested short prompts were processed through the intended local path. This run did **not** record process network connections, TLS/SNI, payloads, or before/during/after storage snapshots, so it does not prove that no unexpected network or persistent data was produced during live inference. The full exact-package privacy gate remains **NOT CLEARED**.

## Exact latest Windows review artifact probe (2026-11-30)

Ran artifact `15349760332` from CI run `46355517947` (source commit `89496bf17aa0aea7f56576ce4c13719cbc9f3831`), whose extracted 595-file package independently matched the CI size/SHA-256 inventory. `main.exe` SHA-256 was `6873edcbac33e33e327820c811fa2d41e09e37f2910ea23bb5c92c8a3527e31d` and Authenticode reported `NotSigned`. The application source and dependencies were identical to the prior inspected source at `0161014`; intervening commits changed workflow and documentation only.

Launched the exact executable for a short normal startup probe with `--no-microphone`, using fresh isolated `LOCALAPPDATA`, `APPDATA`, and `LIGHTBROWSE_MODELS_DIR` directories. It loaded its default Python.org page and closed normally with exit code 0. Process-level sampling observed four remote HTTPS/443 endpoints: `142.251.24.95`, `151.101.0.223`, `3.164.143.32`, and `159.89.245.108`. `151.101.0.223` is among the current DNS answers for `www.python.org`; the other endpoints were not conclusively attributed to a hostname, and no packet payload or TLS SNI capture was performed. There was no microphone input, model/runtime, D1 inference, download, or user-supplied page text in this run. No files were created under the isolated app-data/model directories before or after exit; Windows did create empty `Microsoft/Windows/Caches` directory scaffolding under isolated `LOCALAPPDATA`.

This narrows the exact-package startup/storage evidence, but it is not the required full privacy gate. Idle microphone listening, real ASR/D1 inference, download behavior, multiple sites, payload inspection, Windows-wide telemetry, and a complete clean-profile scan remain untested. Release remains **NOT CLEARED**.

## 2026-12-03 current-source package startup probe (CI 47106554798)

Windows CI run [47106554798](https://github.com/Unjuno/lightbrowse/actions/runs/47106554798), source `3cfe7a9f9fa0ea98340952bbfc8bce30f5fca22e`, built `main.exe` SHA-256 `b62abed38c9bea6c3982c2e3d7da708d49801e4bda2950986a6a891d5474b028` (`NotSigned`). The exact packaged application ran for 20 seconds with the microphone disabled, exited normally (code 0), and the report recorded no process-owned established TCP endpoint, no local UDP endpoint, and no file under its isolated app/model/temp roots before, during, or after. The report is in audit artifact `lightbrowse-windows-audit-47106554798`.

This is only an idle, microphone-disabled package-startup check. It does not observe active microphone capture, ASR/D1 inference, model downloads, arbitrary browsing or page-resource traffic, TLS contents, transient connections, UDP remote destinations, other processes, or storage outside the monitored roots. It does not clear the full privacy gate; repeat a broader audit on the final signed candidate.

## 2026-12-05 Japanese source active-audio spot checks

Ran two short checks on source commit `21372fad96bb78b105068c08175c17dcc5911f9f` using Windows SAPI through the physical speaker into the selected USB microphone, production-routed ASR, local D1, and a local-only fixture. `ダウンロードのページを開いて` selected and executed one click; the independent browser verifier confirmed the Downloads fixture URL. `こんにちは。今日はいい天気ですね。` was ignored with no selected or executed action. Both processes exited normally. Each isolated app/temp root had 0 files before, during, and after; tracked ASR model files were unchanged. The positive run sampled one established TCP connection to `127.0.0.1:9932` (local D1); the non-command run sampled none. Neither run observed a UDP local endpoint. No transcript or waveform was persisted.

Reports are outside Git: `D:/CodexData/Lightbrowse/active-source-voice-audit-ja-v2-20261205/active-source-privacy-report.json` (SHA-256 `fd91e3ad103783b50bd2d0f17a7a6384fec1231596065ad788cb8bc529bb2e0c`) and `D:/CodexData/Lightbrowse/active-source-voice-audit-ja-negative-v2-20261205/active-source-privacy-report.json` (SHA-256 `31cca4c94c7c3ece4839292c7f3c137f774c273a545b872e991168cb2a67aa3d`). This is two synthetic source-tree spot checks, not human speech acceptance or exact-package privacy clearance. Socket sampling was every 250 ms and cannot rule out transient connections, UDP remote destinations, TLS contents, unrelated process traffic, or writes outside the isolated roots. The complete active-use privacy gate remains **NOT CLEARED**.
