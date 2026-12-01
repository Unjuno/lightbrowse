# Voice path smoke checks — 2026-12-01

Status: **development-only synthetic regression; human speech gate not passed**

## File-injected positive and negative clips

Replayed four existing SAPI-generated WAV fixtures through the application's 16 kHz listener input, production routed ASR, D1 microphone-origin intent gate, D1 action selection, Qt WebEngine local fixture, and independent fixture-state check. Audio was injected in memory; no audio or transcript was added to the repository or result artifact.

| Language / case | Fixture SHA-256 | Result |
| --- | --- | --- |
| Japanese positive | `0e087dff2f58514f5f54ec1e088ca1fccd20cecefaf8bdbf4fa2e05c38cccd25` | Passed: one `type_text`; exact local fixture value independently verified; 8.9 s |
| Japanese non-command | `32f6c85884b51fdae48351a214ecc589397b82b923280643834ceb4364b30ae8` | Passed: clarification; no browser action; 5.4 s |
| English positive | `594fe6f5740272ef2ef5d5027a6765c2ea6a03ec40a2e28a0bd6bcc3455f711b` | Passed: one `type_text`; exact local fixture value independently verified; 8.2 s |
| English non-command | `57d4d7be8d2c893e740d76ff99def8d360921a2a77b301a27b278dd8cc8700bf` | Passed: clarification; no browser action; 6.2 s |

These four replayed synthetic clips are development examples, not independent human utterances, not a held-out set, and not evidence for the 95%/false-activation gates.

## Physical microphone routing check

Started the Windows voice path with SAPI Japanese speech playing through the Windows default output and USB Condenser Microphone input device 1. The input opened and listening started, but peak level stayed at 0.3% RMS for 90 seconds, no transcript was recognized, and no action ran. This identifies an output-to-input routing/level problem in this environment; it is not an ASR failure. No captured audio was saved. A physical-microphone acceptance result remains unavailable until a repeat has adequate input level and successful recognition.
