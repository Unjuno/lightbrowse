# Current-source physical speaker-to-microphone smoke (2026-12-06)

## Setup

Started the application from the current source checkout with the existing local ASR/model store and loopback D1 service. Continuous microphone listening was enabled. Windows SAPI speech was played through selected physical output devices and captured by the app's default microphone. Four synthetic spoken attempts were made: three English and one Japanese.

## Result

None of the four attempts produced a browser action or a verified goal. The UI continued to report that no browser request had been detected. Input level varied substantially by output route; one attempt showed only a 2.2% peak. A Japanese attempt also produced a transient recognition result that did not correspond to the requested command. The displayed transcript was cleared before closing the app. No audio waveform or transcript was saved.

The app was then paused and closed. A YouTube page visible in the final UI was already in an error state; this was not treated as a successful command result.

A follow-up used the instrumented smoke harness with an explicitly selected USB WASAPI microphone (input 27), the actual SAPI endpoint name for the speakers, and a local search-field fixture. The first harness invocation had an incorrect endpoint name and did not emit audio; that invocation is not counted. With the corrected endpoint, TTS played and the USB input meter recorded a 5.2% RMS peak. The production routed ASR and D1 ran; D1 chose a navigation candidate, then requested clarification. No action executed and the independent field check failed. The sanitized harness result contains only status, counts, device IDs, and timing; transcript text is not enabled or saved. This narrows the first attempts' device-routing uncertainty but leaves the English recognition/intent mismatch unresolved.

A second corrected-endpoint replay on the same local fixture recorded a 7.1% RMS peak. A transient in-memory diagnostic checked only whether the four expected English content words were present; all four were. The harness then observed a D1-selected `navigate` action type followed by a clarification, and independent goal verification failed. The diagnostic wrapper emitted only per-word booleans and result status; it did not print or persist the transcript or audio. This suggests that acoustic delivery and those content words alone do not explain the failure. It still does not establish the exact D1 sub-decision that caused the clarification, nor whether the candidate navigation was accepted by the constrained fixture executor. The run exited as a failed smoke, not a pass.

A later run replayed “Type Big Buck Bunny into the Search box.” using USB WASAPI input 27 and the explicitly selected SAPI endpoint `スピーカー (High Definition Audio Device)`. Input reached 6.0% RMS and the app executed `click` followed by `type_text`, but the independent fixture oracle reported `field_changed_to_expected=false` while the app reported `recognized_goal_verified=true`. No transcript/audio was emitted by the harness. This is a confirmed physical-loop false completion, not a pass. Adding a second D1 audio comparison did not prevent it; the same-model check is correlated and insufficient.

After adding small/base English ASR consensus with word-boundary-aware comparison, the same synthetic prompt was replayed again through the USB mic (10.6% RMS). The ASR hypotheses disagreed on the boundary in “BigBuck” versus “Big Buck”; the app asked for clarification, ran **zero browser actions**, left the form field unchanged, and did not report completion. This catches the prior case but is only one targeted regression, not human-speech acceptance.

## Interpretation

These are smoke investigations, not acceptance scores. The first form replay falsely claimed success for an incorrect exact value; the latest targeted replay caught a spaced/unspaced ASR disagreement and held without action. Same-model audio rechecking was insufficient; dual-ASR consensus catches this exposed case but shared recognizer errors remain possible. Do not count these attempts toward the human-speech threshold or claim physical-microphone voice control passed. Use in-memory synthetic audio for repeatable development checks, and retain content-free stage diagnostics for any later physical replay.
