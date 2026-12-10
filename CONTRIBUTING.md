# Contributing to Lightbrowse

This guide explains where changes belong and how to preserve release evidence. Product and release requirements are defined in [`docs/specification.md`](docs/specification.md); current gate status is in [`docs/evaluation/current-status.md`](docs/evaluation/current-status.md).

## Repository layout

| Path | Contents | Change policy |
| --- | --- | --- |
| `lightbrowse/` | Application, browser adapter, speech, model, and evaluation support code | Keep runtime responsibilities aligned with [`docs/architecture/system-overview.md`](docs/architecture/system-overview.md). |
| `tests/` | Unit and integration tests | Use the subsystem index in [`tests/README.md`](tests/README.md). |
| `scripts/` | Setup, model acquisition, packaging, audit, and evaluation entry points | Use [`scripts/README.md`](scripts/README.md); superseded holdout generators are under `scripts/archive/`. |
| `docs/` | Product specification, architecture, evaluation protocols, and release reviews | Update the relevant index in [`docs/README.md`](docs/README.md) when adding a top-level guide. |
| `docs/evaluation/data/` | Frozen, sanitized manifests and selected result summaries | Treat frozen inputs and recorded results as immutable; create a new version for new evaluation cases. |
| `licenses/` | First-party license and staged third-party license materials | Staged material is not automatically legal clearance; use the packaging review. |
| `.github/workflows/` | CI and Windows packaging-review automation | Keep workflow inputs and produced evidence tied to the exact source revision and package hash. |
| `.codex/agents/` | Project-specific Codex agent settings | Keep repo policy and contributor requirements in `AGENTS.md` and the contributor guide, not only in agent profiles. |
| `.models/` | Downloaded model weights and runtime assets | Keep local and ignored; never commit model binaries. |
| `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `*.egg-info/` | Developer environment and tool caches | Generated local state; do not add it to Git. |
| `build/`, `dist/`, `deployment/`, `Lightbrowse.dist/`, `artifacts/`, `lightbrowse-package-build.*.log`, `.pysidedeploy-build-*.spec` | Package output, build logs, temporary deployment configuration, and audit artifacts | Rebuild locally or retain as external, run-specific evidence; do not commit generated output. |

Root files are intentionally limited to project metadata, launch/build configuration, contributor instructions, and the roadmap. Historical holdout generators stay under `scripts/archive/holdout_generators/`; current task runners and audits stay directly under `scripts/` because CI and the documented commands invoke those paths. Do not relocate Windows build inputs without updating the packaging workflow and its references.

Repository text files use UTF-8, LF, and a final newline as configured in `.editorconfig`. Python and PowerShell use four-space indentation. Markdown preserves intentional trailing spaces (for example, hard line breaks). Keep generated coverage reports, OS metadata files, and local caches out of version control.

### Main code boundaries

- `lightbrowse/agent_loop.py` owns the observe/decide/act/verify cycle; shared loop contracts live in `lightbrowse/agent_loop_types.py`.
- `lightbrowse/d1_decision.py` coordinates D1 action selection. Request construction, action finalization, transcript-value checks, visual confirmation, and voice prompts are kept in focused `d1_*.py` modules.
- `lightbrowse/browser_actions.py` defines browser actions; `lightbrowse/qt_browser.py` adapts them to Qt WebEngine. Goal interpretation and independent completion checks live in `goal_language.py`, `goal_contracts.py`, and `goal_state_verifier.py`.
- `lightbrowse/app.py` composes the desktop UI and workers. Keep device/model setup and background work in their dedicated worker and provisioning modules.

Keep these boundaries descriptive, not absolute: when moving a responsibility, update the architecture overview, the affected subsystem tests, and the relevant README index in the same change. Avoid broad file moves where workflows or frozen evidence refer to stable paths.

## Evaluation data and generated files

The many numbered files in `docs/evaluation/data/` are versioned evaluation inputs and selected sanitized results, not disposable build output. Keep frozen manifests and their result summaries immutable; create a new version when acceptance cases change. The current browser/recovery generator entry points are indexed in `scripts/README.md`; older generators are archived for reproducibility. Full traces, participant audio, consent records, model weights, and package artifacts stay outside Git. The evaluation index identifies which run is current; do not infer that from the largest filename suffix alone.

Before moving or deleting a script or build input, search its references in `.github/workflows/`, the documentation indexes, and packaging scripts. Update every caller and index in the same change. The script and test indexes are intended to enumerate the current top-level entry points and test modules.

## Working conventions

- Keep model weights, participant recordings, consent records, and unrestricted run traces outside the checkout. `.gitignore` excludes common model/audio formats and named private-data directories; only add a narrowly scoped exception for a documented synthetic fixture.
- Do not edit a frozen evaluation manifest or its result in place. Preserve its source revision, manifest identity, and independent verifier evidence.
- Distinguish transcript simulation, synthetic speech, and human microphone evaluation in code and reports; one is not evidence for another.
- Record release evidence against the exact source revision and package hash. A later build is a different candidate, even when source behavior is unchanged.
- Update the relevant index when adding scripts, test modules, evaluation data, or documentation.
- Keep unresolved release gates visible. Passing unit tests or a package build does not imply publication clearance.

## Local workflow

Follow the [development setup guide](docs/development-setup.md) for the pinned environment, model provisioning, and license prompts. The [test index](tests/README.md) documents the CI-equivalent source check and pytest for development reporting. Use the [script index](scripts/README.md) to select focused checks. Windows package workflow and evidence are documented in [`docs/packaging/README.md`](docs/packaging/README.md).
