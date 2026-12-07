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
| `.models/`, `build/`, `dist/`, `.venv/` | Local model assets, build output, and developer environment | These are local/ignored data, not source changes. Do not add them to Git. |

Root files are intentionally limited to project metadata, launch/build configuration, contributor instructions, and the roadmap. Historical holdout generators stay under `scripts/archive/holdout_generators/`; current task runners and audits stay directly under `scripts/` because CI and the documented commands invoke those paths. Do not relocate Windows build inputs without updating the packaging workflow and its references.

## Working conventions

- Keep model weights, participant recordings, consent records, and unrestricted run traces outside the checkout.
- Do not edit a frozen evaluation manifest or its result in place. Preserve its source revision, manifest identity, and independent verifier evidence.
- Distinguish transcript simulation, synthetic speech, and human microphone evaluation in code and reports; one is not evidence for another.
- Record release evidence against the exact source revision and package hash. A later build is a different candidate, even when source behavior is unchanged.
- Update the relevant index when adding scripts, test modules, evaluation data, or documentation.
- Keep unresolved release gates visible. Passing unit tests or a package build does not imply publication clearance.

## Local workflow

Follow the [development setup guide](docs/development-setup.md) for the pinned environment, model provisioning, and license prompts. Use the [test index](tests/README.md) and [script index](scripts/README.md) to select focused checks. Windows package workflow and evidence are documented in [`docs/packaging/README.md`](docs/packaging/README.md).
