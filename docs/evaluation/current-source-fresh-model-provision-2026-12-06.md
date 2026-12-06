# Fresh local model-store provisioning and structural smoke

This is a development smoke report, not a release acceptance report.

## Provisioning

Provisioned the Windows CPU model stack into a previously absent, isolated store at `D:/CodexData/Lightbrowse/first-run-model-provision-6d791b5` using `scripts/setup_windows_models.py --accept-d1-license`. No repository-local or prior model store was changed. The provisioner verified the pinned D1 model, projector, license text, ASR assets, and runtime.

| Store area | Files | Bytes |
| --- | ---: | ---: |
| D1 Omni 2B Q8_0, projector, license | 3 | 2,172,355,854 |
| ASR assets | 16 | 794,471,713 |
| CPU llama.cpp runtime | 54 | 65,924,501 |

D1 model SHA-256: `aedf1a7c341b4281979423dbc39e9c3d3ad1da8834156c8e75af5399ca3b0861`.

## Model-led browser path

With `LIGHTBROWSE_MODELS_DIR` pointing to that new store, ran `scripts/transcript_simulation_smoke.py` against the production transcript → local D1 → Qt WebEngine → independent-goal-verifier path. Each case used a local fixture; external navigation and form submission were blocked. Results:

| Case | Result | Actions | Goal verified |
| --- | --- | ---: | --- |
| Japanese local navigation | completed | 1 | yes |
| English natural navigation | completed | 1 | yes |
| Japanese form entry | completed | 1 | yes |
| Japanese form entry with injected transient failure | recovered and completed | 2 | yes |
| English scroll to bottom | completed | 1 | yes |
| Unrelated Japanese speech text | ignored | 0 | no completion claimed |

All selected actions carried D1 response provenance. The navigation case ran in 2.499 seconds; the other positive cases took 1.877–2.507 seconds, and the unrelated-text case took 0.550 seconds. These timings are incidental smoke measurements, not optimization targets or a statistically meaningful benchmark.

The inputs were injected after ASR. This verifies a fresh-store model startup and the decision/action/verifier structure, but it does not test actual ASR output, acoustic fidelity, or the physical microphone. These six cases are development checks, not held-out acceptance. The previous 50-task browser and 30-task recovery thresholds remain separate gates.

No raw audio or transcript was saved. The application run used only local test pages. The Windows package remains an unsigned review build; this source-level model-store check does not prove clean packaged installation, active-use privacy, redistribution clearance, or release readiness.
