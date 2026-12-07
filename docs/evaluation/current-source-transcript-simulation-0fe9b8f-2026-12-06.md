# Current-source post-ASR transcript simulation (2026-12-06)

Ran the production transcript-to-D1-to-browser path on source `0fe9b8f11ca12fa7ccc0bc15dc0376ed33edc962` using the pinned local `d1-Omni-2B-Q8_0.gguf` model. This deliberately injects text after ASR so the decision/action loop can be checked quickly without microphone hardware or acoustic recognition.

| Case | Result | Actions | Independent goal check |
| --- | --- | ---: | --- |
| Japanese local navigation | completed | 1 click | passed |
| English natural navigation | completed | 1 click | passed |
| Japanese unrelated speech | ignored | 0 | no goal claimed |
| Japanese form entry | completed | 1 text entry | passed |
| Japanese form entry with injected transient failure | recovered and completed | 2 text entries | passed |
| English scroll to bottom | completed | 1 scroll | passed |

All six traces attribute the selected action to a D1 response. The harness outputs only redacted metadata and hashes, not raw transcripts. The injected recovery observed a fresh target before retrying. Results are development smoke evidence only; they do **not** validate ASR, the physical microphone, spoken-value fidelity, public websites, or held-out acceptance. The browser tasks remain restricted to local fixture pages, and form submission/navigation away is blocked.

Run an individual case with:

```powershell
.\.venv\Scripts\python.exe scripts\transcript_simulation_smoke.py --case local_navigation_ja --timeout 30
```

Substitute `natural_navigation_en`, `form_entry_ja`, `form_entry_recovery_ja`, `scroll_bottom_en`, or `unrelated_speech_ja` to reproduce the other rows.
