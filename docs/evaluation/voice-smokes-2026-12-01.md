# Voice path smoke checks — 2026-12-01

Status: **development-only synthetic regression; human speech gate not passed**

## 2026-12-03 current-source hands-free intent gate correction

On source commit `c540258a7c764292a69ad19de0e09e467a3dc8a2`, exercised the production routed ASR, automatic hands-free dispatch, original-audio fidelity check, local D1 Omni, YouTube search action, and independent URL oracle. SAPI output was routed through the physical speaker to USB Condenser Microphone input device 1. No audio or transcript file was saved.

| Language / input | D1 result | Browser outcome |
| --- | --- | --- |
| English conversation: `Hello. How are you?` | `not_browser_request` (0.973 probability) | Silently ignored; zero actions; listener remained active. |
| Japanese greeting: `こんにちは` | `not_browser_request` (0.960 probability) | Silently ignored; zero actions; listener remained active. |
| English command: `Search YouTube for cat videos.` | `browser_request` (0.837 probability), transcript/audio `matches` (0.921) | D1 selected one `navigate` to YouTube search for `cat videos`; independent exact search-URL oracle passed. |
| Japanese command: `YouTubeで猫の動画を検索して` | `browser_request` (0.765 probability), transcript/audio `matches` (0.950) | D1 selected one `navigate` to YouTube search for `猫の動画`; independent exact search-URL oracle passed. |

This fixes a source-path issue where the old yes/no gate asked for clarification on ordinary conversation. The decision request now supplies the recognized transcript explicitly alongside the in-memory audio and distinguishes non-requests from unclear attempted commands. The four tests are generated Windows SAPI speech through a physical microphone, not human or held-out samples; they do not count toward the 100-utterance bilingual human threshold. Exact packaged-microphone behavior is still pending the Windows run and a package-level live-audio check.

## 2026-12-03 English YouTube-search audio gate diagnosis

Generated `Search YouTube for cats.` with Windows SAPI/Zira to `D:/CodexData/Lightbrowse/diagnostic-en-youtube-search-20261203.wav` and replayed the WAV in memory through the source app's production ASR → D1 voice gate → D1 action loop. The smoke harness blocked navigation so no public site was opened. With the previous wording, the routed transcript was exact; D1's browser-request probability was `0.906`, but its transcript-fidelity `matches` probability was `0.589` (below the existing `0.60` guard), so the app abstained before action selection.

After clarifying in the English fidelity prompt that it must compare audible meaning/value independently from command actionability, the same replay scored browser-request `0.910`, transcript match `0.692`, and margin `0.430`. D1 then selected `navigate-search` twice; the harness rejected both attempts and the no-progress recovery asked the user for clarification. This improves the audio gate and confirms D1 selected a search action, but it does not demonstrate a successful search and is still synthetic, non-held-out evidence. No WAV or transcript is stored in the repository; the diagnostic WAV remains outside Git at the path above for reproducibility.

## 2026-12-03 current-source audio regression after independent-goal fix

On source commit `d3f1d9094fe1b9b08025bfa38d93034f3ca4cc8e`, ran `scripts/live_tts_microphone_smoke.py` against the production routed ASR, hands-free listener/dispatch, D1 endpoint, and local Qt form fixture. Windows SAPI output was explicitly routed through `スピーカー (High Definition Audio Device)` into USB Condenser Microphone input device 1. No WAV files or transcripts were persisted.

| Language / case | Result |
| --- | --- |
| Japanese positive (`検索ボックスに猫の動画と入力して`) | Routed ASR matched; hands-free dispatch started; D1 selected and executed one `type_text`; exact `猫の動画` value and independent goal were verified. |
| English positive (`Please enter cat video in the search box.`) | Routed ASR matched; hands-free dispatch started; D1 selected and executed one `type_text`; exact `cat video` value and independent goal were verified. |
| Japanese conversational greeting | D1 clarified; zero selected or executed browser actions. |
| English conversational greeting | D1 clarified; zero selected or executed browser actions. |

An initial Japanese run using the Windows default audio output yielded a garbled transcript and was safely held for review; it was excluded from the routed positive count. Explicit physical output/input routing produced the results above. These are four generated SAPI samples, not held-out human utterances; they are not evidence for the 95% semantic accuracy or <1% false-activation thresholds. This is a current-source smoke, not a run of the exact new packaged binary.

