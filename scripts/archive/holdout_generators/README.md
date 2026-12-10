# Historical holdout generators

The numbered generators in this directory preserve how older frozen browser and recovery manifests were created. They are historical research artifacts, not current acceptance tools.

The repository root keeps only current evaluation entry points. The v50 browser and v27 recovery generators were moved here because they reproduce superseded suites; their outputs remain historical regression evidence.

Run a generator from the repository root with the project environment, for example:

```powershell
.\.venv\Scripts\python.exe scripts\archive\holdout_generators\create_browser_holdout_v49.py --help
```

Many generators import an earlier version from this same directory. Keep the files together. Their output paths point to `docs/evaluation/`; each generator refuses to replace an existing manifest. Check the current release status before using a version, and keep all result traces outside the repository.
