# Historical holdout generators

The numbered generators in this directory preserve how older frozen browser and recovery manifests were created. They are historical research artifacts, not current acceptance tools.

The repository root keeps current evaluation entry points, including `create_browser_release_holdout_v52.py`. Older numbered browser and recovery generators were moved here because they reproduce superseded suites; their outputs remain historical regression evidence. Do not use an archived generator to create a current acceptance set.

Run a generator from the repository root with the project environment, for example:

```powershell
.\.venv\Scripts\python.exe scripts\archive\holdout_generators\create_browser_holdout_v49.py --help
```

Many generators import an earlier version from this same directory. Keep the files together. Historical output paths may point to `docs/evaluation/`; current held-out manifests and result traces must remain outside the repository. Each generator's behavior is version-specific, so inspect its arguments before running it.

## Archived generator inventory

| Suite | Available generator versions |
| --- | --- |
| Browser | v7–v16, v18, v20–v21, v23–v24, v27–v37, v39–v46, v48–v50 |
| Recovery | v3–v6, v8–v23, v26–v27 |

Version gaps are intentional: not every intermediate suite was retained. The current browser generator is `scripts/create_browser_release_holdout_v52.py`; do not treat the highest archived version as current.
