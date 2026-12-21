> **Scope notice — VICE RESET:** This is the inherited refinement-branch tracker. Its category status and CI evidence refer to `feature/vice-complete-refinement`, not the isolated `vice-reset` branch. For VICE RESET, the current status authority is [docs/VICE_RESET_TASK_TRACKER.md](docs/VICE_RESET_TASK_TRACKER.md), with decisions in [docs/VICE_RESET_DECISION_REGISTER.md](docs/VICE_RESET_DECISION_REGISTER.md). Preserve this tracker as historical/reference evidence; do not use it to set reset phase status.

> **MANDATORY:** Before any future VICE AI work, read the complete [Master Project, Decisions & Working Continuity Document](docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md). It defines the project scope, non-negotiable requirements, approval boundaries, how change decisions are made, and the session-start/completion checklists. Then read this tracker and the latest relevant audit. Do not begin from chat summaries alone.

# VICE AI — Complete Refinement Tracker

**Status:** Categories 01–09 and 11 have recorded source/Tier 1 closeouts. The latest Live Mode regression checkpoint passed Fast validation (1,711 tests passed, 16 skipped; compileall and Sherpa real-model smoke passed) and comprehensive Tier 2 Run #2166 (13/13 jobs) on branch HEAD `006545e0c884c6b8d07bb871e11f783c1456158b`. Category 10 remains ACTIVE for HP Victus/Poco physical acceptance, independent security review and the separately approved live Windows database-encryption decision/migration.
**Scope:** Continue and refine the existing VICE AI project. This is not a rebuild.  
**Canonical desktop UI:** `vice/supplied_ui/main_window.py`  
**Canonical launcher:** `launch_vice.py`

## 1. Historical baseline and branch evidence (archived; not the current checkout)

- Repository: `moinoddinshaikh13-alt/VICE-AI`
- Historical source branch at initial audit: `vice-v1-latest-ui-upload`
- Source branch HEAD at audit: `fa592135329b3f630cceef2c537140ab28e1daf8`
- New refinement branch: `feature/vice-complete-refinement`
- New branch parent: `fa592135329b3f630cceef2c537140ab28e1daf8`
- New branch was verified to resolve to the exact same SHA immediately after creation.
- No source files, tests, configuration, manifests or existing trackers were changed during the audit.
- No changes were made to `main`; no PR was merged; PR #24 and its source branch remain untouched.
- The repository comparison reports the source branch is two commits behind `main`. No merge/rebase is authorized or performed.
- A local Git checkout is not attached to this session. Remote refs and files were inspected through GitHub; local working-tree status cannot be reported.
- Initial tracker creation commit: `fa6b54bc6372ea70493fb3589525047c347e58a6`. Subsequent tracker-only audit updates are recorded in Git history.

## 2. Current architecture discovered

Normal startup is:

`launch_vice.py` → `vice.supplied_ui.main.main()` → `QApplication` → `ViceMainWindow`.

The supplied UI is a standalone PySide6 window. It is not embedded in the legacy Tkinter window. The main window uses the existing `OllamaManager`, `WindowsActionBroker`, shared conversation persistence, voice adapters, browser/document workers, notifications and system monitors.

Chat and Voice share `WindowsActionBroker.process_request()`. Voice intent execution is a compatibility wrapper around the same request path. The task planner produces constrained proposals; PolicyBroker and deterministic executors enforce policy. Model output is not unrestricted shell access.

Major service areas:
- AI: `vice/ai.py`, `vice/model_router.py`, `vice/conversation_context.py`
- Request/action: `vice/supplied_ui/vice_backend.py`, `vice/task_planner.py`, `vice/policy.py`, `vice/permission_policy.py`, `vice/agent.py`
- Voice: `vice/supplied_ui/voice_engine.py`, `vice/voice.py`, `vice/asr.py`, `vice/wakeword.py`, `vice/core_audio.py`, `vice/qwen_asr_worker.py`
- Windows: `vice/apps.py`, `vice/application_resolver.py`, `vice/system_controls.py`, `vice/windows_control.py`, `vice/wireless_controls.py`
- Browser/documents: `vice/browser_automation.py`, `vice/pinned_proxy.py`, `vice/safe_http.py`, `vice/documents.py`
- Persistence/workflows: `vice/database.py`, `vice/workflow_store.py`, `vice/workflow_recovery.py`, `vice/memory.py`, `vice/notifications.py`, `vice/scheduler_worker.py`
- UI: `vice/supplied_ui/main_window.py`, `vice/supplied_ui/main.py`, `vice/supplied_ui/vice_backend.py`

## 3. Existing implementation classification

Legend: **Working in source** means the path is present and has automated coverage; it does not mean target-device acceptance is complete. **Partial** means material functionality or acceptance is missing.

| Area | Audit classification | Evidence / boundary |
|---|---|---|
| Canonical PySide6 UI and launcher | Working in source | Launcher imports only supplied UI; installer explicitly refuses silent fallback. |
| Shared Chat/Voice request path | Working in source | Both route through the same broker and conversation persistence. |
| Ollama streaming and cancellation | Working in source; performance acceptance pending | Explicit `think` request field, bounded output, continuation and partial-response notices. |
| Quick/Auto/Think routing | Implemented but needs correction | Think OFF maps to Auto; Auto can select reasoning. |
| Installed-model reporting | Needs correction | Discovery inserts configured model even when not returned by Ollama; readiness/connection can be misleading. |
| Conversation context | Working in source; quality acceptance pending | Bounded chronology, persisted digest-bound summaries, redaction; summaries disabled by default. |
| User memory | Working in source, explicit-only | Save/list/search/edit/delete; no silent memory extraction. |
| Voice pipeline | Faster-Whisper implicit downloads blocked; broader hardware acceptance pending | Sherpa KWS, Core Audio/WASAPI mapping, Qwen3-ASR, Parakeet, cache-only Faster-Whisper, Piper/Windows speech; shared capture ownership. |
| App discovery/resolution | Implemented; target-PC acceptance pending | Registry/Start Menu/game inventory, aliases, fuzzy matching and ambiguity rejection. |
| Window controls | Implemented; target-PC acceptance pending | HWND/PID identity, native actions, postcondition checks and graceful WM_CLOSE. |
| File operations | Implemented within configured roots | Bounded read/search, create folder, copy/move/rename and Recycle Bin actions. |
| Wi-Fi/Bluetooth | Partial | Bounded module exists; complete natural-language and supplied-UI control path is not demonstrated. Bluetooth chat route explicitly says control is not exposed through chat. |
| Browser | Implemented; adversarial/device acceptance pending | Isolated Playwright context, per-action approval, public URL validation and connection-pinning proxy. |
| Documents | Implemented; format/device acceptance pending | Extraction, source-grounded analysis, citation checks and export. |
| Notifications | Implemented; retrieval/idempotency refinements pending | Persistent history, five-second toast, close control, unread count and optional Windows toast. `/notifications` only reports preference. |
| Reminders/workflows | Implemented; lifecycle acceptance pending | One-time/recurring reminders, task history, saved definitions, approval queue and conservative recovery. |
| Background scheduler | Implemented conservatively | Opt-in worker queues due workflows for foreground approval; does not execute actions while VICE is closed. |
| Floating Orb | Implemented in supplied UI; hardware acceptance pending | Movable/resizable overlay, saved position and app-launch transition. |
| Gaming Mode | Partial | Checkpoint, scheduler pause, model unload, game launch and graceful shutdown exist; unverified ShellExecute handoff can still be treated as successful. |
| Work Mode | Not implemented as requested | Split-screen action is explicitly disabled; backend returns unavailable. |
| Study Mode | Partial | Study Focus Timer exists; activation resets the display to 25:00. Preserve existing behavior and test state transitions. |
| Coding Mode | Partial | Current activation primarily selects Think; no complete development-environment workflow. |
| Relax Mode | Partial | Controls are disabled; no demonstrated power-saving profile and media workflow. |
| Standard Mode | Basic | General assistant path exists; mode selection is not a complete workflow orchestrator. |
| Connectors | Not implemented beyond presentation | Provider OAuth/account actions are not implemented. |
| Skills | Partial | Browser and document services connected; Codebase Diagnostics and Clipboard Intelligence are explicitly unconnected. |
| Work split-screen | Not implemented | UI is visibly disabled and has a regression test asserting this. |

## 4. Confirmed defects and root causes

### P0 — Correctness / truthful status

1. **Think OFF can still reason.**  
   Root cause: `ViceMainWindow._toggle_think()` assigns `auto` when the Think checkbox is unchecked. `should_use_think()` and the model router allow Auto to choose reasoning for complex requests.  
   Planned solution: represent Quick, Auto and Think as distinct explicit states; make the UI label/state, model choice and Ollama `think` payload consistent.  
   Candidate files: `vice/supplied_ui/main_window.py`, `vice/model_router.py`, `vice/supplied_ui/vice_backend.py`, `vice/ai.py`.  
   Tests: Quick never reasons; Auto may reason by documented policy; Think always reasons; explicit Think OFF does not accidentally enable reasoning; model/payload/state agreement.

2. **Model discovery can misreport readiness.**  
   Root cause: `OllamaManager.discover_models()` inserts the configured active model into the returned list and returns `bool(models)`. An empty installed-model response can therefore appear non-empty.  
   Planned solution: separate server reachability, installed-model inventory, configured model, loaded-model inventory and inference readiness. Never present a configured-but-missing model as installed.  
   Candidate files: `vice/supplied_ui/vice_backend.py`, `vice/ai.py`, `vice/supplied_ui/main_window.py`.  
   Tests: offline server, empty model list, missing configured model, installed fast/reasoning model, discovery failure and recovery.

3. **Gaming Mode can close VICE after an unverified game launch.**  
   Root cause: `execute_approved()` can return a ShellExecute handoff message that explicitly says the window is unverified; `WindowsActionBroker.launch_game()` nevertheless returns success for any returned message; UI then announces launch success and closes VICE.  
   Planned solution: return typed launch outcomes (verified / accepted-but-unverified / failed). Do not close VICE unless the required game launch postcondition is verified. Preserve rollback and scheduler checkpoint behavior.  
   Candidate files: `vice/agent.py`, `vice/apps.py`, `vice/supplied_ui/vice_backend.py`, `vice/supplied_ui/main_window.py`.  
   Tests: verified process/window, existing window, ShellExecute handoff, early process exit, ambiguous window, cancellation and rollback.

### P1 — Capability gaps

4. Implement the requested mode workflows through one shared workflow coordinator, preserving one global conversation history. Work, Coding and Relax are not complete; Study timer state must be preserved; Gaming must not report unverified success.
5. Expose bounded Wi-Fi/Bluetooth functions through explicit intent routing and UI only after caller/policy review. Keep saved-profile and exact-device boundaries.
6. Add conversational notification-history retrieval; keep the persistent UI history and avoid duplicate event delivery.
7. Keep Connectors and unconnected Skills controls visibly unavailable until real services and security boundaries exist. Do not simulate them.
8. Complete direct natural-language follow-up coverage for files, windows, apps, reminders and multi-step tasks without treating context as authorization.

### P2 — Quality and reliability

9. Benchmark local model latency, tokens/sec, context behavior, model switching and VRAM before considering model changes.
10. Benchmark ASR providers on identical local recordings for English, Hindi/Hinglish and accents; verify wake-word false accepts/misses, device handoff, interruption and long-session recovery.
11. Review worker ownership, GUI-thread affinity, cancellation, stale callbacks, shutdown and sleep/resume. Reuse existing services; do not create another voice pipeline.
12. Review notification idempotency, scheduler races, workflow recovery and reminder delivery.
13. Review database compatibility, optional encryption, backup/restore, file boundaries, browser SSRF/prompt-injection protections and dependency integrity.

## 5. Packaging and CI baseline

- Version in `VERSION.txt`: `0.85.0.dev0`.
- `package_release.py` builds a source package, excludes runtime databases/config/secrets/model caches, creates a SHA-256 manifest and verifies every archived payload.
- Its manifest currently contains product/version/package type/file count/file hashes/runtime-data exclusion, but no source branch, commit SHA or unique build identifier.
- Checked-in `VICE_RELEASE_MANIFEST.json` currently reports 392 entries (391 payload files plus manifest).
- The package required-file list includes legacy `main.py` and `vice/pyside6_app.py` for compatibility/rollback. This does not make them normal startup paths.
- `launch_vice.py` imports only `vice.supplied_ui.main.main`.
- `install_and_run.bat` validates the supplied workspace and explicitly stops rather than silently falling back. `setup_model.py` asks before downloading the configured Ollama model; no silent model pull was found.
- The installer provisions dependencies from requirement files; dependencies are not all bundled as offline wheels.
- Latest source-branch workflow: Windows Python 3.12 / PySide6 v10 contract, run #1168, ID `50077616366`. All listed steps completed successfully: dependency install, compile/import smoke, focused contracts, full repository regression, release-manifest regeneration/verification, source ZIP packaging and artifact upload.
- Workflow source SHA: `861288f2ed31012418caad10364aa62ada1d33e0`.
- The workflow then created manifest/tracker synchronization commit `fa592135329b3f630cceef2c537140ab28e1daf8`, which is the current source-branch HEAD and the new refinement branch parent. The sync commit changes the tracker and manifest, not application source.
- Artifact from run #1168: `VICE-AI-v10-UI`, ID `17128192669`, size 1,071,215 bytes, SHA-256 `bbfea0b62877955b49dab1608cda6121dc78a8c684d3a1abbc63dffa3eed1e1b`, expiry 2026-12-31. This is a source-branch artifact, not a refinement-branch build and not approved as a test package.
- The run's job summary does not expose the exact full-suite test count. Do not invent one.
- The uploaded source ZIP workflow and the clean-install/package workflow are distinct. The latest run #1168 does not by itself prove a physical launch through `launch_vice.py` on the HP Victus.
- Current status documents disagree on their checkpoint SHAs/runs: `CURRENT_STATE.md` cites 36726/#936; the reliability checklist cites 591dd/#925; the 10-task tracker records #1168/fa592. Reconcile documentation only after preserving historical evidence.
- No CI has yet been run for the newly created refinement branch.

## 6. Proposed implementation order (approval required)

| Order | Workstream | Priority | Dependencies | Initial status |
|---:|---|---|---|---|
| 0 | Baseline tests, tracker and source-of-truth reconciliation | P0 | New branch | Audit complete; documentation only |
| 1 | Truthful model status, Quick/Auto/Think and gaming launch verification | P0 | Baseline | Planned; not started |
| 2 | Shared conversational context, follow-ups, intent routing and memory quality | P1 | Workstream 1 | Planned; not started |
| 3 | Windows app/window/file/system action parity, Wi-Fi/Bluetooth integration | P1 | Shared policy and intent contracts | Planned; not started |
| 4 | Voice reliability, ASR benchmarking, wake-word and TTS lifecycle | P1 | Shared cancellation/worker audit | Planned; not started |
| 5 | Standard/Gaming/Work/Study/Coding/Relax workflow orchestration | P1 | Workstreams 1–4 | Planned; not started |
| 6 | Supplied UI refinement, Floating Orb, notifications and workspace parity | P1 | Stable service contracts | Planned; not started |
| 7 | Memory, reminder, notification and workflow lifecycle refinement | P1 | Context and persistence audit | Planned; not started |
| 8 | Security, privacy, threading, reliability and dependency audit | P0 release gate | All preceding changes | Planned; not started |
| 9 | Release packaging, manifest/build identity and hardware acceptance | P0 release gate | All approved implementation batches | Planned; not started |

No workstream is marked complete merely because source code exists. Any feature requiring the target Windows machine remains hardware-acceptance pending.

## 7. Required verification strategy

For each meaningful change:
1. Read the complete target file and all callers/dependencies before editing.
2. Record the root cause and expected behavior.
3. Add focused regression tests without weakening existing tests.
4. Run focused tests and the relevant subsystem suite.
5. Run the complete available regression suite for each coherent batch.
6. Run Windows Python 3.12/PySide6 CI and the applicable broader CI matrix.
7. Rebuild and inspect the exact package from the refinement branch.
8. Verify package branch, source commit, build ID, entry point, included files, manifest count and every SHA-256 digest.
9. Run launcher/import/smoke checks; do not claim a physical launch from import tests.
10. Record CI run, artifact ID/digest, commit SHA and hardware acceptance separately.

### Target HP Victus acceptance (not yet performed)

- Confirm actual Ollama installation and installed models without pulling anything.
- Benchmark Quick/Auto/Think, streaming latency, context and VRAM.
- Exercise application discovery, launch, close, minimize, maximize, restore and focus with real installed apps.
- Exercise Gaming Mode with a verified game and an unavailable/unverified target; confirm VICE only closes after verified launch.
- Test Core Audio default-device changes, headset disconnect/reconnect, wake-word, push-to-talk, English/Hindi/Hinglish transcription, Stop Speech, TTS and long sessions.
- Test browser navigation, redirects, approvals, prompt injection and cancellation.
- Test reminders/notifications, minimize/restore, sleep/resume and background scheduler recovery.
- Visually inspect the supplied PySide6 UI, Floating Orb, notifications and app-launch transition at the laptop's actual display scaling.
- Verify clean install/startup through `install_and_run.bat` and `launch_vice.py`, preserving existing user data/config compatibility.

## 8. Approval boundary and remaining work

**Current status:** Audit findings and proposed plan recorded. Implementation is not authorized yet.

Before implementation:
- User reviews and approves the plan and priorities.
- No application source, test, configuration or database schema changes are to be made before approval.
- No model downloads, model replacements, optional storage activation or privacy-setting changes are authorized.
- No PR merge, main-branch update or unrelated cherry-pick is authorized.

After approval, update this tracker for every workstream with:
- Root cause and discovered behavior.
- Exact files affected.
- Planned and actual solution.
- Tests and exact pass/fail/skip counts.
- CI run URL/ID and result.
- Hardware acceptance result or explicit pending status.
- Commit SHA.
- Remaining work and blockers.

**Definition of done:** The feature works through the canonical supplied UI and launcher, passes focused and full regression tests, retains safety/privacy boundaries, is verified in a package built from the refinement branch with exact source/build identity, and passes applicable target-Windows acceptance.

## Additional user-provided conversational behaviour target (2026-12-18)

The user supplied a complete sample VICE conversation and clarified that the target is a natural, capable personal assistant that understands imperfect everyday language, spelling errors, abbreviations, speech-recognition mistakes, intent, context, and follow-ups. It should ask concise clarifying questions when needed, continue naturally after completed actions with relevant optional follow-ups, accurately understand its own capabilities, avoid unnecessary refusals, and remain consistent with the actual behaviour of each mode/workflow. The supplied transcript is a behavioural reference, not evidence that any simulated action actually happened. VICE must never imitate its fabricated claims (e.g. pretending to read phone notifications, place calls, send messages, play media, or perform actions without connected capability and verified result).

### Initial source inspection findings — conversational behaviour

Inspected current refinement-branch source files: `vice/ai.py`, `vice/task_planner.py`, `vice/conversation_context.py`, `vice/model_router.py`, `vice/supplied_ui/vice_backend.py`, `vice/capabilities.py`, `vice/application_resolver.py`, `vice/permission_policy.py`, and `vice/supplied_ui/main_window.py`.

- `vice/ai.py` already contains a natural-conversation system prompt (answer directly, use history, ask only necessary clarifications, avoid robotic phrasing, never claim unverified actions). Therefore prompt wording alone is not an adequate fix.
- The backend routes likely action requests through `looks_like_action_request` and `NaturalLanguageTaskPlanner` before ordinary chat. The planner is constrained to a fixed operation allowlist. A planner result of `unsupported` is converted directly into a generic action failure rather than returning to the conversational model for a natural explanation or clarification. This is a likely source of abrupt refusals and the feeling that VICE does not understand its own abilities.
- Planner prompt says missing required details should be `unsupported`; it has no first-class clarification result/state for all supported action types. Follow-up clarification state currently exists for a limited set of pronoun-based app/window/file actions.
- `resolve_action_reference` uses verified per-conversation action state for selected pronouns and protects against stale/unverified targets. This is a useful safety foundation, but not general conversational reference resolution.
- `normalize_action_verb` supports selected English/Hinglish command patterns and bounded edit-distance correction of the leading action verb. It does not provide general spelling/ASR correction or robust intent understanding across the whole utterance.
- `application_resolver.py` already provides bounded fuzzy matching, aliases, ambiguity rejection and tests for examples such as FC 26, Omen Hub and typo tolerance. Do not replace this working inventory-based resolver; investigate how to reuse it consistently for all target types.
- `conversation_context.py` preserves bounded chronological history and optional local summaries. Summaries are disabled by default in config; preserve privacy defaults. Context availability alone does not guarantee the action planner or UI follows references consistently.
- `capabilities.py` supplies deterministic capability/runtime facts and has tests for microphone, bounded file access, reminders and interface capability differences. However, capability question detection is primarily regex-based and the response can return a raw capability-facts block; evaluate natural presentation and completeness without weakening authoritative runtime grounding.
- `main_window.py` handles action progress, approvals and results through deterministic UI feedback. No general post-action conversational follow-up-question mechanism was found in the inspected UI path.
- Existing tests include focused coverage for conversation context, capability facts, model routing, permission provenance, and fuzzy application resolution. No test file named `tests/test_task_planner.py` exists at the inspected branch path; locate the actual planner/normalization test coverage before modifying it.

### Required conversational-system workstream (audit/planning only; implementation not approved)

1. Trace the complete typed-chat and voice request paths, including UI persistence, runtime facts, task planner, action proposal, approval, execution, verification, action result, and final user-facing response. Identify duplicated or conflicting response generation.
2. Design a single conversational orchestration layer shared by Chat and Voice. It should decide whether to converse, clarify, answer from knowledge, use a capability, propose an action, or explain a blocker; deterministic policy remains the authority for execution.
3. Add a structured clarification state for missing/ambiguous required details, with safe resumption that requires the current user turn to supply the missing detail and never treats assistant text/history as permission.
4. Improve typo, abbreviation, colloquial English, Hinglish, and ASR-noise understanding through bounded normalization and intent/entity resolution. Preserve original user text; never silently alter paths, URLs, contact identities, message content, or high-impact targets. Ask when confidence is insufficient.
5. Improve contextual reference resolution across recent conversation and verified action results (e.g. this/that/it/the other one/previous file), with explicit ambiguity and stale-state handling.
6. Build capability awareness from live structured runtime facts, with clear distinctions among implemented, available in this interface, connected, ready, permitted, and verified. Avoid generic refusals and avoid claims unsupported by runtime evidence.
7. Add response consistency tests across capability facts, planner, UI, and mode/workflow definitions so VICE cannot contradict its documented Gaming/Work/Study/Coding/Relax behaviour.
8. Add natural optional follow-up generation after verified actions, only where useful; never force a question after every reply, and do not let a generated follow-up trigger an action by itself.
9. Keep a clear trust boundary: conversational intelligence can interpret and explain; only deterministic policy-validated proposals and verified tool results can authorize/report computer actions. No simulated tool success.
10. Add adversarial/regression tests for misspellings, ASR substitutions, vague requests, missing details, ambiguous targets, multi-turn pronouns, user corrections, cancellation, contradictory summaries, unavailable capabilities, and verified/unverified action outcomes.

Status: requirements and initial code findings recorded; further end-to-end audit and test inventory required. No application source, tests, config, model files, or database schema changed for this workstream.


## Categorized problem catalogue (2026-12-18)

The user requested that every refinement problem be sorted into categories and recorded in separate detailed files before implementation begins. Created the following requirements-only catalogue under `docs/refinement/problems/`:

- `00-PROBLEM-CATALOGUE.md` — index, status definitions, global rules, priorities and completion gate.
- `01-conversational-intelligence.md` — CONV-001…008.
- `02-language-and-intent.md` — LANG-001…010 (includes duplicate-name application disambiguation).
- `03-context-and-memory.md` — CTX-001…010 (includes active clarification and demonstrative/ordinal resolution).
- `04-capability-awareness.md` — CAP-001…008.
- `05-action-planning-and-safety.md` — ACT-001…010.
- `06-windows-desktop-control.md` — DESK-001…011 (includes exact app identity and duplicate-name selection).
- `07-voice-and-audio.md` — VOICE-001…009.
- `08-modes-and-workflows.md` — MODE-001…010.
- `09-ui-and-notifications.md` — UI-001…009.
- `10-reliability-privacy-release.md` — REL-001…011.
- `11-self-interface-control.md` — SELF-001…010.

**Updated catalogue size at that checkpoint:** 11 problem categories, 12 Markdown catalogue/index files, and 106 recorded problem entries. This includes 3 duplicate-app/clarification issues: LANG-010, CTX-010 and DESK-011. A later previous-test report adds 11 problem entries; see the current count below.

Each category file records the desired behaviour, problem explanation, examples, expected result, priority, status, likely code areas where known, and acceptance criteria. Unknown root causes remain explicitly subject to audit. Status is RECORDED unless a confirmed defect was found in the initial source audit. The catalogue defines COMPLETED as implementation plus focused tests, related regression tests, required CI/package evidence and separate hardware acceptance; a code edit alone is insufficient.

**Current status:** All catalogue entries are requirements records, not completed fixes. No application source, tests, configuration, model files or database schema were changed while creating these documents. The user has requested a complete inventory first; implementation is still awaiting explicit approval.

**Category catalogue history:** The original 11 catalogue/index files were created and verified on the refinement branch. The self-interface-control category was subsequently added in commit `28005aa01a5e0d657b96cd09f7a8fef5379f6f73`; the index and tracker were updated afterward. The current catalogue contains 12 Markdown files and 103 problem entries.


## Additional user-reported application-resolution issue (2026-12-18)

The user reports two related failures: (1) VICE finds multiple installed applications with the same display name and does not provide a clear, useful way to choose which exact application should open; and (2) after VICE asks for clarification, a short reply such as “open this” can cause VICE to repeat the same question rather than resolving the user's selection and continuing the original request.

Recorded as:
- **LANG-010:** Disambiguate applications with identical or near-identical names.
- **CTX-010:** Resolve “this/that/first/second one” against the active clarification.
- **DESK-011:** Exact application identity and duplicate-name selection.

