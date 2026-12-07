# Human voice acceptance data review

Checked 2026-12-04 for existing Japanese and English speech data suitable for the release acceptance set.

## 2026-12-07 command-speech license follow-up

FutureBeeAI lists both a [Japanese wake-word and command dataset](https://www.futurebeeai.com/dataset/wake-words-and-commands-dataset/wake-words-and-commands-japanese-japan) and a [US English wake-word and command dataset](https://www.futurebeeai.com/dataset/wake-words-and-commands-dataset/wake-words-and-commands-english-us), each described as 20,000+ scripted clips from 50+ speakers. Their examples and categories center on vehicle, voice-assistant, and appliance requests; they are useful candidate material for general speech/command robustness, but they do not provide the browser-specific held-out prompts required here.

Rights distinguish the sample from a purchased set. The vendor's [sample-use policy](https://www.futurebeeai.com/policies/ai-ethics-responsible-policy#11-fair-use-and-evaluation-of-dataset-samples) restricts free samples to judging data quality, structure, and relevance before purchase; it explicitly disallows internal testing, research, model training, or product activity and requires deletion after 15 days unless a commercial agreement is executed. Therefore a free sample cannot be used to run Lightbrowse's ASR or acceptance benchmark. The published [standard data license](https://www.futurebeeai.com/policies/ai-data-license-agreement) permits model testing and product development for purchased datasets, but restricts redistribution or sharing, including on open-source platforms. Private internal evaluation may fit that grant; including the recordings in Lightbrowse, its repository, or a public evaluation artifact would not. The page's generic availability statement does not substitute for the signed agreement's specific scope.

The pages advertise custom collection of custom wake words/commands. A contract for the exact frozen browser prompts could create relevant human-spoken material, but price, task wording coverage, release-gate evaluation rights, retention, and speaker-level metadata/consent terms are not established by the public pages. No sample was downloaded, vendor contacted, purchase made, or terms accepted. Treat both off-the-shelf datasets as procurement leads only; neither currently counts as acceptance evidence.

Meta's [Fair-speech dataset](https://ai.meta.com/datasets/speech-fairness-dataset/) contains human-recorded English digital-assistant commands (26,471 utterances, 593 speakers), but its published [download agreement](https://ai.meta.com/datasets/speech-fairness-downloads/) grants use for measuring or evaluating robustness and algorithmic fairness of AI/ML models in speech applications. The full terms must be accepted to access it, and the stated purpose is narrower than a general browser-task semantic accuracy benchmark. No agreement was accepted and no data was downloaded; do not count it toward the positive release gate yet.

The [Fluent Speech Commands Public License](https://fluent.ai/wp-content/uploads/2021/04/Fluent_Speech_Commands_Public_License.pdf) explicitly restricts use to noncommercial and academic purposes and excludes commercial testing, benchmarking, industrial research, and product development. Despite its useful English command format, it is not eligible for Lightbrowse release acceptance under the current planned use.

These sources do not provide a ready-to-use, rights-cleared bilingual browser-command acceptance set. Free FutureBeeAI samples cannot be used for internal tests; paid sets may support private robustness evaluation under their standard license but are not browser-specific and cannot be redistributed. A custom collection could target the frozen prompts, subject to a reviewed contract and cost. Meta may support a narrower English robustness analysis after agreement review. None of these paths is authorized or counted in current scores.

## 2026-12-07 follow-up on newer Japanese speech sources

The current Mozilla Data Collective card for [Common Voice Scripted Speech 27.0 Japanese](https://mozilladatacollective.com/datasets/cmu5xbhnf00fmnq07z9p3aa70) identifies CC0-1.0, an ASR/read-speech task, and explicitly forbids speaker re-identification and re-hosting. Its 2026-09-11 corpus release has many human speakers, but its scripted sentence corpus does not contain the fixed browser-goal utterances. It remains suitable only for separately labeled ASR or non-command diagnostics, not positive semantic acceptance.

The [Hadou Voice Dataset card](https://huggingface.co/datasets/hadou1225/Hadou-Voice-Dataset) describes Japanese recordings by one speaker, including AICA/ITA readings. It permits broad model and creative use but forbids redistributing the original or transformed recordings as a standalone dataset/asset pack. One speaker and non-browser scripts cannot satisfy the bilingual two-speaker positive gate.

The [RIKEN Word Processor Operation Dialogue Speech Corpus](https://research.nii.ac.jp/src/en/RIKEN-DLG.html) is task-relevant Japanese speech: it includes requests to create documents and questions about word-processor operation, with 129 participants. Its publisher lists the corpus as **research purpose only**. It is therefore not eligible for this distribution-neutral product gate absent a separately granted use right, and its tasks do not cover the frozen browser prompts. The 2025 [DSLCMM paper](https://aclanthology.org/2025.iwsds-1.29/) describes Japanese multimodal human-system dialogues and gesture/facial-expression commands, but it does not establish a compatible browser-command task set or the exact audio redistribution terms needed here.

These checks do not close the human-speech gate. No reviewed source provides eligible human-spoken Japanese and English examples aligned to the frozen browser goals. Do not download restricted corpora or count read/assistant dialogue as positive browser-command results. The consented in-project recording route remains available once its positive end-to-end runner is implemented.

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
