# Lightbrowse

Lightbrowse is being built as a local, single-window browser operated through ordinary spoken goals. Its intended decision maker is Liquid AI D1 Omni: the app presents the current observation and available typed actions, D1 selects one, and the browser validates and executes that exact selection.

This repository is under active implementation. See the [documentation map](docs/README.md), [system specification](docs/specification.md), [architecture overview](docs/architecture/system-overview.md), and [current release evidence](docs/evaluation/current-status.md); the release gates are not yet met.

Unless a file says otherwise, Lightbrowse's first-party source code is licensed under [Apache-2.0](LICENSE). This license does not replace the separate terms for Qt, Chromium, model weights, or other third-party components. The current Windows executable is not cleared for distribution; see the [license and notice review](docs/packaging/license-review.md) and [Windows code-signing policy](docs/packaging/code-signing-policy.md).

## Development setup

See the [script index](scripts/README.md) for setup, packaging, and evaluation tools.

Windows 11 and CPython 3.14.10 are the currently verified Windows baseline; the source declares compatibility with CPython 3.11–3.14. A microphone is needed for voice input. Install into a project-local virtual environment:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

Model weights and local runtime files belong in `.models/` and are intentionally ignored by Git. D1 Omni uses the local `llama.cpp` `/v1/systemone` typed-choice API; its response is a discrete choice, not generated prose. The app must not silently substitute a rule-based action when D1 is unavailable or returns an invalid choice.

The provisional default is D1 Omni 2B Q8_0 because the 600M candidate made false page-action choices on exposed Japanese speech diagnostics. Provision the pinned 2B weights, multimodal projector, and model license with:

```powershell
.\.venv\Scripts\python.exe scripts\download_d1_2b.py
```

