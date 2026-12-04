# Human voice acceptance data review

Checked 2026-12-04 for existing Japanese and English speech data suitable for the release acceptance set.

## Finding

No dataset reviewed here satisfies the full target of **natural human browser-command utterances in both Japanese and English**, with known speakers, sufficient language coverage, and rights compatible with the planned product evaluation. Existing public data can support narrower ASR or negative-speech diagnostics, but cannot be counted as the required positive browser-command set.

| Dataset | What the primary dataset source says | Fit for this gate |
| --- | --- | --- |
| [Google FLEURS](https://huggingface.co/datasets/google/fleurs) | CC BY 4.0, multilingual human recordings for ASR and speech tasks. The dataset card explicitly describes a read-speech focus and warns that it differs from noisier production speech. | Suitable for attributed read-speech ASR diagnostics and non-command controls. It is not a spontaneous browser-command corpus or ambient-noise set. |
| [Mozilla Common Voice Japanese 27.0](https://mozilladatacollective.com/datasets/cmu5xbhnf00fmnq07z9p3aa70) | CC0-1.0 scripted read speech; the dataset page forbids attempting to identify speakers and forbids rehosting or resharing the dataset. | Useful for Japanese read-speech ASR diagnostics. Its scripted sentences do not supply the required browser-command semantics; do not publish audio or infer speaker identities. |
| [uezo/maid-k2-3481-multilingual](https://huggingface.co/uezo/maid-k2-3481-multilingual) | The model card says its Japanese audio was generated with Irodori-TTS and its English with Qwen3-TTS; the included assistant400 text is CC0, while the model and data are listed as Apache-2.0 except CMU ARCTIC prompt text. | Has Japanese assistant-response and English casual synthetic speech that could extend TTS regression. It is not human speech and cannot count toward positive or human-negative release acceptance. No model weights or audio were downloaded for this review. |
| [ReazonSpeech](https://huggingface.co/datasets/reazon-research/reazonspeech) | Japanese television speech; the dataset card requires use solely for purposes permitted under Article 30-4 of the Japanese Copyright Act. | Not a general-purpose product acceptance corpus and not a browser-command set. Keep it out of this public-release gate. |

English voice-command corpora also need per-dataset term review: a dataset focused on smart-home intents is not automatically representative of browser commands, and research-only/noncommercial conditions cannot be silently treated as public-release clearance. Synthetic SAPI/TTS output is useful for regression but does not satisfy the human-speaker requirement.

## Evidence still required

- At least 100 held-out, human-spoken positive browser commands: 50 Japanese and 50 English, all 25 task prompts per language spoken by at least two consenting speakers per language.
- At least 100 separate human non-command/conversation and environmental-audio clips, with a predeclared false-activation oracle and no unintended browser actions.
- A frozen manifest, speaker-separated split, prompts and expected semantic goals, microphone/device conditions, scoring script, and retention/deletion record before evaluation.
- Count any unrequested clarification or transcript-review prompt on a negative/unknown clip as a false activation, even if the browser action layer blocks all state changes. Report browser actions and user-visible interactions separately so the action boundary cannot hide an unwanted start.
- Written consent and data-use rights for evaluation. Store raw audio outside the repository, avoid speaker-identifying analysis, and publish only aggregate scores unless participants explicitly consent to broader release.

Until qualifying data and consent are available, the human voice gate remains **OPEN**. Do not relabel read speech or TTS as natural human command acceptance evidence.
