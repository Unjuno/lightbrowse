# Lightbrowse

Lightbrowse is being built as a local, single-window browser operated through ordinary spoken goals. Its intended decision maker is Liquid AI D1 Omni: the app presents the current observation and available typed actions, D1 selects one, and the browser validates and executes that exact selection.

This repository is currently under active implementation. See [the system specification](docs/specification.md) and [current evidence](docs/evaluation/current-status.md); the release gates are not yet met.

Unless a file says otherwise, Lightbrowse's first-party source code is licensed under [Apache-2.0](LICENSE). This license does not replace the separate terms for Qt, Chromium, model weights, or other third-party components. The current Windows executable is not cleared for distribution; see the [license and notice review](docs/packaging/license-review.md).

## Development setup

Windows 11, Python 3.11 or later, and a microphone are the current development baseline. Install into a project-local virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

Model weights and local runtime files belong in `.models/` and are intentionally ignored by Git. D1 Omni uses the local `llama.cpp` `/v1/systemone` typed-choice API; its response is a discrete choice, not generated prose. The app must not silently substitute a rule-based action when D1 is unavailable or returns an invalid choice.

The provisional default is D1 Omni 2B Q8_0 because the 600M candidate made false page-action choices on exposed Japanese speech diagnostics. Provision the pinned 2B weights, multimodal projector, and model license with:

```powershell
.\.venv\Scripts\python.exe scripts\download_d1_2b.py
```

