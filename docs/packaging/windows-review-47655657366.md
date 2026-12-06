# Windows review build 47655657366

Date: 2026-12-06. Successful Windows review for PR head `1f51e76b4182e3eafbdbf731ef4e62e6e518340a`; the exact Windows workflow checkout and package source is `12dfad6f201be7117471c602f341d6479eeec3df`. This is a review build, not a public release.

## Verified

- Locked Windows source suite: **748 tests passed**.
- The packaged WebEngine/render smoke, clean-folder launch, empty-model-store first-run UI smoke, per-user install/launch/uninstall, license-material checks, and exact corresponding-source bundle generation/upload passed.
- The package contains **592 files / 589,205,414 bytes**. `main.exe` SHA-256: `a9cb87eb8cae38511023ad8ac50704ad8cb1a7999bed75e6afc019d1bcb4b1bd`.
- Authenticode is **NotSigned**.
- The audit indexes 90 notice/license materials and 115 native PE files. I independently checked all 90 indexed license/material paths, sizes, and SHA-256 values: **90/90 matched**. This verifies integrity, not license applicability or redistribution rights.
- Exact corresponding-source artifact `15991011693`: **711,832,916 bytes**, expires **2027-01-05**. It includes the exact first-party checkout, eight pinned Qt/PySide/Qt module source archives, and package notices.
- Review package artifact `15990492423`: **589,430,284 bytes**, expires **2026-12-13**. Audit artifact `15990741678`: **749,847 bytes**, expires **2027-01-05**.

Artifacts: [Windows workflow](https://github.com/Unjuno/lightbrowse/actions/runs/47655657366), [review package](https://github.com/Unjuno/lightbrowse/actions/runs/47655657366), [audit and corresponding source](https://github.com/Unjuno/lightbrowse/actions/runs/47655657366).

## Exact-package privacy probe limits

The 20-second exact-package probe disabled the microphone, used the default page, and closed normally. It sampled no process-owned TCP/UDP-local endpoints and found no files in the monitored isolated application/model/temp roots. It does **not** cover active microphone capture, ASR/D1 inference, model download, browsing, transient connections, UDP remote destinations, TLS contents, or storage outside the monitored roots. It is not active-use privacy clearance or proof of clean-profile model provisioning.

## Local artifact spot-check

The downloaded 589,430,284-byte artifact was extracted and checked locally. The package contains 592 files; `main.exe` matches the CI SHA-256 above, and Windows reports Authenticode **NotSigned**. The package-license verifier matched all **90** indexed materials and their references (37 Python components, 60 license-file references). The packaged UI launched and loaded `https://example.com/` with the `Example Domain` document. For this isolated launch, the microphone stayed unavailable: the UI reported that the local speech-recognition model was missing. No files were found after close in the isolated roaming AppData, LocalAppData, or TEMP roots. The model-install dialog disclosed a 2.17 GB D1 Omni download, original-language Japanese/English input to local D1, and the LFM Open License's commercial-use limit; the download was cancelled without accepting the license.

On a second launch, `llama-server.exe` was observed listening on loopback `127.0.0.1:9932` while D1 showed `loading`. After closing Lightbrowse, that listener disappeared; only TCP `TIME_WAIT` entries remained. An unexpected listener PID had appeared after the first close and was manually stopped, but its process identity was not captured and the behavior did not recur in this controlled repeat. Treat shutdown cleanup as **not fully resolved**. No external endpoints or UDP remote addresses were sampled during either manual launch, so this is not active-use privacy clearance.

## Still open

Held-out human Japanese/English speech acceptance, exact-package active-microphone privacy, packaged clean-profile model download and inference, component-specific redistribution/relink clearance, a durable corresponding-source offer, and trusted signing remain open. The package is unsigned and is not approved for public distribution.

## 2026-12-07 exact-package microphone follow-up

The pinned faster-whisper-base verifier snapshot was absent from the isolated model store used for the previous package UI probe. It was downloaded to an external development model store (Hugging Face `Systran/faster-whisper-base`, pinned revision `ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66`; model-card license MIT) and all three configured ASR resolvers (small primary, base verifier, Japanese Reazon) resolved successfully there. This does not establish that the packaged first-run flow downloads/provisions these snapshots.

The source setup script already requested both pinned multilingual Whisper snapshots, but did not verify that the model hub returned the required files before printing that each was ready. On 2026-12-07, the script was changed to reject an incomplete snapshot and a regression test was added for that failure. The current full source suite passes **750 tests**; this is later source than the reviewed executable above. A new Windows package run and exact-package provisioning check have not yet been performed.

The exact review executable was relaunched with that external store and D1 reached `model ready`; the UI reached `Microphone: listening (44100 Hz)`. The first test used the system-default input; Windows showed approximately 0.2% RMS and no request. After pausing, selecting `マイク (USB Condenser Microphone) — Windows WASAPI`, and resuming, a physical speaker TTS replay could not be completed as a reliable test; no browser request or page action was observed. The app was closed and process PID 38820 was stopped after its close control did not take effect; afterward no process remained on loopback port 9932. This is not a passing acoustic test. It indicates the packaged device-selection/waiting path needs a controlled repeat, and the close-control behavior also needs investigation. No external endpoints were sampled; active-use privacy remains open.
