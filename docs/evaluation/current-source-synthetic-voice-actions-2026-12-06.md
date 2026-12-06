# Current-source synthetic voice action regression (2026-12-06)

## Scope

This regression exercised the production continuous-listener input path, routed ASR, local D1 action selection, browser action boundary, and independent page-state verifier with generated SAPI speech. It is synthetic TTS regression evidence only; it is not held-out human speech, command-semantic acceptance, or a conversational false-activation estimate.

- Product source: `76c2f9c38bc6a9db849fa6a123dd017792d683bb`.
- D1: local D1 Omni 2B Q8_0, CPU backend, loopback endpoint `http://127.0.0.1:9932/v1/systemone`.
- ASR: production routed recognizer using local English and Japanese model assets.
- English TTS voice: Microsoft Zira Desktop (`en-US`). Japanese TTS voice: Microsoft Haruka Desktop (`ja-JP`).
- Audio was replayed as 16 kHz mono PCM through the app's in-memory microphone stream; it was not saved into the repository.
- Generated audio and detailed machine results remain outside Git at `D:/CodexData/Lightbrowse/synthetic-voice-search-v1-20261206/`.

## Results

| Language | Task | Recognized request | Selected browser action(s) | Independent result | Input-to-result |
|---|---|---|---|---|---:|
| English | YouTube search | “Search YouTube for cat videos.” | navigate | Requested YouTube search URL/query verified | 12.5 s |
| Japanese | YouTube search | “YouTubeで猫の動画を検索して” | navigate | Requested YouTube search URL/query verified | 14.4 s |
| English | Search-field dictation | “Enter cat videos into the search box.” | click, type_text | Exact field value independently verified | 9.2 s |
| Japanese | Search-field dictation | “検索欄に猫の動画と入力して” | click, type_text | Exact field value independently verified | 11.1 s |
| English | Link navigation | “Open the Python downloads page.” | click | URL and independent goal verified | 8.2 s |
| Japanese | Link navigation | “Pythonのダウンロードページを開いて” | click | URL and independent goal verified | 9.7 s |

All **6/6** synthetic positive tasks passed their task-specific independent checks. These are six fixed prompts, one execution each; they do not meet the human evaluation sample size or held-out criteria.

## Fix discovered during the regression

An English dictation task and its Japanese counterpart initially executed the intended click and exact text entry, but then stopped because the independent field verifier had not received the D1 audio approval from the preceding step. The original utterance had already passed D1's intent and transcript-fidelity checks; the approval state was dropped when the planner resumed after an intermediate click.

The fix retains the original audio for a follow-up exact-value preflight when ASR needs review, while not attaching that audio again to ordinary next-action selection. When the transcript passed the fidelity gate, only an exact value parsed from that approved utterance is marked as approved for the independent field check. Added a regression that failed before the fix and passed afterward.

## Verification and limits

- Focused planner regressions: **3 passed**.
- Full test suite on this source: **715 passed, 134 subtests passed**.
- The six positive results above use generated speech and bounded YouTube/local fixture tasks. They do not test human command accuracy, human conversation/noise false activation, arbitrary-site form behavior, or acoustic speaker-to-microphone performance.
- Qt offscreen runs logged GPU-context fallback warnings; all six scripted tasks still completed successfully. A visible packaged-app GPU/audio check remains part of release review.
- Human Japanese/English positive-command acceptance and the exact-package active-use privacy, redistribution/source, clean-machine install, and trusted-signing gates remain open. Public release is **NOT READY**.