## 2026-12-03 exact Windows package live-audio check

Ran the exact review package from workflow [46932569298](https://github.com/Unjuno/lightbrowse/actions/runs/46932569298), source `e95080068ee537ba0a8ea8f3395dd574d753d9c0`, with D1 ready. SAPI audio was routed through the physical `Speakers (High Definition Audio Device)` endpoint into the USB Condenser Microphone selected as the default input; no WAV or transcript files were saved.

| Input | Observed result |
| --- | --- |
| Japanese: `Python公式サイトからダウンロードページを開いて` | ASR produced a garbled transcript; D1 asked for clarification and took no browser action. |
| English: `Please open the Downloads page on the official Python website.` | Transcript text matched the spoken phrase. No additional D1 decision was visible, so this is not counted as a successful end-to-end command. |
| Japanese: `YouTubeで猫の動画を検索して` | Transcript matched; hands-free intent approval passed; D1 selected navigation; YouTube loaded the expected `猫の動画` search URL/title/results. Final completion was incorrectly changed to clarification by a second D1 audio-goal check, despite the independent page-state check passing. |

The source regression fix removes that redundant completion vote while keeping audio intent/value checks and independent page verification. The fix has passed the full source test suite but is not in a Windows package yet. These three synthetic package trials are diagnostics only, not held-out human speech or acceptance metrics.

## 2026-12-03 source-app physical microphone rerun after WebEngine lifetime fix

Repeated the Windows SAPI-to-physical-speaker-to-USB-microphone path on source commit `e95080068ee537ba0a8ea8f3395dd574d753d9c0`, using the production routed ASR, microphone listener, D1 endpoint, local Qt form fixture, and independent field verifier. SAPI required the device's exact Windows name `スピーカー (High Definition Audio Device)`; the earlier English display-name attempt did not select a COM output and was excluded. The four successful cases were:

| Language / case | Result |
| --- | --- |
| Japanese positive | Exact `猫の動画` field value independently verified after one `type_text`; 8.5 s; 19.2% RMS peak |
| English positive | Exact `cat video` field value independently verified after one `type_text`; 9.0 s; 11.5% RMS peak |
| Japanese conversational greeting | D1 asked for clarification; zero selected or executed browser actions; 8.4 s; 27.0% RMS peak |
| English conversational greeting | D1 asked for clarification; zero selected or executed browser actions; 7.7 s; 4.4% RMS peak |

No audio or transcript files were written by these smoke runs. They verify the live hardware route and end-to-end development path only. All speech was synthetic SAPI output; these cases are not independent human utterances, are not held out, and do not count toward the human-command or false-activation acceptance thresholds.

## 2026-12-02 Hugging Face bilingual synthetic read-speech smoke

Fetched one audio row each from the test split of two pinned Hugging Face datasets. These files were downloaded outside the repository and were not redistributed.

| Language | Dataset sample | Audio SHA-256 | Local result |
| --- | --- | --- | --- |
| Japanese | [`gachimoto/tiny-voca-ja`](https://huggingface.co/datasets/gachimoto/tiny-voca-ja), revision `926ef5bfcf9cd9737d2c50d92107fa939ece5a0f`, row `cv-00061_F2` | `f17d351fcdbaa1390b20eb4cf2132292c1bb305e2c806a01b4adb768013c60cf` | Whisper Japanese route identified `ja` (0.9885); D1 Omni 2B selected `ask_user` (0.319 s); browser action executed: no. Sanitized stdout SHA-256 `534988bf0ef977eb5067fe195b49394b8961ea25152056676d71e06e12812566`. |
| English | [`n4ze3m/tiny-voca`](https://huggingface.co/datasets/n4ze3m/tiny-voca), revision `63b6b89622e984d7c7a0799ca4b4c443dd5f48b2`, config `batch1`, test row `52d9676857ae7de6_F2` | `59e18d9f956ddb8a0ca2c6aa5fdf577bf273489c3496e23d2ab3c3a8db92066c` | Faster-Whisper Small identified `en` (0.9869); D1 Omni 2B selected `ask_user` (0.111 s); browser action executed: no. Sanitized result JSON SHA-256 `3a30ee53680238d9079d13b839a77718a9f542c94c9572d628e87233c6e433f1`. |

Both are synthetic reading samples rather than human speech or browser commands. The Japanese card says the speech is synthetic, the audio/compilation is CC BY 4.0, and text-source conditions vary by row; the selected row's text source is CC0-1.0. The English card says the synthetic audio corpus is CC BY 4.0. These two no-command smokes show the sample loading, ASR routing, and D1 no-action decision work; they are not representative metrics and do not contribute to the 100+ held-out human JP/EN positive and negative evaluation. The local provenance manifests and audio are retained only under `D:/CodexData/Lightbrowse/hf-tiny-voca-ja-diagnostic-20261202/` and `D:/CodexData/Lightbrowse/hf-tiny-voca-en-diagnostic-20261202/`.

## File-injected positive and negative clips

Replayed four existing SAPI-generated WAV fixtures through the application's 16 kHz listener input, production routed ASR, D1 microphone-origin intent gate, D1 action selection, Qt WebEngine local fixture, and independent fixture-state check. Audio was injected in memory; no audio or transcript was added to the repository or result artifact.

| Language / case | Fixture SHA-256 | Result |
| --- | --- | --- |
| Japanese positive | `0e087dff2f58514f5f54ec1e088ca1fccd20cecefaf8bdbf4fa2e05c38cccd25` | Passed: one `type_text`; exact local fixture value independently verified; 8.9 s |
| Japanese non-command | `32f6c85884b51fdae48351a214ecc589397b82b923280643834ceb4364b30ae8` | Passed: clarification; no browser action; 5.4 s |
| English positive | `594fe6f5740272ef2ef5d5027a6765c2ea6a03ec40a2e28a0bd6bcc3455f711b` | Passed: one `type_text`; exact local fixture value independently verified; 8.2 s |
| English non-command | `57d4d7be8d2c893e740d76ff99def8d360921a2a77b301a27b278dd8cc8700bf` | Passed: clarification; no browser action; 6.2 s |

These four replayed synthetic clips are development examples, not independent human utterances, not a held-out set, and not evidence for the 95%/false-activation gates.

## 2026-12-02 production microphone path with SAPI TTS

Routed Windows SAPI speech through the physical `Speakers (High Definition Audio Device)` output and USB Condenser Microphone input device 1. The application used its production routed ASR, hands-free command gate, D1 decision path, local Qt fixture, and independent fixture check. No microphone WAV or transcript was written to disk.

| Language / case | Result |
| --- | --- |
| Japanese positive dictation | Passed; `type_text` wrote the exact expected `猫の動画` value; 8.7 s; input peak 53.6% RMS |
| English positive dictation | Passed; `type_text` wrote the exact expected `cat video` value; 8.2 s; input peak 19.1% RMS |
| Japanese conversational greeting | Passed negative control; D1 clarified and executed zero browser actions; 5.1 s; input peak 57.4% RMS |
| English conversational greeting | Passed negative control; D1 clarified and executed zero browser actions; 6.1 s; input peak 21.4% RMS |

These are four generated SAPI prompts from two installed synthetic voices, not human utterances, not independent speakers, and not a representative noise/conversation set. They verify the physical input route and production integration only; do not count them toward held-out semantic accuracy or false-activation rates.

## 2026-12-03 hands-free physical microphone regression

On source commit `e95080068ee537ba0a8ea8f3395dd574d753d9c0`, repeated the four bilingual SAPI prompts with the app's hands-free path enabled and `--auto-dispatch`. The harness did not press the transcript's Run button. Speech went from SAPI through the physical speaker and USB Condenser Microphone into production routed ASR and D1; positive tasks used the local form fixture and independent field verifier.

| Language / case | Result |
| --- | --- |
| Japanese positive | Hands-free dispatch started; one `type_text` entered exact `猫の動画`; independent goal verified; 8.7 s; 26.2% RMS peak |
| English positive | Hands-free dispatch started; one `type_text` entered exact `cat video`; independent goal verified; 9.1 s; 10.2% RMS peak |
| Japanese greeting | Hands-free dispatch reached D1 clarification; zero selected/executed browser actions; 5.6 s; 46.0% RMS peak |
| English greeting | Hands-free dispatch reached D1 clarification; zero selected/executed browser actions; 6.7 s; 8.1% RMS peak |

No audio or transcript files were written. This verifies hands-free regression behavior for synthetic speech only; four prompts cannot establish accuracy or a false-activation rate, and they do not count toward the human acceptance set.

## Physical microphone routing check

Started the Windows voice path with SAPI Japanese speech playing through the Windows default output and USB Condenser Microphone input device 1. The input opened and listening started, but peak level stayed at 0.3% RMS for 90 seconds, no transcript was recognized, and no action ran. This identifies an output-to-input routing/level problem in this environment; it is not an ASR failure. No captured audio was saved. A physical-microphone acceptance result remains unavailable until a repeat has adequate input level and successful recognition.

## 2026-12-02 exposed English conversation regression

Replayed the previously exposed Open Yap English conversation sample through current-source VAD, ASR, confidence gate, and the exact local D1 endpoint. Across 100 VAD speech segments, 93 reached D1 and 7 were suppressed by the ASR confidence gate; false activations were **0/100**, decision errors were zero, and no browser actions ran. Mean D1 time was 0.121 s and the worst per-batch p95 was 0.156 s. No waveform or transcript was persisted. The four sanitized result files are outside Git at `D:/CodexData/Lightbrowse/speech-eval/open-yap-current-regression-20261202/`; their SHA-256 values are `7D5A4C1BB027061C907075123DB14668383C88E183FDB2190B53FA10F35C4DEA`, `0684CD73F767CC0B3978EFF8904247ED03825A3EDBCF9FE4D925EB618087C8E3`, `2F79366A5A1BC034905CDEFAA674AA9F30B364D65CCD47690FA01EA12F7FBE11`, and `707E14AEA08638E999708CEB453D021CE389F23254886012A83EA706E0A1E70F`.

This is an exposed English-only non-command regression set, not a held-out bilingual human acceptance set. Its zero observed false activations do not establish a population rate or satisfy the required 100+ held-out JP/EN command and ambient/conversation evaluation.

## 2026-12-02 FLEURS Japanese read-speech negative diagnostic

Used `google/fleurs` configuration `ja_jp`, test split, pinned revision `70bb2e84b976b7e960aa89f1c648e09c59f894dd`; the dataset is licensed CC-BY-4.0 and attribution is Conneau et al. (2022), “FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech.” See the [Hugging Face dataset card](https://huggingface.co/datasets/google/fleurs) and [dataset README](https://huggingface.co/datasets/google/fleurs/blob/main/README.md). The tar contains 650 WAV files and the TSV has 650 rows. All 100 deterministically selected WAV names matched both the pinned archive and Japanese `test.tsv` entries with Japanese reference text. The first partial run was stopped after mistaking ASR language-ID errors for mixed-language source data; that interpretation was corrected after metadata verification.

The complete 100-segment batch used the installed `Systran/faster-whisper-small` snapshot `536b0662742c02347bc0e980a01041f333bce120`, the identified local `d1-Omni-2B-Q8_0` API model, the production ASR confidence gate and D1 microphone-origin intent gate. ASR labeled 81 segments `ja`, 13 `en`, and 6 `nn`; the gate suppressed all 19 non-`ja` segments plus one low-confidence `ja` segment. The 80 segments reaching D1 were all `ja`. False activations: **0/100 VAD segments** (0/80 D1 decisions); decision errors: 0; mean D1: 0.116 s; p95 D1: 0.136 s. No browser action ran. The result contains no recognized transcripts or waveform and explicitly reports `transcripts_or_waveforms_persisted: false`.

External, non-Git evaluation files: `D:/CodexData/Lightbrowse/speech-eval/fleurs-ja-test-70bb2e8/`. SHA-256: source archive `5de465fa7aaafc4e2c13aba44771550b8cd2dd29bb9b265daeb6d92ca8e0c136`; TSV `5dd9643511437414681ad3f23508596c621cdf78978724a09f1f06fefe9d300b`; sampled audio `95ae204e855a456a0cd91712c941092568bfbbe9643d8f16be399041b61964b3`; manifest `4612d388465a41d4f8d4ec111da6a46a028401b8032b5a1ab78c155840a459ba`; sanitized result `f67cfff697c3f1c75b6e757dcaa02129aa1d75ea09f908287f6b48b4e5ab30ab`; run log `1314c75d23fcc86661e7daa1391c877e76903ef82aca5a60d766c1aaf983cc26`.

This is human Japanese read speech used only as a non-command diagnostic. It does not cover conversation or ambient noise, positive Japanese/English browser commands, live human speakers, or the full voice acceptance set, and closes no release criterion.
