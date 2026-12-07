# Test index

Run the complete suite from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests are organized by product boundary rather than mirrored source folders:

| Area | Main test modules |
| --- | --- |
| Decision and action loop | `test_agent_loop.py`, `test_d1_decision.py`, `test_d1_planner.py`, `test_browser_actions.py`, `test_goal_contracts.py`, `test_live_goal_verifier.py` |
| Browser and Qt integration | `test_qt_browser_integration.py`, `test_public_canonical_contract.py`, `test_evaluation_route_fixture.py` |
| Speech and voice evaluation | `test_speech.py`, `test_voice_evaluation.py`, `test_voice_collection.py`, `test_live_tts_microphone_smoke.py`, `test_transcript_simulation.py`, `test_transcript_simulation_smoke.py` |
| Evaluation data and provenance | `test_browser_holdout_scoring.py`, `test_evaluation_manifest_validator.py`, `test_evaluation_provenance.py`, `test_sanitized_holdout_scores.py`, `test_asr_evaluation.py` |
| Model provisioning and assets | `test_d1_model_assets.py`, `test_provisioning.py`, `test_setup_windows_models.py`, `test_translation.py`, `test_translation_routing.py` |
| Windows packaging, privacy, and notices | `test_windows_build_config.py`, `test_windows_runtime_installer.py`, `test_package_privacy.py`, `test_verify_package_audit_binding.py`, `test_verify_package_license_inventory.py`, `test_stage_python_license_materials.py`, `test_pcm_asr_packaging.py` |

The module names are a navigation aid, not a substitute for running the full suite. Device-backed microphone and package checks have separate scripts and must not be inferred from unit-test results; see [evaluation status](../docs/evaluation/current-status.md) and [evaluation tools](../scripts/README.md).
