# VICE AI — Complete Reliability, Integration and Product-Completion Checklist

> **This is the active working checklist for the approved VICE v10 desktop UI.** Tick an item only after its acceptance criteria pass. A source edit or a green CI run alone is not enough where Windows/device acceptance is required.

## Latest verified checkpoint — 16 December 2026

- Active branch: `vice-v1-latest-ui-upload`; current branch tip `591dd7627307583e6ec379a27a21064d83fafcb3`.
- CI [run #925](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49798414535) passed on that exact commit: Windows Python 3.12 / PySide6 compile and import smoke, 417 targeted UI/backend tests, 1,172 full repository regression tests (8 skipped), release ZIP packaging and artifact upload.
- Package artifact: [VICE-AI-v10-UI](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49798414535/artifacts/17001135164), 963,289 bytes; SHA-256 `651dd556f2c76ade42d54842ac888233f950d088ff7a706d32a6b4aaba2220e6`.
- Main remains unchanged at `37ee16a5504980701c19fa7d67ed0abb293739c6`; no merge or rebase.
- P1, P4, P6 and P16 received source/test corrections in CI #925; they remain partial only for the explicit rollback-parity and physical Windows acceptance gates recorded in their rows.
- The 22 previously completed problems remain closed and must not be reworked unless a later change causes a regression.
- P21–P49 and P55–P58 remain partial where indicated below; proceed in four-problem batches and preserve already validated work.
- Physical Windows 11/audio/GPU/game tests, Android hardware acceptance and independent security review cannot be marked complete from CI alone.

---


## P1–P58 status tracker

Legend: **[x]** automated/source checks support the fix; **[~]** partially addressed, with acceptance or parity still open; **[ ]** not re-audited after the current branch changes. A checked item is not a substitute for physical Windows acceptance.

| ID | Problem | Status | Current evidence / remaining work |
|---|---|---|---|
| P1 | Three screens and four routers disagree | [~] | Added a regression contract proving `launch_vice.py` boots the standalone supplied `ViceMainWindow`; default Chat/Voice continue to use the shared broker. CI #925 passed. Legacy rollback screens remain and full rollback parity/retirement is not complete. |
| P2 | Default chat box bypasses actions | [x] | Default chat uses the shared request broker; routing contracts pass. |
| P3 | Default voice box refuses actions | [x] | Voice transcripts use the shared request broker; no hard-coded action refusal remains in the default path. |
| P4 | Launching only works from Applications | [~] | Added broker tests proving an unapproved direct app launch never reaches the executor and an approved launch consumes its one-use proposal and records the verified result. CI #925 passed. Physical Windows app/window postcondition acceptance remains. |
| P5 | Installer smoke-tests the wrong screen | [x] | CI compiles and smoke-tests the supplied workspace used by the launcher. |
| P6 | UI inventory and production code contradict | [~] | Corrected the inventory's stale UI source path to `vice/supplied_ui/main_window.py`, documented the actual `launch_vice.py` bootstrap, and added a source contract for that production path. README checkpoint and plan-approval description refreshed; CI #925 passed. Historical inventory reconciliation and rollback retirement remain open. |
| P7 | Filler words before commands break recognition | [x] | Filler-word normalization and golden sentence tests cover leading casual words. |
| P8 | Trailing filler words break app matching | [x] | Trailing filler normalization is covered by direct-resolution tests. |
| P9 | Small command/app typos break matching | [x] | Command-verb typo normalization and app-match tests are present. |
| P10 | Short app aliases are missing | [x] | Common app aliases are covered by the shared normalizer tests. |
| P11 | Hindi/Hinglish commands are ignored | [x] | Hinglish open/close/window verbs are covered by normalization tests; real speech recognition acceptance remains separate. |
| P12 | Ordinary chat is mistaken for an action | [x] | Explanatory questions and ordinary chat examples are tested as non-actions. |
| P13 | Websites by name cannot be opened | [x] | Curated HTTPS site aliases and unknown-site non-guessing have tests; /web opens an encoded Google search. |
| P14 | Multi-app requests depend on the model | [x] | Deterministic compound app launch resolution is covered by planner tests. |
| P15 | Planner is brittle and lacks short-term context | [x] | In addition to bounded untrusted conversation context and strict schema validation, the shared Chat/Voice broker now passes the last bounded task-plan state to the planner as untrusted follow-up context only; it cannot authorize or resume actions. Regression tests cover failed prior steps and injected/untrusted fields. Windows Python 3.12 CI #899 passed on `14b7f4872c6585d54a920df0ae4213916e5f7103`; local-model quality acceptance remains separate. |
| P16 | Two different rules decide approvals | [~] | Direct application launches and task plans now use one shared fail-closed approval-dialog helper with No as the default; regression coverage verifies both paths use it. PolicyBroker one-use proposals remain mandatory. CI #925 passed. Physical Windows approval-flow acceptance remains. |
| P17 | Window actions always ask for approval | [~] | Removed the stale `window_action` exemption from `DIRECT_USER_ACTIONS`; named window actions now remain confirmation-required in the shared permission helper. Regression coverage and Windows Python 3.12 CI #899 passed on `14b7f4872c6585d54a920df0ae4213916e5f7103`. Kept partial pending target-Windows GUI/approval acceptance and the broader P16–P20 audit. |
| P18 | A veto word cancels an entire mixed request | [~] | Clause splitting and per-clause explicit-intent matching have regression coverage; CI #899 passed the full regression suite. Broader multilingual phrase coverage and voice-transcription acceptance remain open. |
| P19 | Multi-step plans ask inconsistently | [~] | Only allowlisted low-risk read-only operations are grouped; mutations, desktop input, window actions and unknown operations use per-step approval. Classifier tests and CI #899 full regression passed; UI/Windows approval-flow acceptance remains open. |
| P20 | Chat/voice approval flow is missing | [~] | Supplied Chat and Voice route through the shared `process_request`, `WindowsActionBroker`, app-launch confirmation helper and PolicyBroker; CI #899 full regression passed. Distinct workspace approval presentation and target-Windows acceptance remain open. |
| P21 | Capability facts are missing from some chat paths | [~] | Re-audited supplied Chat and Voice: both snapshot runtime facts on the UI thread and pass them through the shared broker to Ollama; legacy callers receive a conservative fallback. Corrected capability-query fallback to report UNKNOWN when microphone state is not supplied. Windows Python 3.12 CI #879 passed on `0886fc7ad2b15aaaed78beb22bcabf226e035ea5`; physical voice/device acceptance remains separate. |
| P22 | System prompt encourages false refusals | [~] | Re-audited the mandatory authoritative response policy layered after saved/custom prompt text: it distinguishes supported, ready and permitted states and prohibits unsupported refusals or success claims. Custom prompts are preserved by additive prompt-schema migration. Full automated regression and packaging passed in Windows Python 3.12 CI #879 on `0886fc7ad2b15aaaed78beb22bcabf226e035ea5`; broader prompt-quality acceptance remains open. |
| P23 | Capability questions use narrow phrase matching | [~] | Re-audited deterministic capability-question routing. Added regression coverage for common English/Hinglish variants (folder management, document reading, web search, websites, brightness, Windows apps) and negative cases for general questions. Windows Python 3.12 CI #879 passed on `0886fc7ad2b15aaaed78beb22bcabf226e035ea5`; finite phrase coverage and real voice transcription acceptance remain open. |
| P24 | Old config keeps an obsolete system prompt | [x] | Re-audited additive `PROMPT_SCHEMA_VERSION` migration and fixtures: old custom prompt, personalization and extension data are preserved; future prompt schemas are rejected without modification. Mandatory current policy is layered at runtime instead of overwriting the saved prompt. |
| P25 | Refusal messages differ by screen | [~] | Shared Chat/Voice failures now use reason-coded `build_action_failure` for action preparation/execution, local reports, reminders, workflows, summaries, application/game launch and media controls. Re-audit confirmed every reason code currently called by the supplied backend has a catalogue entry, including `workflow_failed`, `summary_failed` and `confirmation_required`; multi-app preparation also uses the shared builder. CI #899 passed. Deliberate operation-specific refusals and legacy/rollback screen parity remain outside this demonstrated coverage, so full centralization is not claimed. |
| P26 | AI says it cannot act while actions run | [~] | Re-audited shared request ordering: deterministic capability/local/action handlers run before model fallback; action proposals and verified executor results produce UI feedback, and failures use reason-coded messages. The model is not used to claim action completion. Full panel-level acceptance for every action result remains open. |
| P27 | Date/time questions are unreliable | [x] | Re-audited deterministic English/Hinglish clock routing; local time is formatted with timezone name and UTC offset, and aware injected clocks are preserved. Existing tests cover time questions, non-time educational questions and timezone handling. |
| P28 | Weather/live facts have no source | [~] | Re-audited live-weather detection: current weather/forecast requests receive an explicit no-verified-source response, while educational weather questions fall through to normal chat. No live weather provider is connected; do not mark live weather support complete. |
| P29 | Timers and alarms are not understood | [~] | Re-audited explicit timer/alarm parser and shared broker integration with existing one-time reminders; incomplete or ambiguous requests require clarification and alarms use the next local occurrence without guessing AM/PM. Foreground/background delivery and target-Windows notification acceptance remain open. |
| P30 | Media and volume controls are unreachable | [~] | Re-audited explicit volume/brightness parsing and PolicyBroker proposals; setters read back the resulting value and reject mismatches. Allowlisted media keys are approval-gated, but playback state is explicitly not independently verifiable. Real device/media acceptance remains open. |
| P31 | System questions need exact wording | [~] | Fixed the educational-question guard so explicit status questions such as “What is my GPU usage?”, “What is my storage status?”, “What is my network status?” and “What are the running processes?” reach their deterministic local report handlers. Added regression cases; CI #912 passed on latest HEAD. Still partial: broaden phrase/voice coverage and verify live reports on target Windows hardware. |
| P32 | Sentence-form remember/recall is missing | [~] | Added Hinglish explicit save, recall and list commands, including question-form recall; ordinary conversational “remember when…” phrasing does not silently save. Regression tests and CI #909 passed; CI #912 also passed on the newer branch HEAD. Still partial: broader natural-language/voice coverage and vector memory are not implemented. |
| P33 | Delete-file intent is not detected | [~] | Re-audited planner `recycle_file` operation, root-scoped PolicyBroker proposal, explicit confirmation, symlink/directory rejection and Windows Recycle Bin postcondition. Permanent deletion remains unsupported. Real Windows Recycle Bin acceptance and latest-head CI remain. |
| P34 | Screenshot/screen description is unreachable | [~] | Re-audited screenshot/OCR planner operations, root-scoped proposals, explicit approval, local OCR and screenshot file postcondition. Screenshot and OCR are not automatic and do not upload images. Target-Windows capture/OCR acceptance and latest-head CI remain. |
| P35 | Undo/again/stop/cancel are not recognized | [~] | Re-audited bounded task-control parser, dedicated per-task cancellation signal, pending-proposal rejection, safe repeat rules and verified action references. Generic undo does not guess a target or blindly send Ctrl+Z; already completed side effects are not automatically reversed. Latest-head CI and full UI acceptance remain. |
| P36 | Apps cannot be politely closed | [~] | Re-audited exact-window close path: sends normal WM_CLOSE, allows application save dialogs, never force-kills, and verifies the target HWND disappears. Automated adapter/approval tests exist; target-Windows application behavior remains to be exercised. |
| P37 | Minimize/maximize/restore sentence actions fail | [~] | Re-audited English/Hinglish verb normalization, task-planner window actions and native state read-back for minimize/maximize/restore/activate. Each window action remains approval-gated. Target-Windows GUI acceptance remains. |
| P38 | Window matching requires an exact title | [~] | Re-audited visible-window identity matching by normalized title/process metadata, exact HWND/PID binding into proposals and ambiguity rejection with candidate titles. Process metadata is best-effort; target-Windows multi-window acceptance remains. |
| P39 | Follow-ups do not remember the last target | [~] | Re-audited per-conversation persisted verified app/file/search references and clarification-answer handling shared by Chat/Voice. Ambiguous or unverified targets are not reused; prior context never grants authorization. Full cross-session UI acceptance remains. |
| P40 | Launches are not tracked | [~] | Re-audited post-launch window polling using executable/process identity, distinction between new-window and verified existing-window handoff, and persisted HWND/PID/title only after verified results. Process-only launch remains explicitly unverified. Physical Windows launch acceptance remains. |
| P41 | Enter/click/scroll support is unclear | [~] | Re-audited allowlisted Enter as a desktop hotkey operation subject to PolicyBroker confirmation; browser click is a separate confirmation-required operation. Generic desktop click/scroll are not exposed as task-planner operations and remain out of scope. |
| P42 | Legacy slash commands are absent from new screens | [~] | Re-audited current shared `command_router.py`: 90 entries; aliases normalize hyphens/underscores; 30 commands intentionally route to named workspaces and are not direct chat executions. Full direct-execution parity for those routes remains open. |
| P43 | Plain sentences do not reach existing features | [~] | Re-audited shared Chat/Voice `process_request`: deterministic system controls, media, local reports, reminders, memory, app/window/file planning and website aliases run before model fallback. Natural-language parity is feature-specific and not complete for every workspace/legacy command. |
| P44 | Natural-language reminders differ by screen | [~] | Re-audited one-time, recurring and timer/alarm parsing in the shared Chat/Voice broker, including list/edit/cancel and explicit workspace routing for recurring edits. Full phrase parity and Windows notification/sleep-resume acceptance remain open. |
| P45 | Battery/storage/process/network reports are Tk-only | [~] | Re-audited deterministic local report routing in `local_intents.py` through shared Chat/Voice `process_request`: battery, storage, processes, network/Wi-Fi, GPU/VRAM, system, startup, backups, apps and diagnostics. Target-device provider availability and latest-head CI remain. |
| P46 | New screens do not explain available commands | [x] | Help is generated from the shared command table. |
| P47 | Running-app list shows installed apps | [~] | Re-audited distinct intents: running/open apps route to visible-window inventory (`list_windows`); installed-app requests use `discover_applications`. Regression tests assert the two paths do not cross-call. Latest-head CI pending. |
| P48 | Placeholder buttons look functional | [x] | Unconnected media buttons are disabled/labeled; split-screen remains disabled/labeled. |
| P49 | Game discovery misses Xbox/Game Pass titles | [~] | Re-audited game-library scanner integration and packaged-app launch argument preservation through PolicyBroker; tests cover EA SPORTS FC 26 matching, ambiguity, scanner/custom entries and multi-argument Explorer AppsFolder targets. Actual Xbox/Game Pass inventory on the target PC remains to be accepted. |
| P50 | Screens use inconsistent conversation context | [x] | Shared context builder and summary enable/disable behavior have regression coverage. |
| P51 | Response style is stored in two places | [x] | Re-audited additive migration of legacy `response_style`, `custom_instructions` and `auto_speak_responses` into canonical `vice_ui_personalization`; current UI and Ollama prompt/TTS consumers read the canonical object. Migration tests preserve canonical precedence and unrelated voice settings. |
| P52 | Emergency Stop silently drops chat text | [x] | Default chat shows the stopped state and retains typed text. |
| P53 | Busy voice requests disappear | [x] | Busy voice transcript is retained in the Voice input field with a visible status message. |
| P54 | Voice and chat have separate histories | [x] | Default voice and chat submit through the same conversation object/history path. |
| P55 | README promises unsupported behavior | [~] | Re-audited README's capability limits, voice provider caveats, browser restrictions, approval model, Quick/Think model fallback and current command parity. README still needs reconciliation against the newest P21–P50 audit and the latest validated commit before documentation parity can be closed. |
| P56 | Version numbers disagree | [x] | vice.__version__ is 0.85.0-dev, matching the current development version. |
| P57 | No current-screen source-of-truth document | [~] | `docs/VICE_CURRENT_STATE.md` now records the 16 December checkpoint, tested source HEAD `14b7f4872c6585d54a920df0ae4213916e5f7103`, CI #899 and the distinction between tested source and later documentation-only commits. Historical sections still need reconciliation. |
| P58 | Tests do not cover real sentences through routes | [~] | Golden phrase coverage spans command router, local intents, planner, reminders, capabilities and shared Chat/Voice broker tests. CI #899 passed 411 targeted tests and 1,163 full regression tests (8 skipped). A comprehensive end-to-end phrase matrix and real Windows voice acceptance remain. |

## 0. Scope lock and audit baseline (historical)

> The baseline below predates the 15 December 2026 checkpoint above; use the latest verified checkpoint and P1–P58 tracker as the current status.


- Repository: `moinoddinshaikh13-alt/VICE-AI`
- Audit branch: `vice-v1-latest-ui-upload`
- Baseline commit: `d35d35650e9bb97a7e134dbce78411759758feac`
- Baseline CI: VICE v10 UI validation, run **#116**, completed successfully on this commit.

## Scope lock — retained study features

- Study Mode and Study Focus Timer remain supported.

### Non-negotiable project rules

- [ ] Keep the approved VICE v10 interface as the only normal/main desktop interface. Do not restore or redesign the old interface.
- [ ] Preserve the current architecture and working services. Read the complete current file before modifying it; do not copy older files over current files.
- [ ] Do not rewrite VICE from scratch. Extract shared services from existing code and connect them through adapters.
- [ ] Do not change database tables/columns unless a documented migration is necessary and backward-compatible.
- [ ] Do not merge, rebase, force-push, or modify `main`. Keep work on the approved working branch unless the user explicitly changes that instruction.
- [ ] Keep all actions behind the existing PolicyBroker/proposal/approval model. Preserve one-use, expiring, fingerprint-bound approvals, audit history, Emergency Stop, safe path checks and the no-shell execution rule.
- [ ] Never claim success without a verifiable postcondition. Distinguish completed, partially completed, rejected, cancelled, failed and unverified.
- [ ] Android APK implementation/build work is **deferred**; the user will handle that separately. Preserve compatibility, but do not start Android APK work in this checklist.
- [ ] Connector implementation is **deferred by the user's instruction**. Do not build Gmail/Calendar/Drive OAuth or connector UI now. Keep its security requirements recorded for a later explicitly approved workstream.
- [ ] Error fixing is **not project completion**. After all discovered defects are fixed and verified, continue into the broader feature, quality, performance and release-readiness work in Section 8.

### Status and evidence convention

- `[x]` = implemented in the audited branch and supported by relevant automated evidence; it does not automatically mean real-device acceptance is complete.
- `[ ]` = unresolved, not connected, not sufficiently tested, or acceptance evidence missing.
- `[~]` = partial implementation or mixed evidence; do not call it complete.
- Each item must record: source paths/functions, tests added/run, CI run/commit, Windows acceptance evidence (when applicable), and remaining limitations.
- Labels: **Verified-source** means directly established by code; **CI** means automated tests passed; **Windows acceptance** means exercised on the target Windows 11 machine; **Research** means an externally sourced design recommendation.

### Implementation progress — 15 December 2026

**Latest validated source commit:** `6cc014d76f5a8b038dd2c3fff456520e93adc1a6`  
**CI:** VICE v10 UI validation run [#193](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49405403064) — completed successfully. Python compile, UI import smoke, 248 targeted tests and 1,044 full-regression tests all passed.  
**Artifact:** `VICE-AI-v10-UI`, 929,670 bytes, SHA-256 `8fbc573f7909866fa2adbe489b62510ddf3e49511d4c02c6c0c92050419c5728`, expires 28 December 2026 (GitHub Actions artifact ID `16815559308`). [Download from run #193](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49405403064/artifacts/16815559308).

Newly implemented and covered by CI:
- The supplied desktop Chat and Voice entry points now pass streamed chunks from the existing `OllamaClient.chat_stream` through a Qt worker signal into live transcript bubbles.
- Both Chat and Voice expose Stop controls. Cancellation sets a per-generation event and closes the active HTTP response; stopped streams retain an explicit partial-response notice.
- Emergency Stop cancels the active stream, invalidates stale generation callbacks and leaves a visible cancellation state instead of an empty bubble.
- Chat navigation and Voice reset detach the live label before deleting its widget; streamed model text is rendered as plain text.
- The existing Core Audio endpoint resolver, WASAPI endpoint-ID mapping, endpoint-change notifications, push-to-talk reopen logic and Sherpa wake-word recovery were re-audited. Automated coverage exists for endpoint identity and push-to-talk recovery; real headset/laptop-microphone switching still requires Windows acceptance.

Previously implemented and covered by CI on this branch:
- Chat and voice share the approved request-routing path; creative prompts can fall through to normal chat.
- Explicit application launches from chat and voice use the same one-use confirmation and verified launch service.
- Planner-generated task plans create PolicyBroker proposals, show per-step previews and require explicit approval before sequential execution. Unsupported or stale-window plans fail closed.
- Local PC date/time and supported local system reports route through deterministic local-intent handlers.
- Chat and voice use the shared SQLite conversation context; duplicate voice-history ownership was removed.
- Foreground one-time and recurring reminder delivery is wired into the approved UI. Reminder records use SQLite's `content` field and display due times in the PC's local timezone.
- Emergency Stop reaches browser and document workers, suppresses stale chat/voice inference results, and invalidates pending browser and document operations.
- Normal desktop shutdown is separate from Emergency Stop so closing VICE does not silently revoke unrelated user preferences.

**Evidence boundary:** CI does not validate actual HP Victus Windows GUI behavior, microphone/headset switching, Ollama latency/VRAM, Windows or other physical-device acceptance. Retired class automation is out of scope. Several checklist items are marked `[~]` because the current implementation covers only the supported subset or still has lifecycle/real-device gaps.

Implemented and covered by CI on this branch:
- Chat and voice now share the approved request-routing path; creative prompts can fall through to normal chat.
- Explicit application launches from chat and voice use the same one-use confirmation and verified launch service.
- Planner-generated task plans create PolicyBroker proposals, show per-step previews and require explicit approval before sequential execution. Unsupported or stale-window plans fail closed.
- Local PC date/time and supported local system reports route through deterministic local-intent handlers.
- Chat and voice use the shared SQLite conversation context; duplicate voice-history ownership was removed.
- Foreground one-time and recurring reminder delivery is wired into the approved UI. Reminder records now consistently use SQLite's `content` field rather than the old JSON `title` field.
- Emergency Stop now reaches browser, document   workers, suppresses stale chat/voice inference results, and revokes persisted retired-feature consent. The scheduled retired runner was removed.
- Normal desktop shutdown is kept separate from Emergency Stop so closing VICE does not silently revoke the user's scheduled retired-feature opt-in.

**Evidence boundary:** CI does not validate actual HP Victus Windows GUI behavior, microphone/headset switching, Ollama latency/VRAM, Windows Task Scheduler registration, sleep/wake behavior, or other physical-device acceptance. Retired class automation is out of scope. Several checklist items are marked `[~]` because the current implementation covers only the supported subset or still has lifecycle/real-device gaps.

---


### Follow-up implementation and validation — 15 December 2026

- **Validated source commit:** `f7d57d0caf43bf7cc76e1b23645963777fb00058`.
- **CI:** VICE v10 UI validation run [#207](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49410649865) — completed successfully. Python 3.12 dependency install, compile, supplied UI/backend/backend smoke test, targeted contracts, full repository regression suite, source ZIP packaging and artifact upload all passed.
- **Artifact:** `VICE-AI-v10-UI`, 934,825 bytes, SHA-256 `51f062a5f3ae2b1194e1f9de27edddd9a4bea806f65d1850ebdc68a080348f17`, artifact ID `16818705516`, expires 28 December 2026.
- **Voice/media follow-up:** explicit voice preference commands now share the Chat/Voice request router and reload the existing local TTS engine; media buttons and bounded media phrases route through the existing PolicyBroker approval/audit boundary. Automated tests cover parsing, allowlisting, shared routing and policy execution. Real Windows playback and voice output still require target-device acceptance.
- **Evidence boundary:** run #207 is the first passing CI after the media-control parser regression was corrected. It does not certify actual media-player state, microphone/headset switching, retired scheduled execution, Windows Task Scheduler registration on the target laptop, or GUI acceptance.


### Follow-up implementation and validation — 15 December 2026

- **Validated source commit:** `9ce556a7c45ea70724ce48db3c830ce129edf684`.
- **CI:** VICE v10 UI validation run [#210](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49411928232) — completed successfully. Historical class-automation tests, full repository regression, source ZIP packaging and artifact upload passed.
- **Artifact:** `VICE-AI-v10-UI`, 936,649 bytes, SHA-256 `967212ddf01411c2e8a053f3d2a35a120ef8333f1374eb8b4b3e688305e83bf9`, artifact ID `16818751497`, expires 28 December 2026.
- **Historical retired-feature hardening:** sign-in verification is reset on a new sign-in attempt and service shutdown; unattended opt-in rechecks the live signed-in dashboard in the isolated persistent profile; WakeToRun registration is queried back after creation. Unit/CI coverage passes; actual target-PC task launch and sleep/wake acceptance remain open.


### Follow-up implementation and validation — 15 December 2026

- **Validated source commit:** `fc97c42ba602da4e9d722515515d9c428bed0021`.
- **CI:** VICE v10 UI validation run [#211](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49412841924) — completed successfully. Natural-language normalization, app aliases, shared request/approval provenance, runtime version consistency, full repository regression, source ZIP packaging and artifact upload passed.
- **Artifact:** `VICE-AI-v10-UI`, 940,198 bytes, SHA-256 `4a02d1d4e961127d495af8d36fd7cedaba184c5a3a16c72e5b9d6fb4896dc255`, artifact ID `16818687241`, expires 28 December 2026.


### Follow-up implementation and validation — 15 December 2026

- **Validated source commit:** `e16e8d305b7fe79d9345026bf097cdee4eae44ce`.
- **CI:** VICE v10 UI validation run [#214](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49414491231) — completed successfully. Targeted control/policy tests, full repository regression, source ZIP packaging and artifact upload passed.
- **Artifact:** `VICE-AI-v10-UI`, 942,356 bytes, SHA-256 `338a12340a051715bb4ad176e0d17039cfaedca9c8ea0128f01e8c5f3da69318`, artifact ID `16820920054`, expires 28 December 2026.
- **Media/system controls:** explicit media commands now create approval-gated task plans; volume and brightness percentage requests use the existing PolicyBroker controls. Direct Relax-mode button clicks use the bounded Windows media adapter.


### Follow-up implementation and validation — 15 December 2026

- **Validated source commit:** `5cc2d80ff0606c8fcbac2d4405c8e9a46f84b34d`.
- **CI:** VICE v10 UI validation run [#215](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49415381299) — completed successfully. Shutdown contract tests, full repository regression, source ZIP packaging and artifact upload passed.
- **Artifact:** `VICE-AI-v10-UI`, 943,356 bytes, SHA-256 `f79c55ffa972de1f96f9c284d99b1bcfc86d44c0f76d9e51ffbfb2ef38b2ff94`, artifact ID `16820800451`, expires 28 December 2026.
- **Shutdown:** active inference is cancelled/joined; browser, document, voice and wake-word workers are stopped and joined. A failed bounded wait now prevents unsafe window destruction.

## 1. Original problem register — P1 to P58

The following preserves the 58 problems and their intended fixes from the supplied 22-page PDF. These items must be rechecked against this branch before editing; some implementation details may have changed since the PDF's source snapshot.

### A. Main window and architecture

- [~] **P1 — Three screens/four independent message routers.** Cause: Tk, previous PySide6, default chat and default voice paths decide what a message means independently. Fix: create one shared application core and make the approved v10 UI's chat, voice, command box, Applications page and other action entry points call it. Retain legacy screens only for rollback until parity is proven. Acceptance: the same request produces the same intent, approval and result regardless of input source.
- [~] **P2 — Default chat bypasses VICE's action/capability system.** Cause: `_send_chat_message` sends directly to `OllamaManager.chat`. Fix: route every message through the shared core first; use normal chat only when the core classifies it as conversation. Acceptance: chat can safely reach supported VICE services and ordinary conversation remains ordinary conversation.
- [~] **P3 — Default voice box refuses actions.** Cause: `execute_voice_intent` has a hard-coded action-prefix refusal instead of using the task/action system. Fix: replace refusal routing with the same shared core used by chat; create proposals and approval requests for supported actions. Acceptance: voice commands can reach supported actions and unsafe/unsupported commands are clearly handled.
- [x] **P4 — App launching is limited to Applications page.** Cause: chat/voice do not reach the broker/action executor. Fix: route chat, voice and Applications through one propose → approve → execute → verify service. Acceptance: same app request behaves consistently from chat, voice and Applications.
- [x] **P5 — Installer checked a different UI from the one it launched (original finding).** Current branch now imports the supplied UI module in `install_and_run.bat` and launches `launch_vice.py`; this source-level correction is present. Follow-up: [ ] strengthen smoke test to construct the actual `ViceMainWindow` offscreen and validate first-run startup without network/model assumptions.
- [ ] **P6 — UI inventory/documentation disagrees with implementation.** Cause: feature inventory still describes supplied UI backend/voice modules as demo components, while the current backend adapter has been refactored to reuse VICE's SQLite, Ollama, PolicyBroker, voice and core services. Fix: audit each statement against the live code, update the inventory, and document what remains unwired (especially chat/action routing); do not hide gaps or call all adapters complete.

### B. Understanding user requests

- [~] **P7 — Filler words before commands break intent detection.** Examples: “bro open notepad”, “yo open notepad”, “okay open notepad”. Fix: normalize common filler words and punctuation without destroying the original request/provenance; test English and Hinglish variants.
- [~] **P8 — Trailing filler words break app resolution.** Examples: “open notepad now”, “open it quickly”, “open chrome na”. Fix: clause-aware normalization for trailing fillers, urgency and politeness words.
- [~] **P9 — Typo correction and approval use different text.** Examples: “opn notepad”, “open notepas”. Fix: use one normalized interpretation record for target resolution and approval provenance; accept only a unique best match with a safe margin; ask when ambiguous.
- [~] **P10 — Common aliases are missing.** Examples: “vs code”, “vscode”, “code”, “calc”, “cmd”, “files”. Fix: maintain a tested alias registry linked to discovered canonical app identities, not ad-hoc substring checks.
- [~] **P11 — Hindi/Hinglish commands are missed.** Examples: “notepad kholo”, “chrome chalao”, “band kar do”. Fix: add language-aware phrase/verb maps, code-switch support, app-before-verb and verb-before-app forms; ask for clarification when uncertain.
- [~] **P12 — Ordinary conversation is misclassified as an action.** Examples: “make me laugh”, “create a poem”, “find the derivative”, “read me a story”. Fix: classify the object and intent, not a verb alone; a planner result of `chat` must fall through to normal chat.
- [x] **P13 — Websites by name cannot be opened reliably.** Completed in the audited branch: `vice/task_planner.py` contains a deterministic curated HTTPS alias resolver; `vice/supplied_ui/vice_backend.py` routes known aliases through the existing `open_url` task proposal and PolicyBroker approval flow. Unknown website names are not sent to the model for domain guessing and request an exact HTTPS address; ordinary app names (for example, Notepad) remain on the app-launch route. Tests: `test_known_website_aliases_resolve_to_curated_https_destinations`, `test_unknown_website_name_is_not_guessed_and_non_website_is_ignored`, `test_known_website_request_creates_approval_plan_without_calling_model`, `test_unknown_website_name_is_not_sent_to_model_for_domain_guessing`, and the existing explicit-app routing regression. CI run #413 passed on `b6fdb2a04e08b79b6efb01489f5ca3ff1f26dbe0`: compile, imports, supplied UI/backend contracts, full repository regression, source ZIP packaging and artifact upload. Windows browser launch/approval acceptance remains unverified.
- [x] **P14 — Multiple-app requests depend too much on the LLM.** `resolve_compound_app_launch` locally splits ordered `open/launch/start` app conjunctions (maximum five), inherits the original verb for subsequent clauses, and resolves every name against the installed-app inventory. Any unknown or ambiguous target fails closed before any proposal is created. The backend creates one ordered `open_app` task plan and reuses the existing combined low-impact approval. Tests cover order, inherited verbs, non-compound requests, ambiguous names and the five-step bound. Windows multi-app launch acceptance remains required.
- [x] **P15 — Planner output/history handling is brittle.** `NaturalLanguageTaskPlanner` validates required fields and supported operations, accepts only safe optional step fields, rejects unknown operations/unexpected step keys, retries malformed structured output exactly once, bounds prior context to six messages/3,000 characters, marks it untrusted, passes pending-action state, and `OllamaClient.chat_json` strips reasoning tags/JSON fences. Targeted tests and CI #426 pass; latest source commit `531f6e7d92f8336bf790829fa388d758409c8e37`. Windows local-model acceptance remains open.

### C. Approval consistency

- [x] **P16 — Intent matching and approval provenance disagree.** App resolution and direct-launch confirmation now share `normalize_action_verb`, `resolve_explicit_app_launch` and `requires_confirmation_for_request`. Directly named, uniquely resolved low-risk app launches use the direct-action rule; inferred, ambiguous, compound or explanatory requests still require approval. Tests cover aliases, ASR typos, Hinglish and negated/explanatory requests.
- [x] **P17 — Window actions have inconsistent confirmation rules.** Window actions are classified as confirmation-required in the shared permission policy, including directly phrased requests; the proposal requires the exact visible window title and the broker rejects non-unique matches. Tests cover direct, explanatory, vague and compound requests. CI #426 passes at `531f6e7d92f8336bf790829fa388d758409c8e37`. Target Windows window-focus acceptance remains open.
- [x] **P18 — A veto word in one clause cancels another explicit action.** `is_explicitly_requested` now splits independent clauses before checking negation/explanatory language and target provenance. A negated or explanatory clause cannot authorize its target or cancel a separate positive clause. Tests cover negative-plus-positive, explanatory-plus-positive and target isolation.
- [x] **P19 — Multi-step plans produce repeated/inconsistent approvals.** The supplied UI presents one combined approval summary for plans consisting only of allowlisted low-impact operations (`open_app`, `search_files`, `read_file`, `summarize_file`, `open_url`, `read_public_webpage`). File mutations, desktop typing/hotkeys, external submissions and unknown operations remain per-step confirmation. Decline/expiry/Emergency Stop still reject the whole unexecuted plan. CI #426 passes at `531f6e7d92f8336bf790829fa388d758409c8e37`.
- [x] **P20 — Default chat/voice and Applications do not share one approval flow.** Chat and Voice already use the same `WindowsActionBroker.process_request` and `_confirm_app_launch`; the Applications page now delegates to that exact `_confirm_app_launch` method rather than maintaining a separate confirmation dialog and launch path. All three use the same `self.broker`/PolicyBroker and the same `EmergencyStopCoordinator`. Tests assert the three entry points converge on the shared approval path and coordinator. Note: Browser and Document workers retain separate service-specific proposal stores; this item is limited to the default Chat/Voice/Applications flow and does not claim a global cross-service pending store.

### D. Capability truthfulness and prompts

- [x] **P21 — The model is not given current VICE capabilities in every chat path.** Fix: inject a compact, factual runtime capability snapshot and relevant live state into every normal chat call; do not infer readiness from source code alone.
- [x] **P22 — Prompt wording can cause false refusals.** Mandatory runtime-aware policy is layered after saved prompts; it distinguishes supported capability from current readiness and prohibits unsupported action-success claims. Validated by Windows Python 3.12 CI #452 on `1d9790dd072d7ea4e5bee91daf2dc2c84e9b64d7`; full regression and packaging passed.
- [x] **P23 — Capability questions depend on a narrow phrase list.** Expanded English paraphrases and Hinglish capability questions route through runtime facts before action/chat fallback. Validated by Windows Python 3.12 CI #452 on `1d9790dd072d7ea4e5bee91daf2dc2c84e9b64d7`.
- [x] **P24 — Old saved prompts override new defaults.** Additive prompt-schema migration preserves the exact saved custom prompt, personalization and extension keys; future schema versions are rejected without downgrade. Validated by Windows Python 3.12 CI #452 on `1d9790dd072d7ea4e5bee91daf2dc2c84e9b64d7`.
- [~] **P25 — Different screens report failures in different/confusing wording.** Added `vice/action_feedback.py` with reason-coded, actionable failure messages and wired the shared builder into the supplied UI backend's Emergency Stop, local-report, reminder, website, media/system-control, planner and task-execution failure paths. Added `tests/test_action_feedback.py`. **CI pending**; the current work is not yet proven across every legacy/rollback screen or every approval-expiry/dependency path.
- [~] **P26 — Chat text can contradict an action running elsewhere.** Supplied UI action responses remain deterministic core/executor text; empty executor results now fail closed instead of being rendered as an action result, while an empty file-search list is preserved as a verified “no matches” outcome. Task-plan failures use the shared reason-coded builder. Added `tests/test_verified_action_results.py`. **CI pending**; per-operation postcondition coverage and all screen paths still require validation.

### E. Basic assistant functions

- [~] **P27 — Current date/time/timezone are missing from default chat.** Fixed a malformed clock-intent declaration and over-escaped word boundaries in `vice/local_intents.py`; retained local timezone-aware PC clock output and added deterministic IST (`UTC+05:30`) regression coverage in `tests/test_local_intents.py`. **CI pending**. Still require confirmation that every normal chat/planner subrequest receives current date/time/timezone facts and Windows clock acceptance.
- [~] **P28 — Weather/live facts have no reliable source.** Clear current-weather/forecast requests now return an explicit no-live-source response before model chat; educational weather questions remain normal chat. No weather/search provider is connected, so current conditions are deliberately not guessed. Tests cover live-weather refusal and model bypass; CI and broader live-fact coverage remain pending.
- [~] **P29 — Timers and alarms are not consistently routed.** Explicit “set a timer for 10 minutes” and “set an alarm for 7am” requests now parse to the existing one-time reminder format and save through the shared reminder service. An alarm without a day resolves to the next future local occurrence; ambiguous/incomplete times ask for clarification. Replies disclose that VICE must be running with reminder delivery enabled and that this is a reminder notification, not a guaranteed audible system alarm. Parser and routing tests added; CI and real notification delivery acceptance remain pending.
- [~] **P30 — Volume, brightness and media controls are not reachable from the default interface's natural-language path.** Explicit Chat/Voice media phrases still create one-use `media_key` task proposals through the existing approval step. Volume and brightness now require read-back to match the requested level (within 1 percentage point) before reporting success; mismatch or unavailable read-back is an error. Media-key feedback explicitly says playback state is not independently verifiable. New read-back tests added; CI and real Windows device/player acceptance remain pending.
- [~] **P31 — Local system reports depend on exact wording/legacy path.** Fix: route battery, charging, CPU, RAM, GPU/VRAM, storage, network/IP, Wi-Fi and process reports through typed local-intent handlers before model chat.
- [ ] **P32 — Memory create/recall/edit/delete are not naturally accessible from the approved UI.** Fix: expose explicit, user-controlled memory actions and visible review/edit/delete; do not silently capture sensitive personal facts.
- [ ] **P33 — “Delete file” is ambiguous and not safely handled.** Fix: map ordinary delete to Recycle Bin only, clearly explain that behavior, confirm the exact target, and keep permanent deletion unsupported unless separately authorized.
- [ ] **P34 — Screenshot/OCR/screen-description capabilities are unreachable from natural requests.** Fix: route to existing local modules, require explicit permission for capture, disclose that screenshots may contain private information, and verify output.
- [ ] **P35 — Stop/cancel/again/undo/never mind are not resolved against active work.** Fix: maintain task IDs and pending state; implement cancellation and safe repeat; implement undo only where a reversible operation and fresh state verification exist.

### F. App/window management and follow-ups

- [x] **P36 — Polite close-app operation added to the shared approved action path.** Uses WM_CLOSE on Windows and the platform window close adapter elsewhere; verifies the target window disappears and reports when a save prompt keeps it open. No force-kill or taskkill path added.
- [~] **P37 — Natural-language window controls.** Added deterministic English aliases for hide/show/switch-to/bring-up alongside existing minimize/maximize/restore/activate and Hinglish forms. CI validation and real Windows UI acceptance are pending.
- [~] **P38 — Window identity hardening.** Resolution accepts app names or partial titles, prefers exact title matches, uses process executable metadata when available, rejects ambiguous matches with candidate details, and binds the resolved title/HWND/PID into approval. Real Windows process-image access and GUI acceptance remain pending.
- [~] **P39 — Bounded action-reference resolution.** Added safe “open it again” resolution from a recent explicit app-launch utterance; prior context supplies a target, never authorization. File/search-result references and durable conversation state remain pending.
- [~] **P40 — Window-level launch postconditions.** Launch verification receives executable path and spawned PID, detects windows by executable identity, and can report a uniquely matched existing app window as already open. Durable launch history and real Windows acceptance remain pending.
- [ ] **P41 — Enter/click/scroll are incomplete or inconsistently exposed.** Fix: define a safe allowlist and target-window binding for Enter/hotkeys; click/scroll stay disabled unless a separate explicit design and safety review approves them.

### G. Existing feature parity

- [ ] **P42 — Legacy slash-command catalogue is inaccessible from the main UI.** Fix: move supported commands to a typed command registry with handler, usage, permission/risk rule, source and tests; generate help from the registry. Do not copy command handlers wholesale from Tk.
- [~] **P43 — Plain-language requests do not reach existing controls.** Fix: build phrase-to-intent mappings for volume, brightness, Wi-Fi, screenshot/OCR, system reports, memory, reminders, folders/files, web search, tiling and window management.
- [~] **P44 — Reminder creation/list/edit/cancel works differently by screen.** Fix: one reminder service for natural language and UI forms, with timezone/DST correctness, list/edit/cancel and delivery notifications.
- [~] **P45 — Battery/storage/process/network reports are not available in the default main chat path.** Fix: connect existing local report functions to the shared core and capability registry.
- [ ] **P46 — Help/examples are missing or stale in the new interface.** Fix: generate `/help`, “what can you do?” and first-run examples from the actual command/capability registry.

### H. Incorrect results and inert controls

- [x] **P47 — “Running apps” can return installed apps.** Completed on this branch: running/open-app phrases route to the live top-level window inventory (`list_windows`), while “list installed apps” remains on `discover_applications`. Regression tests cover both paths and assert the opposite service is not called. CI #404 passed on commit `6cf51700927339e36d8aa90b34401e984e8ef9b7`; real Windows window-inventory acceptance remains part of target-device validation.
- [~] **P48 — Buttons appear functional while backend actions are placeholders.** Fix: inventory every button/toggle/menu item; connect it to a real service with state readback or clearly disable/label it. No silent no-op controls.
- [ ] **P49 — Game discovery only reads manually saved config entries.** Fix: implement bounded scanners for supported Steam/Epic/EA/Xbox sources or clearly scope the feature; reject installers/uninstallers and ambiguous entries.
- [~] **P50 — Each interface has different conversation history limits.** Fix: one context builder with token/character budget, chronology, summary digest validation, recent verbatim messages, truncation markers and explicit Ollama `num_ctx` configuration.
- [ ] **P51 — Personalization/settings keys differ across paths.** Fix: define one typed settings schema and migration from old keys; all screens and the shared core read the same source.
- [~] **P52 — Emergency Stop can silently suppress chat.** Fix: show a visible paused message, preserve typed input, explain how to resume, and prevent queued actions from executing.
- [x] **P53 — Voice requests can disappear while another inference is active.** Typed Voice input remains in its field when busy; recognized speech is now preserved in that field when inference is active or actions are paused, with an explicit status message asking the user to review and resend it. No silent transcript loss; automatic queuing remains intentionally disabled.
- [~] **P54 — Voice and chat have separate histories.** Fix: use one conversation history and one shared action/session state across typed chat, voice and commands, with source metadata.

### I. Documentation, packaging and tests

- [~] **P55 — README promises capabilities the default UI may not expose.** README now matches the active development version and latest validation evidence; complete capability-registry parity and end-user claims still require the P58 audit.
- [x] **P56 — Version numbers disagree.** `VERSION.txt` is now the canonical version source for `vice.__version__` and release packaging; `pyproject.toml` is checked against its normalized development version, and tests assert runtime, project metadata and README version consistency.
- [~] **P57 — Documentation is fragmented/stale.** Active Current State, Tasks, Changelog, Master Roadmap, Master and checklist now include the latest branch/CI evidence; historical snapshots remain and still need archival/clear historical labeling.
- [ ] **P58 — Tests do not exercise complete sentences through the approved UI's real routing path.** Fix: add golden intent tests, service integration tests, offscreen UI tests and Windows acceptance tests; a green suite of helper-only/static tests is not sufficient.

---

## 2. Additional generalized findings from the live branch audit

These are additional findings beyond the PDF. They are based on the current branch source inspection and must be confirmed with focused tests before implementation is finalized.

### Shared brain, chat and conversation

- [x] **G01 — Default chat bypasses the shared task/action core.** The supplied chat send path calls `WindowsActionBroker.process_request`; explicit local intents, reminders, app launches, task plans and normal chat share the same backend router. Regression tests cover the routing contract.
- [x] **G02 — Default voice broker is not the constrained task planner.** The supplied voice send path calls the same `WindowsActionBroker.process_request` used by Chat, with the existing TaskPlanner, PolicyBroker and approved executor. The older `execute_voice_intent` method remains for compatibility but is not the supplied UI's default route.
- [ ] **G03 — Legacy capability features are not automatically present in the supplied UI.** Evidence: old `main.py` has local-intent routing, planner, context builder, adaptive model selection, memory context and reminder polling; the supplied UI's chat path does not call these. Fix: parity-map every legacy service to the final UI and shared core.
- [x] **G04 — Default chat does not use the existing conversation-context builder.** `OllamaManager.respond` uses `build_conversation_context` with the active SQLite conversation ID and bounded history for both Chat and Voice; configured context sizing is passed to Ollama.
- [x] **G05 — Adaptive Quick/Auto/Think model routing is not connected to the default UI chat path.** The shared `OllamaManager.respond` path calls the existing model router and `should_use_think`; Chat and Voice carry the same response-mode state, and spoken mode changes update the UI selector.
- [x] **G06 — Default chat uses non-streaming chat while the UI inventory promises streaming.** `OllamaManager.respond` uses `OllamaClient.chat_stream` when an `on_chunk` callback is supplied, passes the active cancellation event, and the UI displays partial Chat/Voice output with Stop controls. Streaming/cancellation contract tests pass.
- [x] **G07 — Voice turn history can be duplicated.** Evidence: `execute_voice_intent` appends user/assistant messages to `voice_history`, and `_on_voice_done` appends the same pair again. Fix: assign history ownership to one layer and add exact turn-count tests.
- [x] **G08 — Chat and voice have separate active-context stores.** The supplied UI has no separate `voice_history` store; both sources use the active SQLite conversation ID and the shared context builder. New-chat/reset behavior remains tied to the selected conversation.
- [~] **G09 — Runtime capability facts are injected into supplied Chat and Voice requests.** `vice/runtime_context.py` builds a timezone-aware, non-secret snapshot of OS, model, broker state, worker status, reminders, notifications, worker readiness and privacy boundaries; the main UI snapshots it before dispatch and the shared backend appends it to the system prompt. CI run #397 passed. Remaining: audit planner/subrequest paths, validate stale/failed worker status semantics, and perform Windows runtime acceptance; facts are context only and never grant permission.
- [ ] **G10 — Prompt/config migration needs a versioned schema.** Evidence: prompt version mismatch is documented and `config.py` must be checked for migration. Fix: version and migrate system prompt, response style, custom instructions, voice language and model settings without losing user customizations.

### Threading, task lifecycle and Emergency Stop

- [x] **G11 — Reminder callback can update Qt widgets from the inference worker thread.** Evidence: `execute_voice_intent` runs inside `InferenceWorker` and calls `self._add_reminder_text`, which writes reminder widgets. Fix: workers return typed results; update all widgets only on the GUI thread through queued signals/slots.
- [~] **G12 — Microphone capture ownership is now serialized in the supplied v10 UI.** A process-wide `MicrophoneCaptureCoordinator` gives `listen_once` and the wake-word listener an exclusive, cancellable microphone lease; the UI hands off between wake-word, Voice and Chat dictation by stopping the other worker and waiting for release. Unit and UI-contract tests pass. Remaining: real HP Victus tests for headset removal, Windows default-endpoint switching, simultaneous user input and recovery after device reconnect.
- [~] **G13 — Emergency Stop is not yet a fully unified global cancellation boundary.** A generation-based `EmergencyStopCoordinator` is now injected into the v10 foreground broker and Browser and Document workers. It shares a cancellation event, invalidates pre-stop approvals across brokers, rejects stale queued work after Resume and suppresses stale worker results. Cross-broker approval, stale-generation, active-executor and browser cancellation tests pass in CI. Remaining: a single shared pending-approval store, audit of any services created outside the supplied UI, and target-Windows acceptance.
- [~] **G14 — Browser and Document work share the in-process Emergency Stop contract.** Active document analysis and browser automation observe the shared cancellation event; queued operations are generation-bound and stale results are suppressed. Separate service-specific approval stores and real Windows acceptance remain.
- [x] **G15 — Busy-state handling silently drops requests.** Chat and typed Voice inputs are left intact when busy; ASR transcripts are copied into the Voice input field when VICE is busy or paused, with an explicit retry message. Requests are visibly rejected/preserved rather than silently discarded; no unbounded queue is introduced.
- [~] **G16 — Active inference is not explicitly cancelled/joined during window shutdown.** `closeEvent` now calls `_stop_generation()` to set the active cancellation event and close the Ollama stream, invalidates the request generation, shuts down the broker and waits up to 10 seconds for `active_inference`. If the worker does not exit, the close event is ignored so Qt cannot destroy a running QThread. Windows hang/timeout acceptance remains open.
- [N/A] **G17 — Retired class-automation worker shutdown.** `retired worker stop()` now cancels an in-flight BrowserAutomation operation through its thread-safe cancellation hook, then queues shutdown. `closeEvent` waits up to 10 seconds and refuses to destroy the window while the worker is still running. Real Windows/browser teardown acceptance remains open.
- [~] **G18 — Worker lifecycle and GUI-thread callback safety are improved in the supplied v10 UI.** Inference workers are all registered, their completion/error callbacks are dispatched through bound GUI-thread Qt slots, speech errors and wake-word completion use bound slots rather than UI-mutating signal lambdas, and Emergency Stop/window close stop and join every tracked inference worker. System vitals, app inventory, model discovery/switching and diagnostics retain their QThread/bound-slot workers. Remaining: FunctionWorker callbacks are not cooperatively interruptible, a complete audit of every non-inference worker and callback is still required, and real runtime shutdown/timeout acceptance remains.

### Reminders, system status and UI behavior

- [~] **G19 — Supplied UI reminder page saves/lists/deletes but does not show a due-reminder polling/delivery loop.** The default UI now polls due one-time and recurring reminders with a foreground timer and sends Windows toast notifications. Restart, missed-delivery and sleep/resume reliability still need broader acceptance.
- [~] **G20 — Recurring reminder lifecycle is now exposed in the supplied Reminders page.** The page now creates recurring reminders from an explicit first due time and interval, lists them separately from one-time reminders, and supports edit, pause, resume and cancel through the existing SQLite-backed service. The foreground reminder poll already claims and delivers recurring due items. New UI contract coverage passed in Windows CI run #388 and is included in the release ZIP. Remaining: offscreen page interaction/visual acceptance, and restart/sleep-resume delivery acceptance.
- [~] **G21 — System vitals sampling ran from a UI timer path.** Sampling now runs in a 2-second SystemVitalsWorker and publishes snapshots through a Qt signal. Worst-case provider latency, snapshot-age telemetry and broader device acceptance remain.
- [~] **G22 — App inventory refresh ran synchronously from the UI callback.** Inventory now runs in FunctionWorker; UI results are signal-delivered and stale job results are ignored. Stage-level progress, cooperative cancellation and cache-age telemetry remain.
- [~] **G23 — Model discovery was synchronous.** Discovery and switching now run in FunctionWorker; discovery uses a separate OllamaManager with a bounded 5-second request, model operations are serialized, and requests are preserved during switching. Cache-age and reconnect telemetry remain.
- [~] **G24 — Diagnostics executed synchronously in the UI callback.** Diagnostics now run in FunctionWorker and return through Qt signals; the obsolete synchronous handler is removed and guarded by a regression test. Per-stage progress and cooperative cancellation remain.
- [ ] **G25 — Settings and utility surface is not yet proven feature-complete.** Audit every config key, setting and old command; assign each to Voice, Chats, Applications, Skills, Reminders, Profile, Personalization, Settings or Tools. No capability may disappear merely because it lacks a visible control.
- [ ] **G26 — Game discovery currently returns saved config entries only.** Evidence: `WindowsActionBroker.discover_games`. Fix: connect supported game inventory scanners or label the current manual-only behavior clearly.
- [~] **G27 — Several visible controls/workspaces remain incomplete.** Browser history/persistence/profile clearing and Windows media controls are connected; Connectors remain deferred, and Codebase Diagnostics, Clipboard Intelligence and remaining Tools parity are still incomplete.
- [ ] **G28 — Main window is a large monolithic module.** Fix: split by service/controller/view modules only where it reduces coupling; keep the approved UI visually unchanged and add module contracts.
- [ ] **G29 — First-run UI construction and full offscreen instantiation are not proven by import-only smoke tests.** Fix: instantiate `ViceMainWindow` with fake local services and test every page, signal connection, teardown and no-network startup.
- [ ] **G30 — UI acceptance across display scaling/resolution/accessibility remains incomplete.** Test 100/125/150/200% DPI, short/tall windows, dual monitors, keyboard navigation, focus, screen readers, scrolling, high contrast and theme changes.

### App control, security and external workflows

- [ ] **G31 — Window close/minimize/maximize operations are not routed through the approved main UI's shared core.** Reuse existing `vice.system_controls` where possible; add polite close with verified postconditions; no force-kill.
- [ ] **G32 — Application launch verification must distinguish process start from a usable window.** Test Start Menu shortcuts, Explorer/ShellExecute, packaged apps, Settings and short-lived launchers; report unverified when no window/process postcondition is observable.
- [~] **G33 — Global stop is shared, but approval stores remain per-service.** Browser, Document and foreground services retain their existing one-use PolicyBroker instances and audit records; they now share one cancellation generation so Emergency Stop invalidates outstanding approvals across those instances. Remaining: decide whether a central pending-approval store is warranted and add full cross-worker expiry, replay, target-change, rejection and restart tests.
- [ ] **G34 — Prompt injection remains a residual risk in documents, webpages, saved memories and model-generated plans.** Add adversarial end-to-end tests; content must remain untrusted and cannot grant permission or override user intent.
- [~] **G35 — Data retention/deletion must be traced end-to-end.** Browser session retention is opt-in and clearing the isolated profile requires separate approval; SQLite, summaries, logs, audit records, exports, backups, caches and ASR temporary files still need a complete deletion inventory/report.
- [ ] **G36 — Database encryption is optional and currently OFF by default.** Do not claim local data is encrypted merely because DPAPI key storage exists. Verify database, backups, exports, logs and ACLs separately; keep encryption migration supervised and backed up.
- [ ] **G37 — Browser DNS-pinning/SSRF mitigations need target Windows and independent review.** Test redirects, DNS changes, IPv4/IPv6, private/reserved addresses, proxy parsing, downloads and browser persistence.
- [N/A] **G38 — Retired class automation acceptance.** Not applicable after the user's decision to remove the feature.
- [N/A] **G39 — Retired class automation privacy tests.** Not applicable after the user's decision to remove the feature.
- [N/A] **G40 — Retired class automation WakeToRun acceptance.** Not applicable after the user's decision to remove the feature.
- [ ] **G41 — Background workflow scheduler only queues approval requests; it does not autonomously execute saved actions.** Verify this is accurately explained in UI/docs; test overlap/idempotency, timezone/DST, sleep/resume, crash recovery and pending approval persistence.
- [ ] **G42 — Android companion is out of implementation scope for this work.** Record physical-device acceptance as deferred; do not create/build/modify the APK without explicit new approval.
- [ ] **G43 — Connectors are deferred.** Keep a future design note for least-privilege OAuth, encrypted token vault, revoke/disconnect, audit and explicit write/send approvals; do not implement now.
- [~] **G44 — Version, README, current-state, roadmap, manifest and package docs must agree.** VERSION.txt, runtime version, pyproject metadata and README use the normalized 0.85.0-dev version and consistency tests pass; active state/roadmap are updated, but historical docs still need archival/labeling.

---

## 3. Generalized solution architecture — implementation design gate

Do not patch each phrase independently. First design and test the shared architecture below.

- [ ] **One message orchestration entry point.** Example contract: `handle_message(text, source, conversation_id, session_state)`. Sources include chat, voice, command box and UI action requests. It returns a typed result: answer, action proposal, clarification question, queued/busy response, cancellation result or ordinary-chat request.
- [ ] **Deterministic processing order.** (1) global Emergency Stop/pending approval/cancel controls; (2) safe normalization; (3) clause splitting and language detection; (4) pronoun/referent resolution; (5) deterministic local intents and aliases; (6) constrained planner only for unresolved action-like requests; (7) ordinary chat fallback.
- [ ] **Typed intent/plan schema.** Every operation has a canonical name, validated arguments, target provenance, risk level, reversibility, required permissions and postcondition verifier. Unknown fields/operations fail closed. Use model structured output only as a parser aid, never as authority to execute.
- [ ] **Single operation registry.** Each operation declares handler, validation, permission rule, approval wording, cancellation support, audit event, timeout and verification. Generate help/capability answers from this registry.
- [ ] **Single policy/approval service.** Share the Emergency Stop state and pending-action invalidation across all action workers. Keep one-use, expiring, fingerprint-bound proposals. No separate worker-local broker may bypass the global stop boundary.
- [ ] **Session and conversation state.** One chat history across text/voice, bounded context, pending question/plan, last app/window/file/search result, and source metadata. Resolve “it/that/again/wo” only when a fresh unambiguous referent exists.
- [ ] **Risk-based approvals.** Directly named low-risk actions may follow the approved policy. File mutations, typing, clicks, external writes/sends, ambiguous targets and inferred destinations require explicit approval. Approval is scoped to exact target and exact operation.
- [ ] **Postcondition-based results.** Use states such as PROPOSED, AWAITING_APPROVAL, APPROVED, RUNNING, SUCCEEDED, PARTIAL, FAILED, CANCELLED, BLOCKED and UNVERIFIED. Never infer success from a subprocess call or model response.
- [ ] **Task lifecycle manager.** Track task IDs, resource locks, cancellation tokens, queue limits, timeouts, progress, recovery and shutdown. A busy request is queued once or visibly rejected; never silently discarded.
- [ ] **Thin approved UI.** UI pages render state and send requests to services; no page implements its own command grammar, approval rules or execution semantics.
- [ ] **Thread-safe UI boundary.** Blocking IO/model/device/browser work happens outside the GUI thread. Worker results return through queued signals/slots; only the GUI thread mutates widgets.
- [ ] **Shared service contracts.** Chat, voice, Applications, Reminders, Skills and Tools use the same task/policy/status contracts while retaining service-specific adapters.
- [ ] **Feature inventory before moving controls.** Map every existing capability to a visible approved location. Preserve the user's already-approved placements; ask before moving or omitting any other feature.
- [ ] **Architecture review gate.** Document interfaces, state transitions, failure semantics, migration plan and tests before refactoring. Avoid large one-shot rewrites.

---

## 4. Test and verification framework

- [ ] **Golden sentence suite.** Run every phrase in the PDF and this checklist through the same core with fake model, clock, app inventory, window list, file tree, audio devices and policy broker.
- [ ] **English/Hinglish matrix.** Include filler prefixes/suffixes, spelling errors, punctuation, app-before-verb, verb-before-app, code-switching, negation, quoted text, ambiguous referents and multi-clause requests.
- [ ] **Intent boundary tests.** Verify jokes/poems/math/explanations never become desktop actions; “how do I open X?” never executes; “don't open X” never executes; a true command in one clause is not cancelled by unrelated wording in another.
- [ ] **Approval provenance tests.** Direct named target, alias, typo, model-inferred target, ambiguous target, multi-step plan, expired proposal, altered fingerprint, replay, rejection and Emergency Stop.
- [ ] **Action adapter tests.** Fake Windows windows/processes, apps, files, registry, network, monitors, speakers, browser, scheduler and notifications. Include absent, duplicate, stale, inaccessible and changing targets.
- [ ] **Postcondition tests.** For every operation, simulate success, partial success, timeout, stale target, access denied, user cancellation and no state change. Result wording must match actual state.
- [ ] **Conversation tests.** Shared voice/chat history, duplicate-turn prevention, follow-up resolution, long context, summaries, summary invalidation, explicit `num_ctx`, Quick/Auto/Think selection and model-unavailable fallback.
- [ ] **Thread/lifecycle tests.** GUI-thread-only widget updates, concurrent dictation prevention, cancellation, worker shutdown, app close during inference, app close during browser/document work, restart and stale worker cleanup.
- [ ] **Emergency Stop matrix.** Activate while chat, voice, browser, document, file action, workflow is active; ensure no new mutation starts, queued approvals are invalidated and cleanup completes.
- [ ] **Reminder tests.** Create/list/edit/cancel/recurring/pause/resume/due notification; timezone offsets, DST ambiguous/nonexistent times, restart, sleep/resume and notification disabled.
- [ ] **UI runtime tests.** Construct the actual `ViceMainWindow` offscreen with fake dependencies; navigate every page, trigger every control, validate status/error states, and close with active workers.
- [ ] **Contract tests are not enough.** Keep static source checks as a supplement, not the only evidence. Exercise actual core/service functions and the real UI event path.
- [ ] **Windows 11 acceptance on target laptop.** Type and speak every golden sentence; test Notepad, Chrome, Edge, Explorer, Settings, packaged apps, two Chrome windows, save dialogs, OneDrive Desktop, multiple monitors, scaling, headset connect/disconnect, wake-word and ASR.
- [ ] **Voice acceptance metrics.** Measure WER/CER for English/Hindi/Hinglish and code-switching, false wake accepts/misses, time-to-first-transcript, end-to-end latency, RAM/VRAM and coexistence with Ollama.
- [N/A] **Retired class-automation controlled acceptance.** Not applicable after the user's decision to remove the feature.
- [ ] **Security acceptance.** Threat model, permission review, local data inventory, backup/restore, browser SSRF/DNS tests, malicious documents/pages, dependency audit, ACL/DPAPI/SQLCipher tests and independent review.
- [ ] **Release acceptance.** Clean install, upgrade, repair, rollback, uninstall/reinstall, preserve user data, checksum, manifest, version consistency and recovery instructions.

---

## 5. Implementation order and release gates

### Gate 0 — Baseline and safety

- [x] Confirm final UI branch and baseline commit.
- [x] Confirm current CI run #116 succeeded.
- [ ] Re-run the latest full CI suite after the first code change; retain run URL and exact commit.
- [ ] Add a source-to-feature map before changing code.
- [ ] Record current test skips, expected hardware skips and untested Windows-only paths.

### Gate 1 — Shared core and global safety (highest priority)

- [ ] Design/approve shared orchestrator, operation registry, session state and typed results.
- [ ] Unify chat and voice routing.
- [ ] Unify approval/provenance and Emergency Stop across all services.
- [ ] Fix task queue, cancellation, busy states and shutdown.
- [ ] Add golden tests before migrating UI calls.

### Gate 2 — Core assistant behavior and action parity

- [ ] Natural language, aliases, typo handling, English/Hinglish and chat/action separation.
- [ ] App launch/close/window management and follow-ups.
- [ ] File operations, screenshots/OCR, local reports and safe system controls.
- [ ] Reminder/timer/alarms and notifications.
- [ ] Memory, help, capability facts and prompt/settings migration.
- [ ] Model routing, streaming and conversation context.

### Gate 3 — Voice reliability

- [ ] One microphone owner and robust Core Audio endpoint switching.
- [ ] Wake word, VAD, ASR provider routing, multilingual accuracy and TTS.
- [ ] Continuous listening/turn-taking, cancellation and barge-in.
- [ ] Target-device performance and long-session acceptance.

### Gate 4 — Every UI page and control

- [ ] Full feature placement audit.
- [ ] Wire/hide all placeholders.
- [ ] Worker-thread and non-blocking behavior.
- [ ] Runtime construction, navigation, accessibility, resize/DPI and shutdown tests.
- [ ] Verify final UI visually on target Windows; do not redesign the approved UI.

### Gate 5 — Browser, documents, workflows and security

- [N/A] Retired class-automation scheduled attendance acceptance and privacy tests are out of scope.
- [ ] Browser/document end-to-end and prompt-injection acceptance.
- [ ] Workflow overlap/idempotency, sleep/resume and recovery tests.
- [ ] Security review, retention/deletion and backup/restore verification.

### Gate 6 — Documentation and release readiness

- [ ] Reconcile README, current-state, roadmap, version, manifest, installer and package.
- [ ] Archive stale historical docs without deleting useful evidence.
- [ ] Clean install/upgrade/repair/rollback/uninstall acceptance.
- [ ] Independent security review findings resolved or explicitly accepted.
- [ ] Final full regression and target-device acceptance signed off.

---

## 6. Required target-Windows acceptance references

The existing repository documents remain active test references and must be reconciled into this checklist rather than discarded:

- `docs/PHASE1_TEST_READINESS.md` — source/CI vs target-device boundary and remaining Phase 1 acceptance.
- `docs/PHASE2_3_ACCEPTANCE.md` — Quick/Auto/Think, context, ASR engines, model installation, multilingual voice, endpoint switching, TTS and physical microphone tests.
- The former class-automation acceptance document was removed with the retired feature; it is not an active release requirement.
- `docs/SECURITY_AUDIT.md` — local data, companion service, prompt injection, browser SSRF/DNS pinning, screenshots, exports, dependency supply chain and independent security review.
- `docs/VICE_MASTER_ROADMAP.md` — wider product roadmap. Reconcile its branch/commit/CI metadata before treating its statuses as current.

Important known acceptance boundaries from those docs:
- Qwen3-ASR, Parakeet and Faster-Whisper require real language/latency/RAM/VRAM benchmarking; Windows Auto must not silently use an unvalidated provider.
- Voice endpoint changes require physical headset/laptop-mic switching tests.
- VoiceLifecycle/continuous streaming/barge-in are not complete merely because wake word and push-to-talk exist.
- Workflow background worker queues due approvals; it does not execute actions autonomously.
- WakeToRun can wake a supported sleeping device; it does not turn on a fully shut-down laptop. Firmware/power settings and Windows session state matter.
- Retired class automation is not part of active scope; historical acceptance evidence is archived only.
- SQLCipher database encryption is OFF by default. DPAPI-protected key storage does not mean the live database, exports, logs and backups are all encrypted.

---

## 7. External technical research and design references

Use these as design evidence, not as a substitute for testing the actual implementation.

1. **Qt for Python — QThread and thread affinity:** use worker objects/signals and respect QObject thread affinity; do not update widgets from worker threads.  
   https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html  
   https://doc.qt.io/qtforpython-6.10/overviews/qtdoc-threads-qobject.html

2. **Ollama — structured outputs:** JSON Schema-constrained outputs can improve consistency for intent extraction/planning. The application must still validate every field, target and allowed operation before policy approval.  
   https://ollama.com/blog/structured-outputs

3. **Windows — polite window close:** WM_CLOSE is a close request that lets the target application process the request and potentially ask the user to save changes. It is not equivalent to force-killing a process.  
   https://learn.microsoft.com/en-us/windows/win32/winmsg/wm-close  
   https://learn.microsoft.com/en-us/windows/desktop/api/winuser/nf-winuser-sendmessage

4. **Windows — UI Automation:** use supported control patterns and accessible element identity where title-only or coordinate-only automation is brittle; verify target identity and state before acting.  
   https://learn.microsoft.com/en-us/windows/desktop/WinAuto/uiauto-uiautomationoverview  
   https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-controlpatternsoverview

5. **Windows Core Audio:** default endpoint changes are asynchronous notifications. A robust capture pipeline must handle `IMMNotificationClient::OnDefaultDeviceChanged`, device state changes and stream reconnection rather than trusting a numeric device index.  
   https://learn.microsoft.com/en-us/windows/win32/api/mmdeviceapi/nf-mmdeviceapi-immnotificationclient-ondefaultdevicechanged  
   https://learn.microsoft.com/en-us/windows/win32/coreaudio/stream-routing-implementation-considerations

6. **Windows Task Scheduler:** WakeToRun requests waking the device for a scheduled task, but real behavior depends on power state, firmware and device configuration.  
   https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-waketorun  
   https://learn.microsoft.com/en-us/windows/win32/taskschd/about-the-task-scheduler

---

## 8. After error fixing — broader product improvements (mandatory continuation)

> **IMPORTANT: Completing P1–P58 and every additional error item is not the end of VICE AI. Error fixing is only the reliability prerequisite. Once the error register is closed, work must continue through this section. Do not stop development or call VICE complete merely because the bug checklist is green.**

### Conversational intelligence and personalization

- [ ] Deliver natural multi-turn conversation across chat and voice, with accurate reference resolution and long-session continuity.
- [ ] Improve local-model answer quality, latency, context-window use, summary quality and truthful uncertainty.
- [ ] Validate Quick/Auto/Think model selection and VRAM arbitration on the actual HP Victus RTX 4050.
- [ ] Expand user-controlled memory review, correction, provenance, expiry and deletion; preserve opt-in and privacy lifecycle.
- [ ] Add robust multi-language/code-switching behavior across both speech recognition and spoken responses.

### Voice-first experience

- [ ] Complete continuous turn-taking, barge-in, interruption, partial transcripts, queueing and recovery.
- [ ] Complete global DICTATE hotkey, focused-app context, optional style-aware cleanup and explicit insertion workflow if approved.
- [ ] Optimize wake-word false accept/miss rates, ASR WER/CER, TTS quality and long-duration stability.
- [ ] Add voice pipeline diagnostics that reflect actual capture/ASR/LLM/TTS state.

### Computer use and productivity

- [ ] Make supported computer-control tasks reliable end-to-end with transparent plan previews, approvals, progress and verified outcomes.
- [ ] Improve safe multi-step workflows, recovery, idempotency, pause/resume and user review.
- [ ] Complete app inventory breadth and launch/window tracking for supported installed applications.
- [ ] Expand file/document productivity with previews, safe no-overwrite defaults, provenance and undo where genuinely reversible.
- [ ] Add source-grounded research/citations and a local knowledge base/RAG only with provenance, refresh and deletion lifecycle.

### Product polish, performance and release

- [ ] Optimize startup, app discovery, UI responsiveness, model warmup, RAM/VRAM and idle CPU/battery use.
- [ ] Complete background/tray lifecycle, visible listening/background status, pause/stop and crash recovery if retained in product scope.
- [ ] Complete polished installer, first-run setup, optional component selection, upgrade/repair/rollback/uninstall and signed release packaging when infrastructure is available.
- [ ] Complete independent security review, data-retention/deletion review and recovery drills.
- [ ] Produce a final end-to-end release report with all evidence and known limitations.

### Deferred items — do not start without renewed approval

- [ ] **Android APK/Android companion implementation:** user will handle this separately; preserve integration compatibility only.
- [ ] **Gmail/Calendar/Drive/GitHub/Notion connectors:** deferred; do not build now. Future implementation must use least-privilege OAuth, encrypted token storage, revocation, audit logs and explicit approval for write/send actions.
- [ ] **Electron conversion:** not part of the immediate reliability checklist unless the user explicitly reopens that product decision. Preserve the approved v10 UI in the current desktop stack.

---

## 9. Definition of done

A problem is complete only when all applicable evidence exists:

- [ ] Root cause identified and documented.
- [ ] Fix is in the approved branch and preserves existing functionality.
- [ ] Focused regression test fails before the fix and passes after it (or equivalent proof).
- [ ] Full relevant test suite and package/installer checks pass.
- [ ] Same behavior verified through the approved main UI's actual chat/voice/command entry paths.
- [ ] Windows 11 hardware/UI acceptance passed where the operation depends on Windows, audio devices, browser, apps, scheduler or system APIs.
- [ ] Security/approval/postcondition behavior is tested for actions.
- [ ] Docs, capability registry and UI state match the real implementation.
- [ ] Checklist status, commit SHA, CI run and device evidence are recorded.

**Project completion rule:** VICE is not “finished” when errors are fixed. It is ready only after the reliability gates, broader improvements, required feature acceptance, security review, installation/recovery tests and final release evidence are all complete.


### Historical retired-feature follow-up

- [N/A] **G45 — Retired class-automation session verification.** Not applicable after the user's decision to remove the feature.


### Latest implementation and validation — 15 December 2026

- **Validated source commit:** `a17d45c00d4b62c137d1276d5f4c19747a4f93dc`.
- **CI:** VICE v10 UI validation run [#251](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49418505163) — completed successfully. Python 3.12 compile/import checks, 340 targeted contracts, 1,088 full repository regression tests, source ZIP packaging and upload all passed.
- **Artifact:** `VICE-AI-v10-UI`, 949,955 bytes, SHA-256 `07ae354c76d6e54d55cd4c92c1494ac3fd6d4162f52fc262eb26672332540956`, artifact ID `16822316322`, expires 28 December 2026.
- **Browser workspace:** approval-gated Back/Forward/Reload; opt-in persistent isolated profile; separate approval to clear stored cookies/site data; status retains persistence after closing; worker operation allowlist and proposal-expiry cleanup. Service and UI contracts pass.
- **Document workspace:** bounded multi-segment analysis and hierarchical reduction; existing Ollama streaming path with cancellation; explicit warnings when extraction limits are reached; warnings carried into analysis/exports; Emergency Stop clears loaded document content and pending approvals. Service/UI contracts pass.
- **Reliability:** restored the shared `requires_confirmation` helper required by compatibility launchers; CI path filters now include the shared permission policy and workflow file; visible stale Skills approvals clear on Emergency Stop.
- **Still partial/open:** G13/G14/G33 remain partial because workers still own separate PolicyBroker instances rather than one shared global cancellation boundary. G21–G24 (vitals, app inventory, model discovery and diagnostics on the UI thread), G18 thread audit, G29 full offscreen instantiation, G30 target display/accessibility, G34 adversarial prompt-injection acceptance, G35 end-to-end data retention, G37 SSRF/DNS review, G38–G41 retired class-automation acceptance (N/A), and G44 version/document reconciliation remain open.
- **Explicit deferrals:** G42 Android APK remains out of scope. G43 Connectors remain deferred by user instruction; do not implement until explicitly re-authorized.
- **Device boundary:** CI does not certify actual Playwright sessions, Windows media playback, microphone/headset behavior, Ollama latency/VRAM or sleep/wake behavior on the target laptop.


### Latest implementation and validation — 15 December 2026 (CI run #277)

- **Validated source commit:** `40909bf717d464a497b3aab7d02a7dbf1b032f78`.
- **CI:** [VICE v10 UI validation #277](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49421605047) passed: Python 3.12 compile/import checks, 341 targeted tests, 1,092 full repository tests, source ZIP packaging and upload.
- **Artifact:** `VICE-AI-v10-UI`, 959,003 bytes, SHA-256 `a00316909dfaf1489eed6711b83e09f46348287f89a7d23ece7e7954396c4487`, artifact ID `16824732371`, expires 28 December 2026.
- **UI responsiveness:** SystemVitalsWorker, app inventory, model discovery/switching and diagnostics now execute off the GUI thread. Qt signals carry results to bound UI slots; stale results are rejected; model operations are serialized; shutdown joins workers. G21–G24 remain [~] until progress/cancel/cache-age/latency telemetry and target-device acceptance are complete.
- **Browser/doc/voice/media:** browser history, opt-in profile persistence and explicit profile deletion; bounded multi-segment document analysis and extraction warnings; shared voice preference routing and allowlisted PolicyBroker-controlled Windows media keys are present and covered by CI.
- **Remaining boundaries:** no CI claim for actual Windows GUI responsiveness, live browser login, media-player playback, local Ollama/TTS latency, retired class automation (N/A). G13/G14/G33 remain partial due separate PolicyBroker instances and no shared global cancellation event. Connectors (G43) and Android (G42) remain explicitly deferred.


### Latest CI confirmation — 15 December 2026

- Branch HEAD `fc8da950f0d92e3ae80dd6701ff6f12101d5ff19`; [CI #280](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49422644636) passed: 341 targeted tests, 1,092 full regression tests, Windows Python 3.12 compile/import and package upload.
- Artifact `VICE-AI-v10-UI`, 963,067 bytes, SHA-256 `f5ca333fb50a01a0817ba0e997a546837550a369fe2e769dbbaf5d03bffb632a`, ID `16824733709`, expires 28 December 2026.
- G21–G24 implementation remains partial: background workers exist, but cooperative cancellation/progress, cache-age/latency telemetry and target-device acceptance remain.
- G12 is now partial: exclusive microphone ownership and v10 UI handoff are implemented and CI-tested; physical headset/default-endpoint recovery remains. G13/G14/G33 remain partial: the shared in-process cancellation generation now spans foreground, Browser and Document workers, but pending approval stores remain per service.
- G18 full callback/thread audit, G29 full offscreen instantiation, G30 display/accessibility, G34 adversarial prompt-injection, G35 end-to-end data retention, G37 SSRF/DNS, G38–G41 real retired-feature WakeToRun acceptance and G44 release/document reconciliation remain open.
- CI does not validate live Playwright sessions, retired class automation (N/A), real loopback/ASR, local Ollama/TTS latency or Windows media playback.


### Shared Emergency Stop implementation and CI validation — 15 December 2026

- **Validated source commit:** `1b657c84be796c20d1dacfaf6524e7b3f17136ea`.
- **CI:** VICE v10 UI validation [run #352](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49430465421) — success. Python 3.12 compile/import, 349 targeted tests, 1,100 full repository regression tests (9 skipped), source ZIP packaging and artifact upload all passed.
- **Artifact:** `VICE-AI-v10-UI`, 967,751 bytes, SHA-256 `4bbf08b716d1f8b7474b2110f63e4f68f9dc9398260e2a74719114717f406d37`, artifact ID `16828406938`, expires 29 December 2026.
- **Implementation:** added `vice/cancellation.py` with a thread-safe, generation-based `EmergencyStopCoordinator`; the v10 foreground broker and Browser and Document workers receive the same instance. Pending approvals from earlier generations are invalidated, queued tasks carry their enqueue generation, active browser/document operations receive the shared event, and foreground approved side effects check cancellation before execution.
- **Regression coverage:** new `tests/test_emergency_stop_coordinator.py` and `tests/test_shared_policy_stop.py`; browser worker and UI contract tests updated; release manifest and Windows CI compile/targeted-test commands include the new module and tests.
- **Still partial:** G13/G14/G33 remain [~] because service-local pending approval stores remain separate and target-Windows acceptance has not been performed. This CI result is automated evidence only.
- **Scope:** approved v10 UI retained; `main` untouched; Android remains excluded; Connectors remain deferred. No connector implementation is present in the working branch.


### Exclusive microphone ownership and CI validation — 15 December 2026

- **Validated source commit:** `1a99adc1696486ca5059d36b93fb47b56e24d6f1`.
- **CI:** VICE v10 UI validation [run #360](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49431454081) — success. Python compile/import, 353 targeted tests, 1,104 full repository regression tests (9 skipped), source ZIP packaging and artifact upload all passed.
- **Artifact:** `VICE-AI-v10-UI`, 971,453 bytes, SHA-256 `660ba3a0dc34e0d0756c8136433405a5b08868a3639b33f8e09e3c15fe2c03ee`, artifact ID `16828363581`, expires 29 December 2026.
- **Implementation:** added `vice/microphone_capture.py`, an exclusive, cancellable process-wide microphone lease. Both `voice.listen_once()` and `WakeWordListener` acquire/release the same lease; capture ownership is released in `finally` paths. The v10 UI now performs a deterministic handoff between wake-word, Voice push-to-talk and Chat dictation, stopping the other worker and waiting for it to exit before starting the new capture.
- **Regression coverage:** `tests/test_microphone_capture.py` verifies exclusive ownership, cancellable waits and owner-only release; `tests/test_microphone_handoff_contract.py` verifies all three UI entry points use the shared handoff and that Emergency Stop/shutdown cancel pending handoffs. Release manifest and Windows CI include the new module and tests.
- **Still partial:** G12 remains [~] until headset removal, default-endpoint changes and recovery are exercised on the actual HP Victus. CI does not have the user's physical microphone/headset environment.


### Worker thread-affinity and inference lifecycle — 15 December 2026

- **Validated source commit:** `7b7c5a31f7d7c04326f7193ad58e0593692a3265`.
- **CI:** VICE v10 UI validation [run #373](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49433045944) — success. Compile/import, 355 targeted tests, 1,106 full repository regression tests (9 skipped), source ZIP packaging and artifact upload all passed.
- **Artifact:** `VICE-AI-v10-UI`, 973,419 bytes, SHA-256 `893697ec5e12b6da8d1db3c05439e1708323cf8d597d96c7e50c69f621868b89`, artifact ID `16829319801`, expires 29 December 2026.
- **Implementation:** InferenceWorker now supports cancellation events and emits result/error dispatch signals routed through bound GUI-thread Qt slots. All inference workers are tracked in a registry; Emergency Stop signals all of them, and window shutdown stops/joins every tracked worker rather than relying on a single `active_inference` pointer. Worker completion clears the active pointer and schedules safe deletion. Speech-capture error and wake-word finished signals now use bound slots.
- **Still partial:** G18 remains [~] because FunctionWorker callbacks cannot yet be interrupted cooperatively and the remaining worker classes still need a complete lifecycle/callback audit plus real Windows shutdown acceptance.


### Recurrence UI implementation — validation pending

- Recurring reminder UI, backend adapters, release manifest, package assertions and Windows workflow test selection are committed on `vice-v1-latest-ui-upload`.
- The most recent completed CI run before these reminder changes was [run #379](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49433708618), which passed compile/import, targeted contracts, full regression, packaging and upload at source commit `9139aa6113ea6f9daacbebf80188ad909dda8259`. It does **not** include the recurring reminder UI commits.
- The recurring reminder changes require a fresh CI run on the current branch HEAD before G20 can be promoted beyond partial.


### Recurring reminder UI — Windows CI #388

- **Validated source commit:** `1861a0258f4131775eee40a9894a198390f5a9f3` (includes recurring reminder UI, backend adapters, package assertions and CI selection).
- **CI:** [Run #388](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49434458332) — success. 360 targeted tests passed; full regression: 1,111 tests passed, 9 skipped. Compile/import, package and upload steps passed.
- **Artifact:** `VICE-AI-v10-UI`, 977,020 bytes, SHA-256 `7f154b014fe64f58dd1e47431c48f501d7683acd469928fbdccbfba53e552113`, artifact ID `16831130172`, expires 29 December 2026.
- **Scope:** recurring create/list/edit/pause/resume/cancel controls use the existing SQLite-backed recurring reminder service; no database schema changes.
- **Still partial:** no real Windows toast delivery/restart/sleep-resume test or full offscreen UI interaction test has been run.


### Latest implementation and validation — 15 December 2026 (CI run #397)

- **Validated source commit:** `30132afcf11b72eb6a11e5e2c9ee6fe3bc00d1ee` on `vice-v1-latest-ui-upload`.
- **CI:** [VICE v10 UI validation #397](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49435582601) completed successfully. Python compile, supplied UI import smoke, targeted UI/backend contracts (**366 tests**), full repository regression (**1,117 tests; 9 skipped**), source ZIP packaging and upload all passed.
- **Artifact:** `VICE-AI-v10-UI`, 980,769 bytes, SHA-256 `30d6b258513a1da3d559e995c2dbacf8a621179f1a93c28150f0c2f0ae0d1409`, artifact ID `16831787004`.
- **G09 runtime context:** implemented in `vice/runtime_context.py` and wired into supplied Chat and Voice request dispatch. Explicit timezone-aware test clocks retain their supplied offset; live snapshots use the machine local timezone. Automated contracts pass. G09 remains partial until planner/subrequest propagation and target-Windows service-readiness acceptance are audited.
- **G20 recurring reminders:** implementation and UI/backend contracts were validated in CI #388/#389; offscreen UI interaction, Windows toast, restart and sleep/resume acceptance remain open.
- **Evidence boundary:** CI does not prove physical Windows GUI behavior, actual worker operation success, hardware-specific acceptance.


### Checklist update — 15 December 2026 (CI #404)

- [x] **P47 — Running versus installed application inventory.** `resolve_local_query` routes running/open applications to `list_windows`; installed-app enumeration remains `discover_applications`. Tests cover four running-app phrasings and assert installed inventory is not called, plus the reverse test for installed apps. CI [#404](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49466578616) passed all targeted and full regression steps, packaging and artifact upload. Commit: `6cf51700927339e36d8aa90b34401e984e8ef9b7`. Target Windows acceptance is still required before claiming hardware-level verification.


### Follow-up implementation and validation — 15 December 2026

- **Validated source commit:** `b6fdb2a04e08b79b6efb01489f5ca3ff1f26dbe0`.
- **CI:** VICE v10 UI validation run [#413](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49469766462) — completed successfully. Compile, import smoke, supplied UI/backend contracts, full repository regression, source ZIP packaging and artifact upload all passed.
- **Website routing:** curated HTTPS aliases route through the existing approval-gated `open_url` planner. Unknown site names are never guessed by the model; ordinary app names continue through app-launch routing.
- **Evidence boundary:** browser launch and approval interaction on the target Windows desktop remain unverified.


### Planner, window approval and task-plan confirmation — CI #426

- **Validated source commit:** `531f6e7d92f8336bf790829fa388d758409c8e37`.
- **CI:** [VICE v10 UI validation #426](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49477206039) passed compile/import, supplied UI/backend contracts, full repository regression, source ZIP packaging and artifact upload.
- **P15:** bounded planner retry, strict operation/schema validation, safe optional fields, reasoning-tag/fence cleanup, bounded untrusted conversation context and pending-action state.
- **P17:** window actions remain confirmation-required and target the exact visible window title.
- **P19:** one combined approval for eligible low-impact plans; per-step approvals remain for mutating, desktop-input, external and unknown operations.
- **Device boundary:** local Ollama behavior and real Windows window focus still require target-machine acceptance.


### Runtime prompt and capability routing — CI #440

- **Validated source commit:** `7bca83b8b90a1d4b6d288ed08ea92c5a5e2af601`.
- **CI:** [VICE v10 UI validation #440](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49479446991) passed Windows Python 3.12 compile/import, supplied UI/backend contracts, full repository regression, source ZIP packaging and artifact upload.
- **P14:** ordered local multi-app resolution; ambiguous or unknown app targets fail closed.
- **P20:** Chat, Voice and Applications share the same confirmation helper, PolicyBroker and Emergency Stop coordinator.
- **P21:** legacy chat entry points receive a conservative runtime snapshot; unknown device/worker state is explicitly marked unknown.
- **Target-device boundary:** real Windows multi-app launches and Applications-page approval interactions still need manual acceptance.

### Prompt reliability and capability questions — validated

- [x] **P22:** mandatory runtime-aware response policy is layered after saved prompts so stale prompt text cannot cause false capability refusals or unsupported success claims.
- [x] **P23:** expanded deterministic capability-question matching for common English paraphrases and Hinglish; shared request routing answers from runtime facts before Emergency Stop blocks action requests.
- [x] **P24:** additive prompt-schema version migration preserves the exact saved custom prompt, personalization and unknown extension keys; future schema versions are rejected without downgrade.
- **Validation evidence:** Windows Python 3.12 CI run [#452](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49481320209) passed on commit `1d9790dd072d7ea4e5bee91daf2dc2c84e9b64d7`. Compile, import smoke tests, supplied navigation/PySide6 contracts, full repository regression suite, source ZIP packaging and artifact upload all succeeded.



### P25–P27 implementation follow-up — 15 December 2026 (validated by CI #491)

- **Working branch:** `vice-v1-latest-ui-upload`; `main` was not modified.
- **P25:** added `vice/action_feedback.py` and `tests/test_action_feedback.py`; the supplied UI backend now uses shared reason-coded feedback for the main action-failure paths.
- **P26:** `execute_task_proposal` now rejects a missing/empty executor result rather than presenting it as a completed action. A verified empty search result remains a successful “no matches” response. Task-plan execution failures use the shared failure builder. Added `tests/test_verified_action_results.py`.
- **P27:** fixed the clock-intent declaration/regex regression and added a fixed-offset IST clock test.
- **Commits:** P27 source `be50a171`; P27 test `516e07a5`; shared feedback `5e745e28`; backend integration `e9cb3a6d`; verified-empty-result handling `f60d42fb`; feedback tests `71dc7816`; action-result tests `54e95106`.
- **Latest code commit:** `54e951066a329abb919552f563bc2dbfd45a879f`.
- **CI status:** superseded by successful full validation in CI [#491](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49488920823), commit `d3617ca15b4e8a1e218c2660875c64aa867ebd03`. See the validation record below.
- **Device boundary:** no target-Windows acceptance is claimed.



### P28–P30 implementation follow-up — 15 December 2026 (validated by CI #491)

- **P28:** added deterministic handling for live weather/forecast questions when no verified source is connected. The supplied UI backend returns an honest limitation before normal model chat, preventing a guessed forecast. Educational weather questions remain ordinary chat.
- **P29:** added bounded timer/alarm parsing in `vice/natural_reminders.py`; explicit timers and alarms route through the existing timezone-aware `parse_schedule` and SQLite reminder service. Alarms without an explicit day resolve to the next future local occurrence. Incomplete/ambiguous requests ask for clarification. Replies explain that VICE must be running with reminder delivery enabled.
- **P30:** strengthened volume and brightness postconditions. The requested value must match the device read-back within one percentage point; mismatch or unavailable read-back is not reported as success. Media-key responses explicitly state that playback state is not independently verifiable.
- **Regression coverage:** updated `tests/test_local_intents.py`, `tests/test_natural_reminders.py`, `tests/test_supplied_ui_conversation_routing.py` and `tests/test_system_control_postconditions.py`.
- **Key commits:** P28 routing `9340f05e`, P28 weather regex `c121364f`/`f902ecf4`/`fb2c3abf`; P29 parser `25a37fa2`, regex correction `7e612512`, backend routing `6eaad796`; P30 read-back `3095c353`; routing/system-control tests `f9a707ab`/`997ca1e3`.
- **Validation:** the earlier push workflow runs #479 and #483 were cancelled before jobs started. They are superseded by successful full validation in CI [#491](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49488920823). Real Windows device acceptance remains separate.
- **Scope:** no weather provider or new external network access was introduced; existing reminder storage/scheduler is reused; the approved VICE v10 UI and PolicyBroker approval boundary are preserved.


- **Latest P28–P30 source/test commits:** `b8f56765` (weather intent boundaries), `8f10567c` (volume/brightness bounds), `42da62e9` (range tests), `6fada09b` (package test requirements).
- **Release packaging:** `package_release.py` now requires `vice/action_feedback.py` and the new P25–P30 regression tests. `VICE_RELEASE_MANIFEST.json` has been refreshed with the changed source/test SHA-256 values and file count **370**; package creation still regenerates and verifies the embedded manifest from actual packaged bytes.


### P25–P30 validation re-trigger — 15 December 2026

- The previous push attempts (#479 and #483) were cancelled before jobs started; they provide no test evidence.
- Re-triggering the existing `VICE v10 UI validation` workflow by updating this tracked checklist on `vice-v1-latest-ui-upload`. The workflow's push path filter explicitly includes this checklist.
- Source HEAD before this trigger: `1b673bf39f9b0dd660f529c2b4017594e9a99a69`. The P25–P30 source and regression-test changes remain pending validation; do not mark them complete until a run on the resulting commit passes.
- `main` remains untouched; no merge, rebase or force-push performed.


### CI #486 failure analysis and correction — 15 December 2026

- **Run:** [#486](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49487117485), commit `feb77ed85abcf24f50790c2ca9d0b7cbe5ced6d3`.
- Dependency installation, Python compile and supplied workspace import smoke passed. The targeted suite ran 399 tests and failed 3 assertions; full regression and packaging were correctly skipped.
- **Failure 1–2:** `tests/test_runtime_context.py` checked for the literal characters `\\n` despite the contract and test name requiring actual newline separators. Corrected both assertions to check real line breaks and reject escaped newline text.
- **Failure 3:** `resolve_local_query` converted an already timezone-aware clock value through the runner's local timezone. It now preserves an aware supplied value and only applies `astimezone()` to a naive machine-local `datetime.now()` result.
- **Correction commits:** clock handling `3e741ec9`; runtime-context assertion correction `7dc95019`.
- **Validation:** corrections are committed; a fresh Windows workflow run is required before P25–P30 or the related clock/runtime items can be marked CI-verified. Target-device acceptance remains separate.
- `main` remains untouched; no merge, rebase or force-push performed.



### CI #489 full-regression failure analysis and correction — 15 December 2026

- **Run:** [#489](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49488143575), source commit `10828ed9c68810d925117fffd7c54a166ccf3567`.
- Dependency installation, Python compile, supplied workspace import smoke and the targeted navigation/PySide6 backend contract step all passed. The full repository suite ran **1,170 tests** and reported **1 error, 9 skipped**.
- **Root cause:** `execute_task_proposal` converted list/tuple executor results into a newline-joined string before checking whether the collection was empty. Therefore a valid empty `search_files` result became `""` and hit the generic unverified-empty-result guard. The existing test correctly expected an empty search result to mean “completed and found no matching items.”
- **Correction:** preserve the collection until its emptiness is checked. Only an empty list/tuple from the explicitly identified `search_files` operation is treated as a verified no-match result. `None`, whitespace-only strings and empty collections from other action types continue to fail closed. Added regression coverage proving empty non-search results are rejected.
- **Correction commits:** backend fix `8152e3c45fe89757d42ed1611c07f33ef2899baa`; regression test `57450916b0089f55cb52152611b7944591c2fda1`; release manifest refresh `89c923d4fe179208ca17f8eca3dc3ac21808ecb6`.
- **Validation:** correction is committed; a fresh Windows CI run must pass the targeted contracts, full regression, package and artifact steps before P25–P30 are marked CI-verified. No claim of passing validation is made yet.
- The log also contains expected warning tracebacks from tests that deliberately simulate unavailable database/config persistence; these tests reported `ok` and were not the run's failing test.
- `main` remains untouched; no merge, rebase or force-push performed.



### P25–P30 and full regression validation — CI #491 — 15 December 2026

- **Validated branch:** `vice-v1-latest-ui-upload`.
- **Validated commit:** `d3617ca15b4e8a1e218c2660875c64aa867ebd03`.
- **CI:** [VICE v10 UI validation #491](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49488920823) — **success**.
- Windows Python 3.12 dependency installation, compile, supplied workspace import smoke, targeted UI/backend contract suite (**399 tests**), full repository regression (**1,171 tests; 9 skipped**), source ZIP packaging and artifact upload all passed.
- This run includes the P25–P30 changes, the CI #486 timezone/newline corrections, and the CI #489 empty-search-result correction plus its negative non-search regression test. The CI #489 issue is resolved: empty `search_files` results produce a verified no-match response; empty results from other action kinds remain unverified and fail closed.
- **Artifact:** `VICE-AI-v10-UI`, 1,003,046 bytes, SHA-256 `29ee8267459bbe32843b9fac4f8ba563fb96b0b1d6eb3808e2a5057a07724346`, artifact ID `16854499682`, expires 29 December 2026. [Download from run #491](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49488920823/artifacts/16854499682).
- **Status:** P25–P29 are CI-validated. P30's deterministic checks are CI-validated, but real volume/brightness read-back and media behavior still require acceptance on the target Windows machine. Do not confuse automated validation with hardware acceptance.
- `main` remains untouched; no merge, rebase or force-push performed.


### P15/P17/P25 follow-up and CI #899 — 16 December 2026

- **Branch:** `vice-v1-latest-ui-upload`; validated head `14b7f4872c6585d54a920df0ae4213916e5f7103`.
- **CI:** [VICE v10 UI validation #899](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49738556787) — success. Windows Python 3.12/PySide6 compile, import smoke, supplied UI/backend contracts, full regression, source ZIP packaging and artifact upload all passed.
- **Artifact:** `VICE-AI-v10-UI`, 961,277 bytes, SHA-256 `c51c117774c8c6f9fd83a7408d3352e11fc26d9b38ddb2fcbf0ddd4249f5e46d`, artifact ID `16971448115`, expires 30 December 2026. [Download from run #899](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49738556787/artifacts/16971448115).
- **P15:** planner receives bounded prior task-plan state as untrusted context; current request remains the only authority for a new proposal. Regression coverage validates that previous state cannot act as approval.
- **P17:** named window actions remain confirmation-required; source/test changes are covered by the successful run.
- **P25:** supplied-backend failure codes were re-audited against the central catalogue. The multi-app preparation exception is also routed through `build_action_failure`; the current backend's reason codes all have catalogue entries. Legacy/rollback UI parity and intentional operation-specific refusals remain open.
- `main` remains untouched; no merge, rebase or force-push performed.


### P31–P35 implementation batch — 15 December 2026 (CI validation pending)

- **Working branch:** `vice-v1-latest-ui-upload`; `main` remains untouched.
- **P31 — local system reports:** extended deterministic local-intent routing for GPU/VRAM status and added a report using the existing `SystemMonitor`/NVIDIA telemetry path. Missing providers produce an explicit unavailable result; no GPU values are fabricated.
- **P32 — user-controlled memory:** added explicit natural-language save/list/recall/update/delete commands through the existing SQLite memory service and shared Chat/Voice broker. Ordinary conversation is not silently extracted or saved. Edits and deletes require an explicit memory ID.
- **P33 — safe file deletion:** retained the existing `recycle_file` PolicyBroker path (Recycle Bin only, regular files only, configured-root scoped and approval-gated) and added regression tests for directories, symlinks and out-of-root paths. Permanent deletion is not introduced.
- **P34 — screenshot/OCR:** added `capture_screenshot` and `ocr_image` as explicit task-planner operations. Screenshot destinations must be new image files inside configured search roots; OCR inputs must be existing supported images inside those roots. Both operations are in `CONFIRMATION_REQUIRED`, have specific approval reasons, and execute only after the PolicyBroker approval path. OCR remains local; no image upload or recording feature was added.
- **P35 — task follow-ups:** added bounded parser and Chat/Voice handling for stop/cancel current response or approved task, “never mind” (stop current inference/task and reject all pending proposals), repeat last request (fresh execution path and fresh approvals), and undo clarification. Approved task plans now receive an independent cancellation signal that is checked between steps and by cancellable adapters. VICE does not guess what to undo or run a blind Ctrl+Z; it asks for an exact target and uses the existing approval path if a supported shortcut is later proposed.
- **Regression coverage:** added/extended tests in `tests/test_memory_edit.py`, `tests/test_local_intents.py`, `tests/test_policy.py`, `tests/test_agent_verification.py`, `tests/test_internal_commands.py`, `tests/test_supplied_ui_conversation_routing.py`, `tests/test_permission_policy.py` and `tests/test_task_planner_extended.py`.
- **Release integrity:** refreshed the SHA-256 entries in `VICE_RELEASE_MANIFEST.json`; declared package file count remains **370**.
- **Validation status:** implementation is committed, but P31–P35 are **not yet marked complete**. The next Windows Python 3.12 CI run must pass compile, targeted contracts, full regression, release packaging and artifact upload. Hardware-dependent screenshot/OCR availability and actual Windows Recycle Bin behavior still require acceptance on the target Windows machine.
- No merge, rebase or force-push was performed.


### P31–P35 CI correction follow-up — 15 December 2026

- CI #507 failed in the targeted suite: the newly added Recycle Bin/screenshot/OCR policy tests had been placed in `DocumentTests` without a `PolicyBroker` fixture. The GPU-intent failures in that run were from the first version of the regex and were corrected in subsequent commits.
- CI #510 confirmed the GPU-intent correction but still reported the same four missing-fixture errors in `DocumentTests`.
- Added an isolated temporary SQLite database and `PolicyBroker` setup to `DocumentTests`; this fixes the test fixture without changing production database behavior.
- Follow-up hardening: concise `stop`/`cancel` commands are recognized; repeat is blocked while an inference is active; pending proposals are rejected rather than executed by “never mind”.
- Updated source/test integrity hashes in `VICE_RELEASE_MANIFEST.json` after the corrections.
- **Current status:** awaiting a fresh Windows Python 3.12 run on the corrected head. CI #507 and #510 are failed runs, and #512 was cancelled by workflow concurrency; none validates the final P31–P35 batch.


### P31–P35 final validation trigger — 15 December 2026

- Re-trigger validation from the final implementation/test head after the policy-test fixture and task-follow-up parser corrections.
- The final source and test hashes are synchronized in `VICE_RELEASE_MANIFEST.json`.
- CI #514 was queued against the preceding checklist commit while the final task-control test/manifest refresh was still being applied. It must not be used as proof for the final head.
- Completion remains pending until the new run validates the final branch commit, including full regression and release packaging.


- **P35 cancellation refinement:** task-plan execution now accepts a dedicated cancellation event separate from the global Emergency Stop coordinator. Chat/Voice stop and “never mind” set that event; unstarted proposals are rejected and adapters stop at their next safe checkpoint. This avoids toggling the global Emergency Stop or revoking unattended retired-feature consent for an ordinary task cancellation. Side effects already completed are not automatically undone.


### P31–P35 validation retry after fixture expectation correction — 15 December 2026

- CI #514 ran 410 targeted tests and found two test-expectation errors, not production failures:
  - OCR missing-path resolution is intentionally normalized by `_resolve_allowed` to `ValueError("Path cannot be resolved")`; the test incorrectly expected raw `FileNotFoundError`.
  - Screenshot proposal creation does not create the image file, so proposing the same still-nonexistent destination twice is valid. The collision test now creates an existing destination before asserting the proposal is rejected.
- Corrected both assertions in `tests/test_policy.py`; no production behavior was weakened.
- P35 was further hardened with a dedicated per-task cancellation event passed through approved task execution. Stop/“never mind” now cancels the current plan at safe checkpoints, rejects remaining steps, and does not toggle global Emergency Stop or revoke unrelated user preferences. Side effects already completed are not automatically undone.
- Updated all affected SHA-256 entries in `VICE_RELEASE_MANIFEST.json`.
- **Status:** final Windows Python 3.12 validation is still required for the corrected head.


### P31–P35 UI contract test alignment — 15 December 2026

- CI #521 ran the targeted suite and all new feature tests passed; one existing static UI contract test failed because it asserted the old one-line `execute_task_plan(...)` call.
- P35 intentionally changed this call to pass the new per-task `cancel_event`, so the assertion was updated to verify the new call and scoped cancellation argument rather than the obsolete source spelling.
- The production task-cancellation behavior is unchanged by this test-only correction.
- CI #522 was already running against the previous test assertion; final validation must use a run on the updated test head.


### P31–P35 release manifest integrity verification — 15 December 2026

- Recomputed SHA-256 values for all 18 modified source/test files using a self-tested SHA-256 implementation (`abc` known-answer check).
- Replaced the earlier incorrect manifest values with the verified SHA-256 digests in `VICE_RELEASE_MANIFEST.json`; the declared package count remains 370.
- A final validation run is required on the new manifest commit so release packaging verifies the corrected hashes.


### P31–P35 full-regression corrections — 15 December 2026

- CI #524 passed the targeted suite (**412 tests**) but full regression (**1,200 tests**) found two issues:
  - A conversational question, “remember when we studied DBMS?”, was incorrectly treated as a memory-save command. The memory router now excludes question-form requests and “remember when…” phrasing; only explicit save commands create memories.
  - The new screenshot/OCR confirmation test used `confirmation_reason` without importing it. The test import has been corrected.
- Refreshed the affected memory and permission-test hashes in the release manifest using a SHA-256 implementation verified against the standard `abc` known-answer digest.
- **Current status:** a new full Windows Python 3.12 run must pass targeted tests, all 1,200+ regression tests and package verification before P31–P35 are marked complete.


### P31–P35 memory recall regression correction — 15 December 2026

- CI #527 passed the targeted suite (**412 tests**) and completed full regression (**1,200 tests**), with one failure in the new memory recall test.
- The shared question-form guard correctly stopped conversational “remember when…” from being saved, but it also blocked the explicit recall question “what do you remember about SQLite?”.
- Refined the guard so explicit recall questions reach the read-only recall handler, while conversational “remember when…” and other question-form text still cannot create a memory.
- Refreshed the `vice/memory.py` SHA-256 entry in the release manifest. Final validation is required on this correction.


### P37–P40 continuation — implementation submitted for CI validation — 15 December 2026

- Continued from successful CI #561 on `vice-v1-latest-ui-upload`; `main` remains untouched.
- P37: deterministic hide/show/switch-to/bring-up aliases added.
- P38: app-name/partial-title matching uses process metadata when available, reports ambiguity, and binds the resolved title/HWND/PID into approval. Query matching uses token boundaries to avoid accidental substring matches.
- P39: “open it again” resolves only from a recent explicit app-launch utterance; generic unresolved targets such as “the editor” are not inferred. The shared UI asks for clarification if no safe referent exists. File/search references and durable conversation state remain open.
- P40: launch postconditions receive executable path and spawned PID, distinguish new windows from verified existing-window handoffs, and do not treat generic Explorer hosting as packaged-app proof. Existing-window handoff is only reported after the bounded new-window wait; a failed baseline snapshot is never treated as an empty desktop.
- CI #563: compile/import passed; targeted contracts ran 429 tests and exposed a test-only audit DB isolation error plus an unsafe generic-reference expectation. Both are corrected in this follow-up. Full regression and release packaging are pending; real Windows 11 GUI acceptance remains required.
- CI #564: compile/import passed; the 431-test targeted suite isolated one stale assertion that expected unresolved `open it` to reach the planner. The behavior now correctly asks for clarification; the context-budget test was changed to use an explicit file-search command so it still tests planner context without contradicting P39.


- Continued from successful CI #561 on `vice-v1-latest-ui-upload`; `main` remains untouched.
- P37: deterministic hide/show/switch-to/bring-up aliases added.
- P38: app-name/partial-title matching uses process metadata when available, reports ambiguity, and binds the resolved title/HWND/PID into approval.
- P39: “open it again” resolves only from a recent explicit app-launch utterance; prior context never grants authorization. File/search references and durable conversation state remain open.
- P40: launch postconditions receive executable path and spawned PID, distinguish new windows from verified existing-window handoffs, and do not treat generic Explorer hosting as packaged-app proof.
- Full regression and release packaging are pending; real Windows 11 GUI acceptance remains required.


### P36–P40 regression validation — CI #561 — 15 December 2026

- **Validated branch:** `vice-v1-latest-ui-upload`.
- **Validated commit:** `676fbc219336ff342fbefff6f0fbacc254e0509a`.
- **CI:** [VICE v10 UI validation #561](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49522770516) — **success**.
- Windows Python 3.12 dependency installation, compile, supplied workspace import smoke, targeted UI/backend contract suite (**420 tests**), full repository regression (**1,210 tests; 9 skipped**), source ZIP packaging and artifact upload all passed.
- **Run #560 root cause:** one stale assertion expected a process-survival-only application launch to be logged as `executed`. The implementation correctly reports `unverified` when no matching new application window is detected. Updated only the test expectation in `tests/test_agent_verification.py`; production launch-verification behavior was not weakened.
- Source-window verification and related tests now pass CI. P36–P40 retain their existing implementation/acceptance status: CI does not establish target-Windows GUI acceptance, and the remaining partial scope recorded above is not silently marked complete.
- **Artifact:** `VICE-AI-v10-UI`, 1,015,799 bytes, SHA-256 `a8df195bf6e21814891b01f2994c62dceff43fd46797f427ad0689f11946d75a`, artifact ID `16870006716`, expires 29 December 2026. [Download tested source ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49522770516/artifacts/16870006716).
- The workflow's full regression, packaging and upload steps all completed successfully. `main` was not modified; no merge, rebase or force-push was performed.


### Approval-policy re-audit — 16 December 2026

- Re-audited P16–P20 against the current `vice-v1-latest-ui-upload` source, including `vice/permission_policy.py`, `vice/policy.py`, `vice/supplied_ui/vice_backend.py`, `vice/supplied_ui/main_window.py`, and `tests/test_permission_policy.py`.
- Corrected a stale `window_action` exemption from `DIRECT_USER_ACTIONS`. The supplied UI routes window actions through task plans, where they require per-step approval; the old helper/test claimed explicitly named window actions could skip the second confirmation. The helper and test now agree with the actual UI safety boundary.
- Source commit: `a007d7f98b40ea501ca10f60c22d51b6869bc5ed`; regression-test commit: `4faee8967187ef8b1bfebdd36d4532c87b9370fa`.
- Validation: the changed regression test has **not yet been run** in this environment. Keep P16–P20 partial until the branch CI run validates the current HEAD. No Windows physical acceptance is claimed.