The downloader resumes partial transfers, verifies both GGUF files and the exact license text by SHA-256, and places the license under `.models/d1-omni-2b/`. The two weight files total about 2.17 GB. A recent local Qt form/media fixture run passed 5/5 with 2B; single-action decisions took about 12-13 seconds and a two-field task took about 55 seconds. The 600M comparison took about 8 seconds per decision but passed only 3/5 and chose web search for two form requests. These are small diagnostic samples, not held-out browser accuracy or a general latency benchmark. To run the 600M comparison model explicitly, set `LIGHTBROWSE_D1_MODEL=600m`. The model uses Liquid AI's LFM Open License v1.0. It permits redistribution subject to its notice and license conditions; commercial use by a legal entity with annual revenue of USD 10 million or more is not granted by that license. This conditional model license is separate from Lightbrowse's project license. The app and dependency bundle still require a complete compatibility and notices review before release. Review the [model card](https://huggingface.co/LiquidAI/d1-Omni-2B) and [pinned model license](https://huggingface.co/LiquidAI/d1-Omni-2B-GGUF/blob/36707287af55fc9ab03e34bda6a6cc82075499b1/LICENSE).

The model store defaults to `.models/` beside the source checkout. A standalone Windows build defaults to `%LOCALAPPDATA%\Lightbrowse\models`, outside the application folder so it remains writable; `LIGHTBROWSE_MODELS_DIR` can override it. The same store holds D1 weights/projector, the llama.cpp runtime, and ASR cache. In the standalone app, select **Install local AI models**, review the D1 terms, and choose **Accept and download**. The app shows setup progress and starts D1 and microphone listening after all pinned assets are verified. The downloads require a network connection and several gigabytes of free storage. For a source checkout, use:

```powershell
$env:LIGHTBROWSE_MODELS_DIR = 'D:\LightbrowseModels'
.\.venv\Scripts\python.exe scripts\setup_windows_models.py --model-dir $env:LIGHTBROWSE_MODELS_DIR
```

The runtime setup verifies the pinned Windows CPU archive and the matching llama.cpp MIT license before installing them under the model store. An existing hash-verified runtime is backfilled with its license if it is missing; a modified license is rejected. The ASR setup caches the pinned model for local loading at startup. Launch Lightbrowse from the same PowerShell session so it inherits the model-store path.

Before the combined setup script downloads anything, it displays the D1 Omni LFM Open License v1.0 conditions and asks you to type `ACCEPT`. Declining exits before downloading the runtime or any model. For a non-interactive setup, pass `--accept-d1-license` only after reviewing the full license linked above; the flag is an explicit acceptance. The D1 weights are about 2.17 GB, in addition to the local ASR and runtime assets.

The local multilingual speech recognizer detects Japanese or English. D1 receives both languages in their original form. A local Japanese→English translation bridge is retained as an experimental evaluation utility but is not part of the default browser path. Speech is transcribed locally and shown in the editable field. **Hands-free voice control is enabled by default:** clear Japanese or English speech is sent automatically to local D1 without pressing Run. D1 decides whether it is a browser request and chooses each browser action; empty, unclear, or low-quality recognition remains editable and does not dispatch. Before D1-selected speech-derived text is typed, searched, or opened as a URL, D1 compares the exact proposed value with the original in-memory audio. If it cannot confirm the value, Lightbrowse asks for correction and does not perform that page change. Turn off **Hands-free voice control** to review and explicitly submit the transcript instead. Typed requests go directly to D1. Physical microphone trials show inconsistent Japanese and English recognition, and the held-out release gates are not met.

The microphone selector lists available system inputs, including separate Windows MME, DirectSound, and WASAPI endpoints when exposed by PortAudio. Lightbrowse captures at the selected device's native rate and resamples in memory for VAD/ASR. Pause listening before changing the selected device; no audio or device choice is persisted.

The setup command downloads pinned faster-whisper-small and ReazonSpeech Japanese ASR weights into the model store's `asr/` directory. Whisper detects the language and handles English. Japanese speech is transcribed by Whisper and cross-checked with ReazonSpeech K2 v2. If the Japanese transcripts differ, hands-free mode sends both hypotheses and the in-memory audio to local D1 for a separate intent and value check. D1 may use a candidate only after comparing the exact proposed value with the original audio; if it cannot validate one, Lightbrowse asks the user and performs no page change. If the cross-check itself fails, the transcript stays editable and is not automatically submitted. Both recognizers run locally on CPU. When the microphone starts, Lightbrowse opens only the locally provisioned files. Run model setup before the first launch. Captured audio is transcribed locally.

To use the smaller, faster base model for language detection and English transcription, set `LIGHTBROWSE_ASR_MODEL=base` in the same PowerShell session used for setup and launch. Japanese still uses Whisper plus the ReazonSpeech cross-check. For an existing model store, rerun the ASR download steps:

```powershell
$env:LIGHTBROWSE_ASR_MODEL = 'base'
.\.venv\Scripts\python.exe scripts\download_asr.py --model-dir $env:LIGHTBROWSE_MODELS_DIR
.\.venv\Scripts\python.exe scripts\download_reazon_asr.py --model-dir $env:LIGHTBROWSE_MODELS_DIR
```

Use `LIGHTBROWSE_ASR_MODEL=small`, or clear the variable, to return to the default.

Run the automated suite with:

```powershell
.\.venv\Scripts\python -m unittest discover -v
```

The Windows dependency lock includes the pinned pytest development runner so a fresh locked environment can also run the suite with `.\.venv\Scripts\python -m pytest -q`.

The currently verified Windows CPU dependency set is recorded in `requirements-lock-win.txt` and was clean-installed and tested on CPython 3.14.10; the full suite also passes on CPython 3.11.9. The lock installs the project with `-e .`; refresh it only after a clean install and the full suite.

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

## Repository map

- `lightbrowse/` — browser app, speech and model integration, action loop, and goal verification.
- `tests/` — automated unit and integration tests; start with the [test index](tests/README.md).
- `scripts/` — setup, packaging, audits, and evaluation tools; start with the [script index](scripts/README.md).
- `docs/` — product specification, architecture, evaluation evidence, and release reviews; start with the [documentation map](docs/README.md).
- `licenses/` — first-party license and staged third-party license materials. Review the [redistribution status](docs/packaging/license-review.md) before packaging.
- `pyproject.toml`, `uv.lock`, and `requirements-*.txt` — project metadata and pinned Windows development/build environments.
- `AGENTS.md` and `.codex/agents/` — repository work instructions and Codex agent configurations.
- `ROADMAP.md` — implementation milestones; release evidence and acceptance status live in `docs/evaluation/current-status.md`.

Keep model weights in ignored `.models/`, and keep participant recordings, consent records, and full evaluation traces outside the Git checkout.
