# Speech evaluation data suitability

Reviewed 2026-12-05 for the release speech gate. The gate requires at least 100 held-out human-spoken Japanese and English browser commands, semantic match >=95%, and false activation <1%. A corpus is not counted as positive command evidence merely because it contains human speech.

| Source | Terms and access | Fit for this gate | Decision |
| --- | --- | --- | --- |
| Mozilla Common Voice Scripted Speech 27.0 Japanese | Mozilla Data Collective identifies CC0-1.0, prohibits speaker identification and re-hosting, and describes intended use as ASR evaluation/training. | Human Japanese read speech, not browser-command utterances. Useful for ASR/read-speech negative controls, not positive browser-goal accuracy. The already-used 25.0 negative set remains regression evidence only. | Do not count toward the positive command gate. New version could support a separately labeled negative/read-speech evaluation after manifest freeze. |
| Corpus of Spontaneous Japanese (CSJ), 9th edition | NINJAL says public online access is available; commercial use requests are considered individually. The corpus is a research corpus, not an unrestricted CC dataset. | Natural Japanese speech, mostly monologues; not browser commands. Access and any redistribution/usage rights must be checked for the specific use. | Do not download or count as release-gate command data without verifying the access terms; semantically mismatched. |
| Japanese Conversational Speech Dataset (SpeechData.ai) | Dataset card states commercial license, samples by request, $95/hour listed. | Spontaneous Japanese conversations; not browser commands. It could only help a conversational false-activation set after written terms are reviewed. | Not freely usable; no request or purchase made. |
| Meta Fair-Speech | Meta describes 26,471 unscripted US English assistant command utterances from 593 paid participants and marks the dataset license “Limited”; its intended use is fairness evaluation across demographic groups in assistant domains. | Could inform a separate English ASR/fairness diagnostic; it is English only, domain-limited (music, utilities, messaging, etc.), and has no browser-goal success labels. | Do not accept the agreement or count this toward the release gate. Its public description is insufficient to conclude that Lightbrowse's positive browser-goal evaluation fits the agreement. |
| Google Speech Commands | Dataset card is CC-BY-4.0; isolated English command words. | Single-word voice-control labels, not open-ended browser tasks; English only. | Useful only for low-level keyword/ASR diagnostics, not the semantic browser-command gate. |

## Conclusion

No reviewed corpus satisfies the bilingual positive browser-command acceptance requirement. Meta Fair-Speech is the closest English human command set, but supports only a separately scoped fairness/ASR diagnostic unless its agreement is confirmed for Lightbrowse's use; it has no Japanese parallel and no browser-goal labels. The existing exposed Common Voice/FLEURS/Open Yap results remain negative/read-speech or conversational safety evidence, not positive-command accuracy. The existing SAPI-through-speaker/microphone positives are synthetic regressions, not human-speaker acceptance.

This is a data-suitability finding, not legal advice or permission to redistribute corpus audio. No click-through terms were accepted and no new corpus audio was downloaded in this review.

## Primary sources

- [Mozilla Common Voice Japanese 27.0 dataset card](https://mozilladatacollective.com/datasets/cmu5xbhnf00fmnq07z9p3aa70)
- [NINJAL Corpus of Spontaneous Japanese overview](https://clrd.ninjal.ac.jp/csj/en/) and [released data details](https://clrd.ninjal.ac.jp/csj/en/data-index.html)
- [SpeechData.ai Japanese conversational speech dataset card](https://huggingface.co/datasets/SpeechDataAI/japanese-conversational-speech)
- [Meta Fair-Speech overview](https://ai.meta.com/datasets/speech-fairness-dataset/) and [terms/download page](https://ai.meta.com/datasets/speech-fairness-downloads/)
- [Google Speech Commands dataset card](https://huggingface.co/datasets/google/speech_commands/blob/main/README.md)
