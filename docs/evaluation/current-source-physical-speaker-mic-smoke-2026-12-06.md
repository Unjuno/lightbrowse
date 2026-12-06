# Current-source physical speaker-to-microphone smoke (2026-12-06)

## Setup

Started the application from the current source checkout with the existing local ASR/model store and loopback D1 service. Continuous microphone listening was enabled. Windows SAPI speech was played through selected physical output devices and captured by the app's default microphone. Four synthetic spoken attempts were made: three English and one Japanese.

## Result

None of the four attempts produced a browser action or a verified goal. The UI continued to report that no browser request had been detected. Input level varied substantially by output route; one attempt showed only a 2.2% peak. A Japanese attempt also produced a transient recognition result that did not correspond to the requested command. The displayed transcript was cleared before closing the app. No audio waveform or transcript was saved.

The app was then paused and closed. A YouTube page visible in the final UI was already in an error state; this was not treated as a successful command result.

A follow-up used the instrumented smoke harness with an explicitly selected USB WASAPI microphone (input 27), the actual SAPI endpoint name for the speakers, and a local search-field fixture. The first harness invocation had an incorrect endpoint name and did not emit audio; that invocation is not counted. With the corrected endpoint, TTS played and the USB input meter recorded a 5.2% RMS peak. The production routed ASR and D1 ran; D1 chose a navigation candidate, then requested clarification. No action executed and the independent field check failed. The sanitized harness result contains only status, counts, device IDs, and timing; transcript text is not enabled or saved. This narrows the first attempts' device-routing uncertainty but leaves the English recognition/intent mismatch unresolved.

## Interpretation

These are failed physical acoustic-loop smokes, not acceptance scores. Explicit endpoint selection proves that one replay generated measurable signal at the USB mic, but it does not prove that ASR captured the intended words. The corrected run shows the application reached D1 and asked for clarification; it still does not isolate whether the problem was ASR content or D1 interpretation. Do not count these attempts toward the human-speech threshold or claim physical-microphone voice control passed. Use in-memory synthetic audio for repeatable development checks, and retain content-free stage diagnostics for any later physical replay.