Required behaviour: retain stable candidate identities and useful differentiators (publisher, package identity or install source); present one clear choice question; resolve ordinal/demonstrative replies against the active conversation-scoped candidate set; consume the clarification once; launch only the exact selected candidate; verify the resulting process/window. Never select the first match by inventory order, repeat the same clarification after a valid answer, or claim launch success without verification.

Status: RECORDED / AUDIT REQUIRED. No application code or tests were changed for this report. Root cause must be established by tracing the resolver → planner → clarification state → executor → launch verification path before implementation.

## Previous-test findings captured (2026-12-18)

The user supplied a detailed record of problems observed during the 17 December 2026 test. The full reproduction list is preserved in `docs/refinement/test-reports/2026-12-17-previous-test-findings.md`. The relevant category files were updated with problem IDs, expected behaviour and acceptance criteria:

- **CONV-009:** Simple questions should receive concise, natural answers proportional to the request.
- **LANG-011:** Resolve spoken app names, abbreviations and number words (including FC 26 variants) with ASR-aware normalization.
- **CTX-011:** “Retry” must resume the original pending action against a revalidated target.
- **DESK-012:** Route direct ordinary application-close requests through the existing window-control system.
- **DESK-013:** General, inventory-driven application matching, alias normalization, target-type ranking and deduplication; named apps are regression fixtures, not hardcoded special cases.
- **DESK-014:** Navigate File Explorer to Windows known folders such as Pictures, Documents, Downloads, Desktop and Videos.
- **DESK-015:** Audit and improve comprehensive installed-app discovery and recognition across install sources, including unseen applications; measure false negatives/positives and prohibit per-app hardcoded patches.
- **VOICE-010:** Diagnose and correct the wake-word audio-buffer type error and inconsistent stream recovery state.
- **UI-010:** Remove the obsolete duplicate bottom notification renderer while preserving the working Notifications section.
- **UI-011:** Keep routine successful app actions in chat rather than persistent notification history; reserve notifications for important events and deduplicate repeated warnings.
- **REL-012:** Keep microphone and Neural Orb controls responsive during prolonged sessions; audit GUI event loop, worker and signal lifecycle.
- **MODE-011:** Modes are executable PC environment workflows, not separate assistants/chat products. Keep one VICE assistant, shared general interaction surface and voice availability; each mode performs its actual setup workflow and supports exit/restoration.

The existing **UI-006** requirement was expanded to connect natural-language notification-history queries to the same authoritative store as the Notifications section (latest/recent notifications, errors and warnings).

**Current catalogue size:** 11 categories, 12 catalogue/index Markdown files, 1 consolidated previous-test report, and **118 recorded problem entries**. The 12 newly added entries are distributed across CONV, LANG, CTX, DESK, VOICE, UI, REL and MODE. DESK-015 captures the broader discovery-coverage requirement. All entries were initially RECORDED / AUDIT REQUIRED at this historical catalogue-creation checkpoint. This status was later reconciled in the 2026-12-19 section at the end of this tracker.

**Implementation boundary unchanged:** This was documentation and requirements capture only. No application source, tests, runtime configuration, model files or database schema were changed. The next step is source-level root-cause audit and reproduction-test mapping; implementation still requires the user's explicit approval.

## User clarification: test examples are not exhaustive; do not hardcode (2026-12-18)

The user clarified that the application names in the previous test report are only a few examples. Many other installed applications are not recognized, and many capabilities have not yet been tested individually. The named examples must not be treated as the complete defect list or patched one by one.

**Resolution requirements updated:**
- Rewrote DESK-013 as a generic, inventory-driven application matching/alias/target-type/deduplication requirement; named products are regression fixtures only.
- Added **DESK-015 — Comprehensive discovery and recognition of installed applications**, covering discovery-source completeness, install methods, metadata extraction, unseen apps, false negatives/positives and launch identity.
- Updated the previous-test report to explicitly mark its examples as non-exhaustive and prohibit product-specific hardcoded fixes as the primary solution.
- Acceptance must use broad representative inventories and unseen-app tests, not only the named examples. A small data-driven alias/override layer is allowed only where generic metadata cannot resolve a stable ambiguity.

**Current catalogue size:** 11 categories, 12 problem catalogue/index Markdown files, 1 consolidated previous-test report, and **118 recorded problem entries**.

This remains requirements capture only. No application source, tests, runtime configuration, model files or database schema have been changed. The implementation approval boundary is unchanged.

## Conversation-refinement research reviewed (2026-12-18)

Reviewed the user-provided research in `Pasted markdown(5).md`. It is useful as a behavioural specification, architecture reference and evaluation-plan input, but it was written without private-repository access and contains inferred module names and unverified implementation suggestions.

Full review and decisions: `docs/refinement/research/2026-12-18-conversation-refinement-research-review.md`.

**Accepted:** natural and concise conversation; robust typo/Hinglish/ASR understanding; multi-turn context and structured clarification; typed outcomes; shared Chat/Voice semantics; strict separation of model interpretation, deterministic policy, execution and verification; truthful capability awareness; mode workflows; notification-history retrieval; and a labelled evaluation corpus including unseen applications.

**Corrections:** do not create a duplicate orchestration stack; do not blindly truncate context or enable long-term memory; do not switch/download models from speculative VRAM estimates; do not use blanket `taskkill` retries; do not close VICE before verified game launch; do not persist every routine action as a notification; do not invent fallback folders/defaults; verify proposed APIs/flags against source; and treat numerical performance targets as hypotheses until baseline measurements exist.

The research mostly strengthens existing catalogue items; no duplicate problem IDs were added. Existing architecture and code remain authoritative. The next audit deliverable is an exact end-to-end typed Chat/Voice flow map, including source call sites, context, planner outcomes, policy, executor, verification, response composition and test coverage.

**Implementation remains unapproved.** This review changed documentation only.

## Personal-agent architecture research reviewed (2026-12-18)

Reviewed the user-provided “Designing a Personal AI Agent: Architecture and Key Components” research. It is useful primarily for durable task execution, checkpointing, idempotency, controlled triggers, notification prioritization, reusable workflows, session isolation, observability and failure-injection testing.

Full assessment: `docs/refinement/research/2026-12-18-personal-agent-architecture-review.md`.

**Accepted for audit:** task lifecycle and checkpoint recovery; stable operation IDs and duplicate-side-effect prevention; bounded local background workers where existing infrastructure is insufficient; explicit trigger/decision separation; notification deduplication and priority; versioned reusable workflows; correlated privacy-safe diagnostics; and crash/retry/resume tests.

**Not adopted by default:** automatic background memory consolidation, cloud-first execution, external messaging/connectors, unrestricted ReAct tool loops, vector databases without measured need, or MCP as a supposed source of new capabilities. These conflict with or exceed VICE's current local-first scope and privacy/authorization requirements.

Next audit should inspect the existing scheduler, workers, task persistence, retries, notification history and workflow orchestration alongside the typed Chat/Voice request-flow map. No duplicate subsystem should be added before existing code is traced.

**Implementation remains unapproved.** Documentation only; no application source, tests, model configuration or runtime settings changed.


## OpenUltron selective repository review (2026-12-18)

The user supplied https://github.com/codeWithNitish01/OpenUltron and explicitly clarified that VICE must not adopt ideas simply because another project has them. Only techniques that demonstrably simplify, accelerate or improve an identified VICE capability should be retained. The full selective review is recorded in `docs/refinement/research/2026-12-18-openultron-selective-review.md`.

**Overall decision:** OpenUltron is a source of a few useful implementation patterns, not an architectural replacement. No OpenUltron code was copied, and no VICE application code, tests, dependencies, model configuration, runtime settings or database schema were changed.

**Candidates retained for comparison against the actual VICE source:**

1. **Windows UI Automation:** inspect whether a small adapter can improve existing broker/executor interaction with native app controls and windows. First trace VICE's current Win32/API/window-control path. UIA should be a targeted fallback where it provides a real benefit, not a parallel automation framework. Revalidate HWND/PID/control identity immediately before input; reject stale controls; never trust UI text as instructions.
2. **Deterministic fast paths:** simple deterministic requests should avoid unnecessary LLM planning where VICE already has a safe authoritative capability. Reuse existing routing; do not bypass target resolution, policy, ambiguity handling or post-action verification.
3. **Visible cancellation:** compare OpenUltron's Escape/mouse interruption concept with VICE's existing emergency-stop and worker cancellation. Any stop must propagate through current execution, queued steps and retries, prevent late side effects, release resources and report a truthful partial/cancelled state. Do not create a second stop subsystem.
4. **Fresh-state verification and no duplicate step replay:** after a window/page transition, observe the new state before continuing. Audit VICE's existing executor verification and idempotency. Re-observation alone is not enough; crash/retry after a side effect must reconcile actual state before replay.
5. **Reuse open application windows:** compare its app/window reuse with VICE's inventory-driven resolver. Preserve generic discovery and matching; do not replace it with a small hardcoded alias dictionary. Browser tab title matching is not authoritative URL identity.
6. **Voice listener coordination:** its single-listener/HUD coordination and wake phrase tolerance are useful concepts. Its inspected basic default-microphone recording helper does not solve VICE's Windows Core Audio endpoint identity/change/recovery requirement; retain the Core Audio-rooted approach.
7. **Scheduler/task persistence:** use its SQLite scheduler and run-history tests as comparison material only. They do not prove exactly-once external side effects or crash-safe idempotent recovery. Audit VICE's existing scheduler/workers first; do not add a duplicate scheduler.

**Not selected:** replacing VICE's architecture or PySide6 UI; replacing/downloading models; adding a second unrestricted agent/tool loop; copying hardcoded app lists; replacing Core Audio with generic microphone capture; cloud-first workers or external messaging/connectors; automatic memory consolidation or vector DB without measured need; copying coordinate-based mouse automation as the default; treating OpenUltron's self-authored security assessment as independent proof.

**Next audit actions added:**
- Compare VICE's existing Windows broker/executors and verification with the smallest potential UIA adapter.
- Trace deterministic intent routing and measure which simple requests unnecessarily invoke the model.
- Trace stop/cancellation propagation through planner, workers, executor, queued steps and retries.
- Trace app/window identity and reuse against generic inventory-based discovery.
- Trace microphone ownership between wake listener and push-to-talk while preserving Core Audio endpoint resolution.
- Audit scheduler persistence, retry/idempotency, cancellation, restart and notification history with failure injection.
- Build unseen-app, stale-target, cancellation and crash/retry tests before proposing implementation.

The detailed review also records candidate acceptance tests and risks. The reference README and security assessment are project-authored and are not treated as independent verification. Claims are limited to inspected repository source and test files.

**Implementation remains unapproved.** Continue documentation and source audit only until explicit user approval. The next audit deliverable remains the exact end-to-end Chat/Voice flow map plus the existing background-task/scheduler lifecycle audit.


## Roamies selective repository review (2026-12-18)

The user supplied https://github.com/KenKaiii/Roamies and asked for a source-level review of wake word, speech recognition, natural conversation, live screen understanding and editing. The controlling rule is selective adoption only: another project's feature is not automatically a VICE requirement.

Full source review: `docs/refinement/research/2026-12-18-roamies-selective-review.md`.

**Verified architecture:** Tauri 2 shell + Rust host + Node sidecar agent; separate Windows voice helper (CPAL, Parakeet TDT 0.6B v3 int8 ONNX, transcript-based wake matcher) and Windows hands helper (Win32, UI Automation, Windows OCR and screen capture). The helper has extensive unit/contract tests; the model-backed wake E2E tests are ignored unless the model and spoken recordings are provided. README states that the Parakeet model is approximately 670 MB and is downloaded once; no VICE model download is authorized.

**Strongest candidates retained for VICE audit:**
1. **UIA-first Windows interaction:** inspect whether native semantic control trees, invoke/toggle/select/focus/SetValue and value readback can fill a specific gap in VICE's current window/action APIs. Must be a small adapter behind the existing WindowsActionBroker and centralized policy—not a parallel agent.
2. **OCR and explicit selected-region screen understanding:** compare with existing VICE window, browser and screenshot capabilities. Use only on explicit user request; minimize captured context and define retention/transmission. No continuous screen capture by default.
3. **Fresh observation after every UI transition:** re-resolve current window/control after each step; short-lived observation IDs tied to HWND/PID/tree generation; verify each postcondition before continuing.
4. **User-input-aware cursor borrowing:** assess whether waiting for user inactivity and restoring cursor/focus can prevent interaction conflicts in the existing VICE executor.
5. **Streaming speakable-text filtering:** audit existing VICE TTS streaming for a small adapter that skips code, URLs, paths, tables and screen-only lines without altering the full transcript.
6. **Voice improvements are comparison-only:** compare its transcript wake matcher, dynamic noise-floor logic, transcription coalescing and Parakeet model against VICE's current listener on a common corpus. Preserve VICE's Core Audio endpoint identity/change/recovery and single capture owner. No new model/runtime without approval and target-device benchmarks.

**Not adopted:** Tauri/Node rewrite, second assistant/tool framework, unconditional provider changes, always-on screen capture, coordinate-first desktop control, regex-only safety policy, or Parakeet download/model replacement. Roamies' README notes that small vision models can read screens but often point inaccurately; VICE's Qwen3 4B text model must not be assumed to provide vision-grounded GUI operation.

**Important evidence boundary:** modules and tests were inspected from Roamies `main`; its test suite was not executed and no target-device acceptance was performed. The README/PRIVACY/AGENTS files are project-authored documentation, not independent validation. Source paths and confidence limits are detailed in the research document.

**Next VICE audits:** current app/window control and broker; existing UIA presence or absence; current browser DOM path vs native/canvas gaps; screenshot/region capture and privacy retention; typed action/policy/postcondition mapping; unseen-app tests across Win32/WinUI/WPF/Qt/Electron/custom canvas/elevated apps; UIA stale/control ambiguity/access failures; cancellation and rollback; Core Audio/wake/ASR lifecycle; TTS stream parsing.

**Implementation remains unapproved.** Documentation only: no VICE application source, tests, dependencies, models, runtime settings or database schema changed. No Roamies code copied, branch merged or PR created.


## Windows + Android baseline and security audit — Phase 1 (2026-12-18)

Preliminary source-level findings are recorded in **[the Windows + Android baseline/security audit](docs/refinement/audits/2026-12-18-windows-android-baseline-security-audit-phase1.md)**.

### Exact branch and validation baseline

- Refinement branch HEAD before this audit: `0fb8cea9092bb4b99b150ed4dd9b16a1c925a06c`.
- Source branch HEAD: `fa592135329b3f630cceef2c537140ab28e1daf8`.
- GitHub compare: refinement branch is 47 commits ahead / 0 behind; the comparison lists documentation additions, not source-code changes.
- Source commit `861288f2ed31012418caad10364aa62ada1d33e0` passed VICE v10 UI validation run #1168 (ID `50077616366`); the next manifest synchronization commit changes only the tracker and release manifest.
- Run #1168 was one Windows Python 3.12 job. It is not Android, physical-device, multi-version security-matrix or independent security acceptance.
- `README.md` and `CURRENT_STATE.md` cite older validation checkpoints and need reconciliation without deleting historical evidence.

### Verified security findings

- Ollama requests are restricted to exact loopback URLs and the HTTP session disables environment proxy inheritance. No hosted LLM API is configured in the inspected default path. Public web/browser workflows still make explicit outbound requests to public sites.
- Database encryption is explicitly opt-in and defaults OFF in both `config.example.json` and `vice/config.py`; standard SQLite is used unless enabled. SQLCipher + Windows DPAPI key protection exists but does not prove the user's live DB is encrypted.
- Legacy plaintext ZIP backups remain available while the DB is plaintext. Encrypted Scrypt + AES-256-GCM backups also exist.
- Windows ACL hardening for the pairing/TLS key and DPAPI key paths exists in current source; target-PC ACL verification is still pending.
- Companion server defaults to loopback. LAN binding is opt-in. Current protocol has TLS pinning, one-use pairing code, HMAC, timestamp/nonce replay protection, revocation, bounded workers and file transfer limits.
- Android paired token is encrypted with Android Keystore AES-GCM. Notification title/body history is stored in ordinary SharedPreferences and is not forwarded to PC in the current build.
- No MFA/biometric re-authentication flow was found in the inspected Android manifest, Gradle dependencies, client or UI. Pairing code + certificate pin is enrollment protection, not ongoing MFA.
- Android source currently supports pairing, local PC chat, on-device speech on supported devices, offline-only TTS selection, approved PC app launches, reports, local app launch/status, optional local notifications and bounded file transfer.
- SMS/WhatsApp, call logs, making/answering calls, AI call receptionist/transcription, alarms, silent/DND and laptop-initiated phone operations are not implemented in the inspected Android manifest/client/server.
- Android notification storage, physical Android build/pairing, MFA, database encryption-at-rest defaults, backup safety and external network egress remain priority audit items.

### New project-wide user requirements

The user explicitly set **privacy, security, MFA and zero mandatory cost as the highest project priorities**. These apply to Windows, Android, voice, messages, calls, transcripts, notifications, memory, backups and cross-device operations.

No paid APIs, subscriptions, cloud hosting or mandatory paid services may be introduced. Prefer local/open-source components. Carrier calls/SMS, connectivity, electricity and hardware may still incur normal external costs. No feature may weaken privacy or security to meet a capability request.

The expanded Android scope includes phone notifications, SMS/messaging, WhatsApp interactions, call history, alarms, silent/DND, call initiation/answering and an AI call receptionist that transparently speaks to callers and later provides a transcript/summary. All remain research/design requirements, not implemented capabilities.

### Status and next work

- This is **Phase 1 of the baseline/security audit**, not the completed audit and not a certification.
- No application source, tests, dependencies, configuration, models, runtime settings or database schema were changed.
- Continue source audit of data flows, storage/ACL/retention, backup and recovery, pairing/API tests, full Chat/Voice execution and approval flow, voice/audio lifecycle, workers/scheduler, dependency manifests and outbound network behavior.
- Then complete the Android security/capability feasibility study, MFA design, zero-cost dependency review, target-device acceptance plan and risk-ranked final roadmap.
- **Implementation remains NOT APPROVED / NOT STARTED.**


### Voice/audio privacy addendum (2026-12-18)

The Phase 1 audit was extended to `vice/voice.py`, `vice/asr.py`, `vice/wakeword.py`, `vice/core_audio.py`, `vice/voice_manager.py`, `vice/qwen_asr_worker.py`, `vice/supplied_ui/voice_engine.py` and the model setup scripts. Details are in the baseline/security audit report.

- Positive: Sherpa wake-word KWS is separate from full ASR, CPU/16 kHz, opt-in and uses the existing Core Audio capture owner. Qwen uses `local_files_only=True`; Parakeet uses local model paths. Android speech is on-device-only with no cloud fallback; Android TTS selects offline voices only. Qwen ASR and Piper TTS temporary WAVs are deleted in `finally` blocks. Voice benchmark WAV saving requires explicit `--save-audio`.
- **New P0/P1 risk:** Faster-Whisper is constructed from a model-name alias without a local-cache-only check or separate installation approval. Auto mode can fall back to it when Qwen/Parakeet are unavailable. If the model is not cached, upstream model download may occur on first use. Add installed-model-only behavior and an explicit user-approved install path; test with network disabled. No download was performed.
- **New P1 risk:** ASR and TTS temporary WAVs are deleted during normal completion, but abrupt process termination can leave audio files behind. Audit temp-directory ACLs and add safe, age-bounded stale-file cleanup after checking live-worker ownership.
- Existing tests cover PCM conversion, ASR fallback selection, wake endpoint changes and bounded retries, but do not prove offline-only Faster-Whisper behavior or physical HP Victus microphone acceptance.
- The user-reported Sherpa `a bytes-like object is required` exception remains unverified at its exact runtime boundary.

No source, test, dependency, model, configuration or runtime changes were made. Implementation remains unapproved.


### Repository hygiene and network-egress audit addendum (2026-12-18)

- `.gitignore` and `package_release.py` exclude runtime config, databases, backups, logs, model caches, browser profiles, credentials, private keys/certificates and temporary files from source packaging. Package hash/manifest checks are present.
- Inspected direct core/desktop/voice/Android dependencies contain no paid cloud-AI or analytics SDK. A complete transitive license/security audit remains pending.
- `runtime_logging.py` writes rotating local logs and states chat contents/secrets are not logged; every logging callsite and exception payload still needs review. Logs are not encrypted by this module.
- Public web reading/browser automation intentionally makes external requests. This must remain user-initiated, visible and bounded. The inspected default Ollama path is loopback-only and disables environment proxies; this is not proof every subsystem is offline.
- `validation.yml` defines broader Linux/Windows matrices, SQLCipher/DPAPI/ACL tests, pip-audit and CycloneDX SBOM jobs. Latest source run #1168 was the separate one-job Windows UI workflow and is not evidence those broader jobs passed on the current source SHA.
- See audit report sections 9–10 for voice data retention, Faster-Whisper potential implicit model download, temporary audio cleanup, packaging, logging and egress details.

No source implementation was changed. Audit remains IN PROGRESS and implementation remains unapproved.


---

## Master working document and session continuity

- Authoritative working charter: [docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md](docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md).
- This document must be read in full at the start of every VICE AI work session, before using this tracker or editing source.
- It consolidates the mission, Windows + Android scope, privacy/security/zero-cost requirements, existing architecture, confirmed audit findings, known limitations, reference-project decisions, test evidence boundaries, approval rules, and the required method for deciding, implementing and validating changes.
- It explicitly allows justified refactoring, replacement or redesign when needed, provided dependencies and callers are inspected, compatibility is preserved or deliberately migrated, and regression tests pass. Do not interpret preservation as a ban on architecture changes.
- Windows and the existing Android companion remain one coordinated refinement workstream. Cross-platform contracts and compatibility must be checked as capabilities evolve.
- The user explicitly authorized staged application source/test implementation on 2026-12-18. This is bounded by the roadmap and standing privacy/security/zero-cost/regression rules. Live database migration, user-data/runtime-default changes, model downloads, broad permission/LAN changes, paid/hosted services, CI execution, branch integration and release publication still require their own explicit approval.
- Session-start checklist, work-completion evidence checklist and document hierarchy are defined in the master document. Update both this tracker and the master document when durable decisions or status change.



## Windows data-flow and storage audit — Phase 2 (2026-12-18)

- Report: [docs/refinement/audits/2026-12-18-windows-data-flow-storage-audit-phase2.md](docs/refinement/audits/2026-12-18-windows-data-flow-storage-audit-phase2.md).
- Scope inspected: config/database, SQLCipher routing, key storage/ACL helpers, plaintext/encrypted backups and restore, logs, ASR/Piper temp audio, PDF/calendar/email/memory exports, privacy inventory and DB deletion categories.
- New P1 finding: `conversation_action_state` is omitted from both the chat deletion category and data inventory; existing chat-deletion tests do not cover it.
- New P1 finding: encrypted restore writes a plaintext SQLite stage to disk; crash/power loss can bypass finally cleanup.
- New P1 finding: managed storage inventory omits audio temp files, restore stage/rollback files and user-selected exports.
- Additional findings: logger ACL/retention/callsite review incomplete; memory/reminder JSON export can overwrite; config/backups/logs under application root create conditional sync-folder exposure.
- Positive controls and inspected test coverage are detailed in the report.
- Evidence boundary: source inspection only; tests not run; no user data, local device or actual Windows ACL inspected; no source code changed.
- Next: inspect SQLCipher migration/key rotation/recovery, all logger callsites, temporary-file producers, export/import entry points, deletion semantics and ACL test evidence.


## SQLCipher key lifecycle audit — Phase 3 (2026-12-18)

- Report: [docs/refinement/audits/2026-12-18-sqlcipher-key-lifecycle-audit-phase3.md](docs/refinement/audits/2026-12-18-sqlcipher-key-lifecycle-audit-phase3.md).
- Confirmed source controls: Windows DPAPI protected key, no plaintext fallback, fail-closed missing key, guarded staged migration, SQLCipher integrity/row-count validation, crash-recoverable rotation journal, encrypted recovery envelope.
- Gaps: key-rotation encrypted stage has no explicit ACL call; recovery file can be orphaned if rotation stops before DB/key commit; real Windows ACL/DPAPI, file-lock and power-loss acceptance pending.
- Tests inspected only; not executed. No live keys/database touched; no source changes.


---

## Comprehensive source-level audit — FINAL (2026-12-18)

- Final report: [docs/refinement/audits/2026-12-18-vice-complete-refinement-comprehensive-final-audit.md](docs/refinement/audits/2026-12-18-vice-complete-refinement-comprehensive-final-audit.md).
- Scope completed at source-review level: Windows architecture/AI/actions/browser/networking/data/backup/voice/workers; Android client/server/security/permissions/protocol; requested phone feature feasibility; dependencies/zero-cost review; CI/test evidence; target-device acceptance plan.
- Source-level comprehensive audit: **COMPLETE**.
- Runtime/device/security acceptance: **PENDING**. No tests were run in this audit; no Android Gradle build, live DB/key operation, model download or physical-device test was performed. This is not a security certification.
- No application source or test implementation was changed.
- Critical findings include DB encryption OFF by default and plaintext legacy backups; restore plaintext staging; chat action-state deletion/inventory gap; incomplete storage inventory and unbounded Windows notification/audit retention; unencrypted Android notification storage; no MFA/biometric step-up; implicit Faster-Whisper model-download risk; model discovery false-positive; Think toggle/model mismatch; API version not negotiated; no Android CI; no CI run on refinement HEAD; no current-SHA vulnerability/license scan.
- Android AI receptionist cannot be promised using ordinary public third-party APIs because call screening does not expose a general two-way call audio stream and CAPTURE_AUDIO_OUTPUT is privileged. Refer to official links in final report.
- Next phase: user review/approval of the roadmap. Proposed order: (0) CI + dependency/Android build gates; (1) P0 database/backup/restore protection; (2) data deletion/retention/inventory and MFA; (3) model/Think/ASR correctness; (4) Android protocol/security and on-demand notifications; (5) feasible Android utilities; (6) UI/workflow polish and target-device release acceptance.
- Historical Phase 2/3 "next audit" lists above are superseded by this final source-level audit. The remaining work is operational acceptance and implementation, not another broad source audit.


