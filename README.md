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

## Repository map

- `lightbrowse/` — browser app, speech and model integration, action loop, and goal verification.
- `tests/` — automated unit and integration tests; start with the [test index](tests/README.md).
- `scripts/` — setup, packaging, audits, and evaluation tools; start with the [script index](scripts/README.md).
- `docs/` — product specification, architecture, evaluation evidence, and release reviews; start with the [documentation map](docs/README.md).
- `licenses/` — first-party license and staged third-party license materials. Review the [redistribution status](docs/packaging/license-review.md) before packaging.
- `.github/workflows/` — CI and Windows package-review automation.
- `.codex/agents/` — project-scoped Codex agent configurations; repository work policy is in `AGENTS.md`.
- `pyproject.toml`, `uv.lock`, and `requirements-*.txt` — project metadata and pinned Windows development/build environments.
- `ROADMAP.md` — implementation milestones; release evidence and acceptance status live in `docs/evaluation/current-status.md`.

Keep model weights in ignored `.models/`, and keep participant recordings, consent records, and full evaluation traces outside the Git checkout.
