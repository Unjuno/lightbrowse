# Repository layout

This page explains where maintained code and evidence live. Start from the root [README](../README.md) for setup, [the documentation index](README.md) for project guidance, and [the scripts index](../scripts/README.md) for executable tooling.

## Tracked structure

| Path | Contents | Maintenance rule |
| --- | --- | --- |
| `lightbrowse/` | Qt desktop UI, browser adapter, typed action contract, D1 client, speech and provisioning code | Product source. Keep behavior boundaries documented in `docs/specification.md`. |
| `lightbrowse/app.py` | Main Qt window and UI coordination | Keep the window focused on UI and lifecycle coordination; startup and packaged smoke paths belong in `startup.py`. |
| `lightbrowse/startup.py` | CLI startup, packaged setup-child dispatch, and startup smoke checks | Keep package startup checks independent from window construction; preserve `app.main` as the compatibility entry point. |
| `lightbrowse/workers.py` | Background model-setup and browser-goal workers; Qt signals and request bridge | Keep blocking D1/goal execution outside the window class; the UI coordinates workers through signals and queued browser requests. |
| `lightbrowse/model_runtime.py` | D1 model/runtime selection, writable model-store resolution, and local inference-server lifecycle | Keep process startup and runtime discovery independent of the Qt window; the UI imports only the settings and server boundary it needs. |
| `lightbrowse/browser_scripts.py` | Page-side JavaScript for DOM observations and frame traversal | Keep injected page logic separate from Qt lifecycle and typed action execution in `qt_browser.py`. |
| `lightbrowse/d1_*.py` | D1 choice protocol, loopback transport, goal/value verification, and one-step planner | `d1_decision.py` is the compatibility facade; implementation belongs in the responsibility-specific module. |
| `tests/` | Unit, integration, package, and release-gate checks | Tests are grouped by the component or gate they exercise. |
| `scripts/` | Setup/build commands, evaluation runners, and diagnostics | Keep command paths stable: workflows, tests, and historical reports call these paths directly. The index distinguishes supported entry points from diagnostics and versioned generators. |
| `docs/` | Specification, architecture, current status, and dated evidence | Use `docs/README.md` and `docs/evaluation/README.md` as entry points. `docs/evaluation/current-status.md` is the live release summary; `status-history.md` and versioned reports preserve chronology. Dated reports and frozen manifests/results preserve provenance; do not rename, regenerate, or overwrite them to make a score look current. |
| `docs/development-setup.md` | Developer environment, model provisioning, evaluation, and diagnostic instructions | Keep the root README concise; update this guide when setup commands or prerequisites change. Commands assume the repository root as the working directory. |
| `licenses/` | Third-party notices, license texts, and package source materials | Preserve source paths and checksums used by package audits. |
| `.github/workflows/` | CI and Windows package review workflow | Update path filters whenever tracked build inputs move. |
| `.codex/agents/` | Project-specific AgentMD model profiles | These are intentional repository configuration, not local cache. |
| Root project files | Packaging metadata, lock files, app entry point, roadmap, and first-party license | Keep user-facing setup in `README.md`; detailed distribution steps belong in `docs/packaging-windows.md`. |

## Local and generated files

Model weights and runtime assets belong in `.models/` or an external model store. Virtual environments, caches, package build outputs, test coverage, and locally built wheels are ignored by Git. Raw recordings and user data must stay outside the repository. Never add generated package output or temporary benchmark results to the frozen evidence tree.

## Before moving or removing files

Search the repository for references from tests, packaging scripts, workflow path filters, and dated reports. Historical evaluation artifacts are intentionally retained even when a newer version exists. If a file is genuinely obsolete, remove it only after updating live references and recording why its evidence is no longer needed.