---

## Implementation progress — first bounded remediation (2026-12-18)

### DATA-DELETE-01 — conversation action state privacy deletion and inventory

- Finding: `conversation_action_state` was omitted from the chat deletion category and data inventory.
- Source change: added it to `_DATA_TABLES["chat"]` before conversation deletion, with explicit row-count reporting; added it to `data_inventory()`.
- Regression test: expanded `test_chat_privacy_deletion_includes_saved_conversation_summaries` to create action state and assert inventory, deletion count and post-delete absence.
- Files changed: `vice/database.py`, `tests/test_data_privacy.py`.
- Commit: `b44ab916bcb91d506e8c2ff31aa8771034e7556c`.
- Status: **IMPLEMENTED — TEST EXECUTION PENDING**. Not complete until focused and regression tests pass.
- No live user DB/config/key, Android device, model, dependency or permission was changed. CI execution is now automated for every push to `feature/vice-complete-refinement`.

### Automatic validation workflow

- Updated `.github/workflows/validation.yml` to trigger on every push to `feature/vice-complete-refinement`, while retaining pull-request validation for the existing target branches and manual dispatch.
- Workflow commit: `0e181de4f73d4e0afbab8cdd6b429f793a70ff3a`.
- The workflow uses the existing Linux Python matrix, Windows SQLCipher/DPAPI/ACL matrix, Windows Python 3.14 compatibility checks, dependency audits/SBOM generation, and Windows package/installer smoke tests.
- No application runtime defaults, user data, credentials, permissions or external services were changed.
- Push-triggered CI is authorized for routine commits on this refinement branch; no repeated manual approval should be needed.
- High-impact operations remain separately gated: live data/key migration, encryption-default changes, broad permission/network changes, paid/hosted services, merges, releases and deployment.
- Note: an open PR targeting one of the existing PR base branches may also receive a PR-triggered run for the same push. The concurrency group serializes runs but does not guarantee deduplication.

Next: inspect the automatically triggered run(s) for the latest branch HEAD and review all failures. Do not start the next dependent remediation until DATA-DELETE-01 focused and broader regression tests pass.


---

## CI failure analysis and corrective batch (2026-12-18)

- Latest pre-fix validation: run #1834, commit `76eeee6de63882e0b136a0dcd3383b9e545d8075`, failed.
- Confirmed regression-suite root cause: `requirements-core.txt` + `requirements-test.txt` omitted PySide6 even though several discovered tests import the supplied PySide6 UI and voice adapter unconditionally. The separate Windows Python 3.14 core job passed because it explicitly installed `desktop-requirements.txt`.
- Confirmed dependency-lock root cause: setuptools automatic flat-layout discovery treated the repository's `vice`, `assets` and `android` directories as competing Python packages while uv resolved the project metadata.
- The CycloneDX main-project step also ran after lock/export failure and attempted to audit a requirements file that had not been generated.
- Corrective changes committed on `feature/vice-complete-refinement`:
  - `a4acf13d7b4e466459d5dc36d65b30cc64a89604`: add the existing pinned PySide6 runtime to `requirements-test.txt`, which is the manifest used by all full regression jobs.
  - `522adfacad80fe862c2880bbe8e21b8cbfad52f3`: explicitly restrict setuptools package discovery to `vice*`; Android and assets remain handled by the source-package builder.
  - `cbf51794834fe0e066c48c94de207c7e74f03d66`: skip the main-project CycloneDX generation only when the dependency export file does not exist, avoiding a misleading secondary failure after an earlier lock/export failure.
- No application runtime defaults, user data, database/key state, model files, permissions, LAN exposure or paid services were changed.
- **Validation status: PENDING** on the final corrective HEAD. The first automatic run observed after the batch was queued against the first commit; the final HEAD still needs its own CI run. Do not mark the remediation or DATA-DELETE-01 complete until the exact final-SHA full matrix passes.


### CI corrective batch 2 — Qt/OpenGL runtime dependencies (2026-12-18)

- Run #1838 on `faf1a575940bb858c95726e6da480dbddbc5167b` confirmed that the dependency lock and both audit/SBOM jobs passed, but all platform regression jobs still failed on missing UI runtime dependencies.
- Linux Python 3.11–3.14: PySide6 import failed because the Ubuntu runners did not provide `libEGL.so.1`. This caused four import/smoke errors; the remaining suite executed (1,274 tests reported).
- Windows Python 3.11–3.14: the supplied UI import failed because the test environment omitted PyOpenGL, despite the canonical desktop requirements already declaring it. Two failures/errors were reported in each Windows full-suite job (1,324 tests reported).
- Corrective commits on this branch:
  - `8979bb5577f6a2faa85bdb117237ef880b104419`: add `PyOpenGL>=3.1.7` to `requirements-test.txt`.
  - `fbdaed4fec8a4430a155fb1e609cfd0f002b1af9`: align the project `tests` extra with PySide6 and PyOpenGL.
  - `4ff9d1967717980e3eca35096d5fd99ccc87ee7a`: install Ubuntu `libegl1` and `libgl1` before Linux Python regression tests.
- No UI implementation was changed; dependencies now reflect the supplied UI's actual import requirements. No user runtime, DB, keys, models, settings, permissions or network exposure were changed.
- **Validation pending:** the latest branch HEAD is `4ff9d1967717980e3eca35096d5fd99ccc87ee7a`; its exact-SHA CI result must be checked. Do not mark DATA-DELETE-01 complete until focused and full regression tests pass.

## Validation and remediation update — 2026-12-18

This section supersedes earlier pending-status notes for the items listed below.

### DATA-DELETE-01 — conversation action-state deletion and inventory

**Status: VALIDATED**

- The chat deletion path now includes `conversation_action_state`, including cleanup of legacy orphan rows.
- The privacy inventory includes the table.
- Regression coverage verifies the row is counted, deleted, and absent after chat deletion.
- Validated by VICE validation run #1843 on commit `a2cc254b76fe335eeb892f33344bc0ec556a86aa`: all 12 workflow jobs succeeded. The focused privacy test passed in the Windows Python 3.11 and 3.12 regression logs.

### P0 — encrypted restore staging

**Status: IMPLEMENTED AND CI-VALIDATED**

- Encrypted-database restore now validates the decrypted SQLite image in memory.
- The restore path rebuilds the database in an in-memory SQLCipher connection, exports it directly to an encrypted staging file, verifies SQLCipher integrity and table row counts, and only then atomically publishes the stage.
- Pairing credentials and replay-nonce rows continue to be removed from restored data.
- The plaintext-database compatibility path retains its existing file-based validator and behavior.
- In-memory validation errors for invalid/corrupt SQLite images are normalized to a clear `ValueError`.
- The implementation does not change the user's encryption setting, migrate a live database, rotate keys, or modify live user data.

Regression evidence on corrected commit `a002aa47e220b942cbe5552d599eb3f7f8a1266a`:

- `test_backup_database_bytes_are_validated_without_a_plaintext_stage` passed.
- `test_restore_restores_data_and_creates_encrypted_pre_restore_backup` passed.
- `test_encrypted_backup_and_restore_with_real_sqlcipher_driver` passed on Windows Python 3.11, 3.12, 3.13 and 3.14. The test inspects the staging file immediately before publication and confirms it does not have the plaintext SQLite file header.
- Full regression suites passed: 1,325 tests per Linux/Windows matrix job.
- VICE validation run #1853 completed successfully with all 12 jobs, including dependency audits/SBOM and Windows clean-install/installer smoke plus package generation: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50165834101
- CI artifact: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50165834101/artifacts/17169172626
- Artifact SHA-256: `600a1b9883dcc29a9af6880953d0c4e6e8dc6fda29c32c64d6f872d2042f9376`

**Acceptance boundary:** this is hosted-CI validation, not a physical-device installation or a power-loss test on the user's HP Victus. No live database, DPAPI key, encryption configuration, model, or device permission was changed. Keep live migration and any change to encryption defaults behind separate explicit approval.


---

## Encrypted-first Data Protection workspace — 2026-12-18

**Status: IMPLEMENTED AND VALIDATED on `2aaab54c870fdcdc91f9a19d708cac2163ea26f9`.**

- Added Tools → Data Protection to the supplied UI, using the existing background worker lifecycle.
- Encrypted `.vicebackup` creation is the default and uses a passphrase (12+ characters; confirmation required).
- Legacy plaintext ZIP export requires both a dedicated opt-in checkbox and a second warning/confirmation; it is disabled while database encryption is enabled and resets after an attempt.
- Restore requires selecting a listed backup, entering the passphrase, and confirming replacement of local VICE database history. Restore is blocked while chat/voice generation, dictation, background, browser or document tasks are active.
- Backup slash commands route to the Data Protection workspace rather than suggesting direct execution.
- Legacy ZIP creation now snapshots and assembles the archive in memory; only the explicitly requested final ZIP is written as plaintext. No hidden plaintext snapshot/archive/verification temporary files are created.
- Both restore paths validate database bytes in memory and avoid plaintext SQLite staging/rollback files.
- A private encrypted recovery archive is created before database replacement. Unlike normal backups, this internal archive retains the current pairing/replay state so rollback restores the exact prior database. It is stored separately from the ordinary backup list. If rollback itself fails, the encrypted recovery archive is preserved and its path is reported.
- Regression coverage includes explicit opt-in, encrypted pre-restore passphrase requirement, absence of plaintext temp files, injected restore failure/rollback, pairing-state preservation and real SQLCipher integration.

### Validation

- Run #1898: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50241797166
- Exact commit: `2aaab54c870fdcdc91f9a19d708cac2163ea26f9`.
- **All 12 jobs succeeded.** Linux and Windows full regression matrices (Python 3.11–3.14) each reported 1,332 tests; all four Windows real-SQLCipher jobs passed. Windows Python 3.14 compatibility, dependency audits/SBOM, clean-install smoke and Phase 1 package smoke also passed.
- Artifact: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50241797166/artifacts/17202273369
- Artifact SHA-256: `4f103602f8ba6e4bc85fab45b17add9532fecf933ecd9c9251aecdf078131565`.

**Not claimed:** physical HP Victus/Poco device acceptance, actual power-loss recovery acceptance, or security certification. No live database migration, encryption-default change, key rotation, model change, permission change or device action occurred. Internal encrypted recovery archives contain pairing state; retention/cleanup policy remains a follow-up.


---

## Implementation update — action verification and workflow recovery (2026-12-18)

### Batch 1 — application/Gaming Mode launch outcomes

- Commit: 40ec5843e1c32ca5b5973fe61f8013f1810f1c04.
- Change: Added string-compatible typed application-launch outcomes. Direct launch and Gaming Mode now require completed_verified; accepted_unverified is not reported as success. Multi-step plans preserve an uncertain state and stop later steps.
- Tests: Added executor, direct app launch, game launch, multi-step plan and recovery-classification regressions.
- Validation: Run #1902 passed Linux Python 3.11–3.14 and Windows Python 3.11–3.14 regression/security matrices; Linux and Windows dependency audit/SBOM jobs passed. Full suites reported 1,336 tests per matrix. Windows clean-install/Phase 1 package smoke was still running at this checkpoint.
- Status: Regression matrices passed; package smoke pending; physical HP Victus acceptance pending. ACT-006/ACT-007 and MODE-003 remain only partially addressed.

### Batch 2 — truthful workflow recovery assessment

- Commit: e3c6ec292c3b4320f29e5fa6c6520805c237289a.
- Change: Recovery command now reports actual disposition, status, step counts and safe next guidance; removed reliance on nonexistent recoverable/reason fields.
- Tests: Added command-level coverage for uncertain and failed workflows.
- Status: Exact-HEAD CI validation pending. Do not mark complete until the latest branch SHA passes.

### Current work discipline

- Continue on feature/vice-complete-refinement; do not integrate unrelated branches.
- Keep one bounded implementation issue active at a time. Run focused tests, full regression, Windows/Android compatibility checks where relevant, then update this tracker and the master working document.
- Preserve the existing architecture unless source evidence justifies a refactor. Keep the string-compatible result boundary for legacy consumers.
- No live database/key migration, encryption-default change, model download/switch, broad permission/network change, paid service, merge or release without its separate approval.
- Next: finish package smoke and exact-HEAD validation, then proceed to the next verified issue.


---

## Validation closeout and next issue — 2026-12-18

### Prior launch/recovery batches — validation completed

- Run #1902 passed on `40ec5843e1c32ca5b5973fe61f8013f1810f1c04`; all 12 jobs succeeded, including Linux/Windows regression matrices, dependency audits/SBOM and Windows clean-install/Phase 1 package smoke.
- Run #1903 passed on `e3c6ec292c3b4320f29e5fa6c6520805c237289a`; all 12 jobs succeeded. This validates the workflow-recovery response contract.
- Run #1904 passed on documentation HEAD `558f93ea33de7d5327072bcfc83c4cb78ee3a575`; all 12 jobs succeeded, including Windows package smoke.
- These results supersede the earlier checkpoint notes that described #1902/#1903 package or exact-HEAD validation as pending.

### Batch 3 — ACT-001 unsupported planner fallback

- Source commit: `5701581ca2c1a904af775375a1b0f31f1d9077fc`.
- Test syntax correction: `a05b8ca7d393fd18bce4f9340c0e6b9000fb4af4`.
- Change: a planner `unsupported` classification no longer becomes a generic failure. The original request falls through to ordinary chat for explanation or clarification. This path does not prepare an executable proposal; all action execution remains behind the existing validated plan and policy path.
- Regression: command-level test asserts the conversational response path is used and `prepare_task_plan` is not called.
- Exact-SHA validation: VICE validation run #1906 passed all 12 jobs on `a05b8ca7d393fd18bce4f9340c0e6b9000fb4af4`: Linux Python 3.11–3.14, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL, Windows Python 3.14 core compatibility, Linux/Windows dependency audit and SBOM, and Windows clean-install/Phase 1 package smoke.
- Every Linux/Windows full regression matrix reported **1,339 tests, zero failures**. The Windows clean-install package smoke also reported 1,339 tests and passed.
- Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50272056089
- Phase 1 test package artifact: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50272056089/artifacts/17216079038
- Artifact ID: `17216079038`; size: `1,974,314` bytes; SHA-256: `11ab65a54506fa91c97ff3c7ced4cabff536fb09c16a7f4ad87dcfda530f5704`.
- Status: ACT-001 partially implemented and CI-validated. A correct conversational fallback is tested; real-model answer quality and accurate unsupported-capability explanations remain acceptance work. No unsupported request is allowed to execute without a validated plan.

### Scope and acceptance boundary

- No model was downloaded/switched; no database, keys, user data, Android source, permissions, network exposure or runtime defaults were changed.
- No branch merge or release was performed. Hosted CI and disposable Windows installer smoke do not replace physical HP Victus/Poco acceptance.
- Keep ACT-006/ACT-007 and MODE-003 marked partial: only application/Gaming Mode launch verification is implemented, not all action families or the complete Gaming workflow.

### Next bounded issue

Proceed to ACT-003 (risk-based approval) only after a fresh source-level review of the current approval policy, all callers and tests. Preserve explicit approval for destructive, external, privacy-sensitive, ambiguous and other high-impact actions; do not weaken Emergency Stop or action provenance.

## ACT-003 — Risk-based window-action approval hardening (2026-12-18)

**Status:** IMPLEMENTED and CI-VALIDATED on source/test commit `d90b7c6d5adf82192d331aa3bf52568630112db3`. Physical HP Victus acceptance remains PENDING.

### Confirmed defect and decision

The shared approval policy could treat an explicitly requested `close` like a low-impact window-state change. A missing or unknown window-action verb could also fall back to generic window-action matching. The legacy Tkinter and PySide6 approval paths did not consistently pass the actual action verb into the confirmation decision.

The policy is now fail-closed for window actions:
- Only `minimize`, `maximize`, `restore` and `activate` may skip a second confirmation, and only when the current request explicitly matches both the action and exact target.
- `close` always requires confirmation, even when explicitly requested. The confirmation explains the possible unsaved-work prompt and states that VICE sends a normal close request rather than force-terminating the app.
- Missing, unknown or mismatched verbs/actions and mismatched targets require confirmation.
- Inferred plan actions remain gated. Emergency Stop behavior was not changed.

### Files changed

- `vice/permission_policy.py` — safe direct-action allowlist, strict verb matching, action-aware confirmation and close-specific reason.
- `main.py` — forwards the planned action and slash-command action to the shared policy.
- `vice/pyside6_app.py` — forwards the step action to the same policy and close-specific reason.
- `vice/supplied_ui/vice_backend.py` — makes `/permissions` accurately describe the conditional window-action rule.
- `tests/test_permission_policy.py` — exact-target/verb, close, missing/unknown action and confirmation-reason regressions.
- `tests/test_action_feedback.py` — close approval and safe low-risk plan voice-feedback regressions.
- `tests/test_supplied_ui_action_plan.py` — contract test that all desktop approval callers forward the action verb.

### Validation evidence

