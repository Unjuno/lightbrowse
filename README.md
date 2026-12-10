# Lightbrowse

Lightbrowse is being built as a local, single-window browser operated through ordinary spoken goals. Its intended decision maker is Liquid AI D1 Omni: the app presents the current observation and available typed actions, D1 selects one, and the browser validates and executes that exact selection.

This repository is under active implementation. See the [documentation map](docs/README.md), [system specification](docs/specification.md), [architecture overview](docs/architecture/system-overview.md), and [current release evidence](docs/evaluation/current-status.md); the release gates are not yet met.

Contributors: see [CONTRIBUTING.md](CONTRIBUTING.md) for the repository layout and rules for preserving frozen evaluation and release evidence.

Unless a file says otherwise, Lightbrowse's first-party source code is licensed under [Apache-2.0](LICENSE). This license does not replace the separate terms for Qt, Chromium, model weights, or other third-party components. The current Windows executable is not cleared for distribution; see the [license and notice review](docs/packaging/license-review.md) and [Windows code-signing policy](docs/packaging/code-signing-policy.md).

## Quick start

The detailed Windows setup, model provisioning and license acceptance, microphone behavior, evaluation commands, and packaging notes are in the [development setup guide](docs/development-setup.md). Follow its model setup instructions before launching the app.

Install the project and development tools from the checked-in lock file (requires `uv` and CPython 3.14.10):

```powershell
uv sync --locked --extra dev --python 3.14.10
```

## Where to start

| If you need to… | Start here |
| --- | --- |
| Understand the product goal and acceptance gates | [System specification](docs/specification.md) |
| See what is implemented and what still blocks release | [Current release status](docs/evaluation/current-status.md) |
| Install the development environment or provision local models | [Development setup](docs/development-setup.md) |
| Find the runtime component boundaries | [System architecture](docs/architecture/system-overview.md) |
| Run a focused tool or regression check | [Script index](scripts/README.md) and [test index](tests/README.md) |
| Build or review a Windows package | [Packaging index](docs/packaging/README.md) |
| Contribute without changing frozen evidence accidentally | [Contributor guide](CONTRIBUTING.md) |

## Repository map

| Area | Contents and boundary |
| --- | --- |
| `lightbrowse/` | Runtime browser, speech, local model integration, action loop, and goal verification. |
| `tests/` | Unit and integration tests; hardware-dependent microphone and package checks are documented separately. |
| `scripts/` | Current setup, packaging, audit, and evaluation entry points. Superseded holdout generators live in `scripts/archive/`. |
| `docs/` | Product specification, architecture, evaluation protocols and records, and release reviews. `docs/evaluation/current-status.md` is the release status source of truth. |
| `docs/evaluation/data/` | Frozen manifests and selected sanitized evidence. Preserve versioned inputs/results; do not treat them as build output. |
| `licenses/` | First-party license and staged third-party materials. Staging is not distribution clearance; see the [license review](docs/packaging/license-review.md). |
| `.github/workflows/` | CI and exact-source Windows package-review automation. |
| `.codex/agents/` | Project-scoped Codex agent configurations; repository-wide policy remains in `AGENTS.md`. |
| `pyproject.toml`, `uv.lock`, `requirements-*.txt`, `pysidedeploy.spec` | Project metadata and pinned development/build configuration. |
| `ROADMAP.md` | Milestone sequence. Measured results and release blockers stay in the current status ledger and dated evidence. |

Local model weights, virtual environments, participant recordings, consent records, full traces, and package artifacts stay outside Git. `.gitignore` excludes common model and raw-audio formats as well as named private-data directories. If a small synthetic fixture must be versioned, document its provenance and add a narrowly scoped exception; never force-add participant audio or full traces. Model weights belong in the ignored `.models/` directory.
