
# Packaging and release reviews

Check [current release status](../evaluation/current-status.md) first. It is the canonical gate summary; the documents below hold the supporting evidence and unresolved review details.

- [License review](license-review.md) — third-party notices, source availability, and remaining distribution questions.
- [Corresponding-source and relinking preparation](corresponding-source-and-relinking.md) — hash-pinned source candidates, what they do not yet prove, and recipient-facing work still required.
- [Native package review queue](native-review-queue.md) — exact-package, per-file checklist for the 115 native binary candidates; candidate mappings are not legal clearance.
- [Packaging evidence data](data/README.md) — package-bound candidate crosswalk snapshots with exact hashes and review status.
- [Privacy review](privacy-review.md) — observed network, microphone, and storage scope with limitations.
- [Privacy review history](privacy-review-history.md) — preserved dated source reviews and package probes; use the privacy review for the current summary.
- [Code-signing policy](code-signing-policy.md) — trusted Windows signing requirements and current status.
- [Windows packaging guide](windows-guide.md) — current build and install instructions.
- [Windows review history](windows-review-history.md) — preserved package builds and dated Windows review limitations.
- [License review history](license-review-history.md) — older exact-package inventories and provenance evidence.
- [Native component crosswalk tool](../../scripts/create_native_component_crosswalk.py) — creates an exact-package, hash-bound candidate map; it does not provide license clearance.

These documents record evidence and unresolved conditions; a passing build or hash inventory alone does not constitute distribution clearance.
