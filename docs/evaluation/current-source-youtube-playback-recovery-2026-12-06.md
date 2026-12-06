# Current-source YouTube playback recovery smoke (2026-12-06)

Product source: `dfed2e253da9e94f1f80947924f8d979d4fb7370` (evaluation-only scope correction was made after this product commit).

## Evaluation-boundary correction

The first fault-injection run ended as `needs_user` because the smoke evaluator rejected D1's current visible YouTube play button as outside its allow-list. That was a test-harness limitation, not a browser execution failure. The evaluator now allows only a current-observation `button` visibly named `Play`/`再生`, or the media player's `play` action, and only while the exact target video URL is open. Pause, unrelated buttons, stale element IDs, and other pages are rejected by unit tests.

The harness injects one failed result on the first such play action. It then requires a successful play action from a different observation and independently verifies the playback state. This tests recovery behavior without broadening browser permissions.

## Result

The corrected evaluation passed once against the public Big Buck Bunny YouTube video. D1 navigated to the target, received an injected failure on the visible play button, then on a fresh observation selected the media player's play operation. The independent verifier found `paused=False`; result was `completed`, `verified=true`, and `recovered_after_new_observation=true` in approximately 4.7 seconds. No account action or form submission occurred.

The result is one targeted recovery regression, not a statistical recovery rate and not part of a new held-out acceptance set. The target-site UI can change; this narrow scope should fail closed if its expected visible play affordance changes.

## Verification

- Playback-smoke scope unit tests: **2 passed**. These cover current visible play button/media play acceptance and rejection of pause, unrelated buttons, stale targets, and other pages.
- Full local unittest discovery: **723 tests passed** after adding the two scope tests.
- `compileall` and current Windows CI result are recorded in the status note after the source change is pushed.
