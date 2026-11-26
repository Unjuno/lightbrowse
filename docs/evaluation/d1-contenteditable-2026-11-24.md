# D1 contenteditable editing smoke (2026-11-24)

## Task

On a local off-the-record Qt WebEngine fixture, the D1 Omni 2B Q8_0 model received the Japanese request `「Hello world」をarticle editorに入力して` and selected `type_text` for a visible `contenteditable` textbox initially containing `Draft`.

## Result

- D1 selected exactly one `type_text` action; the target was the current observation's editor element ID.
- After execution, the independent `LiveGoalVerifier` found the exact requested text in the uniquely named visible editor and completed the task.
- The observed form-value map was available only to the local verifier. A request audit confirmed it was absent from every D1 model request.
- The profile was off-the-record, the fixture rejected external navigation, and the measured loop took **20.824 seconds**.

Reproduce with `LIGHTBROWSE_FORM_SMOKE_EDITOR=1 .venv\\Scripts\\python.exe scripts\\d1_form_smoke.py` from the repository root (in PowerShell, set `$env:LIGHTBROWSE_FORM_SMOKE_EDITOR='1'` before running the script).

## Scope

This confirms local contenteditable text replacement, independent exact-value verification, and the privacy boundary for one editor task. It does not confirm public-site editors, formatting/selection behavior, submitting or publishing edits, multilingual content, or broad task success. Release remains **NOT READY**.
