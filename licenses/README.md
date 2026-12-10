# Third-party license materials

`../LICENSE` covers Lightbrowse's first-party code. It does not grant rights to redistribute third-party runtimes, model files, or browser-engine components.

## Contents

- [`QtWebEngine/`](QtWebEngine/) contains staged Qt WebEngine and Chromium license/source materials. See the [Qt WebEngine material notice](QtWebEngine/source-materials/LICENSE.md).
- [`python-runtime/`](python-runtime/) contains Python runtime license material staged for Windows package review.
  It also contains the pinned Intel OpenMP 2025.3.0.640 license and third-party notice candidate. The package stager copies these to `licenses/Native/`; their presence is evidence for review, not redistribution clearance.

## Review status

Presence in this directory means material was collected for review; it does not mean redistribution has been approved. The authoritative component-by-component status is the [license review](../docs/packaging/license-review.md). Package inventory and source-delivery evidence are tied to exact review builds and are tracked in the [release status ledger](../docs/evaluation/current-status.md).

Do not replace or regenerate staged notices without updating their provenance and hash records. Do not add downloaded model weights or private user data here.
