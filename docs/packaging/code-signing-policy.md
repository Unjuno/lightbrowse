# Windows code-signing policy

Status: **RELEASE BLOCKER — no trusted signing service or publisher certificate is configured**

Lightbrowse must publish Windows installers and executables with an Authenticode signature issued by a publicly trusted code-signing certificate or an explicitly approved open-source signing service. A self-signed certificate is not sufficient. Until that path is active and verified, Windows outputs are review artifacts only and must not be presented as release downloads.

## Release signing controls

- Build the release candidate in the repository's hosted Windows workflow from an exact reviewed commit. Do not sign artifacts built on an untracked workstation.
- Run the locked test suite, package inventory, clean-install, package smoke, and privacy checks before requesting a signature.
- Require a named human release approver to inspect the commit, workflow run, package inventory, license/notice audit, and release notes before each signing request.
- Keep signing keys in a hardware-backed or managed signing service. Never place private keys or signing passwords in the repository, workflow artifacts, or source checkout.
- Sign the installer and every first-party executable that Windows users launch. Apply a trusted timestamp using SHA-256; then verify the final signature, signer identity, timestamp, and post-signing SHA-256 on the exact release asset.
- Publish detached SHA-256 checksums and identify the source commit and workflow run alongside the signed files.
- If any pre-release review file is unsigned, label it prominently `UNSIGNED REVIEW BUILD — NOT FOR PUBLIC DISTRIBUTION` and keep it out of the public release page.

## Current implementation status

The Windows workflow currently builds unsigned review packages, records `Get-AuthenticodeSignature`, and uploads short-retention CI artifacts. It has no signing step or repository-level signing credential. The latest checked package's `main.exe` reports `NotSigned`. No trusted publisher certificate is installed on the local build workstation. This policy does not claim that any signing provider has approved Lightbrowse.

The SignPath Foundation's published OSS criteria require an already released project and an OSI-approved license for all components. Lightbrowse's source is Apache-2.0, while the optional D1 Omni weights use a separate LFM Open License. That means eligibility cannot be assumed from the first-party source license alone; the provider would need to determine whether the project's distribution model qualifies. [SignPath Foundation eligibility and conditions](https://signpath.org/terms).

## Gate to close

Before marking Windows distribution ready, select and configure an eligible trusted signer, satisfy its terms and project eligibility review, complete an exact-commit non-publishing signing proof, verify the signed output, and record the signer and final artifact hashes. The proof must not publish a release. No external signing account, service integration, paid certificate, or legal terms have been accepted as part of this review.
