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

## Distribution paths checked on 2026-12-02

- **Microsoft Store via MSIX:** Microsoft signs the package after Store certification, and current Partner Center onboarding lists no registration fee for individual or company accounts. This avoids maintaining a publisher signing certificate, but it changes the release format and delivery channel from the present unpackaged review directory. It requires a verified Partner Center account, a Store identity/listing, MSIX conversion, and certification. No account was created and no submission was made. [Microsoft code-signing options](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options), [developer account setup](https://learn.microsoft.com/en-us/windows/apps/publish/partner-center/open-a-developer-account), [Store distribution overview](https://learn.microsoft.com/en-us/windows/apps/publish/get-started).
- **Direct GitHub/web distribution:** The current standalone package must carry a certificate chain trusted by Windows. Microsoft's current guidance recommends Azure Artifact Signing for supported regions at about USD 9.99/month; it requires identity validation, and initial SmartScreen reputation still builds over time. A CA-issued OV certificate is another route, generally a paid annual service. Neither has been purchased or configured. [Microsoft code-signing options](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options).
- **SignPath Foundation:** The free OSS path remains uncertain for this project: the Foundation requires the project to be already released in the form being signed and all components to use an OSI-approved license. The separately licensed optional D1 weights mean eligibility cannot be presumed.

The current workflow produces a standalone directory and PowerShell per-user installer, so direct-distribution signing matches the existing artifact. Store MSIX is a viable no-certificate alternative but requires a packaging and publishing decision and the account holder's identity verification. Do not silently switch channels or submit an app; keep the current outputs labeled as unsigned review builds until one complete trusted route is validated.

## Gate to close

Before marking Windows distribution ready, select and configure an eligible trusted signer, satisfy its terms and project eligibility review, complete an exact-commit non-publishing signing proof, verify the signed output, and record the signer and final artifact hashes. The proof must not publish a release. No external signing account, service integration, paid certificate, or legal terms have been accepted as part of this review.
