# Human speech evaluation dataset assessment

Status: **OPEN — no dataset selected for the final speech gate**

Reviewed: 2026-12-01

The final gate requires Japanese and English human speech, positive browser instructions, and negative conversational/noise clips. Synthetic TTS remains useful for deterministic regression, but it cannot establish performance on human speakers.

## Candidates reviewed

| Dataset | Evidence | Fit for this release gate |
| --- | --- | --- |
| Mozilla Common Voice Spontaneous Speech 5.0 English | CC0-1.0; 5,898 human clips (18.6 hours) responding to open-ended questions. The data-use rule prohibits trying to identify speakers or re-hosting the dataset. [Official dataset card](https://mozilladatacollective.com/datasets/cmu5nqn1h00vwmi07b4dbk085), [Common Voice data terms](https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/) | Useful English non-command conversation negatives. It is English-only and contains no browser-goal command prompts, so it cannot score positive intent accuracy or cover Japanese negatives. Keep speaker IDs pseudonymous and do not attempt re-identification. |
| Mozilla Common Voice 27.0 Japanese | CC0-1.0; 14.36 GB of Japanese read speech. The dataset terms prohibit speaker re-identification and re-hosting. [Dataset card](https://mozilladatacollective.com/datasets/cmu5xbhnf00fmnq07z9p3aa70) | Human Japanese audio, but read sentences are not browser instructions. The large corpus is unnecessary for a small held-out evaluation set; it may help assess general ASR robustness, not goal/intent success. |
| Google FLEURS English test subset | FluidInference's pinned mirror identifies the test set as CC BY 4.0 and provides English human speech with aligned transcripts. [Pinned dataset card](https://huggingface.co/datasets/FluidInference/fleurs-full/tree/1cca811bb8ea4d370345f108f00518167040282c) | Used for 100 English read-speech negative/idle samples through the app's file-injected listener. Useful for English incidental-speech rejection only; it contains no browser-goal positives and does not establish live microphone performance. Audio is not redistributed; attribution is included in the evaluation record. |
| J-CHAT Japanese spoken dialogue | The 2026 paper describes 76,000 hours sourced from YouTube and podcasts, but the paper/anthology record does not state an audio reuse license. [ACL Anthology paper](https://aclanthology.org/2026.lrec-1.444/) | Not cleared for use as evaluation audio from the published information. The “open-source” description alone does not establish rights to the underlying recordings; do not download or use until the exact audio license/provenance is verified. |
| SpeechData.ai Japanese conversational speech | Dataset card states 500 hours from 50 consented speakers, commercial evaluation rights, no audio hosted on Hugging Face, and a listed price of USD 95/hour; sample audio is available on request. [Dataset card](https://huggingface.co/datasets/SpeechDataAI/japanese-conversational-speech) | A potentially suitable Japanese human-conversation negative set if the vendor confirms sample evaluation terms in writing. It does not provide browser commands, samples require contacting the vendor with a company email, and purchase requires explicit budget approval. No contact or purchase was made. |
| HTH Japanese casual conversation preview | Hugging Face marks the dataset `license: other`; the card says only a five-minute preview is in the repository and the full dataset is sold commercially. [Dataset card](https://huggingface.co/datasets/HTH-inc/japanese-casual-conversational-speech-golden-dataset-preview/blob/main/README.md) | Not cleared for evaluation-audio use from the published card. No download or use. |
| MagicData Japanese spontaneous conversation | HF repository metadata says Apache-2.0, but the card's usage section says non-commercial academic research only and refers commercial users to a separate arrangement. [Dataset card](https://huggingface.co/datasets/MagicDataTech/Japanese_Spontaneous_Conversation_Training_Dataset/blob/main/README.md) | Terms conflict; do not use for this public-project gate without written clarification or a commercial license. No download or use. |
| Google Speech Commands | CC BY 4.0; 65,000 one-second utterances of 30 short English words from thousands of contributors. [Google release description](https://research.google/blog/launching-the-speech-commands-dataset/) | Suitable for keyword spotting or a small English noise/command-boundary diagnostic. It does not contain natural browser goals or Japanese speech. |
| Fluent Speech Commands | 30,043 English smart-home/assistant utterances from 97 speakers; CC BY-NC-ND 4.0. [Dataset description and license](https://flageval.baai.ac.cn/docs/en/audio/Intent-Classification/Intent-Classification.html) | Human natural commands, but not browser tasks. Non-commercial/no-derivatives terms are a poor fit for a public project evaluation pipeline; do not use unless the exact use is separately cleared. |
| Meta Fair-speech | 26,471 unscripted English commands from 593 U.S. speakers; Meta describes access as open but the license as “Limited” and links separate license text. [Meta dataset page](https://ai.meta.com/datasets/speech-fairness-dataset/) | Potential English robustness diagnostic, not Japanese or browser-specific. Do not download or incorporate until the linked data license is reviewed against the intended use and redistribution policy. |
| Japanese command datasets surfaced in search | Some are commercial or separately licensed, including the Nexdata 207-hour Japanese-speaking-English command corpus. [ELRA catalogue entry](https://catalog.elra.info/en-us/repository/browse/ELRA-S0422/) | No permissive, clearly reusable Japanese natural browser-command audio set was confirmed in this review. |

## 2026-12-01 additional candidate check

These two newly surfaced Japanese conversation datasets do not resolve the gate: HTH's preview has an `other` license without a clear preview-specific grant, while MagicData's card conflicts between Apache-2.0 repository metadata and its non-commercial-only usage text. SpeechData.ai is the clearest commercial route for Japanese conversational negatives: its card states that speakers gave commercial-use consent, but samples require a company-email request and the listed price is USD 95 per hour. No vendor was contacted, no terms were accepted, and no purchase or download was made. These options only cover Japanese conversation negatives; none provides labeled browser-command positives or the complete bilingual set.

## 2026-12-01 multilingual spoken-intent candidate check

Checked two research datasets whose task type initially looked closer to the goal. Speech-MASSIVE contains crowdsourced, human-recorded spoken intents and is released under CC-BY-SA, but its 12 languages are Arabic, German, Spanish, French, Hungarian, Korean, Dutch, Polish, European Portuguese, Russian, Turkish, and Vietnamese; it contains neither Japanese nor English. MInDS-14 has crowdsourced human speech in three English varieties, but no Japanese; its intents are banking-domain instructions, and the paper describes access as open to the research community without specifying a reuse license in the paper. Neither is a valid replacement for the bilingual browser-command set. No files were downloaded.

Sources: [Speech-MASSIVE paper and language list](https://www.isca-archive.org/interspeech_2024/lee24i_interspeech.pdf), [MInDS-14 paper and collection terms](https://aclanthology.org/2021.emnlp-main.591.pdf).

## Decision

No single candidate found here supports a held-out bilingual test of natural browser instructions under clearly reusable terms. Common Voice spontaneous English can contribute only to the English non-command subset; it does not cover Japanese or positive browser goals. Do not combine these datasets and report that as the requested speech gate: the task domains, languages, license conditions, and utterance styles differ.

The remaining viable route is a small, consented human evaluation set recorded specifically for this project, with documented consent, language/speaker labels, held-out prompts, and a retention plan. A separately licensed commercial corpus is another option, but would require an explicit license and cost review before acquisition. The human speech gate remains **NOT PASSED**; current TTS and English-only conversational-negative diagnostics remain development evidence only.

This is a dataset suitability assessment, not legal advice or a complete license determination. Review the full source terms before any download, processing, publication, or redistribution.

## Local consented recording route

The repository now includes `scripts/record_voice_holdout.py` for collecting an in-project human set after each speaker explicitly consents. The tool stores WAV files and a collection manifest only in a caller-selected folder outside the repository. It records the fixed Japanese or English prompt set, uses pseudonymous speaker IDs, hashes audio and references, does not upload audio, and does not retain negative-speech transcripts. The collection is not considered held out or scored until it has been frozen and routed through the actual listener, ASR, D1, browser and independent goal-verifier path.

Example commands from the project root (replace the data folder and pseudonym; do not use a real name):

```powershell
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --list-inputs
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root D:\LightbrowseSpeechEval --speaker-id spk_01 --language ja --device 1
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root D:\LightbrowseSpeechEval --speaker-id spk_01 --language en --device 1
.\.venv\Scripts\python.exe scripts\freeze_voice_holdout.py D:\LightbrowseSpeechEval\collection-manifest.json D:\LightbrowseSpeechEval D:\LightbrowseSpeechEval\held-out-v1.json
```

For negative clips, use one of `--negative-condition conversation` or `ambient_noise` and set `--count`; record natural non-command speech (with room noise for the ambient condition). The tool asks for an explicit local consent phrase before microphone access and asks separately whether each clip should be kept. Keep the local consent log with the private evaluation data, restrict access, and delete it when the agreed evaluation retention period ends. The directory remains a collection set until an evaluator freezes a disjoint test split; do not tune the application against it.

The local device enumeration was checked on 2026-12-01 and showed USB microphone inputs. No recording has been made yet. This tool is a collection aid, not evidence that the speech gate passed. At least four speakers per language, all 25 positive prompts per speaker, and the negative-language/condition coverage required by the scorer remain necessary; contributors must provide their own consented clips before any final score can be claimed.

`freeze_voice_holdout.py` checks each consent reference, audio and prompt hash, duplicate clip, safe in-root path, and the exact coverage required by `score_voice_holdout.py` before it writes a `split: held-out` manifest. It does not copy or upload audio and refuses to overwrite a frozen manifest. The source collection's SHA-256 is embedded for provenance. Only after this freeze should the audio be run once through the full listener/ASR/D1/browser/independent-verifier path; do not use the resulting held-out outcomes to tune and then report the same set as unseen.

Additional primary cards checked: [HTH Japanese conversation preview](https://huggingface.co/datasets/HTH-inc/japanese-casual-conversational-speech-golden-dataset-preview/blob/main/README.md), [MagicData Japanese spontaneous conversation](https://huggingface.co/datasets/MagicDataTech/Japanese_Spontaneous_Conversation_Training_Dataset/blob/main/README.md), and [SpeechData.ai Japanese conversational speech](https://huggingface.co/datasets/SpeechDataAI/japanese-conversational-speech).
