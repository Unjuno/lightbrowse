# Corresponding-source bundle preparation

## Latest completed package companion

Windows review run [47729808776](https://github.com/Unjuno/lightbrowse/actions/runs/47729808776) passed for product source `ebc4ccf5ea281d1b6173fe09791acef964171622`. The workflow generated a corresponding-source companion tied to `main.exe` SHA-256 `2f733170850d3865ca2ab63ff4c70099fc3b96e6bf02e586da2416c678a8c4aa`; the archive is **711,894,356 bytes**, SHA-256 `27e702cc749d5556310e243b472bbb815a6d91caf76feb54a514755ccf3ef996`, and temporary artifact `lightbrowse-corresponding-source-47729808776` expires **2027-01-06**. It contains the first-party source and staged Qt/PySide source and notice materials. See the [exact Windows review report](windows-review-47729808776.md).

This is a temporary CI review artifact, not a durable recipient source offer. It does not establish complete binary/source correspondence, validate recipient relinking/replacement or installation information, or complete legal review.

## Earlier local bundle assembly

For Windows package review run [47622173221](https://github.com/Unjuno/lightbrowse/actions/runs/47622173221), the repository now has a repeatable bundler and a pinned source-archive manifest:

- Builder: [`scripts/build_corresponding_source_bundle.py`](../../scripts/build_corresponding_source_bundle.py)
- Archive manifest: [`qt-source-archives.json`](../../licenses/QtWebEngine/source-materials/qt-source-archives.json)
- Reviewed package report: [`windows-review-47622173221.md`](windows-review-47622173221.md)

The builder checks the SHA-256 of all eight Qt WebEngine, PySide6, and Qt module source archives before packaging them with the exact package's indexed notice/license materials and a tar archive of the first-party source checkout. It records the source-code/build checkout commit plus the associated executable hash. It refuses to overwrite an existing bundle.

The verified review bundle is stored outside Git at `D:/CodexData/Lightbrowse/source-companion-47622173221-code-8d5.zip`:

- Size: **701,192,572 bytes**
- SHA-256: `f75536d0fa9376ae7b244c846e05ca15051b2744fa58559c0a5d648a3dab4942`
- Contents: **8** pinned source archives and **90** license/notice files
- Associated `main.exe` SHA-256: `41f3bb3ecfbda34b862bdc7b2cc03fbc2dcb01c5512e17b872317b793ba9598e`
- First-party source commit: `8d5b7472e186c758a90d20a409314751ca4fde38`
- Windows build checkout commit: `1b824850f0e3c7e8ae8fb85c844cba0d52052e2f`

The archive was reopened and checked end to end: ZIP integrity passed, all eight source archive hashes matched the pinned manifest, all 90 notice/license files were present, and the metadata matched the binary and source revisions.

## Reproduction

```powershell
.\.venv\Scripts\python.exe scripts\build_corresponding_source_bundle.py `
  --source-dir D:\CodexData\Lightbrowse\qt-source-review-47461895348 `
  --license-materials-dir D:\CodexData\Lightbrowse\audit-47622173221\lightbrowse-license-materials\licenses `
  --output D:\CodexData\Lightbrowse\source-companion-review.zip `
  --source-revision 8d5b7472e186c758a90d20a409314751ca4fde38 `
  --build-revision 1b824850f0e3c7e8ae8fb85c844cba0d52052e2f `
  --binary-sha256 41f3bb3ecfbda34b862bdc7b2cc03fbc2dcb01c5512e17b872317b793ba9598e
```

## What remains open

This is a verified source-material bundle, **not a durable source offer or legal clearance**. It has not been published as an asset controlled by the project, the reviewed executable does not tell recipients where to obtain this bundle, and its archive set has not been proven to be a complete binary-to-source map for every bundled component. Recipient instructions for rebuilding/relinking modified Qt libraries and running the re-linked application have not been validated. The Qt FAQ specifically says a source link controlled only by Qt is not enough for a written offer; Qt's LGPL guidance also calls for complete corresponding source, relink/replacement ability, and installation information. See [Qt's LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations) and [Qt Open Source Licensing FAQ](https://www.qt.io/faq/qt-open-source-licensing).

Before a public release, attach the verified source bundle to the exact versioned release, include a matching source-offer notice and recipient instructions in the binary package, test the documented replacement/relink path, and complete a component-specific license review. Do not describe this review artifact as cleared for distribution.

## CI source delivery structure

The Windows review workflow now prepares the pinned source archives for every package review run, not only manually dispatched runs. It creates a `git archive` snapshot from the exact checkout, builds a source companion against that run's executable hash and staged package notices, and uploads the resulting ZIP as a 30-day CI artifact. This makes the source artifact reproducible and tied to the review package; it is still temporary and does not replace a durable release asset or close the open legal/relink checks.
