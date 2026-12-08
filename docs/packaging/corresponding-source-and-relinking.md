# Corresponding-source and relinking preparation

**Status: engineering draft; not a source offer, legal opinion, or distribution clearance.**

This page records what the current Windows review workflow collects and what must still be done before any release. A hash-verified upstream archive is only a candidate until it is connected to the exact libraries in the exact release package, including downstream changes and build inputs. Do not present this draft or the workflow's 30-day artifact as a recipient's durable source-delivery path.

## Current evidence

The latest completed package review is manual Windows run [48156255430](https://github.com/Unjuno/lightbrowse/actions/runs/48156255430), for PR head `c5d4556a688f8f35dc77021cc7e31dc6ef0f909f`. Its unsigned 594-file package passed the locked source suite, smoke, clean-folder/per-user installation, and inventory generation. The ZIP's published digest and all 594 members were independently matched to the CI inventory. Qt WebEngine runtime/notices and hash-verified Qt/PySide source candidates were staged. Source-candidate artifact `16213412443` was independently downloaded to `D:/CodexData/Temp/lightbrowse-source-candidates-48156255430.zip`; its 695,838,970-byte size and SHA-256 matched GitHub metadata, and all eight source archives inside matched their pinned SHA-256 values. The package artifact is `16213522176` with GitHub ZIP digest `dd13dd6d7e4f9e757c31e163985c5b56e29c37df010e7bf692e43324617cab73`. Both archives are temporary local/Actions artifacts and do not constitute a durable source offer. The 115-row native crosswalk remains unreviewed; exact binary/source correspondence, modifications/build inputs, recipient relinking instructions, applicable license duties, and durable recipient-facing delivery remain unverified. Package identity and gate scope are tracked in [current release status](../evaluation/current-status.md) and [Windows review history](windows-review-history.md).

[`scripts/prepare_qtwebengine_source_asset.ps1`](../../scripts/prepare_qtwebengine_source_asset.ps1) verifies these upstream archives before staging them:

| Candidate | Pinned source archive | SHA-256 | Scope stated by the collector |
| --- | --- | --- | --- |
| Qt WebEngine | [Qt WebEngine 6.140.0](https://download.qt.io/official_releases/qtwebengine/6.140/6.140.0/src/qtwebengine-everywhere-src-6.140.0.tar.xz) | `82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3` | Qt WebEngine and Qt PDF candidates |
| Qt for Python | [PySide6 6.12.0 source](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.0-src/pyside-setup-everywhere-src-6.12.0.tar.xz) | `099c1a597cf33c1b000e11cf68a0b82d216fb802bf81726efc720394f10c7751` | PySide/Shiboken source candidate |
| Qt base | [qtbase 6.12.0](https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtbase-everywhere-src-6.12.0.tar.xz) | `a951bd163c7b80fc6b8c88d7668fb56abf91c152373e13c10666763238131307` | Core, Gui, Network, OpenGL, PrintSupport, Test, Widgets |
| Qt declarative | [qtdeclarative 6.12.0](https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtdeclarative-everywhere-src-6.12.0.tar.xz) | `311f3a2603e1973bb59baef9dfa740a376de713157d4782ee043681e889c9260` | Qml, QmlMeta, QmlModels, QmlWorkerScript, Quick, QuickWidgets |
| Qt image formats | [qtimageformats 6.12.0](https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtimageformats-everywhere-src-6.12.0.tar.xz) | `0943132b5db8de6b6a7f1d162682173e8763c7ed94e80fd39113292845f67762` | Image-format plugins |
| Qt SVG | [qtsvg 6.12.0](https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtsvg-everywhere-src-6.12.0.tar.xz) | `e4ab39534ec97987b1b9b60ef7f4d3253d5912a69f8c713a01753174a4029331` | Qt SVG |
| Qt positioning | [qtpositioning 6.12.0](https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtpositioning-everywhere-src-6.12.0.tar.xz) | `b060d410fac7413b05a0e7938bbf3325f7ad08d7df14af3956270f0696e76763` | Qt Positioning |
| Qt WebChannel | [qtwebchannel 6.12.0](https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtwebchannel-everywhere-src-6.12.0.tar.xz) | `9afdfb64855b33c1cc16a4fdce69a556876f0d5b9df79d88de7306ffa2dca327` | Qt WebChannel |

The script records collection time and hashes in `SOURCE-ARCHIVE-METADATA.txt`. It explicitly leaves exact binary-to-source correspondence, third-party build inputs, notices, recipient relinking instructions, and installation information unresolved. The workflow currently uploads this source companion as a 30-day Actions artifact only when manually dispatched; it is not durable recipient delivery.

## Required before a release candidate can close this gate

1. **Bind all package binaries to source.** Start from the exact final package inventory and hashes. Map every Qt, PySide/Shiboken, Chromium, plugin, and other covered native binary to its exact source release/revision, build options, patches, and any required third-party source. Record unresolved or unmatched rows; do not infer a match from version labels alone.
2. **Rebuild and record modifications.** Reproduce the distributed libraries from the identified source and toolchain, or otherwise establish correspondence under the applicable license. Preserve source patches, configuration, build dependencies, and notices with the package hash.
3. **Exercise relinking and replacement on Windows.** Provide a recipient-facing procedure and necessary compatible build/relink materials. Demonstrate that a modified library can be substituted or relinked and that the resulting application launches and works on the target Windows setup. Record the exact steps and tested package hash.
4. **Provide durable, release-matched delivery.** Keep the source package and recipient instructions available for the required period through a controlled, stable channel tied to the released binary. Confirm downloaded files against published hashes. A transient CI artifact is not sufficient evidence of durability.
5. **Review each component's actual license path.** Resolve the applicable license option and separate third-party terms for every distributed component. Include the required license texts and prominent notices in the package and in this repository's public release materials where required.
6. **Re-run package acceptance on the same artifact.** Once the source, license, relinking, privacy, and signature decisions are settled, verify the final installed package and signature against the exact inventory. Any rebuilt binary is a new candidate and invalidates evidence tied only to the previous package.

Qt's official [LGPL obligations page](https://www.qt.io/development/open-source-lgpl-obligations) says complete corresponding source for used LGPL libraries, including modifications, must be delivered or made available under a written offer, and describes user relinking rights. Its [open-source licensing FAQ](https://www.qt.io/faq/qt-open-source-licensing) separately notes Qt WebEngine's Chromium obligations. Which obligations apply depends on the exact components and licenses in the distributed artifact; this engineering checklist does not determine that question. Obtain a component-level review before distribution.

## Release decision

Until the exact-package mapping, durable source delivery, recipient relinking procedure, and component review are evidenced, keep redistribution marked **OPEN** and do not publish the Windows binary. The authoritative gate state remains in [current release status](../evaluation/current-status.md); the broader packaging record is indexed in [packaging reviews](README.md).
