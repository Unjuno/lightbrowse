# Test index

Run the full source suite used by the Windows review workflow from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -q
```

For pytest-specific reporting during development, run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Both commands discover the same test modules, but may report test/subtest counts differently. Use `unittest discover` when comparing with the Windows review workflow. The `test_*.py` modules are grouped by the boundary they exercise. The module list is a navigation aid; the full suite remains the regression check. The PowerShell process-tree privacy harness is run separately by the Windows review workflow.

| Area | Test modules |
| --- | --- |
| Architecture and dependency boundaries | `test_architecture_boundaries.py` |
| Agent decisions, action execution, and goal verification | `test_agent_loop.py`, `test_d1_decision.py`, `test_d1_planner.py` (covers typed D1 action selection), `test_d1_completion_recovery.py`, `test_d1_transcript_values.py`, `test_d1_visual_confirmation.py`, `test_d1_voice_prompts.py`, `test_d1_protocol.py`, `test_browser_actions.py`, `test_goal_contracts.py`, `test_live_goal_verifier.py` |
| D1 requests, verification, trace, and transport boundaries | `test_d1_requests.py`, `test_d1_verifiers.py`, `test_d1_trace.py`, `test_d1_transport.py` |
| Browser integration and evaluation fixtures | `test_qt_browser_integration.py`, `test_public_canonical_contract.py`, `test_evaluation_route_fixture.py`, `test_d1_visual_smoke.py` |
| Speech, transcript, and voice evaluation | `test_speech.py`, `test_voice_evaluation.py`, `test_voice_collection.py`, `test_voice_fixtures.py`, `test_live_tts_microphone_smoke.py`, `test_transcript_simulation.py`, `test_transcript_simulation_smoke.py`, `test_smoke_logging.py` |
| Audio metrics and negative/idle evaluation | `test_asr_evaluation.py`, `test_hf_audio_negative_batch.py`, `test_hf_audio_negative_metrics.py`, `test_human_audio_negative_vad_batch.py`, `test_freeze_fleurs_idle_manifest.py` |
| Evaluation manifests, provenance, repository indexes, and scoring | `test_browser_holdout_scoring.py`, `test_browser_evaluation_runner.py`, `test_create_browser_release_holdout_v52.py`, `test_create_recovery_holdout_v45.py`, `test_audit_browser_holdout_disjointness.py`, `test_evaluation_manifest_validator.py`, `test_evaluation_provenance.py`, `test_repository_indexes.py`, `test_sanitized_holdout_scores.py`, `test_model_trace.py` |
| Model assets, provisioning, and language routing | `test_d1_model_assets.py`, `test_download_asr.py`, `test_provisioning.py`, `test_setup_windows_models.py`, `test_translation.py`, `test_translation_routing.py`, `test_app_workers.py`, `test_model_server.py` |
| Windows packaging, privacy, and third-party notices | `test_windows_build_config.py`, `test_windows_runtime_installer.py`, `test_package_privacy.py`, `test_verify_package_audit_binding.py`, `test_verify_windows_package_artifact.py`, `test_verify_package_license_inventory.py`, `test_stage_python_license_materials.py`, `test_pcm_asr_packaging.py`, `test_create_native_component_crosswalk.py` |

Hardware-dependent microphone and packaged-app checks are separate from the unit/integration suite. A passing test suite does not establish the held-out speech/browser thresholds or package redistribution clearance; see the [release status](../docs/evaluation/current-status.md), [evaluation tools](../scripts/README.md), and [packaging reviews](../docs/packaging/README.md).

The standalone Windows privacy-process regression is [`test_privacy_audit_process_tree.ps1`](test_privacy_audit_process_tree.ps1). It validates the helper-process audit used by `scripts/audit_windows_package_privacy.ps1`; it is not included in either Python test-runner count.