- Commit: `d90b7c6d5adf82192d331aa3bf52568630112db3`.
- GitHub Actions run [#1916](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50288693952): **12/12 jobs succeeded**.
- All eight Linux/Windows Python 3.11–3.14 regression matrices passed **1,343 tests each**. Windows Python 3.14 core compatibility also passed **1,343 tests**.
- The Windows clean-install/Phase 1 package job passed: clean install/import/config smoke, supplied-workspace imports, the neural-orb UI lifecycle smoke and the full **1,343-test** package regression suite.
- Linux and Windows dependency audit/SBOM jobs passed.
- Phase 1 package artifact: `vice-phase1-test-package-d90b7c6d5adf82192d331aa3bf52568630112db3`, ID `17223123075`, size 1,977,971 bytes, SHA-256 `b008f69f5a927699ff464193b18a9527a566a4a997204eeb0d56dc6a2fab4978`, expires 2027-03-18.
- Windows dependency audit artifact: ID `17222769780`, SHA-256 `645c9a786635164dc582294975292d52618c43503eb40036922fdbb0b50be0e7`.
- Linux dependency audit artifact: ID `17222388659`, SHA-256 `5b074e4f1233066ef3235cff00820bd016da1d6a58b98f317977ee303b4343d7`.

### Acceptance boundary and remaining work

CI and the disposable clean-install runner do not replace physical acceptance. On the HP Victus, still verify explicit close prompts, unsaved-document behavior, exact-target minimize/maximize/restore/focus, inferred multi-step actions and Emergency Stop with real applications. No merge, release, model download, runtime-setting change or physical-device test was performed in this batch.


## P0 — Quick/Auto/Think UI-state consistency (2026-12-18)

**Status: IMPLEMENTED; exact-commit CI-VALIDATED.**

### Confirmed root cause

The canonical supplied UI initialized with Think unchecked but set `response_mode="auto"`. Its Think toggle also mapped the unchecked state back to Auto. Auto intentionally enables extended thinking for complex requests, so turning Think off did not guarantee that Ollama received `think=false`. A failed model switch repeated the same incorrect reset. The shared router and Ollama payload already supported distinct Quick, Auto and Think behavior; the defect was in UI state mapping.

### Bounded correction

- Added `response_mode_for_think_toggle()` to the shared model router. Checked maps to Think; unchecked maps to Quick.
- The supplied UI now starts in Quick because its Think toggle starts unchecked.
- Turning Think off selects Quick, which never enables extended thinking, even for complex prompts.
- Failed model-switch recovery also returns to Quick.
- Explicit `VOICE_MODE:auto` remains a distinct supported choice; Auto can still select reasoning for complex requests.
- Toggle model selection now uses configured `reasoning_model` and `fast_model` names instead of hardcoded Qwen model identifiers. No model is downloaded, and the existing configured models are preserved.

### Regression coverage

- Pure model-router test covers both toggle states.
- Existing router tests continue to cover Quick, Auto and Think model/payload decisions.
- Supplied-UI contract test checks startup mode, toggle mapping, failed-switch fallback and preservation of the explicit Auto voice command.

### Validation gate

Run focused router/UI tests, then the full Linux/Windows Python 3.11–3.14 matrix, dependency audits/SBOM and Windows clean-install/package smoke on the exact implementation HEAD. Record exact test counts and package digest only after CI completes. HP Victus runtime acceptance remains separate and pending.


## 2026-12-18 — ACT-003 approval policy correction: sensitive work only

The earlier ACT-003 narrow window exception did not fully implement the user's product requirement. It left a blanket task-plan approval for routine low-impact plans and retained prompts for ordinary bounded local actions. This correction supersedes that narrow approval behavior.

Decision:
- Routine, explicitly requested and bounded local operations proceed without an extra confirmation: app launch; normal window close/minimize/maximize/restore/focus; file search/read and bounded copy/move/rename/folder creation without overwrite; ordinary volume/brightness/media controls; and ordinary explicit browser navigation/history.
- Closing a normal application uses its normal close request. Any unsaved-work prompt remains owned by that application; VICE does not add a redundant approval dialog.
- Sensitive, destructive, privacy-impacting, externally consequential, privileged, or ambiguous actions still require approval. Examples include recycle/delete, desktop capture/OCR, desktop typing/shortcuts where the active target can receive unintended or externally visible input, browser clicks/form entry/uploads/downloads, camera/microphone/screen sharing/meeting joins, messages/email/form submission/payment, software installation, browser trust/persistence changes, and unknown operations.
- Every planned step is evaluated independently against the current user request. A routine step does not inherit approval from another clause or from model output. A sensitive step still gets its own approval. Ambiguous target/provenance fails closed.
- Emergency Stop, one-use action-bound PolicyBroker proposals, target validation, configured-root restrictions, no-overwrite behavior and postcondition checks remain mandatory.

Implementation files:
- `vice/permission_policy.py`: expand explicitly requested low-risk operation set, include normal window close, preserve fail-closed behavior for sensitive/unknown operations, and ground low-risk actions in the actual request.
- `vice/supplied_ui/main_window.py`: remove the blanket approval dialog for an all-low-impact plan; evaluate every step and prompt only for sensitive or ungrounded actions.
- `tests/test_permission_policy.py` and `tests/test_supplied_ui_action_plan.py`: regression coverage for routine operations, sensitive operations, exact target/provenance, and normal window close.
- CI validation is pending for the exact implementation SHA. Physical Windows acceptance remains pending.


### Approval correction — first CI feedback and follow-up

- Exact-SHA run #1919 on `a144b3937f8389b659a93ac2430cb7e0418d183b` exposed three stale expectations and eleven test errors in the newly added routine-action tests. The errors were caused by a missing test import; the failures were stale expectations that normal close and bounded rename still require approval, plus the voice feedback layer still describing every low-risk plan as awaiting review.
- Corrective follow-up removes the blanket voice-plan approval response, preserves approval messages for sensitive steps, updates the old policy expectations and imports the shared request checker.
- Run #1919 is not a passing validation. The next exact-HEAD CI result is required before this policy correction can be marked validated.


### Explicit workspace actions — remove duplicate approval prompts

- The browser workspace's Open/Navigate, Back/Forward/Reload and Close Session buttons are themselves explicit user actions. They now consume their bounded one-use PolicyBroker proposals immediately after validation instead of presenting a second approval dialog. Domain allowlisting, page clicks, form entry, sensitive search queries, session persistence and profile deletion remain gated. Ordinary public search queries execute directly; queries containing credentials, account/medical identifiers, contact details or similar sensitive content still require approval.
- Selecting a file and pressing Read Selected Document is the explicit authorization for a bounded local read. The document workspace now consumes its one-use, configured-root-validated read proposal immediately and hides the redundant Approve/Reject controls. Emergency Stop still clears loaded document content and blocks further reads.
- Browser/document service tests now cover the direct-action and sensitive-action boundaries. Exact-HEAD CI remains pending.


### Legacy command surface alignment

The legacy Tkinter command surface now passes explicit-user-intent provenance for direct volume/brightness commands, bounded file copy/move/rename/folder operations, selected-file preview and local file summarization. Sensitive operations such as Recycle Bin moves, desktop typing/shortcuts and external submissions remain approval-gated. The canonical supplied UI remains the normal startup path.


### Voice response regression correction

- Run #1922 exercised 1,349 tests per Linux Python matrix. The shared policy and browser/document workspace tests passed; one stale voice-feedback assertion still expected the old blanket review prompt for an explicit Notepad launch.
- Updated that expectation to the new direct-action progress response. The run's remaining platform jobs were still in progress at the time of this note; exact latest-HEAD validation is pending.


### Desktop input risk refinement

Ordinary text entry and allowlisted keyboard shortcuts no longer require blanket confirmation when the user explicitly names the exact currently active local application, the exact text/shortcut, and the operation is not sensitive. Sensitive content and external/privileged targets (browsers, mail/chat, payment/banking, terminals/command shells) remain approval-gated; Enter and shortcuts outside the safe direct allowlist remain gated. The one-step-only task planner rule, active HWND/PID binding, focus revalidation and bounded keyboard allowlist remain intact.


The legacy task planner also now evaluates desktop typing/shortcut intent against the active window title and exact input before deciding whether an approval is needed. It follows the same local-target/sensitive-content boundary as the supplied UI.


Desktop input contract tests now verify that the action planner exposes the exact text or shortcut separately from the active window title, allowing the shared risk policy to verify both before bypassing confirmation.


The desktop-input sensitive-target matcher also covers cloud document/storage apps and password managers (Google Docs/Sheets, Notion, OneDrive, SharePoint, Dropbox, 1Password, Bitwarden, LastPass and KeePass) in addition to browsers, messaging, banking, payment and terminal targets.


Browser workspace approval is now risk-aware at the element level: a verified, allowlisted anchor link is treated as ordinary navigation and executes directly; buttons and controls without a validated link destination still require approval because they may submit or mutate external state.


Bounded copy/move/rename actions now require both the source and destination to be explicitly present in the same user-request clause before the confirmation can be skipped. A destination inferred only by the model or carried from conversation context remains approval-gated.


Verified anchor navigation is additionally screened for consequential link labels/paths (delete, sign-out, purchase, payment, submit, download, export, reset, permission changes and similar actions). Those links remain approval-gated even when their URL is allowlisted.


A source review caught and corrected a metadata wiring issue before validation: the supplied UI now carries the original TaskStep text/shortcut in `input_text`/`shortcut`, separately from the active window title stored in `target`. This is required for exact content-and-destination provenance checks.


Voice feedback now reads the exact text/shortcut fields from task-plan metadata, so it applies the same desktop-input sensitivity decision as the UI instead of incorrectly announcing approval for a safe local action.


The legacy task executor now recomputes desktop-input authorization against the actual one-use proposal target after the broker captures the active window identity. This closes a focus-change race between the initial intent check and proposal creation.


A final static review corrected the routine-action test matrix so all cases carry an explicit destination/action slot; file mutations use it for source-and-destination verification, while unrelated low-risk actions pass an empty slot.


The legacy action-plan source contract was updated to assert the new target-aware desktop input provenance rather than the superseded destination-only argument.


### Validation queue correction

The refinement-branch workflow now cancels an in-progress run when a newer commit arrives on the same ref. This prevents a superseded Windows package/installer job from holding the only active slot while the current HEAD waits pending. The latest commit still receives the complete matrix; cancelled older-SHA runs are not treated as validation failures.


The read-only `/permissions` response was updated to match the implemented sensitive-only policy, including the exact-target window, local desktop-input, bounded file-operation and conditional browser exceptions. This is a display-text correction only; it does not alter authorization decisions.


## P0 — Truthful Ollama model inventory (2026-12-18)

**Status: IMPLEMENTED; focused and exact-HEAD CI validation pending.**

### Confirmed defect
`OllamaManager.discover_models()` inserted the configured model into the installed-model list even when Ollama's `/api/tags` response contained no models. The UI also treated a falsey model list as equivalent to an unreachable server, so a reachable server with an empty inventory was not distinguishable from a connection failure.

### Bounded correction
- Added `OllamaClient.model_inventory()`, which reports server reachability separately from the server-reported installed model names.
- A valid empty `/api/tags` inventory is now represented as reachable with zero installed models.
- Transport failures and malformed inventory payloads are represented as unreachable/unavailable, not as a valid empty inventory.
- Preserved `available_models()` as a compatibility API returning the installed-name set.
- `OllamaManager.discover_models()` now uses the structured inventory and never inserts the configured model into the installed list.
- The supplied UI now distinguishes unreachable Ollama, reachable-but-empty inventory, and a configured model that is not installed. It retains the configured setting without falsely presenting it as installed.
- No model download, configuration change, database change, or model switch was performed.

### Regression coverage
Added `tests/test_ollama_model_inventory.py` covering reachable empty inventory, installed inventory, unreachable server, malformed response, configured-but-missing model, and unreachable inventory through the manager.

### Changed files
- `vice/ai.py`
- `vice/supplied_ui/vice_backend.py`
- `vice/supplied_ui/main_window.py`
- `tests/test_ollama_model_inventory.py`

### Validation gate
Focused tests and the complete branch CI/package workflow must pass on the exact implementation HEAD before this batch is marked CI-validated. Physical HP Victus verification of the installed and loaded model inventories remains pending.


### Model-state completeness addendum

The implementation was extended to cover all five requested distinctions without causing a model load or inference request during discovery:

- **Server reachability:** derived from the `/api/tags` inventory request.
- **Installed models:** only names actually returned by Ollama `/api/tags`.
- **Configured model:** reported separately and checked case-insensitively against the installed inventory.
- **Currently loaded models:** queried independently from `/api/ps`; failure is shown as unavailable rather than as an empty loaded list.
- **Inference readiness:** never inferred from installation or configuration. Discovery reports `not_probed` for an installed configured model, `not_installed` when it is missing, and `unavailable` when Ollama cannot be reached. A successful real inference is the evidence required to call it ready.

The supplied UI presents installed and loaded counts, configured-model mismatch, and the unverified inference-readiness state. The discovery path does not warm up, load, download, or switch a model.


### Quick/Auto/Think validation closeout

- Exact implementation commit: `59e7541f45276a2373ad80a0376ceda2f55d65a8`.
- Exact-commit validation run #1918 (run ID `50293457898`): all 12 jobs succeeded.
- All eight Linux/Windows Python 3.11–3.14 regression matrices, Windows Python 3.14 core compatibility, Linux/Windows dependency audit and SBOM, and Windows clean-install/Phase 1 package smoke completed successfully.
- Phase 1 package artifact ID: `17226247482`.
- This CI result validates the committed source and package smoke; physical HP Victus acceptance remains pending.


## Exact-HEAD validation closeout — Run #1951 (2026-12-18)

**Validated commit:** `94f718bf76bebbdd7c3b1e9d1123b6a3856b9565`  
**Branch:** `feature/vice-complete-refinement`  
**GitHub Actions run:** [#1951](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50303495436)  
**Result:** 12/12 jobs successful.

### Regression evidence
- Linux Python 3.11, 3.12, 3.13 and 3.14: **1,370 tests passed in each matrix**.
- Windows Python 3.11, 3.12, 3.13 and 3.14 SQLCipher/DPAPI/ACL matrices: **1,370 tests passed in each matrix**.
- Windows Python 3.14 core compatibility: passed.
- Windows clean-install Phase 1 package smoke: passed, including installer execution, imports, neural-orb lifecycle test and packaged-source regression suite (**1,370 tests**).
- Linux and Windows dependency audits and CycloneDX SBOM generation: passed.

### Package evidence
- Phase 1 package artifact ID: `17230482510`.
- Size: `1,996,172` bytes.
- Uploaded artifact SHA-256: `05a33bb5efd5754d88643364c8ac74d9fa48315d798e1c78d8c3f579e32636fd`.
- [Download/view package artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50303495436/artifacts/17230482510).

### Work-item status updated by this exact-HEAD run
- Truthful Ollama model inventory and five-part model-state distinction: **CI-validated**.
- Sensitive-only approval policy refinement and aligned UI/workspace/legacy/voice paths: **CI-validated**.
- Quick/Auto/Think correction: separately exact-commit validated by run #1918; retained.
- Earlier privacy, encrypted restore, Data Protection, action-outcome, workflow recovery, unsupported-planner and initial approval batches retain their own exact-SHA evidence recorded above.

CI validates automated source behavior and disposable Windows packaging only. HP Victus physical acceptance and Poco X6 Pro/Android acceptance remain outstanding. No live user DB, configuration, key, model installation, Android device, branch merge or release was performed by this validation.


## VOICE-01 — Prevent implicit Faster-Whisper model downloads (2026-12-18)

**Status: IMPLEMENTED; exact-HEAD CI validation pending.**

### Confirmed defect
Faster-Whisper was initialized directly from a model alias (for example, `small`). Upstream model resolution can download missing model assets on first use. Auto ASR could reach this fallback when Qwen3-ASR or Parakeet was unavailable, creating an implicit network transfer and potentially large model download during ordinary voice use.

### Bounded correction
- Faster-Whisper model aliases now resolve through Hugging Face Hub with `local_files_only=True`.
- A cache miss returns an actionable unavailable error; VICE does not initiate a model download.
- A user-provided local model directory is accepted only when it contains the required `model.bin` and `config.json`.
- The resolved local directory, not a remote alias, is passed to `WhisperModel`.
- Existing CUDA-to-CPU fallback, in-memory model cache, Qwen/Parakeet routing and ASR selection remain unchanged.
- An explicit setup workflow remains the route for a user-requested model installation; this change does not run it.

### Changed files
- `vice/voice.py`
- `tests/test_voice.py`

### Regression coverage
Added tests for cached alias resolution in local-only mode, cache miss without constructing a recognizer, explicit local-directory use, and rejection of incomplete local model directories. Existing ASR routing tests continue to cover Qwen/Parakeet/Faster-Whisper fallback selection.

### Implementation commits
- `ef683ea6ca8cb7b6a8bdf80060d64c6891b49b69` — initial local-only model resolution.
- `99133500d40daa041afb95b7fcd3b21124304015` — preserve in-memory cache behavior and reject malformed paths.
- `b500b1845e9a5651ea3dfec39706eb395dd4e7cd` — offline model-resolution regression tests.
- `107b73c5d8521b0bb37f2a0e1bf8d465585f9a21` — test import correction.
- `1aefcaf830169c589d9b282fa001e6b50fe56776` — resolve the cached model once before CUDA/CPU fallback, avoiding repeated cache probes.
- `d4f7fe8aef8a169a746815d5096b3383fd09a8f0` — assert Auto mode performs one local-only cache lookup and does not construct a recognizer on a miss.

No model was downloaded, no model/configuration was changed, and no live user data was touched. Focused and full CI validation are pending for the latest branch HEAD. Physical HP Victus microphone/ASR acceptance remains pending.


## Reference-project source comparison — 2026-12-18

Completed a targeted comparison of the two previously supplied public repositories against the actual current VICE refinement-branch source:

- Roamies: https://github.com/KenKaiii/Roamies
- OpenUltron: https://github.com/codeWithNitish01/OpenUltron

Detailed report: `docs/refinement/research/2026-12-18-reference-projects-current-vice-source-comparison.md`.

**Verified current VICE equivalents:** Sherpa-ONNX KWS wake detection; shared microphone ownership and Core Audio endpoint mapping/recovery; Silero VAD/adaptive RMS capture with dynamic noise-floor and 300 ms pre-roll; existing Qwen3-ASR/Parakeet/Faster-Whisper routing; basic local TTS text cleanup; shared EmergencyStopCoordinator and visible cancellation controls; per-action execution verification; local fast paths for curated websites and explicit single/compound app launches; inventory-driven app resolver and verified HWND/PID references.

**Genuine gaps/candidates:** no semantic Windows UI Automation tree was found in the inspected VICE executor path; existing screenshot-to-file and OCR-from-image actions do not establish live selected-region screen context; current TTS formatting is simpler than Roamies' streaming speakable-text parser. These are candidates for focused design, not implemented features.

**Do not duplicate/rebuild:** wake-word detector, microphone manager, ASR provider stack, cancellation manager, command router, application alias system, scheduler or assistant architecture. Retain Sherpa KWS and Core Audio; benchmark wake behavior rather than replacing it. Measure remaining deterministic fast-path gaps before adding routing.

**No external code was integrated.** No Roamies/OpenUltron source, Tauri/Rust/Node stack, Pilot agent, model, dependency, app code, tests, runtime configuration or database schema was added or changed by this comparison. No model download, microphone/screen capture, branch merge or main-branch change occurred.


## P0 source re-check — avoid duplicate implementation (2026-12-18)

A fresh read of the current branch source confirms that two P0 corrections previously listed as planned are already implemented in this branch:

- **Quick / Auto / Think:** `vice/supplied_ui/main_window.py` initializes the Think-off state as `quick` and `_toggle_think()` uses `response_mode_for_think_toggle()`; `vice/model_router.py` keeps Quick deterministic, Think explicit, and Auto adaptive. `tests/test_model_router.py` covers these mode semantics. Do not reimplement this work.
- **Truthful model discovery:** `OllamaManager.discover_model_state()` in `vice/supplied_ui/vice_backend.py` reports reachability, actual installed models, configured model, whether it is installed, loaded models when observable, and an inference-readiness state. It does not add a configured-but-missing model to the installed inventory. Further acceptance depends on the current CI run and target-device testing.
- **Gaming launch verification:** `WindowsActionBroker.launch_game()` requires a structured `ActionExecutionResult` and returns failure for accepted-but-unverified launches. `ViceMainWindow._prepare_and_launch_game()` proceeds only when the broker reports success; failure attempts model recovery. The UI workflow still needs regression/CI and target-device acceptance.

These are source-audit findings, not new changes in this session. The remaining work is to verify the exact current tests/CI and physical-device behavior, then update the catalogue status without treating source presence as completion.


## Approval policy correction — restore the finalized decision (2026-12-18)

A previous update incorrectly reinstated an older narrow rule requiring confirmation for every window close. This contradicted the user's later accepted risk-based policy. The mistake is corrected: ordinary explicitly requested app open/switch/focus/minimize/maximize/restore/close actions do not require an extra confirmation. Confirmation remains required for genuinely high-risk actions (sensitive/private data, destructive changes, privacy/security changes, privileged operations, external consequential actions such as sending/submitting, and other materially risky operations). Missing/unknown verbs, ambiguous or inferred actions, and mismatched targets must not inherit authorization; they remain gated because the request cannot be safely matched, not because all close actions are sensitive.

Restored the exact policy and regression-test file contents from the finalized accepted baseline commit `244a8d83f489dd196263d9416b6e2e71f02b8ae5`:
- `vice/permission_policy.py` again includes `close` in `SAFE_DIRECT_WINDOW_ACTIONS`.
- `tests/test_permission_policy.py` again verifies explicit `close Chrome`, `close Notepad` and `close VICE` do not trigger a redundant approval, while wrong-target and mismatched-action cases remain gated.

Restoration commits: `75d609348bcfeebbd7e6a4488a8f0edba7c00a0b` (policy), `94a8fc101519e92e09eab6f81f941e233e343f6b` (tests). The prior incorrect close-confirmation commits are superseded and must not be treated as the intended policy. Fresh focused tests and CI on the corrected HEAD remain pending.


## Approval boundary — durable clarification (2026-12-18)

**Governing rule:** Do not require approval for routine, explicitly requested, bounded and target-verified computer operations. Require action-specific approval for genuinely harmful, destructive, sensitive, privacy/security-impacting, privileged or externally consequential operations.

- **Direct, no redundant prompt:** open/launch, close, minimize, maximize, restore, focus/activate/switch ordinary windows; normal browser navigation; normal save to a safe destination; local search/read/preview; folder creation; bounded copy/move/rename with explicit source/destination and no overwrite; routine reversible media/settings controls; clearly understood routine non-security prompts.
- **Approval required:** permanent/bulk deletion, wipe/reset/format/uninstall, destructive overwrite/replacement, discarding unsaved work, sensitive data access/disclosure/export, permission/security/privacy changes, privilege elevation, installation or execution of untrusted content, camera/mic/screen sharing or meeting joins, external messages/submissions/uploads/purchases/payments, and broad or hard-to-reverse system changes.
- **Important distinctions:** “Save” does not authorize overwrite, deletion, upload or sharing. “Accept/Allow/Yes” is not automatically safe; inspect the consequence (permissions, privilege, installation, external commitment, etc.). “Clean up” does not authorize permanent or bulk deletion. A normal move to Recycle Bin may be treated as reversible only for an exact, explicitly requested item; permanent/bulk deletion stays gated.
- **Ambiguous/inferred/mismatched action or target:** clarify or block. Never infer a destructive action from context, and never let approval for one target/action authorize another.
- **Mixed plans:** execute harmless verified steps directly and request approval only for risky steps. Confirmation text must name the exact action, target and consequence.
- **Tests required:** paired tests for direct ordinary window controls and normal save versus gated permanent/bulk delete, overwrite, security/permission prompts, privilege elevation, sensitive disclosure and external submission. Cover shared broker, supplied UI, voice, legacy UI and Android surfaces where applicable.
- This is a durable clarification of the accepted sensitive-only risk policy. It does not change the finalized decision that explicit ordinary close/minimize/maximize/restore/focus operations do not require redundant approval. Future changes to this boundary require explicit user authorization.

Full governing explanation and decision procedure: docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md, section “Durable approval boundary — ordinary controls vs harmful/consequential actions”.


## Approval-boundary check and CI closeout — 2026-12-18

- Re-read current `vice/permission_policy.py`, `tests/test_permission_policy.py`, `vice/policy.py`, `vice/task_planner.py`, `vice/agent.py`, the supplied UI broker and relevant task-plan tests.
- Confirmed explicit exact-target close/minimize/maximize/restore/focus remains direct; unknown/mismatched actions remain gated.
- Confirmed file proposals refuse overwrites; recycle operations are approval-gated and move only to Recycle Bin; permanent deletion is not a supported planner operation.
- Confirmed browser state-changing controls, external submissions/messages/payments, uploads/downloads, screen capture/OCR, installation and permission-sensitive actions remain gated.
- Exact branch CI: [Run #1979](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50329448978), 12/12 jobs succeeded, including Linux/Windows Python matrices, Windows SQLCipher/DPAPI/ACL, dependency audits/SBOM and clean-install package smoke.
- Exact tracker commit validated: `7e83535483ba4421906082370b900fe66f441cf2`.
- Physical HP Victus acceptance remains pending. Native OS permission/installer prompts not explicitly represented by a supported action must remain blocked rather than auto-accepted.
- No source behavior was changed during this verification.

The detailed governing rule and evidence limits are in `docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md`, section “Approval-boundary validation closeout — Run #1979”.


## VOICE-01 — exact-HEAD CI validation closeout (2026-12-18)

- The cache-only Faster-Whisper implementation commits through `d4f7fe8aef8a169a746815d5096b3383fd09a8f0` are ancestors of validated commit `7e83535483ba4421906082370b900fe66f441cf2` (18 commits ahead; no source changes between the VOICE-01 implementation commit and this validation head).
- GitHub Actions [Run #1979](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50329448978) completed successfully: **12/12 jobs passed**.
- The run includes Linux Python 3.11–3.14, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL regression, Windows Python 3.14 compatibility, Linux/Windows dependency audit and SBOM, and clean-install/package smoke.
- Therefore VOICE-01 is **SOURCE-IMPLEMENTED + CI-VALIDATED**. Do not mark real-world ASR quality or voice hardware acceptance complete: HP Victus cache-hit/cache-miss behavior, offline operation, CUDA/CPU fallback, headset changes and microphone/ASR quality remain physical acceptance items.
- No model was downloaded and no model/configuration/runtime data was changed.

### Next bounded work item

Proceed with DATA-11: complete logger callsite/data-sensitivity and retention/ACL audit before changing logging behavior. Map the actual logging module and every callsite first; redact secrets/private content at source, preserve actionable diagnostics, and add tests. Do not change log retention defaults or migrate log locations without explicit review.


## DATA-11 — runtime logging privacy correction (2026-12-18)

- Located the actual logger at `vice/runtime_logging.py`; earlier guessed logger paths were not present. The application configures a named `vice` logger with a local rotating handler at `logs/vice-runtime.log`.
- Audited the active runtime logging callsites in `main.py`, `vice/voice.py` and `vice/pyside6_app.py`. The top-level uncaught-exception hook already omitted exception messages and locals. Voice warnings interpolate exception strings, and PySide6 `logger.exception` calls could previously emit exception messages/traceback details.
- Added a privacy formatter that sanitizes rendered messages for common credential fields, bearer tokens, URL credentials/query strings and user/local filesystem paths. Exception output retains the exception class but omits exception messages and traceback details. Formatting uses a copied record so other handlers are not mutated.
- Added focused tests for secret/path redaction, exception-message suppression, record immutability and unchanged rotation settings.
- Preserved the existing log location and retention: 1,000,000-byte rotation threshold, three backups. No retention or storage migration was made.
- Evidence limitation: source confirms rotation configuration, not effective Windows ACLs on the user's machine or actual deployed folder inheritance. Physical HP Victus ACL/permissions acceptance remains pending. Diagnostics report generation is a separate user-visible surface and was not changed in this runtime-logging patch.
- Implementation commits: `6be748325a4886b2791f3dda8f1295a23c4d10e1` (logger) and `c4eddb4dbc577077ac49c8a15e28cbc1c8019198` (tests). CI validation pending; do not mark DATA-11 complete until the focused tests and exact-HEAD CI pass.


### DATA-11 CI failure and correction — 2026-12-18

- First exact-HEAD run [#1987](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50336744904) failed: one new redaction test exposed over-escaped regular-expression and replacement patterns. The same focused test failed in Linux and Windows matrix jobs; dependency audit/SBOM jobs passed. No unrelated regression was identified in the captured logs.
- Corrected the regex/replacement escaping and changed the Windows-path test fixture to use a realistic single-backslash path. Tests were strengthened, not relaxed.
- Correction commits: logger `c84d90bb098a50d92a1d0805e70442625e960214`; test `2e898fbf4be3821628f5e681f96017e56e975ac8`.
- Re-run exact-HEAD CI is pending. DATA-11 remains implementation-in-progress until the focused test and full CI pass.


## DATA-11 diagnostics privacy and regression-test correction — 2026-12-18

- Run #1993 exposed a remaining assertion mismatch in the logging regression: the formatter correctly redacted the complete Authorization=Bearer ... value as Authorization=[REDACTED], while the test incorrectly expected the inner bearer marker to remain. The test now asserts the correct complete-field redaction and separately exercises a standalone bearer token. This preserves, rather than weakens, the privacy requirement.
- Extended diagnostics privacy protection in vice/diagnostics.py: every report detail passes through the shared runtime redactor; database reports no longer include the database path; configuration, Ollama, database and voice exception branches now emit actionable generic messages instead of exception payloads; voice report details suppress microphone/output device names and model paths while retaining readiness and recovery guidance.
- Closed both user-visible diagnostics exception fallbacks: the legacy /diagnostics command and supplied PySide6 diagnostics worker now show a generic safe failure message instead of raw exception text.
- Added regression coverage for path/credential redaction, device/model-path suppression, and realistic single-backslash Windows paths. Existing readiness statuses, optional-capability classification, installer guidance, SQLCipher safety guidance, local-only Ollama checks, and report-copy behavior are preserved.
- Commits: logging assertion 07d8ffc5; diagnostics source 7413c676; diagnostics tests db9770c9 and fixture correction 21be962d; legacy fallback afa72d7a; supplied UI fallback 842f0de8.
- Exact latest validation: Run #1999 (https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50345766339), triggered for commit 21be962db8065708e83dc518622b2cc341df14a5; pending at this note. DATA-11 remains implementation-in-progress until all required jobs pass. HP Victus log-folder ACL verification remains a physical acceptance item.


## DATA-11 — exact-HEAD CI closeout (2026-12-18)

- **Status:** source-implemented + CI-validated; physical Windows ACL acceptance remains pending.
- Exact validated commit: `fa4628e35d6b416aef9dbf26b865412f86ec365c`.
- [GitHub Actions Run #2004](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50346302359): **12/12 jobs passed**.
- Coverage: Linux Python 3.11–3.14 regression, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL regression, Windows Python 3.14 core compatibility, Linux/Windows dependency audit and SBOM, and Windows clean-install/package smoke.
- The passing run includes logger redaction corrections, diagnostics report privacy and safe exception fallbacks, plus the runtime failure test fixture correction. Run #2003's lone failure was test setup: the local DB file was absent, so the intended DB failure branch did not execute. The fixture now creates it; no privacy assertion was relaxed.
- Preserved log path and rotation (1,000,000-byte threshold; three backups). No retention/storage migration, model download, live DB/config change, merge or main update.
- **Still required:** verify effective/inherited ACLs and permissions for the actual runtime log directory on the HP Victus. CI ACL jobs do not substitute for this physical check.


## Windows data-flow/storage audit — follow-up closeout (2026-12-18)

- Source mapping advanced through SQLCipher migration/key rotation/recovery, browser persistence, config atomic writes, document/productivity exports, user-data transfer, companion file transfers, database deletion categories, storage inventory/deletion and Windows ACL callsites.
- Findings and source evidence are recorded in `docs/refinement/audits/2026-12-18-windows-data-flow-storage-audit-phase2.md` §8.
- Confirmed gaps: user-data JSON export can overwrite; calendar/email exports use check-then-write; user-data import is not transactionally atomic; browser settings and phone upload can leave temp artifacts after a crash; recovery archive names are not fully covered by inventory/deletion; inventory omits transfer/export/temp/recovery paths; explicit ACL hardening is limited to DPAPI key and TLS material in reviewed paths.
- Confirmed positive controls: encrypted backups use Scrypt + AES-GCM and exclusive creation; legacy plaintext backup requires explicit opt-in + warning; restore requires confirmation and creates encrypted pre-restore protection; upload publication avoids overwrite; DB deletion includes action state, task workflows and paired-device nonces.
- The earlier action-state deletion gap and encrypted restore plaintext-stage concern are superseded by prior fixes; see the audit report for evidence and corrected disposition.
- Windows storage source audit is sufficiently mapped to advance to the companion-server end-to-end audit. Physical HP Victus ACL and power-loss acceptance remain pending. No application source/tests, live DB/config/key, or branch/main state was changed.


## Companion server audit — source review (2026-12-18)

- Reviewed server, pairing, TLS, Android client and route/primitive tests; detailed findings in Phase 2 audit report §9.
- Confirmed loopback default, explicit LAN opt-in warning, TLS 1.2 minimum, Android SHA-256 certificate pin, HMAC + timestamp + nonce, persistent replay prevention, pairing attempt limits, 8-worker production bound, per-device chat throttle, device-scoped expiring app-launch approvals, authenticated file transfer and server-side revoked-device rejection.
- Gaps: non-chat routes lack per-device rate/quota limits; production bounded server and graceful shutdown are not tested; malformed HTTP/body cases lack integration coverage; some endpoints return raw exception details; cert rotation is not tested and does not revoke paired-device tokens; Android local unpair does not revoke server-side device; no end-to-end pin-mismatch/re-pair/revoke tests; Windows Firewall/LAN behavior unverified; upload storage lacks cumulative quota and crash-left temp cleanup.
- Source/test inspection only; no tests run, no live LAN/Android tests and no source code changes. Continue to the Windows Chat/Voice request-path audit after documenting this stage.


## Chat/Voice cancellation audit — 2026-12-18

- Audit report: `docs/refinement/audits/2026-12-18-windows-data-flow-storage-audit-phase2.md` §10.
- Master continuity record: `docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md`, “Chat/Voice cancellation audit checkpoint”.
- Source files inspected: `vice/supplied_ui/vice_backend.py`, `vice/task_planner.py`, `vice/ai.py`, `vice/agent.py`, `vice/cancellation.py`, and current planner/pairing tests.
- Confirmed safeguards: shared Chat/Voice broker; response-stream cancellation; checks before execution steps and before action start; combined request/Emergency Stop event for approved execution; pending-plan rejection on cancellation; uncertain state on explicit verification failure.
- **CHATVOICE-01 P0 — OPEN:** structured task-planning `chat_json` call does not receive Stop cancellation; no cancellation recheck before plan preparation.
- **CHATVOICE-02 P1 — OPEN:** generic exception handling can label interruption after a possible side effect as failed rather than uncertain.
- **CHATVOICE-03 P1 — OPEN:** uncertain status is persisted in some failure paths but filtered out of the planner's bounded prior-plan context; preserve it as untrusted context and prohibit automatic replay.
- No application source or tests changed in this audit/documentation update. The three items are not counted as fixed.

### Next implementation batch (ordered)

1. Make structured planning cancellation-aware, close/abort the active request on Stop, and recheck cancellation immediately before preparing/surfacing a plan.
2. Distinguish cancellation before side effects from interruption after a possible side effect; verify resulting state or persist/report uncertain and require inspection before a fresh request.
3. Preserve uncertain status in bounded untrusted follow-up context; ensure repeat-last-plan never replays an uncertain/unknown step.
4. Add race, blocked-request, pre/post-side-effect interruption and no-auto-retry regression tests.
5. Run focused tests, full local regression where available, and exact-HEAD CI. Do not change approval policy, branch architecture, model settings, or live data.

After this batch, resume the voice-capture lifecycle audit. The preceding docs HEAD `24a86e110140bbfbfc079c42cfbb1652a8468992` was validated by GitHub Actions Run #2012 (12/12 jobs passed). The new audit/master/tracker documentation commits must be validated on their own final HEAD before claiming current-HEAD CI success.


## 2026-12-19 — Chat/Voice, Android revocation and source reconciliation closeout

- Current working branch remains `feature/vice-complete-refinement`; the branch advanced to `1db8995dfd14055a6ac37023256b5e02f192ef5b` with PC-side Android revocation. This change is preserved; do not overwrite it.
- CHATVOICE-01 was already implemented in current source: structured `chat_json` planning receives Stop cancellation, the active response handle is closed, and cancellation is rechecked before proposals are prepared. Regression coverage: `tests/test_ai_streaming.py`.
- CHATVOICE-03 was already implemented in current source: uncertain prior-step state is carried as untrusted bounded context and repeat-last-plan refuses uncertain/unknown steps. Regression coverage: `tests/test_task_planner_extended.py`.
- CHATVOICE-02 is implemented on the preceding HEAD: `vice/agent.py` marks supported side-effect boundaries; `vice/supplied_ui/vice_backend.py` marks generic post-dispatch exceptions as uncertain and prevents remaining plan steps from running. Pre-side-effect errors remain failed. Tests added to `tests/test_verified_action_results.py` and `tests/test_task_planner_extended.py`.
- PC-side Android unpair is now implemented: authenticated `POST /v1/unpair`, PC token revocation, pending action/chat state cleanup, Android confirmation UI, and local Keystore deletion only after PC confirmation. A local-only clear path is explicitly labeled as not revoking the PC token.
- Race-safety follow-up serializes same-device proposal/approval/rejection against unpair, rechecks current device revocation under that lock, and suppresses in-flight chat responses after revocation.
- Phase 2 source reconciliation found several earlier findings already fixed: exclusive exports, transactional import, atomic browser settings, stale upload cleanup, expanded storage inventory/recovery deletion, bounded companion server, malformed-body tests, sanitized errors and pending-action cleanup. See Phase 2 audit §11. Still open: non-chat route rate limits, cumulative upload quota, server overload/in-flight shutdown stress, certificate rotation/re-pair, firewall/LAN acceptance.
- SQLCipher follow-up: stage DB receives restrictive current-user/SYSTEM ACL immediately after copy and before SQLCipher open; focused regression asserts the call. ACL failure aborts before recovery/journal/live swap. Physical ACL acceptance and orphan recovery-file cleanup remain open. No live key/database rotation was run.
- Run #2072 platform matrices and dependency audits passed, but its final package-smoke job was cancelled when the branch advanced. Run #2073 is validating the Android revocation commit; check its exact result before updating the status. The combined follow-up commit prepared on top of the current branch requires its own exact-HEAD CI.

### Next work batch

1. Complete the current Run #2073 exact-HEAD validation and inspect any failures.
2. Commit the race-safe revocation follow-up, SQLCipher stage ACL fix, and corrected docs together; run exact-HEAD CI.
3. Continue companion-server security: per-device rate limits, bounded cumulative upload storage, certificate rotation/re-pair tests and overload/shutdown tests. Never auto-delete user uploads.
4. Continue physical HP Victus/Poco acceptance: effective ACLs, Core Audio endpoint change/recovery, microphone/wake-word behavior, and LAN/Firewall behavior. Automated CI does not replace this.


## 2026-12-19 — Companion request-rate and upload-quota hardening

- Added authenticated sliding-window limits: 120 general requests/minute, 30 action requests/minute, 60 transfer downloads/minute, and 20 uploads/hour per paired device. Chat's existing 1.5-second pacing remains stricter. HTTP 429 is returned before route execution. Unpair clears the device's rate windows.
- Added a shared 512 MiB phone-transfer storage cap. Quota check and exclusive upload publication are serialized, so concurrent uploads cannot exceed the cap. HTTP 507 indicates quota exhaustion. Existing files are preserved; VICE never auto-deletes user uploads.
- Regression tests cover route-class/per-device limits, unpair cleanup and quota refusal preserving existing files.
- Remaining companion work: certificate-rotation/pin-mismatch/re-pair acceptance, slow-client/overload/in-flight shutdown stress, and physical Windows Firewall/LAN acceptance. Android Gradle build CI has been added to the workflow; check the new job on Run #2075.


## 2026-12-19 — Companion TLS certificate rotation hardening

- Replaced destructive pre-generation unlink in `vice/pairing_server.py --rotate-certificate` with staged `rotate_certificate()` in `vice/tls.py`.
- Generates and validates a fresh certificate/key pair before touching active files; applies key ACL; keeps old pair in same-directory rollback files during publication; restores old pair on ordinary publication/validation errors; refuses incomplete existing pairs.
- Android exact certificate pinning remains strict. Rotation changes the fingerprint and requires out-of-band verification and explicit re-pair; no silent trust-on-first-use or pin bypass.
- Regression tests in `tests/test_tls.py` cover fingerprint rotation, incomplete pair refusal and simulated publication rollback.
- Exact-HEAD CI pending. Physical Android pin-mismatch/re-pair and Windows ACL acceptance remain open.


## 2026-12-19 — Companion overload and Android pin tests

- Added an integration test for the 8-worker bound (using a 2-worker test server): saturate all slots, confirm excess connections are closed, release workers, and confirm capacity is restored.
- Android pin verification is now isolated behind the same helper used by the live TLS trust manager. Unit tests cover exact pin, colon formatting, mismatched fingerprint rejection after rotation, and malformed pin rejection.
- Physical Android re-pair, real LAN overload/slow-client and Windows Firewall acceptance remain open. Exact-HEAD CI pending.


## 2026-12-19 — 118-item catalogue status reconciliation

The 11 category files contain **118 unique problem IDs**. Their current explicit status labels reconcile to:

- **110 RECORDED:** not yet individually source-audited/reconciled against all later commits. This is an audit backlog, not proof that all 110 are confirmed defects or all 110 require new code.
- **5 PARTIALLY IMPLEMENTED / CI-VALIDATED:** ACT-001, ACT-006, ACT-007, ACT-008 and MODE-003. Their remaining model-quality, non-launch operation verification, broader action-language, voice/device and complete Gaming Mode acceptance is still open.
- **3 IMPLEMENTED / CI-VALIDATED:** ACT-003, CAP-001 and DESK-006; physical HP Victus, real Ollama and game-launch acceptance remains where noted.
- **0 category entries currently labelled CONFIRMED DEFECT** after updating CAP-001 and DESK-006 to reflect the later tested fixes.

The three supplemental Chat/Voice audit labels (CHATVOICE-01/02/03) are sub-findings mapped to existing action-planning/reliability requirements, not three extra top-level catalogue entries. Do not add them to 118 as independent requirements or double-count them. The storage/companion audit findings are also tracked as workstream findings and must be mapped to existing catalogue requirements where overlap exists.

**Latest verified CI at this reconciliation:** Run #2077 passed all 13 jobs on exact HEAD `abf5704f1b97c0b7196bb208f789ed6e8088c0b6`, including Android assembleDebug, all Linux/Windows Python 3.11–3.14 lanes, dependency audits/SBOM and Windows clean-install/Phase 1 package smoke. Subsequent TLS rotation and pin/overload test changes are tracked separately and require exact-HEAD CI before closure.


## 2026-12-19 — SQLCipher rotation recovery-envelope cleanup

- Rotation journal v2 records the path and SHA-256 identity of the newly created recovery envelope; v1 journals remain supported.
- If database recovery selects the old key, VICE removes the recovery envelope only when it is still the exact regular non-symlink file created by this rotation. If the file was replaced/modified, it is preserved.
- Normal pre-journal exceptions also clean the exact newly created envelope. New-key recovery retains the recovery file.
- Regression tests cover orphan cleanup and preserving a changed file. A hard crash between recovery-file creation and journaling its identity remains a narrow documented orphan window; never delete an unknown recovery artifact automatically.


- Additional tests verify v2 new-key recovery retains its recovery envelope and legacy v1 journals still recover correctly. Changed recovery files remain preserved. Exact-HEAD CI pending.


## 2026-12-19 — Voice-capture lifecycle audit started

**Verified starting point:** branch \`feature/vice-complete-refinement\`; prior exact HEAD \`ac11fb76df88d2c6d71606981d3a6f767c424bcc\`; Run #2092 passed 13/13 jobs on that exact SHA. The later TTS source/test commits and this documentation update require validation on their new exact HEAD.

### Reconciled source findings

- Shared exclusive microphone ownership exists in \`vice/microphone_capture.py\` and is used by wake-word and speech capture. Unit tests cover exclusivity, cancellable waiting and owner-only release.
- Core Audio endpoint identity resolution, WASAPI mapping and endpoint-change notification handling exist with focused tests. Physical Windows endpoint change/unplug/replug acceptance remains open.
- The reported Sherpa bytes-like boundary issue is already corrected in \`vice/wakeword.py\`: captured frames are normalized through \`bytes(data)\` before NumPy/array conversion. A byte-coercible non-buffer-protocol fixture exists in \`tests/test_wakeword.py\`; Run #2092 passed on a HEAD containing this code/test. Do not duplicate or count it as a new correction.
- Wake-word retry count is bounded, and the listener does not announce readiness until a valid audio frame reaches the detector. Existing tests cover silent streams, endpoint changes and retry exhaustion.
- Speech capture uses the shared capture owner, bounded read watchdog, cancellation and Core Audio endpoint-change recovery; capture resources are released before ASR processing.

### VOICE-006 — Piper Stop Speech idle-state defect

**Root cause:** Piper's worker could remain blocked on an empty queue after Stop Speech set the cancellation event. The first later utterance could then be consumed under the stale event and discarded. The Windows TTS loop had a different flag-consumption order.

**Correction:** Added a queue barrier after pending utterances are drained. Piper consumes the barrier and clears the cancellation marker before reading a fresh utterance; Windows TTS safely ignores the marker. Added a fake-Piper regression test proving an idle stop does not discard the next utterance.

- Test commit: \`ade7c3218685d4d0e019ed957f82f10f1e268471\`
- Source commit: \`d5f8b74e7fa60b7e0113064440051461a347978b\`
- Status: **CI-VALIDATED — Run #2099 passed 13/13 jobs on exact SHA `08857e1269ccb975a0e1baff92630cee15f775f9`**. The 1,434-test packaged-source suite and clean Windows installer/package smoke passed.

### VOICE-008 — closed by exact-HEAD CI

Run #2113 passed **13/13 jobs** on exact source/test SHA f8d341c13770627755fc6af091f5e4156e19b0b7. All eight Linux/Windows Python 3.11–3.14 matrices passed with **1,442 tests per matrix**. Android build, Linux/Windows dependency audits and SBOM, Windows 3.14 core compatibility, and Windows clean-install/package smoke also passed.

The supplied UI now distinguishes Starting, live Listening (only after the first accepted frame), Reconnecting, Error and Stopped. Chat dictation follows the same lifecycle. Wake-word ON is driven by the worker's actual listening status, not by thread creation or message text. Physical endpoint switching/unplug/replug and long-session acceptance remain separate hardware checks.

Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50387586669

### Scope and count

This is a supplemental voice audit checkpoint, not a new top-level catalogue requirement. The 118-item catalogue count remains unchanged; do not add overlapping sub-findings to the total. No live microphone/audio capture, model download, configuration change or hardware test was performed. See Phase 2 audit §15 for the detailed evidence and remaining voice-audit sequence.


## 2026-12-19 — Voice UI lifecycle implementation and Piper CI closeout

### VOICE-006 — closed by exact-HEAD CI

- Run **#2099** passed **13/13 jobs** on exact source/test SHA `08857e1269ccb975a0e1baff92630cee15f775f9`.
- The run included Linux and Windows Python 3.11–3.14 regression matrices, Android companion build, Linux/Windows dependency audits and SBOM, and Windows clean-install/package smoke.
- The packaged-source suite reported **1,434 tests passed**. The clean-install checks passed for config/import, supplied VICE workspace, Sherpa-ONNX/Pycaw voice runtime and isolated neural-orb lifecycle.
- Piper source correction and fake-Piper regression are validated. The punctuation expectation and Windows socket-close assertion were corrected as test portability issues; no pairing-server product behavior was changed.
- Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50383938174

### VOICE-008 — implementation and CI validation closed (Run #2113)

The supplied workspace now distinguishes startup from real live capture:

- `listen_once()` exposes a reconnect callback only after a confirmed Core Audio default-endpoint change and a retry decision. Callback exceptions cannot break capture cleanup.
- `SpeechCaptureWorker` emits a live signal only from the accepted first-audio-frame callback, and emits a separate reconnecting signal during endpoint recovery. The shared lifecycle moves through STARTING, LISTENING, INTERRUPTED and READY/ERROR.
- Voice orb and microphone indicator remain idle during startup, change to listening only after the first frame, return to reconnecting/idle during device recovery, and return to Ready after normal stop. Errors remain visible rather than being overwritten by the completion callback.
- Chat dictation follows the same starting/live/reconnecting/stopped sequence.
- Wake-word control distinguishes STARTING, ON (only when the worker reports actual listening), RECONNECTING, STOPPING and OFF. A text message containing “not listening” cannot falsely set the button to ON.

Implementation commits:
- `b9dc6bf73db173f9604fe45d8c18878871aad16a` — Core Audio reconnect callback in speech capture.
- `0fcc751bc8e393ac093e85024f30e61748ecf6b2` — worker lifecycle signals and first-frame gating.
- `dcf94ed14e4309b491b8543f4a908d4a2e08cb6d` and `8075ac40a58e2414e81808bc3386f5a82a339ecf` — supplied UI voice/chat/wake-word state transitions.
- `9418ec2f388d3073bebcfa6273fb16357f65fbef`, `87b448a0486323806df98322dd713ac6c23529fe`, `72eb600f7040e8a64312c01b78ca8a53a7fd930e`, `f99529e44ee77e71adaf9ae6264b50856fc299ab`, `cc7db8d80d38c1ffaf90bfc026c0d876f447e992`, `818b7262b51782052c94f2fc44b3acfe4c29ec6e`, and `f8d341c13770627755fc6af091f5e4156e19b0b7` — endpoint recovery, lifecycle error/stop handling, wake-word status and UI contract regression coverage.

VOICE-008 exact source/test SHA: f8d341c13770627755fc6af091f5e4156e19b0b7; Run #2113 passed 13/13 jobs. Physical HP Victus microphone switching, headset unplug/replug, long-session and shutdown/recovery acceptance remain untested. No live audio was captured and no user configuration or model was changed.


### VOICE-008 validation closeout

- Run #2113 passed **13/13 jobs** on exact SHA f8d341c13770627755fc6af091f5e4156e19b0b7.
- All eight Linux/Windows Python 3.11–3.14 matrices passed with 1,442 tests each. Android, both dependency audits/SBOMs, Windows 3.14 core compatibility, and clean-install/package smoke passed.
- Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50387586669

### VOICE-009 — TTS interruption, queue ordering and completion ownership

- Added a queue lock so a new utterance submitted concurrently with Stop Speech is ordered after the cancellation barrier, not silently drained by the in-progress stop.
- Each queued utterance carries its own completion callback. A cancelled utterance's late callback cannot mark a replacement utterance finished; the supplied UI uses a generation token and Qt signal to ignore stale worker completion without blocking engine shutdown.
- Piper synthesis failure no longer reports completion before Windows fallback speech has run. Windows TTS clears its speaking event even when no completion callback is configured.
- Regression tests cover concurrent stop/speak, replaced utterance callback ownership, stale UI completion and failed-synthesis WAV cleanup.
- Run #2123 passed **13/13 jobs** on exact SHA 9b27a73a8140b2547104b454253c80a09b4563d7, with 1,446 tests per Python matrix and successful Windows clean-install/package smoke.
- Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50391315985

### VOICE-010 — stale audio residue and unsupported-language fallback

- Added vice/audio_temp.py to delete only VICE-prefixed regular WAV files older than 24 hours in the exact expected temp directory. It leaves fresh files, unrelated files, directories, symlinks and (on POSIX) files owned by other users untouched.
- Piper WAVs now use the vice-tts- prefix; ASR WAVs use vice-asr-. The helper is called before the next Piper worker start or ASR audio write. Normal finally cleanup remains in place; stale cleanup handles crash/forced-termination residue on the next use.
- If Qwen3-ASR returns a usable transcript but detects a language outside its supported catalogue (for example Marathi), Auto now routes the utterance to Faster-Whisper with the detected language hint instead of accepting unsupported Qwen output. Explicit Qwen selection fails with an actionable error. Marathi language-name normalization was added.
- Piper fallback requeue is serialized with Stop Speech so a failed utterance cannot be resurrected behind the stop barrier.
- Regression tests cover safe stale-file selection, ASR temp cleanup, Piper temp cleanup, unsupported Qwen-language fallback and fallback/stop ordering.
- Run #2129 on SHA 89915d7f9888edc85b032e65f4264b506f7a8479 exposed one test-only mock assertion omission (the transcriber argument was missing from the expected call); implementation routing was correct. The assertion is fixed. Latest source/test SHA: fe6a88205ed650358955ef4335b48532bb3732d9. Run #2130 is queued for exact-HEAD validation. Do not close VOICE-010 until it passes.

## 2026-12-19 — Category-batched execution approved

The user approved category-level batching for all remaining refinement work. Default: reconcile and implement all compatible corrections in one category, add its regression tests, run focused/category validation, review the full diff, and make one category-level commit. Split only for documented dependencies/conflicts, urgent high-severity fixes, or a safety/validation constraint. Do not combine unrelated categories. The 118 catalogue IDs across 11 categories are not a remaining-defect count; the 110 previously recorded items must be individually reconciled against current source and commit/test evidence before being treated as defects.

CI is being reorganized into fast push checks, preserved full validation on PR/manual dispatch, and exact-SHA release acceptance. Never remove or weaken the full suite, platform matrix, security checks, Android build, or package smoke. Targeted checks are not full validation. Safe cancellation applies to superseded push/PR runs; independent manual release runs must remain independent. Documentation-only changes may skip code tests only when appropriate documentation/release validation remains.

Authoritative procedure and next-chat handoff: [Category-Batched Implementation & CI Protocol](docs/refinement/CATEGORY_BATCHED_WORK_AND_CI_PROTOCOL.md). Master decisions are recorded in [VICE_AI_MASTER_WORKING_DOCUMENT.md](docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md).

Latest verified baseline: Run #2130 passed 13/13 jobs on exact source/test SHA fe6a88205ed650358955ef4335b48532bb3732d9. VOICE-010 stale audio cleanup and unsupported-Qwen-language routing are source/CI validated. Physical voice acceptance remains pending. Before the next source change, resolve the live branch HEAD and select the next category from its actual open/dependency status; do not assume all recorded items remain unfixed.

## 2026-12-19 — CI tiers enabled and Category 04 implementation batch

CI optimization is now implemented on feature/vice-complete-refinement. The new fast-validation workflow runs on source pushes and relevant PRs with cached Python dependencies, compile checks and critical regression suites. The comprehensive validation workflow no longer runs on every push; it remains intact for PR/release review and manual workflow_dispatch. PR updates cancel obsolete PR runs, while manual full-validation runs use unique concurrency groups and do not cancel one another. Documentation-only changes skip code CI; workflow files and source/test changes still trigger validation. Fast workflow Run #1 passed on exact workflow SHA b75da8023bed63810d71dbd73cad29312aaaa18f: 135 targeted tests passed in 1.188 seconds after dependencies were installed from cache. Full validation remains available and has not been weakened.

Category 04 — Capability Awareness and Runtime Truth — has a single source implementation batch in progress, with fast CI pending. Changes include a shared capability registry with per-interface and task-operation mappings; concise, category-specific capability answers instead of a full diagnostics dump; accurate routine-action approval wording; explicit screen/external-integration boundaries; model-routing facts; and configuration-driven voice Quick/Auto/Think model display. Regression coverage was added for capability scoping, runtime readiness distinctions, external integration honesty, model routing, and registry/dispatcher consistency. See docs/refinement/problems/04-capability-awareness.md for per-ID status. Do not count this category as CI-validated until the new category commit's fast workflow passes; full matrix acceptance remains a separate milestone.

Run #2130 remains the last comprehensive baseline: 13/13 jobs passed on exact source/test SHA fe6a88205ed650358955ef4335b48532bb3732d9. VOICE-010 is source/CI validated; physical voice acceptance remains pending.

## 2026-12-19 — Category 04 fast-validation closeout

Category 04 implementation is committed in one category-level source commit: 6a36942fe1c1d2a5b93bc6ca4517fd729fe66f01. Fast validation Run #4 passed on exact workflow/source tree SHA 6e0d8bf1a1d4937dcbe12d22eaa80b0c9af4adf1: 222 focused tests passed in 0.952 seconds. Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50400793635. Category 04 is closed for source implementation and fast-CI validation. The comprehensive cross-platform matrix and physical HP Victus acceptance remain pending; no local Ollama model was downloaded or benchmarked.

Next category for reconciliation: Category 05 — Action Planning, Execution and Safety. ACT-004, ACT-009 and ACT-010 appear to have substantial existing implementation/test evidence and must be reconciled rather than rewritten. The confirmed remaining gaps include structured request outcome typing/clarification distinction (ACT-002), the planner prompt's approval wording mismatch, and broader per-operation verification/result typing (ACT-005/006/007). Preserve the sensitive-only approval boundary and uncertain-side-effect no-replay safeguards.


## 2026-12-19 — Category 05 action-planning and safety batch

- Category 04 remains closed for source implementation and fast-CI validation: Run #4 passed 222 tests on exact SHA `6e0d8bf1a1d4937dcbe12d22eaa80b0c9af4adf1`; source commit `6a36942fe1c1d2a5b93bc6ca4517fd729fe66f01`.
- Category 05 is one coherent implementation batch: corrected planner policy wording; added typed `answer`/`clarification` outcomes; routed clarification without proposals; carried verified target-resolution provenance into UI and voice per-step approval checks; retained ordered execution and uncertain-side-effect no-replay protections.
- Added regression tests for clarification schema/routing, stale approval wording, verified-reference approval provenance, and rejection of mismatched targets.
- Category 05 fast CI is pending. The 118 entries across 11 categories remain a catalogue count, not a confirmed-defect count. Physical HP Victus acceptance remains pending.


- Category 05 verification extension: postcondition/read-back checks are retained for volume, brightness, window identity, file mutations, screenshot files, app launch and browser navigation. Desktop typing/hotkeys, browser click/type and default-browser open are now explicitly `accepted_unverified`; plans stop and mark uncertain rather than claiming completion. Browser close verifies runtime resource cleanup. Added focused regression coverage; fast CI pending.


## 2026-12-19 — ACT-002 typed outcome integration

The planner and action-policy corrections for Category 05 were already present in source; the remaining confirmed gap was the untyped Chat/Voice broker/UI result boundary. A new tuple-compatible `RequestOutcome` now carries typed status/reason metadata without breaking existing two-value unpacking. The broker wraps legacy results; Chat/Voice workers preserve the outcome through completion/failure callbacks; the UI records it and shows deterministic status for clarification, unsupported capability, policy block, unavailable service, cancellation and error. An unconfirmed planner-unsupported result that falls through to ordinary conversation remains classified as chat, not a false capability claim. Focused tests and fast workflow coverage are added. CI pending.


Release gate note: Category 05 adds `vice/request_outcome.py`; the checked-in `VICE_RELEASE_MANIFEST.json` still requires regeneration/verification at the next release-package milestone. No manifest-integrity pass is claimed by this category's fast CI.


## 2026-12-19 — Category 04 emergency-stop capability status follow-up

The expanded fast suite found that broad capability answers could omit the current Emergency Stop state. The capability resolver now includes a concise authoritative status line (active: new approved actions are blocked until resumed; inactive: not active) without exposing the full runtime diagnostics. Targeted capability answers include the same state. This is a narrow Category 04 follow-up discovered by Category 05's expanded fast suite; exact CI pending.


## 2026-12-19 — Category 05 closeout

- **Category 05 source implementation complete.** Fast workflow Run #15 passed 332 tests on exact HEAD `7ab322ffff5bc64fa2cf325d9011b652b71d3a64`.
- Covered typed request outcomes, sensitive-only risk-based approval, resolved target provenance, ordered execution and partial failures, postcondition verification, explicit `accepted_unverified` results, cancellation/no-replay, safe error mapping, untrusted model output and privacy-safe reason codes.
- **Category 04 follow-up validated:** Run #14 passed 330 tests on `028777abab425d98c2adfad6a4f616e3314de9df`; live Emergency Stop state now overrides stale runtime snapshots.
- Physical HP Victus voice/device acceptance and local-model quality checks remain pending. Full 13-job release validation remains a milestone gate, not replaced by fast CI.
- Next category to reconcile: **06 — Windows desktop control**. Add `vice/request_outcome.py` to the release manifest before final packaging.


## 2026-12-20 — Category 06 Windows/Desktop Control batch

Category 06 (DESK-001…DESK-015) has been reconciled against source and tests and is being implemented as one category-level commit. The source batch adds duplicate-preserving candidate discovery across the supported Windows registration/launcher sources; stable candidate identities and useful duplicate-name labels; Unicode-aware resolver matching and inventory aliases; launch-time inventory refresh; Known Folder API resolution for Desktop/Documents/Downloads/Pictures/Videos; exact Explorer-folder postcondition verification; natural-language Wi-Fi/Bluetooth routing through PolicyBroker; sensitive-only approval for wireless state changes; and bounded filename/type/modified-date search.

The fast validation workflow now includes application resolver/library/discovery tests, Windows path/window/system tests, file/batch-operation tests, wireless parser/policy/executor tests, and the new search tests. Category status is source implementation complete; fast CI pending. Windows hardware acceptance (actual Wi-Fi adapters, Bluetooth devices, redirected folders, Explorer and installed-game inventory) remains pending. Wi-Fi connection/disconnection and Bluetooth device enable/disable are deliberately returned as accepted_unverified until a trustworthy Windows postcondition is read. Bluetooth pairing, radio toggling, arbitrary portable-app disk scans and full-document content indexing are not claimed as supported.

The category-level implementation commit must contain all source, tests, workflow and documentation changes together. Do not start Category 07 until this batch's exact-SHA fast validation passes and the category reconciliation is recorded. Continue to preserve the sensitive-only approval rule; routine window controls and read-only inventory checks must not acquire blanket confirmation prompts.



## 2026-12-20 — Category 06 closeout

Category 06 (DESK-001…DESK-015) is source-implementation complete and fast-CI validated. The consolidated category implementation is on feature/vice-complete-refinement, source/test commit 1b40f67762e89eaae140965b8f69fba067109e11. GitHub Actions Run #50530358949 passed 500 tests; compileall passed. Evidence: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50530358949

The category includes duplicate-preserving Windows app discovery, fresh launch inventory, Unicode/alias matching, known-folder resolution including Videos, exact Explorer folder verification, policy-routed Wi-Fi/Bluetooth operations, and bounded filename/type/modified-date search. Read-only wireless checks do not prompt when explicitly requested; wireless state changes require approval and are reported unverified without a trustworthy postcondition. Routine explicit window controls remain low-risk.

Physical Windows hardware acceptance and full 13-job release validation remain pending; see the Category 06 problem specification. Do not infer those gates from the fast suite. Category 07 is the next category and must be implemented separately as its own category batch/commit.



## 2026-12-20 — Category 07 Voice and Audio reconciliation and hardening

Category 07 (VOICE-001…VOICE-010) has been reconciled against the active branch's source, callers and tests. The core capture owner, Core Audio endpoint resolver/notifications, wake-word recovery, push-to-talk endpoint handoff, local ASR routing, serialized TTS and shared Chat/Voice request path were already present in source. VOICE-005 and VOICE-009 remain partial at the acceptance level because there is no fixed benchmark corpus or measured HP Victus CPU/GPU/VRAM/latency baseline. Hardware acceptance remains pending for all device-dependent items.

The category hardening batch adds an explicit stream_open fact to wake-word status and prevents the listener from remaining logically LISTENING after the stream closes. Push-to-talk reports stream-open separately from first-valid-frame arrival; the supplied UI stays visually idle until that first frame and then changes to Listening. Wake-word PCM is normalized once at the capture boundary and must be a complete mono int16 frame before Sherpa inference; unsupported buffers, odd-length data and short/oversized frames fail closed into the existing bounded recovery path. Regression tests cover accepted buffer types, malformed frames, stream-open/first-frame distinction and endpoint reopen behavior.

Category 07 source implementation is pending exact-SHA complete fast-suite validation. Do not claim hardware acceptance or a measured ASR/model performance result. Keep all Category 07 changes in one category-level implementation commit and do not mix the next category into it.


## 2026-12-20 — Category 07 source and fast-CI closeout

Category 07 (VOICE-001…VOICE-010) is source-implementation complete and Tier 1 fast-CI validated on exact category commit `e216787e51ec17023f7b655f7cd1ee0e4ae858ac`. Fast validation Run #30 passed **1,528 tests** with 13 skipped; compileall passed. Evidence: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50532793858

The batch strengthens wake-word PCM normalization and frame validation, explicit wake-word stream-open state, push-to-talk stream-open/first-frame status, and truthful UI transitions. Existing Core Audio endpoint resolution, shared capture ownership, local ASR routing, serialized TTS and shared Chat/Voice routing were preserved. VOICE-005 and VOICE-009 remain partial for acceptance because no fixed ASR reference corpus or measured HP Victus CPU/GPU/VRAM/latency baseline is recorded. Physical Windows microphone/headset/TTS acceptance remains pending. Tier 2 comprehensive validation is being triggered separately and must not be inferred from Run #30.


## 2026-12-20 — Windows path-identity test portability follow-up

The comprehensive Category 07 milestone run #2134 exposed two Windows-only failures in `tests/test_search_files.py`. The implementation returned the correct files, but the tests compared path strings exactly; Windows runners can represent the same temporary user directory using either the long username path or its 8.3 short-path alias. The assertions now use `os.path.samefile` after checking the result count. This is a test portability correction, not a change to file-search behavior or Category 06 security boundaries. The full matrix is being rerun on the corrected milestone tree.


## 2026-12-20 — Category 08 Modes and Workflow Orchestration

Category 08 (MODE-001…MODE-011) has been reconciled against current source and tests. The source batch adds a shared mode-session coordinator, reversible Relax Mode power-plan handling with startup recovery, truthful Work/Coding/Relax behavior and a persistent deadline-based Study timer. Work Mode explicitly falls back to manual window arrangement because automatic tiling is not connected; Coding Mode never installs tools and reports when the VS Code CLI is unavailable; Relax Mode only applies Power saver when the plan exists and active-plan read-back succeeds. Media playback state is not claimed as verified.

The batch also retains the existing verified Gaming Mode sequence, queue-only opt-in workflow scheduler and single shared Chat/Voice assistant/history. Source/test changes are prepared as one Category 08 commit; exact Tier 1 fast-suite validation is pending. Physical HP Victus mode, game, power-plan, project CLI, sleep/resume and display acceptance remain separate. No model downloads, live audio capture, notification preference changes, or broad permission changes were made.


## 2026-12-20 — Category 08 Tier 1 closeout

- Category 08 — Modes and Workflow Orchestration implementation commit: `9ce9ddde7dd74f3f52ae41c6728ea8c7bf687082`.
- Fast validation Run #35 passed on the exact commit: 1,549 tests passed; compileall passed.
- Run URL: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50534950932
- The category adds a shared mode workflow coordinator, Study timer persistence and deadline handling, reversible Relax Mode power-plan checkpoints/recovery, and truthful Work/Coding/Relax actions with explicit fallbacks. It retains Gaming's verified launch flow, queue-only scheduler and shared Chat/Voice assistant.
- Comprehensive Tier 2 milestone validation is being triggered separately. HP Victus Work/Coding/Relax/Study/Gaming acceptance, actual Windows power-plan availability, VS Code CLI behavior and sleep/resume remain pending.
- Next priority: audit the P0 Security, Privacy and Reliability category before implementation. Read its complete spec and reconcile every ID; do not assume recorded items are confirmed defects.


## 2026-12-20 — Current refinement checkpoint

- Active branch: `feature/vice-complete-refinement`.
- Current Category 10 source/test HEAD: `2333cc0c6b399de6e6d94d90dbd38e2e33084c19`.
- Fast validation Run #39 passed on that exact SHA: 1,551 tests; compileall passed. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50538495023
- Category 10 source changes: package provenance (branch/ref, full commit, unique build ID); AES-GCM encrypted Android notification history using Android Keystore with safe plaintext-preference migration; bounded storage inventory for database sidecars and VICE-owned temporary audio.
- The Category 10 source changes are not a security certification. Active Windows database encryption remains OFF by default, step-up MFA is not implemented, REL-012 has not been reproduced/fixed on the HP Victus, and Windows sleep/resume acceptance remains pending.
- Comprehensive validation Run #50539847853 passed **13/13 jobs** on exact branch HEAD `560021f2d16249f74e4b11406c8b4cd7ddf36084`, after the Category 10 source/test changes. It covers Linux/Windows Python matrices, Windows SQLCipher/DPAPI/ACL, Android build, dependency audits/SBOM and Windows clean-install/package smoke. This is CI evidence, not physical-device acceptance or an independent security certification.
- Do not change live database encryption, migrate user data, alter privacy defaults or claim hardware acceptance without the documented explicit approval/physical evidence.


## 2026-12-20 — Category 10 responsiveness follow-up

- Current source/test checkpoint: `9c5af6aa88885d3ac508908476568039b47e9266`.
- UI responsiveness correction: notification and reminder timer database work now runs in background FunctionWorkers; unread count is cached; notification history reads and toast-dismiss writes are offloaded. Windows OS toast behavior is preserved.
- Regression tests include background-worker dispatch, a Qt event-loop heartbeat while a worker waits, and 25 repeated microphone start/stop cycles.
- Fast validation Run #42 passed on exact SHA `9c5af6aa88885d3ac508908476568039b47e9266`: 1,556 tests; compileall passed. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50539559892
- This is a credible source-level correction for a GUI-thread/SQLite-lock stall path. It does not prove the exact long-session HP Victus failure is fixed. Hardware acceptance remains pending.
- Category 10 remains OPEN for the unresolved P0 database-encryption posture and step-up authentication, plus sleep/resume/network recovery, REL-012 long-session HP Victus reproduction, Android/Windows physical acceptance and independent security review. Tier 2 CI is now passed on the exact documented HEAD.


## 2026-12-20 — REL-005 database-encryption state guard

- Implementation commit: `ea1a6884dc96f531c393c5454ec14ab746859459`.
- Test isolation correction: `979bc12dd16af758283b8bacc64c4cc1e6cc7992`.
- `set_database_encryption_enabled` no longer changes the config flag independently of the live database. Enabling requires a non-plaintext database, an existing protected master key, a successful SQLCipher open and `PRAGMA quick_check = ok`. Disabling refuses to relabel an encrypted database as plaintext.
- The operation is serialized with the database maintenance lock and config update lock, re-reads config before writing, preserves unrelated keys, and uses a unique same-directory atomic staging file.
- Fast validation Run #46 passed on exact source/test HEAD `979bc12dd16af758283b8bacc64c4cc1e6cc7992`: **1,560 tests passed, 13 skipped; compileall passed**. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50542215075
- This does **not** enable encryption on an existing plaintext database and does not migrate user data. Live Windows database encryption remains OFF by default. Backup-authenticated migration, step-up authentication, sleep/resume/network recovery, REL-012 target-device reproduction, physical acceptance and independent security review remain open.


## 2026-12-20 — REL-006 authenticated SQLCipher migration recovery

- Implementation commit: `786d71d7ccae91cbbb68e9c20d86b91870f92143`.
- The migration path no longer treats a `VICEENC1` magic prefix as proof of a recoverable backup. It requires the backup passphrase, authenticates the AES-256-GCM payload, validates the exact VICE archive entries and metadata, checks the SQLite image integrity, and compares the recovery snapshot's table schema and row counts against the live database before loading the SQLCipher driver or creating a stage.
- Migration is serialized against VICE's in-process database transactions. Tampered, forged, wrong-passphrase, malformed and structurally mismatched backups fail before the live database is modified.
- Fast validation Run #47 passed on exact source/test HEAD `786d71d7ccae91cbbb68e9c20d86b91870f92143`: **1,563 tests passed, 13 skipped; compileall passed**. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50542494224
- This is migration-path hardening and regression evidence only. No production/live user database has been migrated. The active Windows database remains unencrypted by default; target-device migration/restore acceptance, step-up MFA, sleep/resume/network recovery, REL-012 HP Victus reproduction, Android/Windows physical acceptance and independent security review remain open.


## 2026-12-20 — Category 10 biometric step-up and Tier 2 closeout checkpoint

- Current source/test checkpoint: `9c540c6990ff51520d8500ec92e2bf398fef915e`.
- Tier 1 fast validation Run #50544325642 passed on that exact SHA: **1,570 tests, 13 skipped; compileall passed**. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50544325642
- REL-005 database-encryption state guard and REL-006 authenticated AES-256-GCM backup-backed SQLCipher migration guard are source/test validated. Windows integration fixtures now create genuine authenticated VICE backups and pass the required passphrase. Existing legacy paired-device rows are preserved by an additive step-up public-key column migration.
- Android companion step-up implementation: the phone creates a P-256 signing key in Android Keystore, configured for per-use strong biometric authorization. The private key never leaves the phone. The PC issues a short-lived random challenge bound to device ID, action ID and action fingerprint; the server verifies ECDSA/SHA-256 before executing the approved allowlisted app launch. Invalid signatures do not execute actions; three failures cancel the pending proposal. Existing paired phones without the key must be re-paired.
- Android build and unit tests, including canonical challenge-message parity, passed. This is CI evidence; physical Poco fingerprint/Keystore behavior remains pending.
- Comprehensive Tier 2 Run #50544523798 passed **13/13 jobs** on exact milestone HEAD `8ccd9d7947330c3f26d3307360457444684d2c4e`: Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Windows 3.14 core compatibility, Android assembleDebug/unit tests, Linux/Windows dependency audits/SBOM, and Windows clean-install/package smoke. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50544523798
- The Windows clean-install/package smoke ran 1,570 tests and uploaded [Phase 1 test package artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50544523798/artifacts/17333285507), 2,171,349 bytes, SHA-256 `75bb40c7b6ec26c29ac30f09815335f28fe7d1ca4d28f3a2fe6559c23d7bfb3b`.
- This supersedes older checkpoint statements above that Android companion step-up was not implemented. It does **not** mean Windows Hello step-up for local desktop actions is implemented.
- Category 10 remains OPEN: active Windows database encryption is still OFF by default and no live database was migrated; Windows Hello local step-up remains open; REL-003 sleep/resume/network resynchronization remains open; REL-012 long-session HP Victus reproduction/acceptance remains open; physical HP Victus/Poco acceptance and independent security review remain open. Do not claim Category 10 complete.


## Category 10 live checkpoint — 2026-12-20 (Android notification-history biometric milestone)

- Active branch: `feature/vice-complete-refinement`.
- Source/test checkpoint: `b744c8b80a5d971bcb5f9b877c594a0aac1ba1a8`; current branch HEAD: `d0595202bd7ee516de4634c182e6570134ea97bc`.
- Tier 1 Run #50546875902 passed on the exact source/test SHA: 1,573 tests, 13 skipped, compileall passed. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50546875902
- Android notification history now uses a fresh AES-GCM key and nonce per record, with each data key wrapped by RSA-OAEP/SHA-256 using a 3072-bit Android Keystore RSA key. The private key requires strong biometric authentication, has a 60-second authorization window, and is invalidated when biometrics are re-enrolled. The notification listener encrypts with the public key only; viewing uses BiometricPrompt with a Keystore Cipher, and decrypted UI content is hidden after 60 seconds. Legacy migration commits the new encrypted representation before deleting old keys/data.
- Current-HEAD comprehensive Tier 2 Run #50547122550 passed **13/13 jobs** on exact SHA `d0595202bd7ee516de4634c182e6570134ea97bc`: Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Windows 3.14 core compatibility, Android assembleDebug/unit tests, dependency audits/SBOM, and Windows clean-install/package smoke. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50547122550
- The Windows package smoke ran 1,573 tests in 177.741 seconds and uploaded [Phase 1 test package artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50547122550/artifacts/17334230494), 2,186,577 bytes, SHA-256 `70b17a0b1655f32a29dd713af5afaca8ff89b8d110aef22f234d708eb5646a46`.
- This supersedes the prior statement that current-source Android build/unit-test validation was pending. It does not establish physical Poco acceptance, hardware-backed key attestation, or an independent security review.
- Remaining Category 10 gates: Windows Hello step-up for sensitive local desktop actions; network-change service resynchronization; REL-012 long-session HP Victus reproduction/acceptance; active Windows database encryption posture (OFF by default; no live DB migrated); physical HP Victus/Poco acceptance; final release-candidate artifact/checksum verification; independent security review.
- Do not close Category 10 based on CI alone.


## Category 10 — Windows desktop step-up checkpoint (2026-12-20)

- Implemented vice/windows_hello.py using the Windows 11 desktop UserConsentVerifier interop API; the implementation requires a valid VICE HWND, accepts only the OS Verified result, bounds the wait, supports cancellation, and never stores biometric/PIN data.
- Sensitive task-plan and browser-panel operations require Windows Hello after the existing one-use VICE approval and before execution. Ordinary explicitly requested app/window controls, local reads and media/volume actions remain exempt.
- The Qt UI delegates native verification to a worker thread; the event loop remains responsive and Emergency Stop cancels the pending WinRT operation.
- Regression tests added for the step-up operation boundary, fail-closed result mapping, unsupported platforms and invalid inputs.
- Category 10 remains open pending exact-HEAD Tier 1/Tier 2 validation, actual Windows Hello availability/prompt testing on the HP Victus, network-change recovery, long-session acceptance, active database encryption decision/migration, physical Poco acceptance and independent security review.


### Windows Hello Qt-thread contract correction — 2026-12-20

The first Tier 1/Tier 2 attempt exposed a regression-contract failure: the Windows Hello worker connected its completion signal through a lambda, while the existing UI threading contract forbids lambda-connected worker completion signals. The worker now stores its typed result and connects the completion signal directly to the bound QEventLoop.quit slot. The verification still runs off the GUI thread, and the UI reads the result after the nested event loop exits. No policy or security boundary changed. Exact-HEAD validation is being rerun.


## Category 10 — Windows network topology recovery checkpoint (2026-12-20)

- Added vice/windows_network.py with native IP Helper notifications for interface changes, unicast address changes and route changes.
- Native callbacks only emit a Qt signal; the GUI thread debounces events and refreshes local Ollama discovery and browser-session status. No external connectivity probes, telemetry, automatic page reloads, form resubmission, upload retry or action replay are performed.
- Regression tests cover registration, signal delivery, close/idempotent cancellation, partial-registration rollback and non-Windows behavior.
- Exact-HEAD Tier 1/Tier 2 validation is pending. Physical adapter, DHCP, default-route, browser continuity and companion reachability acceptance remain open. Category 10 is not closed.


### Network-resynchronization test assertion correction — 2026-12-20

The first fast run after adding native network notifications exposed a brittle source-contract assertion: Python's adjacent string literals are split across source lines, so the test compared a phrase that exists at runtime against an unnormalized source file. The test now normalizes source whitespace before asserting the no-replay contract. The implementation was not changed; all 1,585 tests ran and only this source-format assertion failed. Exact-HEAD validation is being rerun.


### Network-resynchronization source assertion follow-up — 2026-12-20

The previous assertion still treated two adjacent Python string literals as one continuous source substring. The test now asserts the two adjacent literal fragments independently after whitespace normalization. This changes only the source-contract test; the network monitor implementation is unchanged. The previous run completed 1,585 tests with this single assertion failing; exact-HEAD Tier 1/Tier 2 validation is being rerun.


### Windows Hello desktop interop compatibility risk — 2026-12-20

The desktop API is documented for Windows Build 22000 and later, but successful activation is not guaranteed solely by the OS build. A Microsoft Q&A report for Windows build 26300.9711 observed E_NOINTERFACE when requesting IUserConsentVerifierInterop; a Microsoft external staff moderator independently obtained S_OK in another unpackaged desktop environment, so the cause remains unresolved and the report is not evidence that every 26300 installation is affected. See https://learn.microsoft.com/en-us/answers/questions/6059972/userconsentverifier-desktop-interop-returns-e-noin and the API contract at https://learn.microsoft.com/en-us/windows/win32/api/userconsentverifierinterop/nf-userconsentverifierinterop-iuserconsentverifierinterop-requestverificationforwindowasync.

VICE now reports the specific interface-unavailable condition and blocks the sensitive action without trying an insecure fallback. A Windows CI smoke test exercises actual IP Helper registration/cancellation on Windows runners. Neither that smoke test nor Python unit tests can prove that the Windows Hello interface is exposed or that a user-verification prompt succeeds on the HP Victus. Test the exact target Windows build in a normal interactive desktop session; do not infer support from CheckAvailabilityAsync alone.


### Category 10 source validation — 2026-12-20

Tier 1 Fast validation Run #68 passed on exact source/test commit 1241825488591aece887845189db962da4329cc4: 1,588 tests passed in 43.992 seconds and compileall passed. This includes the Windows Hello fail-closed policy tests, native network notification wrapper tests, Qt UI resynchronization contract tests and the Windows-only native IP Helper smoke test (the latter is executed in the comprehensive Windows matrix, not on the Linux fast runner). Comprehensive Tier 2 is now requested on the final source/test SHA. This CI result does not establish Windows Hello interface availability on the HP Victus or physical network-transition behavior.


### Category 10 comprehensive validation and package inspection — 2026-12-20

Comprehensive Tier 2 Run #50549792809 (workflow Run #2148) passed 13/13 jobs on exact milestone HEAD 50d9b76537bf77561d9cf7bb256ef052419bbd9d: Linux and Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Windows 3.14 core compatibility, Android assembleDebug/unit tests, Linux and Windows dependency audits/SBOM, and Windows clean-install/package smoke. [Run #50549792809](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50549792809).

The full Windows 3.11, 3.12, 3.13, 3.14 core and 3.14 SQLCipher jobs each passed 1,588 tests; Linux Python 3.11–3.14 and the packaged clean-install smoke also passed. The Windows 3.14 core job exercised the actual IP Helper interface/address/route notification registration and cancellation smoke test. The package job additionally passed clean-install import/config, supplied VICE workspace import, Sherpa-ONNX/Pycaw runtime import, an isolated PySide6 Neural Orb lifecycle test, and 1,588 packaged-source tests.

The uploaded Phase 1 test artifact is artifact ID 17335200860, size 2,209,168 bytes, outer artifact ZIP SHA-256 c86d57309e3ce1a607c015ce31167c5a09a7fb4be5744f163abe695353515b0d. Its contained VICE_AI-Phase1-Test.zip is 2,244,521 bytes with verified SHA-256 ed95a16280848f02acc0422c67adffca3a01bbd406176bc1241b978a38ae60c9. The embedded release manifest records source commit 50d9b76537bf77561d9cf7bb256ef052419bbd9d, build ID github-50549792809.1, version 0.85.0.dev0, package type phase1-test-source-and-security-evidence, and 474 manifest entries. The package contains vice/windows_hello.py, vice/windows_network.py, tests/test_windows_hello.py, tests/test_windows_network.py and the updated canonical UI. This is a Phase 1 test package, not a final release candidate.

**Category 10 is not closed.** Windows Hello's native desktop interface activation and actual user-consent prompt have not been exercised on the HP Victus. A public report on Windows 26300.9711 describes E_NOINTERFACE in one environment, while another independent unpackaged test succeeded; VICE now reports interface_unavailable and blocks the sensitive action without fallback. Physical HP Victus Windows Hello verification, real network-transition/browser/companion continuity, REL-012 long-session responsiveness, physical Poco acceptance, the Windows active-database encryption decision/migration under an approved recovery plan, and independent security review remain release gates. Active Windows database encryption stays OFF by default; no live user database was migrated. Do not mark CI as physical acceptance.


## Category 10 target-device acceptance

The detailed HP Victus/Poco hardware and independent security review checklist is now stored at docs/refinement/CATEGORY10_HARDWARE_ACCEPTANCE_CHECKLIST.md. Category 10 remains open until those physical gates and the separately approved active-database encryption decision are evidenced. Do not infer them from CI.


## 2026-12-20 — Category 01 Conversational Intelligence source batch

- Reconciled CONV-001…CONV-009 against the live source and existing category work. The natural-conversation prompt, bounded context, planner clarification/unsupported fallback, capability-aware answers, typed action outcomes and shared Chat/Voice broker were already present; these were retained rather than duplicated.
- Corrected the concrete concise-answer defect in \`vice/local_intents.py\`: simple local time questions now return a natural time-only answer; date/day questions are concise; full timestamp/seconds/timezone/UTC offset are included only when explicitly requested.
- Strengthened \`vice/ai.py\` conversation guidance for optional follow-ups, concise factual answers, correction handling and semantic parity across Chat and Voice.
- Updated regression coverage in \`tests/test_local_intents.py\`, \`tests/test_supplied_ui_conversation_routing.py\` and \`tests/test_conversational_behavior.py\`.
- Category spec: \`docs/refinement/problems/01-conversational-intelligence.md\`.
- Status: source batch ready for exact-HEAD Tier 1 validation. Real local-model response quality and physical voice/HP Victus acceptance remain pending; no model was downloaded or changed.


## 2026-12-20 — Category 01 Tier 1 closeout

- Category 01 source/test commit: `ba062d7cfb70ba4cedd8bd8ae635bcd5d3a6d416`.
- Fast validation Run #70 passed on that exact SHA: **1,590 tests run, 1,590 passed, 14 skipped; compileall passed**. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50552184809
- The local clock fast path now answers simple time/date/day questions concisely and retains detailed timezone/UTC-offset output only when explicitly requested. Conversation guidance and regression coverage were expanded for corrections, optional follow-ups, concise factual answers and Chat/Voice consistency.
- Category 01 is complete for source implementation and Tier 1 validation. Live local-model quality, ASR interpretation, spoken naturalness and physical HP Victus voice acceptance remain separate acceptance checks; they are not claimed complete.


## 2026-12-20 — Category 02 Language and Intent source batch

- Preserved the existing bounded typo correction, inventory-based application resolver, ordered compound planning and structured planner outcomes.
- Added generic spoken letter/number normalization and the bounded “this code” ASR alias; no named-game special-case launcher was introduced.
- Added explicit negation normalization and a deterministic pre-proposal guard against excluded app targets/window operations.
- Added slot-tagged clarification persistence and safe one-turn resume, five-minute expiry, cancellation and superseding new requests.
- Added stable-identity application-choice state. VICE now presents numbered options, accepts ordinal/publisher descriptions, revalidates the exact current inventory identity and creates the normal approval plan for that exact executable.
- Preserved exact literal text (including Unicode and leading/trailing spaces) through planner validation. The Windows adapter uses native Unicode SendInput without modifying the clipboard; control characters remain blocked.
- Added Hinglish relative volume controls through the existing media-key allowlist.
- Regression file: \`tests/test_language_intent_refinement.py\`.
- Category spec: \`docs/refinement/problems/02-language-and-intent.md\`.
- Status: source implementation batch committed; exact-HEAD Tier 1 validation pending. Recorded-audio replay and HP Victus physical acceptance remain pending.


## 2026-12-20 — Category 02 Tier 1 closeout

- Final source/test checkpoint: `d20740c14e5e46c2adef8fd73673250c787200d4`.
- Fast validation Run #74 passed on that exact SHA: **1,606 tests passed, 14 skipped, compileall passed**. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50553797242
- Category 02 is complete for source implementation and Tier 1 validation. The suite covers generic spoken letters/numbers, ASR aliases, Hinglish volume controls, negation, typed clarification continuation/expiry, exact Unicode planner payloads and stable-identity app selection.
- Windows Tier 2 validation of native Unicode keyboard input and clean package behavior, recorded-audio replay, and physical HP Victus acceptance remain pending. No claim of live ASR accuracy or hardware typing success is made.


## 2026-12-20 — Category 03 Conversation Context and Memory source batch

- Added verified file-result selection by ordinal and exact name/path, plus “the other file” only when the previous selection and exactly two verified candidates make it unambiguous. Duplicate names require a distinguishing choice.
- Added a per-conversation verified \`previous_app\` reference. Successful app launches maintain a two-entry app stack; explicit switching re-resolves the live window through the existing policy, and successful activation swaps the references.
- Added operation-and-target retry normalization (for example, “retry closing WhatsApp”) as a fresh plan request. Generic “retry the last action” and “do the same thing there” do not execute; destructive actions are never blindly replayed.
- Strengthened summary instructions to preserve names, corrections, decisions, explicit negation/exclusions, constraints and unresolved questions.
- Clarified that saved memory is historical user context, not proof of current device/account/connectivity state; live runtime facts and verified results take precedence.
- Preserved explicit-only memory operations, conversation-scoped action state, delete cascades, summary redaction and digest invalidation.
- Tests: \`tests/test_context_memory_refinement.py\` and updated \`tests/test_database_conversations.py\`.
- Status: source batch committed; exact-HEAD Tier 1 validation pending. Physical window/file acceptance and Windows Tier 2 remain separate.


## 2026-12-20 — Category 03 Tier 1 closeout

- Exact source/test checkpoint: `e651ac1da567cf2fd713a020d6180339b2423c54`.
- Fast validation Run #75 passed on exact HEAD: **1,614 tests passed, 14 skipped, compileall passed**. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50555085517
- Category 03 is complete for source implementation and Tier 1 validation. Tests cover verified ordinal/other-file references, duplicate-name ambiguity, previous-app state swapping, explicit target-bearing retry, summary preservation guidance, memory/live-state separation and previous-app database persistence.
- Windows Tier 2 and physical HP Victus acceptance remain open. Summary/model quality and long-session continuity remain quality acceptance, not proven solely by unit tests.


## 2026-12-20 — Category 09 UI and Notifications source batch

- Added natural-language notification history retrieval and severity filters; \`/notifications\` now shows history, while \`/toast-status\` reads the Windows toast preference separately.
- History retrieval uses the central SQLite notification store and reports severity, read/unread state and timestamp. It executes in the broker worker, not the GUI thread.
- The central dispatcher suppresses routine application-success, wake-word starting/listening and VICE-resume events. Important background completions, warnings and errors remain.
- Equivalent unread warning/error events from the same source deduplicate within 60 seconds. Read/dismissed history is not silently collapsed; toast dismissal is preserved.
- Optional Windows toast-provider failures no longer make local history persistence appear to fail.
- Removed routine app-launch success, Gaming Mode ready, wake-word starting/listening, resume and spoken-alias success notifications.
- UI-010 audit: the canonical UI has one transient top-right toast and one persistent history dialog; no duplicate bottom renderer exists.
- Tests: \`tests/test_notification_history_policy.py\`, updated \`tests/test_command_router.py\`, and \`tests/test_ui_notification_contract.py\`.
- Status: source implementation committed; exact-HEAD Tier 1 validation pending. Physical display scaling/multi-monitor/Orb acceptance remains pending.


## 2026-12-20 — Category 09 Tier 1 closeout

- Exact source/test checkpoint: `eb352bd76ebf3a1d48a2b82399b24d861808e4ac`.
- Fast validation Run #77 passed on exact HEAD: **1,628 tests passed, 14 skipped, compileall passed**. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50556122533
- Category 09 is complete for source implementation and Tier 1 validation. Tests cover natural/slash notification history, severity filters, separate toast preference, 60-second warning/error deduplication, read/toast-dismissal behavior, optional OS-toast failure, routine-success suppression and the canonical single-toast/history-panel contract.
- Windows Tier 2 and physical display scaling/multi-monitor/Floating Orb acceptance remain open.


## 2026-12-20 — Category 11 Tier 1 closeout

- Exact source/test checkpoint: `b7827fb54d6c89c42169dcc8553bd402d7876c7f`.
- Fast validation Run #82 passed on exact HEAD: **1,651 tests passed, 14 skipped, compileall passed**. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50593828257
- Category 11 is complete for source implementation and Tier 1 validation. This covers typed command inventory, Chat/Voice broker routing, GUI-thread enforcement, emergency-stop boundaries, native confirmation for chat deletion, local search, mode/workspace/preference/voice/window/Orb controls and state queries.
- Windows Tier 2/package validation and physical HP Victus acceptance remain open. Do not infer microphone state transitions, actual display scaling, multi-monitor behavior or Orb positioning from Linux fast CI.


## 2026-12-20 — Category status and evidence reconciliation

The per-category specifications for 01, 02, 03 and 09 contained stale “Tier 1 pending” sentences below their later successful closeout sections. Those sentences have been replaced with the exact successful run IDs, tested commit SHAs and remaining acceptance boundaries. Category 11's original RECORDED labels have been reconciled to its source implementation and Tier 1 closeout: Run #82 passed 1,651 tests (14 skipped) with compileall on exact source/test HEAD `b7827fb54d6c89c42169dcc8553bd402d7876c7f`. No hardware acceptance is inferred from this CI evidence.

Current comprehensive validation Run #2149 is running on branch HEAD `90d90da8f84bf57bb861c915183d632bdfff9a11`. At the last check, 12 of 13 jobs had completed successfully; Windows clean-install smoke/package job was still running. Record final outcome only after that job completes.


## 2026-12-20 — Current branch validation checkpoint

- Source/test HEAD: `90d90da8f84bf57bb861c915183d632bdfff9a11`.
- Latest fast Run #83 passed: 1,651 tests, 14 skipped, compileall passed. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50594024950
- Comprehensive Tier 2 Run #2149 is in progress on that exact source/test SHA. Twelve of thirteen jobs passed at the last check; Windows clean-install/package smoke remains in progress. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50594024962
- Documentation-only status/evidence updates do not change the validated source/test tree; use the branch HEAD for the latest document revision.
- Categories 01–09 and 11 are source/Tier 1 closed. Category 10 remains active for physical Windows/Android acceptance, independent security review and the separately approved live database-encryption decision/migration. Active Windows DB encryption remains OFF.


## 2026-12-20 — Comprehensive Tier 2 validation closeout

- Comprehensive Run #2149 passed **13/13 jobs** on exact source/test HEAD `90d90da8f84bf57bb861c915183d632bdfff9a11`: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50594024962
- Linux and Windows Python 3.11–3.14 lanes, Windows SQLCipher/DPAPI/ACL and core compatibility, Android assembleDebug/unit tests, Linux/Windows dependency audits/SBOM, and Windows clean-install/package smoke all passed.
- Packaged-source full regression: **1,651 tests passed, 14 skipped**; isolated PySide6 Neural Orb lifecycle test also passed.
- Phase 1 package artifact ID: `17352688831`; inner package SHA-256: `53068d1e86ae4da000a39ca647367147400d69e9feb746dc1359af28aa7ecf35`; outer artifact ZIP SHA-256: `728724966431fda73062e67ed12d765e03aaffae44d662c0f0fbc56696065a6f`.
- The package is a Phase 1 test package, not a final release candidate. Category 10 remains open for physical Windows/Android acceptance, independent security review and the separately approved live database-encryption decision/migration. Active Windows database encryption remains OFF.


## 2026-12-20 — Category 10 REL-002 Emergency Stop approval-generation correction

- Category-level source/test commit: `9c90d7e756b5b6ca6134a2c72d0ba0308d41c63c`.
- The coordinator now supplies generation-bound execution tokens with an atomic side-effect-start boundary.
- Applied to companion phone actions and desktop app/game/media/task-plan execution; old approvals remain invalid after Stop followed by Resume.
- Regression tests cover the companion and desktop stop/resume race, stale token rejection and side-effect-start ordering.
- Fast validation and comprehensive Tier 2 are being triggered on the exact source/test tree; record their final run IDs and results before marking the source batch CI-validated.
- No live database encryption change, data migration, branch merge or `main` update was performed. Physical HP Victus/Poco acceptance and independent security review remain open.


## 2026-12-20 — REL-002 validation fixture correction

- Initial Tier 2 run exposed partial test doubles created with `WindowsActionBroker.__new__` that omitted the coordinator and proposal generation. Production-created brokers already receive both from normal initialization.
- Updated those fixtures to use a real `EmergencyStopCoordinator` and generation-bearing approved proposals; preserved fail-closed behavior and sanitized user-facing errors.
- Test correction commit: `bb87f2c5d8c265bb59d6a9f5b3757913e45e1f70`.
- Re-run fast validation and comprehensive Tier 2 against the updated exact source/test tree before recording a pass.


## Live status reconciliation — 2026-12-20 (refinement branch)

This section supersedes older branch/CI checkpoint statements above where they conflict. Historical evidence is retained; it is not rewritten as current evidence.

- Active branch: `feature/vice-complete-refinement`.
- Current source HEAD before this documentation-only reconciliation: `475e60b9cded869cf71df81359080159de06189c`.
- Latest source commits: `ad90e1ae` (Qwen3-ASR CUDA free-memory guard), `6a695bec` (serialize ASR model residency and expose privacy-safe wake microphone diagnostics), and `475e60b9` (resume opted-in wake listening after capture/TTS when idle).
- Latest fast validation: GitHub Actions Run #103, ID `50613065111`, exact HEAD `475e60b9cded869cf71df81359080159de06189c`, completed successfully. Job `Fast Python safety and action contracts` passed. Its full regression log reports **1,664 tests run, OK, 14 skipped**; compilation step succeeded. This is fast/Tier 1 evidence only.
- The CI log confirms the wake-word setup test currently regenerates both `VICE` and `HEY VICE` keyword labels. The user has asked to leave the wake phrase change for now; therefore do not treat standalone `VICE` removal as completed. Hardware tests must record the current behavior accurately.
- Comprehensive Tier 2 has not yet been demonstrated on exact HEAD `475e60b9`. Earlier 13/13 Tier 2 runs validate earlier source checkpoints only; they must not be represented as validating these three later commits.
- Current source work has not been physically tested on the HP Victus or Poco X6 Pro. Microphone endpoint selection, acoustic wake detection, TTS/capture handoff, Windows Hello prompt availability, network transitions and long-session behavior remain device acceptance items.
- No PR merge, main-branch update, rebase or unrelated branch integration was performed. Existing draft PRs remain independent.

### Ready-to-test boundary

The refinement branch is ready for a controlled **test session**, not a final release claim. Before testing on the HP Victus, pull this branch and use a disposable VICE profile/test data where possible. Preserve the existing user database and configuration. Do not enable database encryption, migrate the live database, weaken Windows Hello/Emergency Stop/policy controls, or download/replace models. Record the exact commit, Windows build, audio input endpoint, model inventory and sanitized logs. Start with launch/import and low-risk UI checks, then voice/wake/TTS, app/window controls, network/sleep recovery, and finally sensitive-action step-up using disposable test files. Stop and record a blocker rather than bypassing a failed security control.

### Remaining CI gate

Run the comprehensive Tier 2 matrix against the exact post-reconciliation branch HEAD. Until that run succeeds, label the branch **fast-CI passed; Tier 2 pending**. The existing Run #103 is not a comprehensive Windows/Android package validation.


## 2026-12-20 — Voice/wake-word and Qwen3-ASR post-closeout correction

This section supersedes earlier live-status statements above where they conflict. Historical Category 07 closeout evidence is retained; the following is an additional runtime correction on the same refinement branch.

- Exact source/test HEAD: `fbcd9d7f569b2ac831100807618aa82263194e67`.
- Fast validation Run #127 (ID `50623071874`) passed on this exact HEAD: **1,675 tests passed, 16 skipped; compileall passed**. The separate Sherpa real-model job also passed.
- **Wake-word result lifecycle:** the listener now reads Sherpa's keyword result immediately after each `decode_stream` call and resets the stream as soon as a result is returned. Previously it decoded all queued frames before reading the result, allowing a transient keyword result to be overwritten by a later frame. A regression test reproduces that exact transient-result case and asserts detection/reset occurs on the first decode.
- **Wake-word model assets:** production now uses the accuracy-oriented chunk-16 INT8 encoder/joiner with the FP32 decoder. The real-model CI smoke validated the upstream English sample audio using both the chunk-16 FP32 and production chunk-16 INT8 variants.
- The custom eSpeak-generated `Hey VICE` acoustic test was **skipped**, not passed or failed: the same eSpeak voice could not pass the model's known-keyword `LIGHT UP` control, so it was not a valid acoustic proxy. This does not prove the user's microphone/pronunciation works. Real `Hey VICE` recognition and false-trigger behavior remain HP Victus acceptance items.
- The keyword configuration still accepts both `VICE` and `HEY VICE`. The user previously deferred removing standalone `VICE`; do not claim that removal is complete.
- **Qwen3-ASR transport:** the worker uses UTF-8 standard streams and ASCII-escaped JSON-lines output. Regression coverage verifies Hindi/Unicode transcription round-trips without Windows ANSI encoding failures.
- **Qwen3-ASR resource/latency policy:** 2.5 GiB free-VRAM threshold is tested (3 GiB selects CUDA; 2 GiB selects CPU); model-load and inference durations/device are logged; worker startup is bounded to 60 seconds; inference timeout scales from 20 to 60 seconds with audio duration; failed workers are stopped before fallback and temporarily cooled down for 60 seconds to prevent repeated stalls and ASR model overlap.
- Sherpa remains the low-resource CPU wake detector. Qwen3-ASR is the preferred ASR engine; Faster-Whisper is a fallback, not a concurrently resident second ASR model. The main Ollama conversational model remains separate.
- Added the Sherpa CLI's missing `click==8.5.1` dependency to the voice optional requirements and project voice extra; the real-model CI job installs the pinned pronunciation/compiler dependencies.
- No branch merge, main update, live database migration or database-encryption activation was performed. Active Windows database encryption remains OFF.

### Remaining acceptance gates

1. Run comprehensive Tier 2 against the exact milestone HEAD and verify the Windows Phase 1 package and Android debug APK artifacts.
2. On the HP Victus, test actual spoken `Hey VICE`, repeated wake cycles, ordinary-speech false triggers, orb/PTT microphone handoff and listener restoration, headset/default-device changes, TTS self-trigger prevention, sleep/resume and long-session responsiveness. Capture only sanitized diagnostics; do not upload raw voice.
3. Measure Qwen3-ASR model-load/inference latency and actual CPU/GPU choice on the RTX 4050; verify fallback remains bounded and does not leave Qwen ASR and Faster-Whisper resident together.
4. Complete Poco X6 Pro acceptance, independent security review and the separately approved live database-encryption decision/migration. Category 10 remains active until these gates have evidence.



## 2026-12-20 — Exact-HEAD comprehensive validation and package closeout

This section supersedes older "Tier 2 pending", artifact-pending and package-pending statements above. Historical category evidence remains historical.

- Branch: `feature/vice-complete-refinement`.
- Exact source/test HEAD: `203f4d17e3a3f7df5e71cea82d13b3d578a1ef94`.
- Comprehensive validation [Run #2157](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50623306965): **13/13 jobs passed**. The Windows clean-install smoke and Phase 1 package upload step passed.
- Fast validation [Run #128](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50623306730): **1,675 tests passed, 16 skipped; compileall passed**. Separate Sherpa real-model smoke: upstream English sample test passed; synthetic Hey VICE test skipped because the eSpeak LIGHT UP control did not pass.
- Windows package artifact `17365875169`: outer ZIP SHA-256 `b5e29ac156124df176a9846407c03b00001ff3ba1c1f9b254e92d66b498c245d`; inner source ZIP SHA-256 `55c551978949e7f4ec80c45f05ce13752aeac77869e8f4e462f766edcf823171`. Both were verified against the downloaded bytes and embedded checksum.
- Inner package manifest: source commit `203f4d17e3a3f7df5e71cea82d13b3d578a1ef94`; build ID `github-50623306965.1`; 492 payload files plus the manifest (493 entries).
- Android debug APK artifact `17364308754` published after assembleDebug and unit tests passed. Debug-signed test build only.
- Physical HP Victus/Poco acceptance and independent security review are not covered by CI and remain open. Windows live database encryption remains OFF; no live migration was performed.
- Do not merge/rebase `main`. The next execution step is a controlled HP Victus/Poco acceptance session using this exact commit and disposable test data; do not upload raw voice, databases, keys or personal logs.


## 2026-12-20 — High-DPI mode/sidebar SVG regression validation

- Exact source/test HEAD: `2c88622d372c654d00767cd4ba5623d9f5b8cf6c` on `feature/vice-complete-refinement`.
- The supplied PySide6 UI retains the existing inline SVG renderer and six mode icons plus seven registered sidebar icon assets. Regression coverage now checks high-DPI QPixmap/devicePixelRatio rendering, transparent background and antialiasing, active/inactive mode colours, all six modes, and the seven sidebar navigation destinations/collapsed-state behaviour.
- Fast validation Run #160 (ID `50634278994`) passed on this exact SHA: **1,682 tests passed, 16 skipped**, compileall passed. The Sherpa real-model keyword/acoustic smoke job also completed successfully.
- The real-model smoke output confirms both `VICE` and `HEY VICE` keyword labels are still generated. Standalone VICE removal remains deferred by the user and is not marked complete. Synthetic acoustic results must be interpreted from the job log; a passing job alone is not proof of the user's microphone/pronunciation on the HP Victus.
- This fast result does not replace comprehensive Tier 2. Trigger and inspect the 13-job Windows/Linux/Android/security/package matrix against the exact source/test SHA before declaring the UI batch fully validated.
- Physical Windows display scaling, multi-monitor layout, sidebar interaction, wake-word recognition, Windows Hello, and Poco X6 Pro acceptance remain outside CI. Active Windows database encryption remains OFF; no live database migration or branch merge is authorized by this checkpoint.


## 2026-12-20 — UI icon validation handoff correction

- Documentation/milestone branch HEAD: `a2470f2513efb5f68516d9851306cefbeb57b384`; source/test SHA remains `2c88622d372c654d00767cd4ba5623d9f5b8cf6c`.
- Fast Run #160 passed on the exact source/test SHA with 1,682 tests passed, 16 skipped, compileall passed; Sherpa real-model smoke job passed.
- A comprehensive validation marker was committed at `validation-milestones/2026-12-20-high-dpi-ui-icons.md`. The validation workflow is enabled and configured for this path, but GitHub has not exposed a run for marker commit `a2470f2513efb5f68516d9851306cefbeb57b384` yet. Do not claim Tier 2 was triggered or passed. A manual workflow-dispatch action is not available in the connected GitHub actions for this session.
- Next automated gate: manually dispatch `.github/workflows/validation.yml` on `feature/vice-complete-refinement` or obtain the workflow run created by the milestone push; then verify all 13 jobs and artifacts against the exact checked-out SHA.
- The physical HP Victus/Poco tests and independent security review still require target-device/reviewer access. Active Windows DB encryption remains OFF.


## 2026-12-20 — Live Mode regression and comprehensive validation closeout

- Branch: `feature/vice-complete-refinement`.
- Exact validated branch HEAD: `006545e0c884c6b8d07bb871e11f783c1456158b`.
- Live Mode regression coverage added for five consecutive turns without reactivation, interruption-generation invalidation while preserving session context, TTS stop/replacement invalidating stale completion callbacks, exactly-once completion notification, and resuming capture after TTS ends. The supported intent fixture uses a direct request phrase recognized by the current classifier; classifier policy was not weakened.
- Fast validation Run #2166 (workflow ID `50655506324`) passed: **1,711 tests passed, 16 skipped**, compileall passed, and the separate Sherpa real-model keyword/acoustic smoke job passed. This is automated CI evidence, not HP Victus microphone acceptance.
- Comprehensive validation Run #2166 (workflow ID `50655506373`) passed **13/13 jobs** on exact milestone HEAD. Coverage: Linux/Windows Python 3.11–3.14; Windows SQLCipher/DPAPI/ACL; Windows Python 3.14 core compatibility; Android assembleDebug and unit tests; Linux/Windows dependency audits and SBOM; Windows clean-install and Phase 1 package smoke.
- Windows clean-install job completed the disposable-directory installer exercise and uploaded the Phase 1 package. Artifact ID `17378750043`, size 2,333,465 bytes, outer artifact SHA-256 `c5028312c0f592a8fdf74ae1546cfdd346a758d13cfa55e7631970203fc7c4b4`. The embedded package manifest/checksum remains authoritative for the inner package identity.
- Android debug companion artifact ID `17378370652`, size 10,077,018 bytes, SHA-256 `7fbec4c3090e256bb4e759599efceca9eee38349d0cc0a9b7ba506d502d123ae`. CI build/unit tests passed; this does not mean installed or physically accepted on the Poco X6 Pro.
- Dependency evidence artifacts: Windows `17378655096` (SHA-256 `86ee6bc5e3399965eeaecb343e06c7e2629c3ed5b09e93dedebefd13fa9c2582`); Linux `17377417977` (SHA-256 `c3ede0ae204f3340336977e60d44c67cbd0eb4ca81ec012a5a047da2954d4d1c`).
- Live Mode remains **half-duplex**. Voice-triggered barge-in is not implemented; regression tests validate cancellation/stale-callback safety and handoff, not full-duplex interruption.
- No merge/rebase/main update, live database migration, or database-encryption activation occurred. Active Windows database encryption remains OFF.
- Remaining acceptance: HP Victus microphone/wake-word, repeated turns, TTS/echo, ASR latency/resource use, device changes, sleep/resume and long-session responsiveness; Poco X6 Pro install/biometric/companion acceptance; independent security review; and a separately approved live database-encryption decision/migration.


## 2026-12-21 — Approval-bound Windows UI Automation inspection

- Feature branch: `feature/vice-complete-refinement`; no main-branch merge/rebase.
- Added `vice/ui_automation.py`: bounded Windows UI Automation control-tree metadata inspection through static PowerShell and the Windows UIAutomation assemblies. No ValuePattern/TextPattern reads, clicks, typing, clipboard access or screenshots are performed.
- Integrated `inspect_ui_controls` as a supported task operation. `PolicyBroker.propose_ui_inspection` resolves the visible target and binds its exact title/HWND/PID; the normal one-use approval lifecycle is required before `execute_approved` can inspect it.
- The adapter rechecks foreground HWND/PID before and after inspection; it bounds runtime, output bytes, element count and depth; password-control names are suppressed. Returned control names are untrusted data, not instructions.
- Added adapter and integration tests covering approval gating, target identity, focus changes, output bounds, timeout, password-name suppression, executor binding and task-operation registration.
- Fast validation Run #209 (ID `50676987930`) passed on source/test SHA `68843bb1742c3711258440ca1fd6932ee082f0b5`: **1,727 tests passed, 16 skipped; compileall passed**. Sherpa real-model keyword/acoustic smoke passed.
- Comprehensive validation Run #2170 (ID `50677002702`) is running against documentation-inclusive HEAD `7f56c5a7f7080253e4943fa435388f344343e1e8`. Do not call Tier 2 complete until all jobs and the clean-install/package gate pass on this exact SHA.
- Physical Windows UI Automation provider acceptance remains pending on the HP Victus; CI mocks validate policy/adapter contracts but cannot prove provider behavior against installed applications. HP Victus/Poco acceptance, independent security review and the separately approved live database-encryption decision remain open. Windows database encryption remains OFF.


## 2026-12-21 — Conversation clarification lifecycle and stale-context correction

The continuation from the prior session's acknowledgement fix exposed a second conversation-state defect: special fast paths could answer a new request before the pending clarification was inspected. For example, after VICE asks which folder to search, a local question such as “What time is it?” could be answered while the old folder question remained persisted; a later short answer could then be consumed by the wrong request.

Changes on `feature/vice-complete-refinement`:

- `vice/supplied_ui/vice_backend.py`: added a bounded acknowledgement recognizer for combined acknowledgements such as “Thanks, got it”; task clarification persistence is now checked and fails safely when it cannot be saved.
- Added a pending-context transition before slash-command, self-interface, local-report, notification, reminder, capability and other fast-path routing. Clearly new questions/commands supersede pending task clarification, application selection or action-reference state. Short slot answers retain the pending state for the existing safe continuation path.
- The transition clears persisted state before routing the new request. If clearing fails, the request is not prepared or executed and VICE reports the storage problem instead of leaving ambiguous state.
- `vice/local_intents.py`: added pure `is_local_query_request()` classification so read-only local fast paths can supersede stale clarification without executing the report twice.
- `tests/test_request_outcomes.py`: added coverage for acknowledgement normalization, actual slot answers, clarification persistence failure, question/action supersession, local/notification/reminder commands, pending-state retention/clearing, unrelated pending-state kinds and fail-closed storage behavior.
- `tests/test_local_intents.py`: added pure local-query classification coverage, including educational-query exclusions.

Relevant implementation/test commits include `0ee11e8`, `ba81e26`, `242f917`, `baaebf9`, `dcafb5a`, `8facf7b`, `3fcdf1e`, `c0b5689`, `ee63121`, `8b1ed3f`, `5bd7a69`, `131976e` and exact test checkpoint `3c2e310f293b793eb77838a5910160c2715cf260`.

**Validation:** Fast validation Run #225 (ID `50682717144`) was observed in progress on exact test HEAD `3c2e310f293b793eb77838a5910160c2715cf260`; no pass/fail conclusion is recorded yet. No local repository checkout is attached to this session, so tests were not run locally. No manual workflow dispatch, PR merge, branch merge/rebase, main update, database migration or runtime-default change was performed.

**Remaining:** inspect Run #225 to completion and fix any failures before stacking further conversation-pipeline changes. Then add broader end-to-end request-routing tests for stale clarifications across all fast paths, corrections, interruptions, multi-step follow-ups and independent action completion verification. Physical local-model/voice quality remains a separate HP Victus acceptance gate.


### 2026-12-21 — Run #225 failure analysis and verified-reference correction

Run #225 (ID `50682717144`) completed with **one failure** in the full Python suite: 1,744 tests ran, 16 skipped, one failed. Compilation passed and the Sherpa real-model keyword/acoustic smoke job passed. The failing test was `test_clarification_outcome_returns_a_question_without_preparing_actions`: its mocked `_save_action_state` returned `None`, which no longer represents a successful save after clarification persistence was hardened to require a truthy storage result. The fixture was corrected in commit `11413e4a26695c816fb3cf9b310fdaf5fd6c3c26` to return `True`. This was a fixture correction; the fail-safe production behavior was retained.

The subsequent audit found a genuine verification-boundary defect: `launch_app()` and `execute_task_proposal()` could call `_persist_verified_action_result()` before checking `ActionExecutionResult.verified`. An accepted-but-unverified operation could therefore be considered as a source of conversation follow-up references. The source now persists references only for `completed_verified` results. Tests were updated to assert that unverified direct/planned actions do not write verified references. Source commit: `147a34426ad1c56c12aec9cfda0e36bd232141dc`; test commit: `d293af9320b0e57fee1c10fb5c7f8ca6a02f0970`.

A prompt contradiction was also removed: the task planner previously said both to use the structured `clarification` outcome and to choose `unsupported` whenever a required detail was missing. It now reserves `unsupported` for operations outside the supported allowlist and uses `clarification` for missing parameters. Source commit: `faa45a32b8d6d0ee02a72bc70365e4172d2ce464`; a parser/prompt regression test was added in `ccd9dd7bda2ac377cd47639d95223acc5fb5c786`.

**Validation status:** Run #225 does not validate the corrected fixture or later source/test changes. No new workflow run was returned for the latest source/test commits at the time of this update. Do not mark the current tree validated. No local checkout is attached for local execution. The next required gate is a fresh Fast Validation run on the exact latest source/test HEAD, followed by investigation of every failure. Do not rerun Run #225 unchanged; it targets the earlier failing commit.


### 2026-12-21 — End-to-end routing and unverified-reference regression coverage

Follow-up test review found an existing assertion in `tests/test_verified_action_results.py` that expected an accepted-but-unverified action to call the verified-reference persistence helper. That expectation contradicted the safety contract and was corrected to assert no persistence. Commit: `1035307dc8a2962121eb74a341b871e96f974745`.

Additional end-to-end routing tests now exercise a pending folder clarification followed by “What time is it?”: VICE must clear the old state before the local clock fast path returns. A second test verifies that failure to clear the old state blocks the fast path rather than allowing the old question to remain attached. The test doubles and imports were corrected in commits `2bd7c41e37c42309fa52b9bb33854c8a0979a900`, `64f6209f9d0e4a9194e870bea664334e2f34d48c` and `80b62790913697ed5834057deb3f3f79444b941f`.

The planner prompt regression test now asserts that a missing required detail yields a typed clarification, while unsupported is reserved for an operation outside the allowlist. The current implementation/test set includes the stale-state transition, acknowledgement/persistence, local/notification/reminder classification, verified-reference boundary and planner prompt correction.

**Current validation remains pending.** Run #225 failed on the earlier fixture-only mismatch (1,744 tests, 16 skipped, one failure); Sherpa smoke and compileall passed. The fixture was corrected, and subsequent source/test commits added the verified-reference guard, planner prompt correction and dynamic routing tests. No workflow run or commit status was returned for the latest test commit `1035307dc8a2962121eb74a341b871e96f974745`. Do not report the current tree as passing. The next gate is a fresh Fast Validation run on the exact current branch HEAD; this session has no local checkout and no workflow-dispatch action available. No PR/branch merge, rebase or main update was performed.


### 2026-12-21 — Conversation clarification and verified-reference Tier 1 closeout

Tier 1 Fast Validation **Run #244 passed** on exact source/test commit `65764b52a7097fd0fb96c3ecb2a503c8552960c9`: **1,750 tests passed, 16 skipped**, compileall passed, and the Sherpa real-model keyword/acoustic smoke job passed. Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50683591219

This closeout includes the corrected test fixture for successful clarification persistence, pending-context clearing before the full set of deterministic fast paths (local/live facts, voice, explicit memory, media, wireless, system controls, notifications, reminders/timers, self-interface, slash commands and explicit action requests), end-to-end stale-clarification routing tests, and the distinction between conversational memory-recall questions and explicit memory writes.

It also includes the verified-reference boundary: only `completed_verified` action results may persist app/file/search follow-up references; accepted-but-unverified direct or planned actions do not. Missing task parameters now produce a structured clarification, while unsupported is reserved for operations outside the supported allowlist.

**Validation limits:** Run #244 is Linux/Python 3.12 Tier 1 evidence plus the Sherpa real-model smoke. It does not establish local Ollama intent quality, ASR replay quality, Windows device behavior, physical HP Victus voice acceptance, or the comprehensive 13-job Tier 2 release matrix. Those remain separate gates. No main-branch update, merge/rebase, PR merge, live database migration or runtime-default change was performed.


### 2026-12-21 — Acknowledgement isolation across pending question types

The passing Tier 1 batch exposed one adjacent consistency gap: a short acknowledgement was already protected for `task_clarification`, but could still be considered a target answer for `action_reference` or a failed choice for `application_selection`.

Corrections:
- `vice/task_planner.py` now leaves a pending action-reference request untouched when the user says a short acknowledgement such as “Thanks, got it”; it is not converted into a target like “close Thanks, got it”.
- `vice/supplied_ui/vice_backend.py` now reminds the user that an application choice is still pending and asks them to select a numbered option or cancel. It does not send the acknowledgement to application resolution or the planner.
- Added regression coverage in `tests/test_task_planner_extended.py` and `tests/test_language_intent_refinement.py`.

Implementation/test commits: `e08cda85df6235005ae956c3d5a40f42936d7886`, `8a45569dce1d6cdae153de6c14d863a06c9e6cb3`, `0b86388157e7e4e9e82274eb15bda7cb8840ae64`, `60f392b3f726925b49f68026c1314c09b3f1f821`, `775b13d2740d42b156e45067c1109969e8695e5d`.

**Validation:** Fast Validation Run #249 (ID `50683908980`) passed on exact test commit `775b13d2740d42b156e45067c1109969e8695e5d`: **1,752 tests passed, 16 skipped**, Python compilation passed, and the Sherpa real-model smoke job passed. The synthetic eSpeak keyword case was skipped because the generated sample did not pass the model's known-keyword control; the upstream English sample test passed.

### 2026-12-21 — Explicit correction handling for pending action references

A follow-up review found that the application-selection resolver already accepted correction phrasing (for example, “No, I meant Edge”), but the pending action-reference resolver could preserve the correction prefix as part of the target. It now strips a small allowlist of explicit correction prefixes only while answering a live action-reference clarification. A correction such as “No, I meant Edge” resolves the target of the original request; it does not create a new action or bypass normal planning/approval. Added regression tests for action-reference corrections and application-selection corrections.

Source/test commits: `c079f1ffbad80e1aeed8f15d9d90f1704e252865`, `d229510b0c7856664ba7faabf7a26d0325da527c`, `0f0f39e58c2613ccf19169c6bb43e8bb1c1ae4bf`, `11c46e0b2b0e0289a912052761c7d04857533632`. Fast Validation Run #253 (ID `50684920997`) exposed one test failure: the application-choice resolver handled “No, I meant Edge” but did not yet handle “Actually, Edge”. The resolver's correction-prefix allowlist was expanded consistently. The fix is commit `863488b10aa95391317e5114aeb69ff40791600b`. Fast Validation Run #254 (ID `50685096536`) passed on that exact source commit: **1,754 tests passed, 16 skipped**, compileall passed, and the Sherpa real-model smoke job passed. The correction-handling batch is now Tier 1 validated.

### 2026-12-21 — Work Mode automatic window arrangement and restoration

Reconciled the remaining MODE-004 manual-only fallback against the active source. Work Mode now attempts a left/right layout for one uniquely visible ChatGPT window and one uniquely visible Visual Studio Code window. It reads back the geometry before reporting success, rejects missing or ambiguous targets, and attempts to roll both windows back if a partial arrangement fails. Existing windows are snapshotted before Work Mode and restored on exit using HWND/PID identity where available, with exact-title uniqueness as the fallback. Newly opened windows are not forcibly closed. The Qt UI retries window discovery asynchronously and keeps a truthful manual-arrangement fallback.

Implementation/test commits: `addeb052fb6ae65fd49daffb01e8b4c9338acca1`, `c3b5f7b73e01e8f100e8eaf592295ec23a3947d8`, `18cc59dda359321088e9f8169117fe939da551b1`, `6d25b5fb0e785fb7fed28e6fe01af23e370b8643`, and `adb79662d70ef150ec397018b25f18e77cdfaf11`.

**Tier 1 validation:** Run #260 (ID `50686601609`) passed on exact SHA `adb79662d70ef150ec397018b25f18e77cdfaf11`: **1,760 tests passed, 16 skipped**, Python compilation passed, and Sherpa real-model keyword/acoustic smoke passed. Run #259 exposed one stale UI assertion expecting the removed manual-only wording; the assertion was updated to check the new layout flow and truthful fallback.

**Tier 2:** Comprehensive validation Run #2172 (ID `50686778569`) completed successfully: **13/13 jobs passed**. It covered Linux Python 3.11–3.14; Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL; Windows Python 3.14 core compatibility; Linux/Windows dependency audit and SBOM; Android `assembleDebug`; and Windows clean-install smoke plus Phase 1 package/checksum upload. Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50686778569. The run validated marker SHA `f770020d2536bdba894ca36fdd9384266c099eda`; branch HEAD at the first Tier 2 reconciliation checkpoint was `8d725f0440ec68aa174b1b8fb32f7f86c760018a`; subsequent commits in this audit session are documentation-only.

**Still required:** physical HP Victus acceptance for actual browser title matching, multiple monitors, app minimum-size behavior, and window restoration. No physical desktop was available in this session. The branch remains `feature/vice-complete-refinement`; `main` was not modified.


## 2026-12-21 — Semantic Windows UI Automation actions

The read-only UI Automation inspection foundation has been extended with an approval-bound semantic control action path, integrated through the existing task planner, PolicyBroker, WindowsActionBroker and approved executor. The new ui_control_action operation supports invoke, toggle, select and set_value on one uniquely matched control in the exact currently foreground window.

Selectors are exact and non-positional: an action requires ControlType plus an Automation ID and/or exact control name. The provider rejects missing or ambiguous matches, disabled/off-screen/password controls, unsupported control/pattern combinations and foreground HWND/PID changes. It uses static PowerShell, passes model/user values through environment variables rather than command interpolation, bounds provider runtime/output, and does not return field contents. set_value accepts only the exact supplied printable literal, blocks controls whose identifiers/names indicate credential or other sensitive fields, and verifies the exact value internally without returning it. Toggle, Select and SetValue report verified only after provider read-back; Invoke remains accepted-but-unverified because invocation alone does not prove the requested application outcome. Emergency Stop is checked before provider startup and before the side-effect boundary.

Added adapter, policy/executor integration and task-planner validation tests. This is a first semantic-action slice, not full desktop automation completion. Remaining work includes robust provider interruption/cancellation, richer Invoke postcondition verification, application-specific UIA compatibility, visual/region grounding, observation-decision-action-verification orchestration, retry/recovery/idempotency, end-to-end tests and target-PC acceptance. CI must pass on the exact source/test HEAD before this milestone can be marked validated. No local Windows provider test or HP Victus acceptance is claimed.


### Semantic UIA hardening follow-up

After the first passing Tier 1 run, the action adapter was tightened before further feature work: selector traversal now uses a bounded 500-node Control View walk (rather than materializing an unbounded FindAll result); UIA action payloads, including literal text, are sent over subprocess stdin instead of process environment variables; the cancellation token's side-effect boundary is marked only after the target identity and provider prerequisites have been checked; and TogglePattern is permitted on standard Button controls as well as CheckBox controls. A fresh exact-HEAD Fast Validation run is required for these follow-up edits.

### UIA selector provenance hardening

The task-plan validator now requires every non-empty control name or Automation ID to appear in the current user request, and requires set_value text to match a literal substring of that request exactly. This prevents model-invented control labels/IDs and paraphrased form contents from reaching the UIA provider. The bounded traversal now also rejects a tree that reaches the 500-node cap even if the traversal queue happens to be empty at that boundary. Exact-HEAD Fast Validation is pending for these additions.

## 2026-12-21 — Explicit local OCR visual-click fallback

Added a separate ui_visual_click operation for cases where the user explicitly asks for visual/OCR interaction and UIA semantics are not suitable. The approved operation resolves one visible window, captures only its client area in memory, uses local Tesseract OCR, and clicks the center of one unique exact high-confidence text match. It does not persist or transmit screenshots/OCR text and never accepts model-generated coordinates. It rejects ambiguous matches, low-confidence/missing text, stale foreground HWND/PID or changed window geometry, oversized capture regions, and cancellation before input. This operation always requires per-step approval and is reported accepted-but-unverified; the application outcome still needs a separate observation.

Added unit tests for unique/ambiguous/no-match OCR, confidence, stale identity, capture bounds, cancellation and planner/approval/executor routing. This is a text-grounded visual fallback only; icon-only/custom canvas vision and observe-decide-act-verify orchestration remain open. Fresh exact-HEAD Fast Validation is required.

## 2026-12-21 — Explicit local OCR visual-click fallback

Added a separate ui_visual_click operation for cases where the user explicitly asks for visual/OCR interaction and UIA semantics are not suitable. The approved operation resolves one visible window, captures only its client area in memory, uses local Tesseract OCR, and clicks the center of one unique exact high-confidence text match. It does not persist or transmit screenshots/OCR text and never accepts model-generated coordinates. It rejects ambiguous matches, low-confidence/missing text, stale foreground HWND/PID or changed window geometry, oversized capture regions, and cancellation before input. This operation always requires per-step approval and is reported accepted-but-unverified; the application outcome still needs a separate observation.

Added unit tests for unique/ambiguous/no-match OCR, confidence, stale identity, capture bounds, cancellation and planner/approval/executor routing. This is a text-grounded visual fallback only; icon-only/custom canvas vision and observe-decide-act-verify orchestration remain open. Fresh exact-HEAD Fast Validation is required.


### Visual OCR dependency and recovery safeguards

The visual-click provider now preflights the Tesseract executable and fails with an explicit setup message before any click if the engine is missing. The optional desktop installer checks for Tesseract and informs the user; it does not silently download or install third-party software. Both semantic UIA actions and visual OCR clicks are classified as non-idempotent for recovery, so interrupted or uncertain outcomes require manual state inspection and a fresh user request rather than automatic replay.


### Explicit UIA Invoke postcondition verification

The semantic UIA action now accepts an optional expected visible-text postcondition for Invoke actions. The planner requires that phrase to be explicitly present in the current user request and distinct from the invoked control name. The PowerShell provider checks that the expected text was absent before invocation, then polls the approved window's bounded UIA control tree for one exact visible match afterward. It reports verified only when the expected phrase appears exactly once and the original foreground window remains active; otherwise the invocation stays accepted-but-unverified. This uses only UIA control names (not field values), keeps the 500-node limit, and does not capture screenshots. Fresh exact-HEAD validation is required.


### Visual OCR postcondition verification

The visual-click action now accepts an optional expected visible-text phrase, but only when it is distinct from the clicked text and explicitly present in the current request. VICE first confirms the expected phrase was not already visible, sends the approved click, then captures the same approved client area again in memory and runs local OCR. It reports verified only when the expected phrase appears exactly once afterward and the same foreground window/geometry is still active. If verification cannot be performed, the click remains accepted-but-unverified and is never replayed automatically. Added regression tests for successful postcondition verification and pre-existing expected text. Windows CI now parses both static PowerShell UIA scripts to catch syntax errors before device acceptance.



## 2026-12-21 — Desktop UI automation hardening and packaging

This supersedes the earlier "first semantic-action slice" status where later work below closes a listed gap.

- **Semantic UIA:** bounded Control View traversal (maximum 500 visited controls), exact unique selectors, foreground HWND/PID revalidation, enabled/on-screen/password-control checks, and Invoke/Toggle/Select/SetValue patterns. Action payloads are sent to a static PowerShell provider over standard input. Provider execution is bounded and can be terminated on Emergency Stop; timeout/cancellation after the side-effect boundary is marked uncertain.
- **Postconditions:** Toggle/Select/SetValue require provider read-back. Invoke supports a distinct user-grounded expected visible-text phrase and is verified only if absent before and uniquely present afterward; otherwise it remains accepted-unverified.
- **Visual fallback:** explicit approval, client-area-only in-memory capture, local Tesseract OCR, unique exact high-confidence text match, no model-generated coordinates, no screenshot/transcript persistence or transmission, and optional absent-before/unique-after visible-text verification.
- **Policy and recovery:** every UIA/visual action requires per-step approval; proposals bind the exact foreground window; UIA selectors and SetValue literals are validated against the current request; sensitive field names and credential/personal-data-like values are rejected. Both operations are non-idempotent: uncertain actions stop the plan and are never automatically replayed.
- **Packaging:** release-package requirements now explicitly include the UIA and visual-automation modules, desktop inspection/window-control dependencies, OCR system requirements, and the associated tests. The installer already reconciles the pinned Pillow/pytesseract system dependencies, pyautogui desktop extras, and separately installed Tesseract engine with an explicit setup message.
- **Planner contract:** clarified that visual-click reason is empty unless the user explicitly names a distinct expected visible-text postcondition.

Fast validation Run #50729803517 passed on checkpoint 6ce77cf667f73b47cec39c84e613d7bc9153c05c: **1,806 tests passed, 17 skipped**. After the sensitive-input guard, package-required-module checks and test corrections, Fast Validation Run #50730638158 passed on exact source/test HEAD f1ea3e11c8ec7f81ad4150453cec432ff538323a: **1,806 tests passed, 17 skipped**, compileall passed, and the real-model Sherpa wake-word smoke passed. This is the current Tier 1 evidence; Tier 2 full platform/package validation is next.

**Remaining acceptance boundary:** icon-only/custom-canvas controls without UIA metadata or visible text are not supported; elevated-app access is not bypassed; multi-monitor/DPI and app-provider compatibility require physical HP Victus acceptance. No continuous capture or vision-model download was introduced. See docs/refinement/problems/11-desktop-ui-automation.md for the scope and target-device acceptance checklist. Tier 2 validation on the final exact HEAD is still required.



## 2026-12-21 — Desktop UI automation Tier 2 validation closeout

**Tier 2 passed**

Comprehensive validation Run #50730866410 passed **13/13 jobs** on validation marker commit 5d34b58a128422664a1f533b03c64a81c379ece2. This run covered Linux Python 3.11–3.14, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL regression suites, Windows Python 3.14 core/PySide6 compatibility, Linux and Windows dependency audits/SBOMs, Android companion assembleDebug, and the Windows clean-install/package smoke.

The Windows clean-install job built the Phase 1 package, ran the installer in a disposable directory, verified the installed app/config and supplied PySide6 workspace imports, installed voice/desktop test dependencies, and ran the packaged-source regression suite. The package and checksum upload completed successfully. Tier 1 Fast Validation Run #50730638158 also passed on implementation source/test SHA f1ea3e11c8ec7f81ad4150453cec432ff538323a (1,806 tests passed, 17 skipped; compileall and real-model Sherpa smoke passed).

**Implementation status:** code integration, regression coverage, package inclusion and CI validation are complete for the supported UIA + OCR-text + existing Win32/browser interaction paths. The feature remains approval-gated and local; uncertain side effects are never automatically replayed.

**Not claimed complete:** physical HP Victus acceptance. The user must still exercise the checklist in docs/refinement/problems/11-desktop-ui-automation.md. Icon-only/custom-canvas controls without accessible metadata or visible text, elevated-app integrity boundaries, and multi-monitor/DPI-specific cases remain explicit limitations. No branch merge was performed; main remained unchanged at ea4f009e4a3f0e968cc13d650d823a320ff8f9d6.


## 2026-12-21 — Phase 2 conversation quality baseline harness

Added a non-runtime acceptance harness on `vice-reset`:
- `scripts/conversation_acceptance.py`
- `tests/test_conversation_acceptance.py`
- `docs/VICE_CONVERSATION_EVALUATION_PROTOCOL.md`

The harness evaluates ten fixed multi-turn scenarios across Chat and Voice output-surface policies. It reuses `OllamaManager._system_prompt()`, `conversation_system_prompt()`, `build_fallback_chat_runtime_facts()` and the existing loopback-only `OllamaClient` request settings. It pins one exact already-installed model per run and refuses to pull a missing model. It records model digest, prompt hash, first-token latency, wall latency, prompt/evaluation token counts and throughput, plus a human review rubric.

**No production behavior was changed.** No new runtime dependency, prompt rule, model download, action execution, database write or audio capture was added. The script uses `think: false` and leaves temperature/top-p at the installed model defaults to establish a comparable conversational baseline.

Local mocked validation: syntax compilation passed and 8/8 focused tests passed. This is not yet GitHub CI validation, real Ollama model evaluation, spoken-audio acceptance or full Phase 2 acceptance. Run the documented benchmark on the target Windows PC, inspect the report, then research and change one measured variable at a time.


## 2026-12-21 — TTS research and current-path audit

Inspected the active TTS path before choosing another engine:
- TTSSpeaker in the supplied UI delegates to SpeechController in vice/voice.py.
- Current Piper output is synthesized as a complete temporary WAV before playback; pyttsx3 is the fallback. This is not streaming audio generation.
- Existing queue ordering, Stop Speech cancellation/barrier and completion callbacks must remain intact.
- sounddevice is already part of the optional voice dependencies and may support PCM streaming without adding another playback library, subject to Windows output testing.

Research note added: docs/VICE_TTS_TECHNOLOGY_RESEARCH_2026-12-21.md. The recommended first candidate to evaluate is Kokoro-ONNX 82M (isolated Python 3.12, CPU first, then optional GPU). NVIDIA NVIGI Qwen3-TTS 0.6B Q4_K_M is a second candidate if Kokoro quality is insufficient; it offers Windows PCM callbacks but requires native integration and license/runtime review. The official Qwen3-TTS Python path is not currently a true streaming audio API.

No model download, dependency installation or production TTS code change was performed. Piper remains the fallback. Actual A/B listening, latency/resource measurements and packaged-Windows acceptance remain pending.


## Voice-output audit findings — 2026-12-21

These are tracked as evidence-backed findings / hypotheses. No production code has been changed.

| ID | Finding | Evidence | Status |
|---|---|---|---|
| VOICE-OUT-01 | Shared punctuation normalization may flatten Piper prosody | SpeechController normalizes text before engine selection; the shared helper replaces ? and ! with periods. The same text is then sent to Piper and Windows TTS, although the code comment cites SAPI behavior. Piper upstream issue #128 treats punctuation as prosody-relevant. | Research hypothesis; compare identical audio samples before changing |
| VOICE-OUT-02 | Current Piper output is not streaming | Piper synthesizes the complete utterance into a temporary WAV and then plays it with winsound. | Confirmed source behavior; streaming architecture pending |
| VOICE-OUT-03 | Spoken-text normalization does not shorten long answers | The helper strips/normalizes formatting and punctuation but does not summarize. Long model responses therefore remain long when spoken. | Confirmed source behavior; concise voice surface policy needs model evaluation |
| VOICE-OUT-04 | LLM and TTS waits are serial | The UI starts TTS after the complete LLM response; Piper then synthesizes the full utterance before playback. | Confirmed source behavior; sentence-boundary LLM-to-TTS bridge pending |

Research and candidate evaluation are documented in `docs/VICE_TTS_TECHNOLOGY_RESEARCH_2026-12-21.md`. Keep Piper and Windows TTS as fallbacks. Evaluate Kokoro-ONNX first and NVIDIA NVIGI Qwen3-TTS second; do not download or integrate either until the local model baseline and target-Windows A/B test are reviewed.

| VOICE-OUT-05 | Current live voice session is half-duplex | Main window stops microphone capture while VICE speaks and returns to listening after TTS completion; the LiveSession state machine transitions through SPEAKING. | Confirmed source behavior; full-duplex barge-in requires a separate AEC/VAD/interruption design |

| VOICE-OUT-06 | One-wake-word Live Conversation is opt-in | Example config sets live_mode_enabled=false; the Voice & Speech toggle must be enabled for follow-up listening after one wake word. | Confirmed default; verify actual user setting before classifying repeated wake prompts as a runtime bug |
| VOICE-OUT-07 | Auto TTS may fall back to Windows voice | SpeechController uses Piper only when a Piper voice ID is configured and its local model is available; otherwise it uses pyttsx3. | Confirmed source behavior; actual active engine/model on the HP Victus remains unverified |


## CI-discovered Qt worker lifetime issue — 2026-12-21

| ID | Finding | Evidence | Status |
|---|---|---|---|
| UI-WORKER-01 | System metrics QRunnable can emit after its signal QObject has been deleted during window teardown | Windows clean-install logs from both comprehensive runs #2185 and #2186 show `_SystemMetricsTask.run()` failing at `self.signals.result.emit(...)` with `RuntimeError: Signal source has been deleted`. The isolated dashboard test and the overall jobs still pass. The current closeEvent stops the metrics timer but does not wait for an already-running metrics task; the window uses QThreadPool.globalInstance(). | Pre-existing, non-fatal CI log defect; requires a worker-lifetime/shutdown audit and deterministic regression test before correction |
