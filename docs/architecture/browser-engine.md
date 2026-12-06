# Browser engine and implementation notes

## Decision

- Build a lightweight custom browser shell; do not fork a full browser distribution.
- Windows is the initial target; keep the architecture portable to macOS and Linux, with a separate build for each operating system.
- Browser engine: Qt WebEngine (Chromium-based).
- Application language and bindings: Python with the official PySide6 Qt for Python bindings.
- Keep the first version small. YouTube search and playback have been verified in the Windows source application; that is a smoke result, not a broad site-compatibility claim.

## Data and automation boundaries

- Use an off-the-record Qt WebEngine profile so cookies, cache, and browsing data stay in memory and are discarded when the app exits.
- Do not include password management, credential autofill, or saved login sessions. Users may sign in during a session; the temporary profile discards that session when the application exits.
- Do not block sign-in or add a special voice-command policy for login. The model-led general browser may perform the actions the user requests, while normal action validation, fresh observation, and independent goal verification still apply.
- The Windows integration suite verifies memory-only cookies/cache and that a new temporary profile does not reuse site storage. Exact-package active-use privacy remains a separate release check.

## Structural verification

- Windows workflow [47635218238](https://github.com/Unjuno/lightbrowse/actions/runs/47635218238) passed the **739-test** source suite and generated an unsigned package review artifact. The package is unsigned and the corresponding-source bundle is temporary; this workflow predates the current multi-field audio-verification fix.
- The frozen browser acceptance and recovery suites passed **50/50** and **30/30** respectively. They cover bounded task sets, not arbitrary websites.
- The full release gate status, model and audio evidence, and package limitations are maintained in [`docs/evaluation/current-status.md`](../evaluation/current-status.md).

## Licensing status

First-party source code uses Apache-2.0, recorded in the root `LICENSE` and `pyproject.toml`. This does not clear third-party distribution. Before shipping, review Qt/PySide6, Qt WebEngine/Chromium, codecs, model weights, the inference runtime, and all bundled components; include required notices and corresponding-source/relink information. See `docs/packaging/license-review.md` for the open findings.
