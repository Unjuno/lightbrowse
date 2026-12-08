# Windows packaging and install guide

This page describes the current local build and review workflow. The authoritative release decision and latest candidate evidence are in [current release status](../evaluation/current-status.md). The older run-by-run package notes are preserved in [Windows review history](windows-review-history.md).

## Build a local review package

Use a supported standard CPython installation and the build dependencies described in [development setup](../development-setup.md). From the repository root:

```powershell
.\scripts\build_windows.ps1
```

The script validates the Python and Nuitka versions and requires Visual Studio C++ build tools. It creates `Lightbrowse.dist` in the repository root by default. To place output elsewhere, set `LIGHTBROWSE_BUILD_OUTPUT` to a dedicated directory before running the script.

The build accepts standard CPython 3.11, 3.13, or 3.14, Nuitka 4.4, Visual Studio 2022 x64 C++ tools with MSVC 14.44 or later, and a registered Windows SDK. CPython 3.14.10 is the current verified development baseline. The build script checks these prerequisites and stops before compilation if the toolchain is below the required version.

The standalone build excludes model weights and inference runtime. On first use, the app's **Install local AI models** flow displays the D1 model terms and requires explicit acceptance before downloads begin. Keep sufficient disk space and network access available; see [model setup](../development-setup.md).

## Install and remove a review build

Run `scripts\Install-Lightbrowse.ps1` from the extracted package to install into the current user's Lightbrowse program directory and create a Start Menu shortcut. The installer refuses to overwrite an existing destination. Remove it with `scripts\Uninstall-Lightbrowse.ps1`; the uninstaller is restricted to a marked Lightbrowse installation and preserves the separate user model store.

## Review checks and release status

The hosted [Windows review workflow](../../.github/workflows/windows-review.yml) runs the locked test suite, builds and inventories the package, stages Qt WebEngine notice materials, and performs package smoke and installation checks. Hash-pinned Qt/PySide upstream source candidates are collected only on manually dispatched workflow runs; push-triggered runs do not stage them. In either case, the Qt WebEngine binary/source correspondence is unresolved, and staged candidates are not a verified source offer. The workflow checks do not by themselves establish active-use privacy, legal redistribution clearance, a durable corresponding-source/relink path, or trusted signing.

Before any public distribution, review the [license and source obligations](license-review.md), [privacy evidence](privacy-review.md), and [code-signing requirements](code-signing-policy.md). Do not distribute an unsigned review artifact or a candidate while any gate in the [release status ledger](../evaluation/current-status.md) remains open.
