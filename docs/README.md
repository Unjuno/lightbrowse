# Documentation map

## Project definition

- [System specification](specification.md) — product goal, architecture, and normative release gates.
- [System architecture overview](architecture/system-overview.md) — runtime components, ownership, and data boundaries.
- [Implementation roadmap](../ROADMAP.md) — milestone sequence; release evidence is maintained separately.
- [Browser engine decision](architecture/browser-engine.md) — Qt WebEngine and cross-platform rationale.
- [AgentMD setup notes](agentmd-project-setup.md) — repository-level agent guidance integration.

## Development

- [Contributor guide](../CONTRIBUTING.md) — repository layout and change conventions.
- [Development setup](development-setup.md) — Windows environment, local model provisioning, voice behavior, evaluation commands, and packaging notes.
- [Script index](../scripts/README.md) — setup, evaluation, diagnostics, and packaging entry points.
- [Test index](../tests/README.md) — test modules by subsystem and the CI-equivalent source-suite command.

## Evidence and operations

- [Evaluation index](evaluation/README.md) — current status, benchmark protocols, and frozen data.
- [Evaluation data index](evaluation/data/README.md) — manifest/result naming, immutability, and data handling rules.
- [Packaging index](packaging/README.md) — license, privacy, and signing reviews.
- [Windows packaging guide](packaging/windows-guide.md) — current build and install workflow; dated evidence is kept separately.

## Third-party materials

- [`../licenses/README.md`](../licenses/README.md) — staged license material inventory and review boundaries.

## Navigation rules

- Use `specification.md` for required behavior and release thresholds; use `evaluation/current-status.md` for whether those thresholds have evidence.
- Use `evaluation/history.md` and the dated files under `packaging/` for provenance and older runs. Historical results do not replace the current status ledger.
- Keep generated local state and private evaluation material outside Git. Frozen public/sanitized manifests and results belong in `evaluation/data/` under the rules in its README.
