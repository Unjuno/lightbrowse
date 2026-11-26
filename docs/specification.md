# Lightbrowse System Specification

Status: active implementation target  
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
- Listening starts automatically when the browser enters its active listening state. Push-to-talk is not required. The user can clearly see listening state and can pause or stop the microphone at any time.
- The browser uses a temporary profile and does not offer password management, autofill, or saved login sessions. Users may log in if they choose; the session is discarded when the application closes.

## 3. User interaction

### 3.1 Speech capture and correction

1. On launch, show an explicit microphone status and begin local voice activity detection after microphone permission is granted.
2. Capture speech segments only while speech is detected; do not upload or persist raw audio.
3. Run Japanese-capable local ASR. The recognized text is shown in an editable transcript area; after a short correction window it is submitted automatically as the current request. Editing restarts the window, clearing/cancelling prevents submission, and the user can also submit immediately.
4. The user may speak a new request or correction while the application is open without pressing a talk key.
5. A mute/pause control stops capture immediately. Closing the application releases the microphone.
6. Low-confidence or empty recognition must not trigger an unrelated browser action. Show the transcript or a visible clarification request. Speak it only when audible replies are enabled or explicitly requested.
7. Cancelling a pending or active request clears the transcript and prevents any further model-selected browser action. If a local model call is already in flight and cannot be interrupted, ignore its result before dispatching another action.

Automatic submission is fail-closed unless the transcript is non-empty Japanese, language probability is at least 0.50, average segment log probability is at least -1.0, and maximum segment no-speech probability is below 0.60. These are provisional engineering cutoffs, not calibrated accuracy guarantees; held-out speech evaluation must validate them. A transcript below any cutoff remains visible and can be edited or explicitly submitted by the user.

### 3.2 Goal and direct-action requests

- Goal request: a natural-language desired outcome. The system may take multiple model-selected steps and stops only after independent goal verification.
- Direct request: an immediate operation such as navigation, clicking a named/visible target, entering text, scrolling, or media control. It uses the same D1 decision and action execution path, with the user request as the goal.
- The transcript remains editable until execution begins; correcting recognized text replaces the pending request.
- There is no requirement to narrate each action. Show concise visual status, the action taken, and the result. Audible feedback is opt-in.

## 4. System architecture and data flow

