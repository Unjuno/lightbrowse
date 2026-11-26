# D1 local form-submit confirmation smoke (2026-11-24)

## Task and fixture

Goal: `「Hello world」をmessage fieldに入力して送信して、confirm "Message sent"`.

The local off-the-record Qt WebEngine fixture has a message input, a Send button, and a `role=status` region initially reading `Ready to send`. Submitting the form only changes that local status to `Message sent`; it makes no network request. External navigation is rejected by the harness.

## Result

- D1 Omni 2B Q8_0 selected `type_text` for the named message field, then selected `click` for Send.
- Qt captured a fresh observation after each selected action. The independent `LiveGoalVerifier` completed only after the exact requested confirmation appeared newly in the status region. The initial `Ready to send` text and the typed input value did not satisfy the postcondition.
- Request audit confirmed the observed `form_values` map was not sent to D1 or written to the trace. Status feedback is carried separately for local verification; it remains part of ordinary visible page text in the DOM summary.
- Profile was off-the-record; external navigation was blocked; elapsed time was **44.361 seconds**.
- The smoke also exercises the per-goal baseline reset through the production `AgentLoop` and bound `LiveGoalVerifier`.

Reproduce from the repository root with `LIGHTBROWSE_FORM_SMOKE_SEND=1 .venv\\Scripts\\python.exe scripts\\d1_form_smoke.py` in `cmd.exe` (or set `$env:LIGHTBROWSE_FORM_SMOKE_SEND='1'` in PowerShell before running the script).

## Limits

This proves the typed local fixture path only. It does not test submission to a public service, server acceptance, editors that use custom JavaScript state, or broad multi-step completion. A request must include the exact confirmation phrase and the page must expose it through a visible status/alert/live region. Release remains **NOT READY**.

## Repeat run

A repeat after the Japanese confirmation-parser regression fix again selected `type_text` then `click`, passed independent new-status verification, and completed in **46.673 seconds**. Combined with the original run, this is 2/2 executions of one deterministic local task fixture; it is not a varied-task success rate.

## Japanese confirmation wording

A Japanese-only task initially remained incomplete because the fixture still emitted the English status while the task asked for a Japanese confirmation; the verifier correctly declined success, and the loop's repeated click guard eventually stopped it. After making the local fixture's status text configurable and setting it to `送信しました`, D1 selected `type_text` then `click`; the exact new Japanese status independently verified, and the loop completed in **46.331 seconds**. This is one matched Japanese wording fixture run, not a broad model evaluation.
