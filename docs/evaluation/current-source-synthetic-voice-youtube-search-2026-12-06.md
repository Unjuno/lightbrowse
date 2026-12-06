# Current-source synthetic voice YouTube search (2026-12-06)

Measured source: `715ca14644418c47c74458941c9ea297aa204d90` on Windows. These are synthetic Microsoft SAPI commands routed through the physical speaker and USB microphone into the production continuous-listening path, local ASR and D1, browser action boundary, and independent URL check. Audio was not retained. They are smoke tests, not held-out human speech evaluation.

| Language / utterance class | Result | Independent outcome | Time |
| --- | --- | --- | ---: |
| English, YouTube search with a named video | Pass | Search URL and requested query verified | 14.3 s |
| Japanese, general YouTube search | Pass | Search URL and requested query verified | 16.6 s |
| Japanese with an English proper name spoken in katakana | Safe abstention | No navigation; D1 asked for clarification because exact query fidelity remained below the unchanged threshold | 13.6 s |

The last case motivated a prompt-only clarification that clear, complete katakana pronunciation of an English proper name may match its Latin spelling. It explicitly rejects omitted/added words and semantic translation. The corresponding planner regression test passes. Replaying the code-switched case still did not reach the existing `0.70` proposed-text threshold, so it correctly took no action. This is a known capability gap, not a successful normalization result. Do not lower the fidelity threshold to convert this miss into a pass.

For successful requests, the observed D1 intent and action scores were respectively 0.938 / 0.773 (English) and 0.967 / 0.800 (Japanese); proposed-query audio fidelity was 0.847 for the Japanese case. These are three targeted, non-independent smoke trials and must not be reported as accuracy estimates. The release gates for 100+ held-out human utterances, >=95% semantic accuracy, and <1% false activation remain open. Exact packaged active-listening privacy and public release remain open as well.
