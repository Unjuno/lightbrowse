# Fresh local model-store provisioning and structural smoke

This is a development smoke report, not a release acceptance report.

## Provisioning

Provisioned the Windows CPU model stack into a previously absent, isolated store at `D:/CodexData/Lightbrowse/first-run-model-provision-6d791b5` using `scripts/setup_windows_models.py --accept-d1-license`. No repository-local or prior model store was changed. The provisioner verified the pinned D1 model, projector, license text, ASR assets, and runtime.

| Store area | Files | Bytes |
| --- | ---: | ---: |
| D1 Omni 2B Q8_0, projector, license | 3 | 2,172,355,854 |
| ASR assets | 16 | 794,471,713 |
| CPU llama.cpp runtime | 54 | 65,924,501 |

D1 model SHA-256: `aedf1a7c341b4281979423dbc39e9c3d3ad1da8834156c8e75af5399ca3b0861`.

## Model-led browser path

With `LIGHTBROWSE_MODELS_DIR` pointing to that new store, ran `scripts/transcript_simulation_smoke.py` against the production transcript → local D1 → Qt WebEngine → independent-goal-verifier path. Each case used a local fixture; external navigation and form submission were blocked. Results:

| Case | Result | Actions | Goal verified |
| --- | --- | ---: | --- |
| Japanese local navigation | completed | 1 | yes |
| English natural navigation | completed | 1 | yes |
| Japanese form entry | completed | 1 | yes |
| Japanese form entry with injected transient failure | recovered and completed | 2 | yes |
| English scroll to bottom | completed | 1 | yes |
| Unrelated Japanese speech text | ignored | 0 | no completion claimed |

All selected actions carried D1 response provenance. The navigation case ran in 2.499 seconds; the other positive cases took 1.877–2.507 seconds, and the unrelated-text case took 0.550 seconds. These timings are incidental smoke measurements, not optimization targets or a statistically meaningful benchmark.

The inputs were injected after ASR. This verifies a fresh-store model startup and the decision/action/verifier structure, but it does not test actual ASR output, acoustic fidelity, or the physical microphone. These six cases are development checks, not held-out acceptance. The previous 50-task browser and 30-task recovery thresholds remain separate gates.

## Synthetic audio through the production recognizer

Replayed existing generated Japanese and English PCM WAVs through the in-memory input stream, production routed ASR, local D1, Qt fixture, and independent verifier, using the fresh external model store. Japanese passed with one click and exact fixture verification (16.7 s); English passed in hands-free dispatch mode with one click and exact fixture verification (14.4 s). The Japanese and English conversational WAVs were both ignored in hands-free mode, with zero browser actions (11.2 s and 11.1 s). These are four bounded synthetic regressions, not human speech evaluation. No WAV or raw transcript was saved by these runs.

The physical speaker-to-microphone checks used USB microphone input 27 and the High Definition Audio speaker endpoint. A first attempt through the Windows default input measured 0.2% RMS, below the gate, and correctly executed no action. With explicit device routing, the positive Japanese request passed only through the transcript-review/manual-submit path (one click, exact destination verified, 13.0 s); the positive English request passed in hands-free mode (one click, exact destination verified, 11.1 s). Japanese and English conversational speech were both ignored in hands-free mode with zero browser actions (8.4 s and 8.8 s). A separate Japanese hands-free positive run asked for clarification and performed zero actions (27.8% RMS, 11.3 s). Therefore these tests show the physical audio path is connected and fail-closed, but **Japanese positive hands-free dispatch is not yet demonstrated**. The generated-WAV replay bypasses the speaker/microphone acoustic path; a human microphone evaluation also remains open.

### Japanese hands-free repeatability spot-check

Repeated the same Japanese SAPI navigation prompt through the explicitly routed physical speaker/microphone path five times. Four observed runs completed the one-click fixture navigation and independent URL check; one asked for clarification and took no action. Captured input levels were 24.8–29.3% RMS. In three successful diagnostic runs, D1's browser-intent probabilities were 0.839–0.850 and transcript-fidelity probabilities were 0.730–0.823; the next-action choice was the same named link each time. The failed run's decision details were not captured, so this does not localize its cause. This repeated single prompt is only a variability check, not a representative sample or pass-rate estimate. No raw transcript or audio was saved.

### D1 sampling versus captured-audio variation

The bundled llama.cpp 12651 server defaults to random seed (`-1`) and temperature `0.80`; the production command line does not override those values. Started an isolated loopback D1 server with temperature `0` and seed `42` for a controlled comparison. The exact same generated Japanese PCM input produced identical intent, fidelity, and next-action probabilities across three runs and reached the fixture each time (click probability `0.7141`). No product setting was changed.

With that deterministic server, three fresh physical SAPI→USB-microphone captures of the same prompt produced one verified navigation, one ignored utterance, and one clarification. Input RMS was 23.0–26.0%. Thus fixed sampling makes identical model input reproducible, while changes in captured speech/ASR still affect hands-free decisions. Do not infer that deterministic sampling alone meets Japanese voice acceptance; use disjoint speech cases when evaluating any inference configuration change.

The voice smoke harness previously defaulted to the checkout's `.models/asr` even when the application was configured with `LIGHTBROWSE_MODELS_DIR`. It now resolves its default ASR store from the same application model directory; a regression test covers both environment-based defaults and explicit overrides. The focused harness suite passed 5 tests and the voice-evaluation suite passed 52 tests.

No raw audio or transcript was saved. The application run used only local test pages. The Windows package remains an unsigned review build; this source-level model-store check does not prove clean packaged installation, active-use privacy, redistribution clearance, or release readiness.
