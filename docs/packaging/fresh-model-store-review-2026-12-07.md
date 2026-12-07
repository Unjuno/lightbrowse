# Fresh model-store provisioning review

Date: 2026-12-07 JST. This is a source-level first-run provisioning check, not an exact-package acceptance or a release approval.

## Verified in an initially empty store

The tested root was `D:/CodexData/Lightbrowse/fresh-model-provision-20261207/models`; it did not exist before the run. Using the same pinned source provisioners copied into the Windows package:

- `scripts/download_asr.py` downloaded both pinned multilingual Whisper snapshots. The small model revision is `536b0662742c02347bc0e980a01041f333bce120`; the base verifier revision is `ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66`. All four required files (`model.bin`, `config.json`, `tokenizer.json`, `vocabulary.txt`) were present in each snapshot.
- `scripts/download_reazon_asr.py` downloaded Japanese ReazonSpeech K2 v2 revision `291488c8151be24d7da4bf7af26e533fad96e407`; all four required ONNX/token files were present.
- `scripts/download_windows_runtime.py --backend cpu` installed llama.cpp b12651. Its archive marker matches the pinned SHA-256 `b2d794fa7587aba29f654d717ff9b73e31caeabf50a7766692903008bbe0855d`; `LICENSE-llama.cpp` matches `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d`.
- Total provisioned content in that store: **70 files / 860,396,214 bytes** (ASR plus CPU runtime).
- The application ASR resolvers found the exact three snapshots. Production recognizer adapters initialized all three from that store with `local_files_only=True`: faster-whisper small (1.72 s), faster-whisper base verifier (0.46 s), and Reazon Japanese ONNX (4.41 s). This verifies local loadability, not transcription quality or the microphone path.

The focused source tests `tests.test_download_asr` and `tests.test_setup_windows_models` passed (6 tests). Their setup orchestration cases use stubbed downloader subprocesses; the real ASR and CPU-runtime acquisition described above was run separately against the initially empty external store.

For a tiny offline smoke, Windows SAPI generated one English and one Japanese prompt and the production `LanguageRoutedSpeechRecognizer` processed the WAVs from this store. English text matched exactly (“Open the Python downloads page”). Japanese was detected as Japanese and returned the intended phrase, but normalized the English name “Python” to katakana “パイソン”; this was not an exact-text match. Each is one synthetic utterance, not an accuracy estimate, browser action, or held-out human-speech result. Raw WAVs are outside Git in the external model-store directory.

The same two WAVs were then replayed in memory through `scripts/live_tts_microphone_smoke.py`, using this fresh ASR store, the previously provisioned local D1/runtime store, the production voice listener and D1, and a local-only navigation fixture. Both languages reached the fixture's Downloads anchor with one D1-selected click and the independent verifier confirmed the goal. English completed in 25.7 s; Japanese completed in 57.5 s. D1 classified both as explicit requests and matched their audio to the transcript (English match probability 0.899; Japanese 0.855), including the Japanese Python/パイソン transcript difference. No live microphone or public website was used. This is two targeted synthetic development smokes; it does not satisfy held-out human-speech acceptance or clean-profile D1 provisioning.

Two additional Windows SAPI greetings were replayed through the same production listener and D1 against a local fixture. English “Hello, how are you?” and Japanese “こんにちは。今日はいい天気ですね。” were both classified `not_browser_request`; each produced **zero selected and executed browser actions**. The Japanese utterance required ASR review because the recognizers disagreed; D1 still classified it as non-actionable on both checks. Across these four targeted synthetic cases, both positive tasks passed their local goal verifier and both negative controls took no action. This is only a smoke/regression sample, not an estimate of false-activation rate.

## D1 and scope limits

The automated setup sequence still prompts for explicit D1 Omni LFM Open License v1.0 acceptance before any model/runtime downloads. The D1 weights and projector were not downloaded into this fresh store and the terms were not accepted as part of this check. Therefore this does **not** verify complete end-user model setup, D1 inference from a clean profile, the packaged setup UI, or active-use privacy. The model store is outside Git at `D:/CodexData/Lightbrowse/fresh-model-provision-20261207/`.

The Windows package and corresponding-source workflow evidence remains in [review 47696582360](windows-review-47696582360.md). Human bilingual speech acceptance, active-use package privacy, complete license/relink review, durable source delivery, and trusted signing remain open.
