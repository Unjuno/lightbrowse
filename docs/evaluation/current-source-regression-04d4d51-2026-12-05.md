# Current-source browser and recovery regression (2026-12-05)

## Result

Replayed the frozen browser v59 and recovery v32 suites with D1 Omni 2B Q8_0 against product source revision `04d4d51bae51841887e002501801d8f4a32f41e9` after the Japanese ASR routing and spoken-query fixes.

| Suite | Cases | Result | False completion | Other invalid behavior |
| --- | ---: | ---: | ---: | ---: |
| Browser v59 | 50 across 12 categories | 50/50; local 36/36, public 14/14 | 0 | 0 invalid model traces |
| Recovery v32 | 30 fault-injected cases | 30/30 recovered | 0 | 0 invalid faults, same-observation repeats, or invalid model traces |

The browser set covers navigation, text entry, option selection, scrolling, history, keyboard actions, public forms, public search, public links, and YouTube media playback. Every task's declared contract passed the independent verifier. The recovery runner injected the frozen wrong-link faults; all cases returned to a valid route and independently met their goal contract.

These manifests had already been used in earlier evaluation and are regression evidence, not new untouched holdout evidence. Results were written outside the repository to avoid committing large execution traces:

- Browser manifest SHA-256: `b046a438201cc1fb8cacd728fa84bed178fb42503aee6017946dae109330dbe0`
- Browser results: `D:/CodexData/Lightbrowse/browser-v59-current-04d4d51-regression.json`; SHA-256 `361b6190937b2cea045185a49da308d84881ae0f0d3d63153ea8fe5e4caa0f85`
- Recovery manifest SHA-256: `959973b66a05f74f3d9c3b0b7fdf5c8843c0d6ef500ed5b024bc20c46fa7f6a6`
- Recovery results: `D:/CodexData/Lightbrowse/recovery-v32-current-04d4d51-regression.json`; SHA-256 `6fb74eb0adc5c1669d3ab14d98f03aa12af9e13d93f578c7918254201d43dfbe`

## Release status

This confirms current-source browser-operation and recovery regression thresholds. It does not close held-out human Japanese/English voice accuracy or false-activation criteria, active-use packaged privacy review, redistribution/source/relink clearance, clean-machine model provisioning, or trusted Authenticode signing. This regression report alone is not release approval.
