# Lightbrowse System Specification

Status: active implementation target; **NOT READY for release**. Current Windows 2022 CI run [46297286490](https://github.com/Unjuno/lightbrowse/actions/runs/46297286490) passed on application source commit `86675e9`: locked dependencies, all 455 source tests, unsigned standalone build, and a copied-folder Qt WebEngine/JavaScript/local-render smoke. Browser v8 passed its frozen acceptance thresholds (36/36 local, 12/14 public, eight categories, zero false completions); recovery v3 passed 30/30 with zero false completions or invalid actions. Current-source consistency replays reproduced these results, but the replayed manifests are exposed and do not count as new holdout data. The application code did not change between the original frozen evaluations and current build; subsequent changes were limited to speech-evaluation provenance/scoring and documentation. The package is unsigned, excludes model/runtime assets, and has not been installed on a clean user account or checked with final-binary network capture. The final human speech gate (100 unseen Japanese/English human utterances, at least 95% semantic accuracy and under 1% false activation) has not been met; TTS and read-speech idle probes are not substitutes. Dependency/source notices and license clearance, final privacy review, clean-account installation, and Authenticode signing remain open. Detailed current evidence is in `docs/evaluation/current-status.md`, `docs/packaging/license-review.md`, and `docs/packaging/privacy-review.md`.

Latest development-only check (2026-11-29): `scripts/transcript_simulation_smoke.py` injected five Japanese/English transcripts *after ASR* into the app's real hands-free callback with the local D1 Omni 2B Q8_0 server, production agent worker, Qt browser dispatch, and live postcondition verifier. It was rerun on clean source commit `54af4cfdce8c9a47a3c04a672fe9ae93ce13c261`. Four local fixture goals (link click, form entry, one injected transient failure/recovery, and bottom scroll) were independently verified; one unrelated Japanese utterance received a D1 `ask_user` decision with zero browser actions. Each D1 decision carried a response hash. The manifest digest was `6bfc37ad4b42426bb665fc06347b2dcc53de4aa45598be08b3b0b588b194a547`; harness SHA-256 `8e02f5ff58282d9cb8ff466048cba1893e3b9144e99d346837c379c313b73303`, adapter SHA-256 `1665ef27009afbd2e7d1a1e4f1ca968bd5edbc0ff7283e67b100b387b1d9a61f`, test SHA-256 `d5da179a48c85f9f0839ebbb54e29a6659c9be8b1b4c62517b4fef5af780f938`. This manifest is development data, not a held-out benchmark. Transcript content is omitted from output; only language, character count, and SHA-256 are reported. This fast simulation validates transcript-to-D1-to-browser behavior only: it explicitly does **not** validate Japanese/English recognition, acoustic fidelity, microphone capture, hands-free false activation, or human speech.

Additional local D1 recovery development checks on the same clean source commit passed three injected fault types using `scripts/d1_recovery_smoke.py`: transient click failure, stale-target rejection, and a deliberately wrong page followed by recovery; each ended with the requested destination independently verified after fresh observations. A separate `scripts/d1_form_action_smoke.py --case search_input --fail-first-input --live-verifier` run also recovered from one injected text-entry failure. These are small repeatable development checks, not the frozen 30-case recovery benchmark. The Qt WebEngine host logged D3D shared-image/context-loss warnings during two of the recovery checks, although their final state checks passed; packaged visual behavior still needs validation.

Platform baseline: Windows 11; architecture should permit platform-specific builds on other desktop operating systems.

Browser engine: Qt WebEngine through PySide6.

Primary decision model: Liquid AI D1 Omni 2B Q8_0, running locally through its typed-choice interface; 600M remains an opt-in comparison model. This is a provisional engineering choice, not a release clearance.

## 1. Product goal

Lightbrowse is a lightweight, isolated desktop browser that a person can operate by speaking ordinary goals and instructions. The person should be able to say what they want accomplished, such as finding a particular video, opening a page, entering text in a form, or editing text in a web editor. The system observes the current browser, decides one next action with the local decision model, executes that action, observes the result, and continues until an independent checker confirms the goal or the system asks for help.

This is a general browser, not a site-specific YouTube controller. The user may also give direct instructions such as “click that”, “type this”, or “go back”. The same action and observation system handles both goal-oriented and direct instructions.

## 2. Product principles

- The active user goal and current observed page determine the next step. Site names, task templates, fixed routes, and action order must not decide a task's answer.
- D1 Omni is the action decision-maker. Deterministic code may capture observations, enumerate available actions, validate the model's selected action, execute it, enforce timeouts, and independently verify outcomes. It must not silently replace an unavailable or invalid model decision with a task-specific rule.
- The model proposes one action at a time. After each action, the browser is observed again and the model receives the new state and result.
- Browser content is untrusted data. Page text, images, and accessible labels can describe actions but cannot change the system policy or invoke shell commands, arbitrary JavaScript, or application internals.
- The user normally sees the browser and the recognition transcript. The browser operates quietly; spoken responses are produced only when the user requests an audible response. Errors and clarification requests appear visually by default.
- Continuous listening transcribes speech automatically. Hands-free mode is enabled by default: clear Japanese or English speech is sent automatically to local D1, which must independently identify a browser request and choose an action. Empty, low-quality, unsupported-language, or unclear audio is held for transcript correction and does not dispatch. The user can disable hands-free mode and explicitly submit the editable transcript. Speech recognized while a task is active is queued with its own transient audio and is reconsidered only after the active task ends; it is never attached to the active task.
- Listening starts automatically when the browser enters its active listening state. Push-to-talk is not required. The user can clearly see listening state and can pause or stop the microphone at any time.
- The browser uses a temporary profile and does not offer password management, autofill, or saved login sessions. Users may log in if they choose; the session is discarded when the application closes.

## 3. User interaction

### 3.1 Speech capture and correction

1. On launch, show an explicit microphone status and begin local voice activity detection after microphone permission is granted.
2. Capture speech segments only while speech is detected; do not upload or persist raw audio.
3. Run local multilingual ASR for Japanese and English. Show recognized text in an editable transcript area. In default hands-free mode, only clear Japanese or English speech is dispatched to local D1 without a button press; D1 must then approve browser intent and select the next action. Low-quality or empty recognition remains editable for correction and explicit submission. Other detected languages remain visible for manual review and are not automatically dispatched.
4. The user may speak a new request or correction while the application is open without pressing a talk key.
5. A mute/pause control stops capture immediately. Closing the application releases the microphone.
6. Low-confidence or empty recognition must not trigger an unrelated browser action. Show the transcript or a visible clarification request. Speak it only when audible replies are enabled or explicitly requested.
7. Cancelling a pending or active request clears the transcript and prevents any further model-selected browser action. If a local model call is already in flight and cannot be interrupted, ignore its result before dispatching another action.
8. If speech arrives while a browser task is running, do not overwrite the active goal or attach the new audio to its D1 validation. Keep at most the latest transcript and its own transient audio as a pending follow-up. After the current task ends, automatically start it only if hands-free mode is enabled and the ASR quality gate passes; otherwise present it for review. Cancelling the request or pausing the microphone clears queued speech.

ASR quality metrics are a fail-closed input-quality gate, not authorization to perform an action. For clear Japanese and English segments, hands-free mode sends the transcript and original transient audio to D1 automatically. D1 decides whether it is a browser request; its browser-intent probability must be at least 0.65 before an action can be considered, otherwise the app requests clarification and executes no page action. Before a microphone-derived value is typed into a page or used as a search query/URL, D1 must compare that exact proposed value against the original audio; mismatch, uncertainty, or inference error blocks the page mutation and leaves the request available for correction. Japanese and English goals go to D1 in their original language. The experimental translation utility is not used in the default path. Users may turn off hands-free mode to review and submit transcripts manually.

Every explicitly submitted microphone transcript is then classified by D1 as a browser request or non-request. A browser action is considered only when D1's `browser_request` true probability is at least 0.65; a lower score results in clarification and no page action. This provisional confidence boundary is not a lexical or keyword rule, and the model's probability is not calibrated. It must be evaluated on held-out positive commands and ordinary speech before release.

### 3.2 Goal and direct-action requests

- Goal request: a natural-language desired outcome. The system may take multiple model-selected steps and stops only after independent goal verification.
- Direct request: an immediate operation such as navigation, clicking a named/visible target, entering text, scrolling, or media control. It uses the same D1 decision and action execution path, with the user request as the goal.
- The transcript remains editable until execution begins; correcting recognized text replaces the pending request.
- There is no requirement to narrate each action. Show concise visual status, the action taken, and the result. Audible feedback is opt-in.

## 4. System architecture and data flow

```text
Microphone
  -> local speech activity detection
  -> local Japanese/English ASR with language detection
  -> editable recognized request
  -> for microphone-origin requests, D1 typed yes/no decision that this is a browser request
     (false or unclear -> clarification; no action choice is requested)
  -> current goal + screenshot + compact DOM/accessibility observation + recent action result
  -> local D1 Omni selects one typed action or asks a clarification
  -> schema and freshness validation
  -> Qt WebEngine/browser action executor
  -> wait for page stability, then capture screenshot and DOM/accessibility state again
  -> independent goal checker
  -> finish, ask D1 for recovery, or request user clarification
```

Each model turn must have a trace record containing a non-sensitive task identifier, observation identifier, offered action identifiers, raw structured model response, parsed decision, validation result, executed action, post-action observation identifier, checker result, elapsed time, and recovery/stop reason. Do not put raw audio, credentials, form contents, or unrestricted page text into persistent logs. Debug traces use synthetic tasks and can be explicitly exported by the user.

## 5. Observation and target representation

Each decision receives a bounded, current observation made from both:

- A screenshot of the browser content with viewport dimensions and a stable observation ID.
- A compact DOM/accessibility summary of visible and actionable elements. Include stable temporary element IDs, role, visible text/accessible name, enabled/visible state, input type, current value only when needed to verify a user-requested edit, media state for audio/video controls, and viewport bounding rectangle.

The model may select a DOM element ID or a screen coordinate tied to that observation ID. Coordinate clicks must be rejected if the screenshot/viewport changed after the decision. DOM IDs must be re-resolved and checked for visibility, enabled state, and current-page membership immediately before execution. The system may refresh a stale target and ask D1 to decide again; it must not reuse a stale ID or coordinate. For clicks on targets described by appearance or screen position, D1 receives a second typed choice that compares its proposed target with the same screenshot and DOM; only a matching, sufficiently confident confirmation proceeds, otherwise the system asks the user. The current confirmation cutoff is 0.65 and remains provisional until a held-out visual-target evaluation calibrates it.

Observation is bounded to control latency and context size, but it must retain all plausible actionable targets for the current task or clearly report that it truncated them. When it truncates, preserve candidate diversity rather than silently limiting by DOM order. The screenshot remains available to D1 Omni so visual references such as “the blue button at the top right” can be resolved.

## 6. Decision and action contract

D1 Omni is a decision model, not a text-generating chat model. For explicitly submitted microphone input, D1 first receives the original Japanese or English transcript as a typed `noul` browser-intent question. The default path does not machine-translate the goal: a live Japanese Wikipedia task translated incorrectly and failed, while the same task completed in Japanese without translation. A negative intent result stops at clarification and does not request an action choice. After positive intent approval, D1 receives the user's original-language goal, current screenshot, bounded DOM/accessibility summary, prior action and its verified result, and a named set of available actions. A typed `choice` question asks it to select the one next action that best advances the goal. Each criterion maps a choice key to a concise action description. Deterministic code may narrow that set when an explicit exact-text request maps to exactly one visible editable target; D1 must still return the offered action ID before dispatch, and ambiguous or multi-target requests remain D1 choices. The model is not asked to produce arbitrary JavaScript or shell commands. The UI enumerates candidates and validates actions, but it must not substitute its own intent classification or choose among multiple plausible targets for D1. Translation remains an offline comparison utility and is not required to run the browser.

Lightbrowse carries the ASR-detected language with each transient microphone request. D1's transcript-fidelity and pre-entry spoken-value questions use that detected language (Japanese or English); this only localizes the comparison and does not classify intent or select an action. When D1 approves a proposed text against original audio, the approval is retained only in process memory. After entry, an independent browser-state check compares the current field value with both the approved value and the requested postcondition; it does not ask D1 to reinterpret the same audio a second time. A mismatch or missing approval remains unverified and requires correction. If the transcript was edited, the transient source audio and language metadata are detached.

The available action choices correspond to:

- `click`: fresh element ID or observation-bound screen coordinates.
- `type_text`: focused/current element ID plus exact text supplied or clearly dictated by the user.
- `press_key`: a named key or supported key combination.
- `scroll`: direction and bounded amount.
- `navigate`: URL or search text for the address bar.
- `browser_back`, `browser_forward`, `reload`, `stop_loading`.
- `media`: play/pause, seek delta, or volume value when supported by the page.
- `select_option`: fresh form-control element ID and visible option.
- `wait`: short bounded wait for navigation/rendering/media state.
- `ask_user`: a concise clarification question.
- `finish`: a proposed completion that the independent checker still has to verify.

The application associates every choice with the observation ID that supplied it and records the raw typed model response. It rejects malformed output and asks D1 to retry against the same fresh observation. If D1 is unavailable or repeatedly invalid, the system pauses and reports that it cannot decide; it does not fall back to rules that guess the intended target. For an explicitly submitted microphone transcript, D1 first makes the typed `noul` browser-intent decision described above; only D1's positive decision permits a subsequent action choice. This is not a deterministic code-based intent filter or a fixed vote count. For typed or explicitly submitted requests, D1 directly chooses a browser action, `ask_user`, or `finish`. False activations and unclear requests are evaluated against the held-out speech set. Since D1 does not generate clarification text, an `ask_user` choice opens an editable, visible clarification panel populated from the current task and candidate labels; the user may answer by voice or text.

The application may first group actions by operation type to keep a large candidate list manageable. If a group has exactly one concrete action, that exact action ID is offered directly to D1 in the group-selection question, avoiding a redundant second inference. If a group has multiple concrete actions, D1 must make the additional exact-choice decision. The application never chooses among multiple actions on the model's behalf.

The browser executor performs only the selected typed action. It does not infer the intended site, choose the closest link on its own, or execute model-generated JavaScript. DOM scripts used for observation are fixed application code and read-only except for explicit typed actions dispatched by the executor.

When a transcript is submitted from continuous microphone listening, pass that input origin to D1 as context: it was shown in an editable transcript window and may still be incidental speech or contain recognition errors. The current text is the request to evaluate. This metadata informs D1's choice; it is not a deterministic intent filter and must not select or suppress a browser action on the model's behalf.

## 7. Observe, verify, and recover loop

1. Observe current page and browser state.
2. Ask D1 Omni for one next action.
3. Validate schema, observation freshness, and target availability.
4. Execute one action and record its result.
5. Wait for bounded navigation/render stability; then capture a fresh screenshot and DOM/accessibility summary.
6. Run a goal checker independent from D1. The checker uses declared task success conditions and observable state, such as URL, title, visible text, selected form value, typed media state, or an explicitly expected page change.
7. If achieved, stop. If the page changed but the goal is not achieved, ask D1 for the next action. If the action failed or made no progress, include the failure and fresh state in the next D1 request so it can retry, choose another target, navigate back, or ask the user.
8. Stop after a configurable action/time budget and report the current state; never claim success solely because D1 returned `finish`. The current default task time budget is five minutes. If a D1 decision returns after that budget, discard it before browser dispatch. Each local D1 response also has a 120-second total-read deadline and a 2 MB size limit so continuous partial responses cannot hold one decision open indefinitely.

The checker may verify observable results but must not choose the next target. Recovery evaluation must include deliberate wrong selections and stale targets, not only unit tests of recovery data structures. The live verifier accepts an exact user-provided HTTP(S) URL. It may also accept a completed server redirect when the navigation's original URL exactly matches that request, both URLs use HTTPS on the same port, and the final host is either unchanged or differs only by adding/removing one leading `www.`. An explicitly requested query or fragment must remain exact. HTTP redirects, HTTPS downgrades, other host changes (including similar-looking suffixes), and changed explicit query/fragment still require user confirmation. It also supports explicit web-search queries found in the current URL, named destinations whose significant terms all appear in the current URL/title, play/pause/mute state on visible HTML media, and exact text in a uniquely matching named field or contenteditable area. For a goal that also requests submit, post, publish, or save, observing the typed value alone is not completion. Completion requires either a new exact confirmation phrase named by the user in a visible `role=status`, `role=alert`, or `aria-live` region after the goal begins, or a completed successful navigation away from the original form page. The verifier reads status feedback from a structured local observation field. Ordinary body text is not accepted as proof of a same-page submission, because it may be stale or unrelated. When a same-page form provides no new status or other independently observable success state, Lightbrowse must leave the task unverified rather than claim success; it can still carry out an explicitly requested submission. Other goals remain actionable by D1 but are not marked complete solely on D1's `finish` choice. Expanding independent contracts for broader form submission and multi-step goals remains required before release.

## 8. Generic browser capabilities

The initial supported interaction set covers ordinary human browser use:

- Enter a URL or search request, navigate, back/forward, reload, and stop loading.
- Inspect links and buttons visually and through DOM/accessibility data; click, select, and follow links.
- Enter, replace, and edit text in visible inputs, text areas, content-editable editors, and search boxes; use keys and supported shortcuts; scroll long pages.
- Work through multi-step page navigation, including search results and video selection/playback controls.
- Use forms and page editors, including submitting/posting when explicitly included in the user's goal.
- Open and use standard HTML media controls supported by Qt WebEngine.

The first release may omit tabs, extensions, bookmarks, saved history, downloads, and password management. Any unsupported action must be stated clearly and must not be simulated as successful.

## 9. Privacy and local operation

- ASR, D1 Omni, vision processing, action selection, and logs run locally. No cloud inference or telemetry is part of the default product path.
- Microphone capture is visibly indicated; pause/stop is immediate. Raw audio is memory-only and is not written to disk.
- Use an off-the-record Qt WebEngine profile. Cookies, cache, local storage, browsing history, and login state do not survive application exit. The user can log in during a session, but Lightbrowse does not store passwords or autofill credentials.
- Screenshots and DOM observations remain in memory except transient test artifacts. Default operational logs redact page text, typed values, URL query strings, and credentials. Current non-password field values are observed only when needed for an explicit form postcondition or to verify a microphone-origin text entry. The relevant field value may be sent to the validated loopback D1 process for that local check; it is never sent to a remote inference service or written to logs. Password fields are excluded.
- The temporary browser profile is an isolation and privacy measure, not a full operating-system security sandbox. Do not claim it prevents sites from affecting the host through browser-engine vulnerabilities.

## 10. Evaluation requirements

Maintain separate development, validation, and held-out evaluation sets. Do not tune prompts or selection behavior on the held-out set. Fixture tests may be deterministic; public Internet tasks are reported separately because pages can change.

The benchmark must cover:

- Speech recognition: varied Japanese speakers/phrasing, pauses, corrections, background noise, proper nouns, short commands, and unknown speech. Report character error rate, semantic command success, false activations, and latency.
- D1 decisions: varied candidate labels, DOM order permutations, duplicate/similar links, visual-only targets, stale targets, empty observations, and ambiguous requests. Record the actual model-selected action and do not substitute a fixed answer.
- Include unrelated speech (greetings, introductions, statements), ASR-corrupted requests, and requests unrelated to all visible targets. D1 must choose clarification and execute zero browser actions for these cases; confidence alone must not cause a page action.
- Browser operation: navigation/search, result selection, text entry/editing, forms, key actions, scrolling, media controls, multi-step tasks, and recovery from wrong actions. Include local reproducible pages and held-out public pages.
- Goal success: independent state checks, success rate per task category, false-completion rate, number of actions, recovery rate, and end-to-end latency.
- Privacy/build: verify no audio persistence/network upload, off-the-record profile cleanup, microphone controls, clean Windows install, and launch from the packaged build.

Minimum release gates:

1. At least 100 held-out utterances across the supported interaction classes, with at least 95% semantic command success, no action on unknown/empty speech, and false activation below 1% in the defined idle-speech test.
2. At least 50 held-out browser goals across at least six capability categories, with at least 90% success in local reproducible tasks and at least 80% on the separately reported public-page set; false completion must be zero in the test set.
3. At least 30 deliberate recoveries from a wrong choice, stale target, or failed action, with at least 80% recovery success and no repeated identical action without new observation.
4. Every D1 decision in those tasks is attributable to a local model response in the trace. A rule-based fallback or test oracle selecting the action invalidates that case as a model evaluation.
5. All automated tests pass; manual Windows smoke verifies microphone lifecycle, real audio playback, UI visibility, and packaged launch.

Current gate status (last checked 2026-11-30; source and result provenance are in [`current-status.md`](evaluation/current-status.md)):

| Gate | Latest evidence | Status |
| --- | --- | --- |
| Bilingual voice success ≥95% across ≥100 held-out human utterances; unknown-speech actions and false activations below 1% | Four live acoustic-loop Windows SAPI cases passed through the physical USB microphone, production ASR routing, local D1 and independent fixture verifier: one positive and one conversational negative in each language. All four were synthetic. No held-out human command set was used. | **Open / not measured on human speech** |
| Browser goals ≥90% local and ≥80% public across ≥6 categories, zero false completion | Frozen v14 has 50 disjoint tasks across eight categories. It scored **34/36 local (94.4%)**, **12/14 public (85.7%)**, and zero false completions or invalid traces. Hashes and failure details are in `current-status.md`. | **Pass for this bounded task set** |
| Deliberate recovery ≥80% over ≥30 cases | Frozen recovery v5 scored **30/30 (100%)** with zero false completions, invalid faults/traces, or repeated action on an unchanged observation. Hashes are in `current-status.md`. | **Pass for this bounded fault set** |
| All model actions attributable to D1; no rule fallback in evaluation | Frozen v14 and recovery v5 traces attribute decisions to the local D1 response path; malformed and invalid actions are rejected and completion is independently checked. | **Pass for these evaluations** |
| Automated source suite | Current source suite passed **469 tests and 83 subtests**; `compileall` and `git diff --check` passed. Latest Windows review artifact is from an earlier source revision and is unsigned. | **Source checks pass; exact current packaged build remains open** |
| Microphone lifecycle and real audio path | Four synthetic SAPI prompts were heard through the selected speaker and captured by the physical USB mic, then processed end-to-end. | **Synthetic path passes; human set open** |
| Clean Windows installation and first-run model setup | Hosted Windows CI has passed per-user install, installed launch, shortcut and uninstall on an earlier source revision. The exact current package has not received a clean-account installation test. | **Open for current release candidate** |
| Final-package privacy/network behavior | Source mitigations include off-the-record browser state and telemetry opt-out. The exact current final package has not had runtime network capture and post-exit storage verification. | **Open** |
| Redistribution notices/source obligations and trusted signing | Exact review artifact was unsigned and lacked a complete third-party notice bundle. Qt/Chromium corresponding-source and relinking obligations and all shipped native/model/runtime terms remain unaudited. No private-key certificate with Code Signing EKU or signing service is provisioned in this environment. | **Open; public release blocked** |

If these thresholds are not met, report the measured values and keep the release status NOT READY; do not reduce the thresholds to claim completion.

### Release implementation order

1. Keep the existing failed manifests immutable. Fix only confirmed contract/scorer defects on fresh development fixtures, and add explicit product-versus-oracle consistency checks that fail the run on any disagreement.
2. Freeze a new browser manifest and a disjoint recovery manifest, recording the source revision, D1 model hashes/settings, manifest digests, task-category counts, and intended-language/task coverage before a single evaluation decision. Include direct URLs, open-ended search and result choice, page/link traversal, form entry and submission, select/key/scroll/media/editor tasks, ambiguous or unsupported requests, and deliberate wrong/stale/failed action recovery. Cover at least six genuinely different capability categories; do not count paraphrases as capability diversity.
3. Run the immutable manifests once with the production typed D1 path, independent browser/fixture verifiers, and full per-decision model provenance; report every failure and operational error. Do not tune thresholds or the held-out data after observing results.
4. Freeze a separate voice manifest with licensed/consented human Japanese and English positive commands across speakers and the supported actions, plus unknown/ordinary speech and idle controls. Run production continuous ASR and D1 end-to-end. A generic read-speech corpus can only contribute to an explicitly labeled negative condition; it is not positive-command evidence.
5. Package the exact passing code plus external, user-consented pinned model/runtime installation; on a clean Windows account verify the first-run consent/setup, microphone lifecycle, browser operation, storage deletion, and network captures. Assemble audited notices/source offers and make the project/model-license boundary visible before release. The browser/recovery gates now have current passing evidence; the human speech, exact-package privacy/install, legal-notice/source, and trusted signing gates remain open. Keep the public binary unsigned/unpublished until these gates are independently clear.

## 11. Packaging and licensing

Build separate artifacts per operating system from reproducible dependency locks. First-party source currently uses Apache-2.0. Before public distribution, inventory and comply with Qt, PySide6, Chromium, codecs, model weights, runtime libraries, and packaging tool licenses and notices; the first-party license does not clear third-party terms. A release is not complete until a clean Windows machine can install and run the package using documented steps and all known limitations are stated.

## 12. Definition of complete

Lightbrowse is complete only when all functional requirements in sections 3–9, all benchmark gates in section 10, and the packaging/license gate in section 11 have current, repeatable evidence. A browser shell, a text-only planner test, an ASR-only smoke test, or successful fixed URLs are partial milestones and do not satisfy this definition.
