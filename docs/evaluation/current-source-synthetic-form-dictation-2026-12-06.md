# Current-source synthetic form-dictation regression (2026-12-06)

## Scope

Generated Microsoft SAPI WAVs were replayed in memory through the current source's production continuous listener, routed ASR, D1 intent and audio-fidelity checks, browser action boundary, and independent page-state verifier. The browser was a local form fixture. These are synthetic TTS regressions, not human speech or a held-out acceptance sample. WAVs and structured diagnostics remain outside Git at `D:/CodexData/Lightbrowse/synthetic-tts-round2-20261206/`.

## Results

| Language | Utterance | Outcome | Time |
|---|---|---|---:|
| English | “Please put violet tulip care in the search field.” | Exact field value independently verified | 11.3 s |
| English | “Type fresh basil recipes into the search box.” | Exact field value independently verified | 11.4 s |
| Japanese | “検索欄に梅の花の写真と入れてください。” | Exact field value independently verified; D1 approved the original-audio match at 0.906 | 11.0 s |
| Japanese | “検索欄に和風パスタの作り方と入力して” | Exact field value independently verified; transcript match 0.820, proposed-value match 0.706 | 11.2 s |
| Japanese | “検索ボックスに、和風パスタの作り方を入力してください。” | Exact field value independently verified through a click followed by typing | 14.8 s |

An earlier replay of the Japanese pasta utterance received transcript-match 0.677 and proposed-value match 0.663, below the unchanged 0.70 confidence gate, so no browser action ran. The app correctly held the request rather than entering uncertain text. Adding a Japanese delimiter example to D1's prompts improved a repeat of that same generated clip to 0.820 / 0.706, after which the exact value passed the independent field check. A parser gap for the `入れてください` form was also fixed with regression tests; the final replay entered only `梅の花の写真`.

## Interpretation and limits

All five final synthetic positive cases passed on the local fixture. The initial low-confidence result remains part of the development history and was a safe clarification, not a successful task. These examples come from a small set of generated utterances and one TTS voice per language. They do not establish held-out Japanese/English human command accuracy, conversation or ambient-noise false-activation rates, physical acoustic routing, or public-site form performance. No audio or transcript fixture was added to the repository. Do not use these results to close the human-speech release gate.

The current-source unit and integration suite passed **713 tests** after the parser and prompt changes.

## Follow-up: Japanese destination phrase with a spoken pause

An additional generated Haruka SAPI utterance, “検索欄へ、函館の天気予報を入力して”, was first held for clarification by the unchanged confidence gates: transcript match **0.889**, proposed-value match **0.645**, no field mutation. This was a safe positive-task miss, not a pass. The D1 transcript-fidelity, original-audio preflight, and observed-field verifier prompts now explain that “検索欄へ” names the destination, the comma can mark a spoken pause, and “函館の天気予報” is the value. The thresholds were not lowered.

Replaying the **same exposed WAV** through the production continuous-listener → routed ASR → D1 → local browser fixture → independent field verifier path passed: transcript match **0.874**, proposed-value match **0.752**, exactly “函館の天気予報” entered, independently verified, in **11.0 s**. WAV and JSON remain outside Git at `D:/CodexData/Lightbrowse/synthetic-tts-continued-20261206/`; result JSON SHA-256 is `79efcf3b2fb0ad6d9cf2b0f33d24ed1ac16e5bfaf42dc9b02fbdd0c231f51163`.

This is targeted tuning on a known example, so it is not held-out accuracy evidence. It documents a resolved exposed phrase variant while retaining the initial failure. The full source suite on the change passed **718 tests and 134 subtests**. Human speech accuracy and conversational false-activation acceptance remain open.

As a narrow non-regression check after this prompt edit, three other already-exposed generated clips were replayed on the same production path: Japanese “検索ボックスに桜の名所と入れてください。” verified the exact `桜の名所` value in **10.6 s**; English “Put northern lights in the search box.” verified `Northern Lights` in **9.8 s**; and English “Enter a simple lentil soup recipe into the search field.” verified `a simple lentil soup recipe` in **9.4 s**. Each completed without clarification. These four replayed clips are exposed development examples, not an accuracy sample.

## Follow-up: correlated audio approval caused false completion

A subsequent targeted USB-microphone replay of the generated English instruction “Type Big Buck Bunny into the Search box.” exposed a release-blocking false completion. ASR supplied a value different from the known prompt, D1 approved and typed that same value, and the app reported success because the page matched D1's earlier approval. The independent harness oracle compared the final field with the known prompt and rejected the result. No audio or transcript was persisted. This shows that the earlier page-state check was not independent of D1's audio interpretation; prior synthetic form “independent verification” claims overstate what was checked when they only compared the page with the D1-approved text.

The verifier now checks the current target/value has not changed, then asks D1 to compare the live field with the original audio again without including the ASR goal in that comparison. If ASR cannot identify a verifiable field/value contract, the task now asks the user to review it rather than claiming success. Targeted verifier and app-endpoint tests pass, and the full source suite passes **729 tests and 134 subtests**.

The same exposed prompt was replayed through the corrected source and actual USB mic (6.0% RMS). The harness again found `field_changed_to_expected=false` while the app reported `recognized_goal_verified=true`; D1's repeated audio check did not catch the mismatch. Inspection of the known synthetic prompt showed an ASR word-boundary collapse: the transcript rendered “BigBuck Bunny.” A direct WAV check had also shown small/base recognizer disagreement, but the production consensus normalizer discarded all whitespace, hiding that difference.

The production listener now compares pinned faster-whisper-small and faster-whisper-base outputs for English and preserves Latin word boundaries while still ignoring Japanese spacing differences. On a fresh USB-microphone replay (10.6% RMS), the two recognizers produced the conflicting forms “BigBuck Bunny” and “Big Buck Bunny”; hands-free dispatch requested review, performed **zero browser actions**, left the field unchanged, and did not claim success. This prevents the reproduced false completion at the cost of asking the user to resolve the disagreement. It is a targeted regression result, not an accuracy result; agreement between two models can still be wrong. The independent user-confirmation path and held-out human evaluation remain open. The full source suite passed **734 tests and 134 subtests**. Do not claim voice form-entry release readiness.
