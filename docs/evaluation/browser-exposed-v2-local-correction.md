# Exposed browser v2 local replay correction

Status: **development evidence only; not a held-out result**.

The source manifest `browser-held-out-v2.json` (SHA-256 `7d18b38d0b2af76e2950191ef7f6c9bd0e80a98819ee710c4beee6f93a7270eb`) was already exposed and must not be treated as a release evaluation. Its local case `v2-local-option-1` asks for `「保管箱」` in the delivery-method field, while its independent check expected `店頭`. The expected value contradicted the request. The replay copy `browser-exposed-v2-local-corrected.json` changes that check to `保管箱`, keeps the other 35 local cases unchanged, and labels the split as exposed development data.

The exact corrected manifest used for the current replay has SHA-256 `c007df3b0a080e76ea42500d2207b2540ce19e71db3bcc8bbcd223a34593bf23`. With the current D1 Omni 2B Q8_0 model and independent fixture checks, all 36 local tasks passed with zero false completions. Per category: text entry 6/6, option selection 6/6, scroll 6/6, history 6/6, keyboard 6/6, and navigation 6/6. Mean end-to-end time was 2.584 seconds (p95 4.687 seconds). These results are after tuning and correction on an exposed set, so they do not satisfy any held-out release gate. The public v2 results have not been rerun.

The measurement review also fixed two input-observation gaps: quoted English option-selection requests and English `enter ... as the summary` requests now cause visible form values to be collected for verification. The selection-all intent matcher now recognizes “すべて選択して” and “select the entire value in the focused textbox,” which exposes the existing Ctrl+A candidate to D1. These decisions remain model-selected; the matchers only ensure the required observation/action candidate is available.

Reproduce from the repository root with the local D1 endpoint running:

```powershell
.\.venv\Scripts\python.exe scripts\run_local_browser_evaluation.py docs\evaluation\data\browser-exposed-v2-local-corrected.json .models\browser-exposed-v2-local-corrected-result.json
```

The output path must not already exist. The raw result file is intentionally not committed because it contains the full model decision trace.