```text
Microphone
  -> local speech activity detection
  -> local Japanese-capable ASR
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

The model may select a DOM element ID or a screen coordinate tied to that observation ID. Coordinate clicks must be rejected if the screenshot/viewport changed after the decision. DOM IDs must be re-resolved and checked for visibility, enabled state, and current-page membership immediately before execution. The system may refresh a stale target and ask D1 to decide again; it must not reuse a stale ID or coordinate.

Observation is bounded to control latency and context size, but it must retain all plausible actionable targets for the current task or clearly report that it truncated them. When it truncates, preserve candidate diversity rather than silently limiting by DOM order. The screenshot remains available to D1 Omni so visual references such as “the blue button at the top right” can be resolved.

## 6. Decision and action contract

D1 Omni is a decision model, not a text-generating chat model. For automatically submitted microphone input, D1 first receives the original transcript and an explicitly marked, possibly inaccurate translation as a typed `noul` browser-intent question. A negative intent result stops at clarification and does not request an action choice. After positive intent approval, D1 receives the user's goal, current screenshot, bounded DOM/accessibility summary, prior action and its verified result, and a named set of available actions. A typed `choice` question asks it to select the one next action that best advances the goal. Each criterion maps a choice key to a concise action description. The chosen key is mapped back to a typed action by the application; only this ID mapping is deterministic. The model is not asked to produce arbitrary JavaScript or shell commands. The UI controls the candidate set and validates actions, but it must not substitute its own intent classification or target selection for D1's decisions.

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

The application associates every choice with the observation ID that supplied it and records the raw typed model response. It rejects malformed output and asks D1 to retry against the same fresh observation. If D1 is unavailable or repeatedly invalid, the system pauses and reports that it cannot decide; it does not fall back to rules that guess the intended target. For an automatically submitted microphone transcript, D1 first makes the typed `noul` browser-intent decision described above; only D1's positive decision permits a subsequent action choice. This is not a deterministic code-based intent filter or a fixed vote count. For typed or explicitly submitted requests, D1 directly chooses a browser action, `ask_user`, or `finish`. False activations and unclear requests are evaluated against the held-out speech set. Since D1 does not generate clarification text, an `ask_user` choice opens an editable, visible clarification panel populated from the current task and candidate labels; the user may answer by voice or text.

The application may first group actions by operation type to keep a large candidate list manageable. If a group has exactly one concrete action, that exact action ID is offered directly to D1 in the group-selection question, avoiding a redundant second inference. If a group has multiple concrete actions, D1 must make the additional exact-choice decision. The application never chooses among multiple actions on the model's behalf.

The browser executor performs only the selected typed action. It does not infer the intended site, choose the closest link on its own, or execute model-generated JavaScript. DOM scripts used for observation are fixed application code and read-only except for explicit typed actions dispatched by the executor.

When a transcript is submitted automatically from continuous microphone listening, pass that input origin to D1 as context: it passed through an editable transcript window, may have been corrected by the user, and may still be incidental speech or contain recognition errors. The current text is the request to evaluate. This metadata informs D1's choice; it is not a deterministic intent filter and must not select or suppress a browser action on the model's behalf. An explicitly submitted transcript is marked separately.

## 7. Observe, verify, and recover loop

1. Observe current page and browser state.
2. Ask D1 Omni for one next action.
3. Validate schema, observation freshness, and target availability.
4. Execute one action and record its result.
5. Wait for bounded navigation/render stability; then capture a fresh screenshot and DOM/accessibility summary.
6. Run a goal checker independent from D1. The checker uses declared task success conditions and observable state, such as URL, title, visible text, selected form value, typed media state, or an explicitly expected page change.
7. If achieved, stop. If the page changed but the goal is not achieved, ask D1 for the next action. If the action failed or made no progress, include the failure and fresh state in the next D1 request so it can retry, choose another target, navigate back, or ask the user.
8. Stop after a configurable action/time budget and report the current state; never claim success solely because D1 returned `finish`.

The checker may verify observable results but must not choose the next target. Recovery evaluation must include deliberate wrong selections and stale targets, not only unit tests of recovery data structures. The live verifier accepts an exact user-provided HTTP(S) URL. It may also accept a completed server redirect when the navigation's original URL exactly matches that request, both URLs use HTTPS on the same port, and the final host is either unchanged or differs only by adding/removing one leading `www.`. An explicitly requested query or fragment must remain exact. HTTP redirects, HTTPS downgrades, other host changes (including similar-looking suffixes), and changed explicit query/fragment still require user confirmation. It also supports explicit web-search queries found in the current URL, named destinations whose significant terms all appear in the current URL/title, play/pause/mute state on visible HTML media, and exact text in a uniquely matching named field or contenteditable area. For a goal that also requests submit, post, publish, or save, observing the typed value alone is not completion. Such a goal is independently verifiable only when it also names an exact confirmation phrase and that phrase newly appears in a visible `role=status`, `role=alert`, or `aria-live` region after the goal begins. The verifier reads this phrase from a structured local observation field; visible page text can also appear in the regular DOM summary sent to D1, but ordinary body text alone cannot satisfy the submission contract. Other goals remain actionable by D1 but are not independently verifiable yet: if D1 proposes `finish`, Lightbrowse stops and asks the user to confirm or refine the request; it never marks that result complete. Expanding independent contracts for broader form submission and multi-step goals remains required before release.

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
- Screenshots and DOM observations remain in memory except transient test artifacts. Default operational logs redact page text, typed values, URL query strings, and credentials. When a request explicitly quotes text to enter in a named field, current non-password field values may be observed in process memory for a local postcondition check only; they are excluded from D1 requests and logs.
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

If these thresholds are not met, report the measured values and keep the release status NOT READY; do not reduce the thresholds to claim completion.

## 11. Packaging and licensing

Build separate artifacts per operating system from reproducible dependency locks. Before public distribution, inventory and comply with Qt, PySide6, Chromium, codecs, model weights, runtime libraries, and packaging tool licenses and notices. Choose the project license only after that inventory. A release is not complete until a clean Windows machine can install and run the package using documented steps and all known limitations are stated.

## 12. Definition of complete

Lightbrowse is complete only when all functional requirements in sections 3–9, all benchmark gates in section 10, and the packaging/license gate in section 11 have current, repeatable evidence. A browser shell, a text-only planner test, an ASR-only smoke test, or successful fixed URLs are partial milestones and do not satisfy this definition.
