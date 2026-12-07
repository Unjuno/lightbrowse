# Exposed public URL navigation replay

Status: **development smoke only; not a held-out result**.

Manifest: `browser-public-canonical-held-out-v2.json`, SHA-256 `25340d525e08d6adb18ed3878f0e28f6530d44ca78361f2fa65b613f61178cc9`. The manifest was already exposed. Its 14 cases all start at `https://example.com/` and ask the browser to open one fixed HTTPS destination from an allowlisted set. They test explicit URL navigation only.

On 2026-11-28, the current local D1 Omni 2B Q8_0 endpoint and hierarchical decision loop ran all 14 cases. The independent final-URL verifier confirmed 14/14, each with one executed `navigate` action and no fallback; there were zero false completions. Mean end-to-end task time was 4.442 seconds (p95 6.594 seconds). The result file is ignored local data at `.models/dev-public-v2-replay-20261128.json`; it recorded source revision `9a1d3da58384cbae79c3436ff5a026ff61d590db` and a dirty source tree containing the form-observation and selection-all changes. Model metadata identified `d1-Omni-2B-Q8_0.gguf` (Q8_0, 1,837,991,168 bytes) at the local `127.0.0.1:9932/v1/systemone` endpoint.

Reproduce from the repository root with a local D1 endpoint running:

```powershell
.\.venv\Scripts\python.exe scripts\run_local_browser_evaluation.py docs\evaluation\data\browser-public-canonical-held-out-v2.json .models\browser-public-v2-replay-result.json
```

The output path must not already exist. This smoke does not measure search, forms, playback, recovery, or arbitrary multi-step tasks. It cannot satisfy the public-page release gate because the cases are exposed and cover only direct URL navigation.