The downloader resumes partial transfers, verifies both GGUF files and the exact license text by SHA-256, and places the license under `.models/d1-omni-2b/`. The two weight files total about 2.17 GB. The 2B CPU path works but had about 23 seconds mean D1 checker/planner latency on a small exposed diagnostic set; GPU timing is much faster but is not representative of CPU-only users. To run the 600M comparison model explicitly, set `LIGHTBROWSE_D1_MODEL=600m`. The model uses Liquid AI's LFM Open License v1.0. It permits redistribution subject to its notice and license conditions; commercial use by a legal entity with annual revenue of USD 10 million or more is not granted by that license. This conditional model license is separate from Lightbrowse's project license. The app and dependency bundle still require a complete compatibility and notices review before release. Review the [model card](https://huggingface.co/LiquidAI/d1-Omni-2B) and [pinned model license](https://huggingface.co/LiquidAI/d1-Omni-2B-GGUF/blob/36707287af55fc9ab03e34bda6a6cc82075499b1/LICENSE).

The model store defaults to `.models/` beside the source checkout. A standalone Windows build defaults to `%LOCALAPPDATA%\Lightbrowse\models`, outside the application folder so it remains writable; `LIGHTBROWSE_MODELS_DIR` can override it. The same store holds D1 weights/projector, the llama.cpp runtime, translation weights, and ASR cache. In the standalone app, select **Install local AI models**, review the D1 terms, and choose **Accept and download**. The app shows setup progress and starts D1 and microphone listening after all pinned assets are verified. The downloads require a network connection and several gigabytes of free storage. For a source checkout, use:

```powershell
$env:LIGHTBROWSE_MODELS_DIR = 'D:\LightbrowseModels'
.\.venv\Scripts\python.exe scripts\setup_windows_models.py --model-dir $env:LIGHTBROWSE_MODELS_DIR
```

The runtime setup verifies the pinned Windows CPU archive before installing it. The ASR setup caches the pinned model for local loading at startup. Launch Lightbrowse from the same PowerShell session so it inherits the model-store path.

Before the combined setup script downloads anything, it displays the D1 Omni LFM Open License v1.0 conditions and asks you to type `ACCEPT`. Declining exits before downloading the runtime or any model. For a non-interactive setup, pass `--accept-d1-license` only after reviewing the full license linked above; the flag is an explicit acceptance. The D1 weights are about 2.17 GB, in addition to the local ASR, translation, and runtime assets.

The current speech path uses a local Japanese→English translation bridge before D1. To use the default checkout-local store, download its CTranslate2 weights with:

```powershell
.\.venv\Scripts\python scripts\download_translation_model.py
```

This fetches `gaudi/opus-mt-ja-en-ctranslate2` (the Hugging Face model card lists Apache-2.0) into ignored `.models/` unless `--model-dir` is provided. Speech is transcribed locally and shown in the editable field. After a short correction window, the current transcript is automatically sent through D1; users can edit, clear, cancel, or submit immediately. For automatically submitted microphone speech, D1 first decides whether the utterance is a browser request; a negative decision asks for clarification without selecting a page action. This is a D1 decision, not a deterministic rule-based intent filter or fixed vote count. D1 then chooses the browser action, clarification, or completion proposal. Typed requests go directly to D1. This path remains under evaluation and does not meet the held-out release gate.

The microphone selector lists available system inputs, including separate Windows MME, DirectSound, and WASAPI endpoints when exposed by PortAudio. Lightbrowse captures at the selected device's native rate and resamples in memory for VAD/ASR. Pause listening before changing the selected device; no audio or device choice is persisted.

The setup command downloads the pinned `Systran/faster-whisper-base` weights into the model store's `asr/` directory. When the microphone starts, Lightbrowse opens only the locally provisioned files. Run model setup before the first launch. Captured audio is transcribed locally.

To try the slower, higher-accuracy small model, set `LIGHTBROWSE_ASR_MODEL=small` in the same PowerShell session used for setup and launch. For an existing model store, only the ASR download needs to be rerun:

```powershell
$env:LIGHTBROWSE_ASR_MODEL = 'small'
.\.venv\Scripts\python.exe scripts\download_asr.py --model-dir $env:LIGHTBROWSE_MODELS_DIR
```

Use `LIGHTBROWSE_ASR_MODEL=base`, or clear the variable, to return to the default.

Run the automated suite with:

```powershell
.\.venv\Scripts\python -m unittest discover -v
```

The currently verified Windows CPU dependency set is also recorded in `requirements-lock-win.txt` for Python 3.11. The lock installs the project with `-e .` and is environment-specific; refresh it only after a clean install and the full suite.

An experimental Windows standalone build can be produced with `scripts\build_windows.ps1`; see [Windows packaging notes](docs/packaging-windows.md). It excludes all local model/runtime assets and is not cleared for redistribution.

For headless Qt WebEngine test runs, disable GPU compositing to avoid intermittent white captures from the offscreen renderer:

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QTWEBENGINE_CHROMIUM_FLAGS = '--disable-gpu --disable-gpu-compositing'
.\.venv\Scripts\python -m unittest discover -s tests -v
```

By default, the app starts its local 2B server on `127.0.0.1:9932`, restricted to loopback and localhost CORS origins. D1 requests are restricted to a loopback `/v1/systemone` URL; the HTTP client disables environment proxies and rejects redirects so local inference requests cannot be forwarded through those mechanisms. This port avoids colliding with an older 600M server on 9931 in the development setup. Lightbrowse verifies the model identity of an already-running server before use and stops with an error if another model is occupying 9932. For evaluation with another already-running local llama.cpp D1 server, set `LIGHTBROWSE_D1_ENDPOINT` to its loopback `/v1/systemone` URL, for example:

```powershell
$env:LIGHTBROWSE_D1_ENDPOINT = 'http://127.0.0.1:55218/v1/systemone'
.\.venv\Scripts\python.exe -m lightbrowse.app
```

When this variable is set, Lightbrowse checks the configured server but does not start, stop, or manage that external process. Non-loopback URLs and non-`/v1/systemone` paths are rejected. This is an evaluation hook; D1 weights are not bundled, and current latency and held-out accuracy have not met release criteria.

Run a Hugging Face speech sample through local ASR and then D1 against a harmless synthetic two-link browser fixture. The `navigate` and `ask_user` modes measure a D1 decision only and never execute it:

```powershell
.\.venv\Scripts\python scripts\hf_audio_d1_smoke.py C:\path\to\sample.mp3 --expected ask_user
```

Use `--expected navigate` for an explicitly actionable search instruction. Both decision-only modes leave the browser page untouched. The form-action smoke exercises local searchbox, select-option, and contenteditable fixtures; navigation is blocked by the harness:

```powershell
.\.venv\Scripts\python scripts\d1_form_action_smoke.py
```

The sample should be unrelated to browser use, so the expected model choice is `ask_user`; the script does not open the microphone. Start the local D1 `/v1/systemone` server first. This single negative smoke and the test suite do not satisfy the held-out voice/browser gates. See [current evidence](docs/evaluation/current-status.md) for known failures and remaining release requirements.
