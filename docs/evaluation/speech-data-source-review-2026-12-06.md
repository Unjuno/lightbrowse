# Human speech evaluation data-source review (2026-12-06)

## Decision

No qualifying human positive-command dataset was downloaded or used. The available command-oriented corpora reviewed either prohibit product/commercial evaluation, contain text without human audio, require a separate paid or restricted license, or are far too large for a practical evaluation download. Using these restricted materials would not responsibly close Lightbrowse's public-release speech gate.

## Reviewed sources

| Source | Human speech and command relevance | Access terms / limitation | Use for this release gate |
|---|---|---|---|
| [Fluent Speech Commands](https://fluent.ai/fluent-speech-commands-a-dataset-for-spoken-language-understanding-research/) | 30,043 English smart-home/assistant commands, 97 speakers, train/validation/test splits | CC BY-NC-ND 4.0; its publisher expressly forbids commercial-purpose use including testing, benchmarking, or product development | Do not use for product benchmarking |
| [NLP-JapComC](https://magichub.com/jp/datasets/japanese-text-corpus-command-and-query/) | 100 Japanese command/query sentences | Text-only, no speech; CC BY-NC-ND 4.0 | Cannot measure ASR or human spoken-command accuracy |
| [NII Speech Corpus repository](https://www.nii.ac.jp/dsc/idr/en/speech/) | Multiple Japanese speech/dialogue corpora, including command-related collections | Access is limited to non-commercial research, primarily at universities or public research institutions | Not suitable for this product release evaluation |
| [Spoken Smart Home Commands Dataset](https://orda.shef.ac.uk/articles/dataset/Spoken_Smart_Home_Commands_Dataset/33086408) | Human smart-home commands across devices, microphone positions, distances, and noise | CC BY-NC 4.0; 174.31 GB total | No product evaluation under these terms; impractical to fetch for this task |
| [Mozilla Common Voice 27.0 Japanese](https://mozilladatacollective.com/datasets/cmu5xbhnf00fmnq07z9p3aa70) | Large human Japanese read-speech ASR corpus | CC0-1.0, but read speech is not a browser-command benchmark; dataset terms forbid speaker identification and re-hosting | Suitable only for ASR/read-speech regression, not positive-command semantics |
| [Google FLEURS](https://huggingface.co/datasets/google/fleurs) | Parallel human read speech in Japanese and English | CC BY 4.0; not browser-command speech | Used only for negative read-speech regression, not positive command acceptance |
| [ELRA Japanese mobile-phone command corpus](https://catalog.elra.info/en-us/repository/browse/ELRA-S0451/) | 1,245 Japanese speakers; general, human-machine, home, and in-car commands | Access is separately licensed/fee-based; terms and price would need a specific request | Do not download or accept terms without a release-use license review |
| [Nexdata 474-hour Japanese mobile-phone speech dataset](https://www.nexdata.ai/datasets/speechrecog/947) | The vendor describes 1,245 Japanese speakers and content categories including human-machine interaction and smart-home commands | Paid and advertised as commercially licensed. The product page does not establish the precise right to publish benchmark results or the quote for this evaluation | A plausible acquisition route; obtain the complete license and written evaluation/benchmarking terms before use |
| [Nexdata 201-hour Singapore English dataset](https://www.nexdata.ai/datasets/speechrecog/1045) | The vendor describes 452 speakers and content categories including human-machine interaction and smart-home commands | Paid and advertised as commercially licensed. English variety is Singaporean; the exact evaluation/benchmark publication grant and quote are not on the listing | A possible English counterpart for ASR/command-form evaluation; confirm applicability and rights before use |

## Consequence

The existing 100-clip FLEURS regression remains a human read-speech negative set. The generated SAPI positive cases are synthetic regression only. Neither result establishes the requested 100+ held-out human command-semantic cases or the 95% semantic-accuracy / <1% false-activation gate. A potentially usable paid option exists for both languages, but the exact rights to evaluate and publish results and the acquisition cost are unknown. Do not download or use the corpora until the complete license is reviewed and those rights are confirmed. Until then, synthetic and text-injected runs can improve the system but cannot be represented as human-command acceptance.

## Newly identified conversational-data candidates

Two SpeechDataAI dataset cards identify human spontaneous conversation corpora and describe commercial evaluation use: [Japanese](https://huggingface.co/datasets/SpeechDataAI/japanese-conversational-speech) (500 hours, 50 speakers, listed at $95 per audio hour) and [US English](https://huggingface.co/datasets/SpeechDataAI/us-english-conversational-speech) (1,500 hours, 150 speakers, listed at $90 per audio hour). The audio is not hosted on Hugging Face; sample audio and a written quote require contacting the vendor. The cards say the recordings have signed commercial-use consent, but Lightbrowse-specific false-activation testing and publication of aggregate results still need written confirmation.

These are conversational corpora, not labeled browser requests. If the license is confirmed, they may support the non-command / incidental-speech side; they cannot replace the positive command gate. That gate needs 25 frozen browser-command prompts in each language, spoken by at least two consenting human speakers per language, plus a disjoint negative set. Custom recording or separately consented recordings are needed for the positive commands. No vendor has been contacted and no paid data has been ordered.
