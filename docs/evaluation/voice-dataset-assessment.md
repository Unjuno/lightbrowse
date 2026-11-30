# Human speech evaluation dataset assessment

Status: **OPEN — no dataset selected for the final speech gate**

Reviewed: 2026-12-01

The final gate requires Japanese and English human speech, positive browser instructions, and negative conversational/noise clips. Synthetic TTS remains useful for deterministic regression, but it cannot establish performance on human speakers.

## Candidates reviewed

| Dataset | Evidence | Fit for this release gate |
| --- | --- | --- |
| Mozilla Common Voice Spontaneous Speech 5.0 English | CC0-1.0; 5,898 human clips (18.6 hours) responding to open-ended questions. The data-use rule prohibits trying to identify speakers or re-hosting the dataset. [Official dataset card](https://mozilladatacollective.com/datasets/cmu5nqn1h00vwmi07b4dbk085), [Common Voice data terms](https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/) | Useful English non-command conversation negatives. It is English-only and contains no browser-goal command prompts, so it cannot score positive intent accuracy or cover Japanese negatives. Keep speaker IDs pseudonymous and do not attempt re-identification. |
| Mozilla Common Voice 27.0 Japanese | CC0-1.0; 14.36 GB of Japanese read speech. The dataset terms prohibit speaker re-identification and re-hosting. [Dataset card](https://mozilladatacollective.com/datasets/cmu5xbhnf00fmnq07z9p3aa70) | Human Japanese audio, but read sentences are not browser instructions. The large corpus is unnecessary for a small held-out evaluation set; it may help assess general ASR robustness, not goal/intent success. |
| J-CHAT Japanese spoken dialogue | The 2026 paper describes 76,000 hours sourced from YouTube and podcasts, but the paper/anthology record does not state an audio reuse license. [ACL Anthology paper](https://aclanthology.org/2026.lrec-1.444/) | Not cleared for use as evaluation audio from the published information. The “open-source” description alone does not establish rights to the underlying recordings; do not download or use until the exact audio license/provenance is verified. |
| SpeechData.ai Japanese conversational speech | Dataset card states 500 hours from 50 consented speakers, commercial evaluation rights, no audio hosted on Hugging Face, and a listed price of USD 95/hour; sample audio is available on request. [Dataset card](https://huggingface.co/datasets/SpeechDataAI/japanese-conversational-speech) | A potentially suitable Japanese human-conversation negative set if the vendor confirms sample evaluation terms in writing. It does not provide browser commands, samples require contacting the vendor with a company email, and purchase requires explicit budget approval. No contact or purchase was made. |
| Google Speech Commands | CC BY 4.0; 65,000 one-second utterances of 30 short English words from thousands of contributors. [Google release description](https://research.google/blog/launching-the-speech-commands-dataset/) | Suitable for keyword spotting or a small English noise/command-boundary diagnostic. It does not contain natural browser goals or Japanese speech. |
| Fluent Speech Commands | 30,043 English smart-home/assistant utterances from 97 speakers; CC BY-NC-ND 4.0. [Dataset description and license](https://flageval.baai.ac.cn/docs/en/audio/Intent-Classification/Intent-Classification.html) | Human natural commands, but not browser tasks. Non-commercial/no-derivatives terms are a poor fit for a public project evaluation pipeline; do not use unless the exact use is separately cleared. |
| Meta Fair-speech | 26,471 unscripted English commands from 593 U.S. speakers; Meta describes access as open but the license as “Limited” and links separate license text. [Meta dataset page](https://ai.meta.com/datasets/speech-fairness-dataset/) | Potential English robustness diagnostic, not Japanese or browser-specific. Do not download or incorporate until the linked data license is reviewed against the intended use and redistribution policy. |
| Japanese command datasets surfaced in search | Some are commercial or separately licensed, including the Nexdata 207-hour Japanese-speaking-English command corpus. [ELRA catalogue entry](https://catalog.elra.info/en-us/repository/browse/ELRA-S0422/) | No permissive, clearly reusable Japanese natural browser-command audio set was confirmed in this review. |

## Decision

No single candidate found here supports a held-out bilingual test of natural browser instructions under clearly reusable terms. Common Voice spontaneous English can contribute only to the English non-command subset; it does not cover Japanese or positive browser goals. Do not combine these datasets and report that as the requested speech gate: the task domains, languages, license conditions, and utterance styles differ.

The remaining viable route is a small, consented human evaluation set recorded specifically for this project, with documented consent, language/speaker labels, held-out prompts, and a retention plan. A separately licensed commercial corpus is another option, but would require an explicit license and cost review before acquisition. The human speech gate remains **NOT PASSED**; current TTS and English-only conversational-negative diagnostics remain development evidence only.

This is a dataset suitability assessment, not legal advice or a complete license determination. Review the full source terms before any download, processing, publication, or redistribution.
