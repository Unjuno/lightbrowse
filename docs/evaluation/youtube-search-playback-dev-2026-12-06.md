# YouTube search and playback development evaluation — 2026-12-06

Status: **development regression only; not a held-out acceptance set**

## Scope

Five public YouTube tasks search for a named open animated film, select a matching video, and start playback. Completion requires an independent check of the watch URL, matching title, and advancing media clock. The frozen task manifest is [youtube-search-playback-dev-2026-12-06.json](youtube-search-playback-dev-2026-12-06.json).

The cases were used to tune the implementation. They are not independent release-acceptance evidence and do not replace the broader 50-task browser suite. Public YouTube results, availability, and playback behavior can change over time.

## Structural recovery change

The first development pass completed 4/5 tasks. “Tears of Steel” repeatedly selected the same unplayable video after returning to results. The loop did not carry the failed video ID across the back navigation, so the model was offered the same failed choice again.

The fix keeps explicitly unsupported YouTube video IDs in per-task internal observation metadata, without exposing those IDs as model-visible labels. When a task searches and plays a video, the browser action layer suppresses a previously failed ID from future result choices. D1 still chooses the next offered result; the code does not hardcode a replacement title or video.

Regression coverage verifies that the failed ID survives a return to results, is excluded from choices, and remains absent from the model-visible candidate descriptions.

## Current-source result

On source `42359ef732be87cb67e1a523a919e02d6303a06b`, the five tasks completed **5/5**, all with independently verified playback-clock progress. Mean elapsed time was **10.69 seconds**.

| Task | Result | Seconds |
| --- | --- | ---: |
| Big Buck Bunny | independently verified | 8.75 |
| Spring | independently verified | 11.32 |
| Elephants Dream | independently verified | 7.91 |
| Sintel | independently verified | 8.52 |
| Tears of Steel | independently verified | 16.93 |

The result attests to manifest SHA-256 `3f2d491753fae02ec2f9a7017c0b38f8b6acaacb72a735ea3210260b99d52ba9`. The sanitized result is retained outside Git at `D:/CodexData/Lightbrowse/youtube-playback-dev-20261206-documentation-manifest.json`, SHA-256 `702eb1f1f59b14ed02601f1821d98c8831b1d2c02ef8da1be319897f5d2c9da8`.

## Package regression

Windows workflow [47597013710](https://github.com/Unjuno/lightbrowse/actions/runs/47597013710) built the PR candidate and passed **717 source tests**, packaged WebEngine/JavaScript/render smoke tests, clean-folder launch, and per-user install/launch/uninstall checks. It produced a 592-file unsigned package; `main.exe` SHA-256 is `48e9c8c6acba6bb3616d00f3107dec6d0231d019768ae17785b8ad64d7f8064a` (Authenticode `NotSigned`). The exact package's 20-second default-page probe ran with the microphone disabled, exited normally, and recorded no sampled TCP/UDP endpoints or files in monitored roots. This does not test active listening, inference, model download, browsing, short-lived traffic, or unmonitored storage. The audit independently verified 90/90 staged license-material files by size and SHA-256. The package is an unsigned review build, not approved for release.

## Release limits

This evaluation exercises YouTube result selection and playback only. It does not establish held-out task success, speech accuracy, false-activation rate, or broad site compatibility. Human-spoken Japanese/English acceptance, active-use privacy of the exact package, durable corresponding-source/relink delivery, complete redistribution clearance, and trusted signing remain open. Do not infer release readiness from this report.
