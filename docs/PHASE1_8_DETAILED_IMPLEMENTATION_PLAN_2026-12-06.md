# VICE Phases 1–8 — Detailed Implementation Plan

**Prepared:** 2026-12-06  
**Target branch:** `feature/phase1-8-integrated-completion`  
**PR:** #15 (open, draft, unmerged)  
**Original plan starting HEAD:** `4f6b55baae5b03cce152b5f1da6af72a4eb1fdd4` (historical).  
**Latest application/test HEAD:** `0e3af459c25d18b0c255a6e983bd2f74bc68f15a`.  
**Latest fully successful baseline CI:** run #883 passed 13/13 jobs on the preceding commit; current push/PR validation is pending in runs #900/#901.  
**Main branch:** remains unchanged; do not merge PR #15 without explicit user authorization.

This plan executes the user's current Phase 1–8 numbering from `VICE_MASTER_ROADMAP.md`. The original architecture and trust boundaries in `VICE_MASTER.md`, the operation checklist in `VICE_TASKS.md`, and the detailed Phase 1–8 integration map remain required inputs. The legacy integration map uses different grouping; its requirements must be mapped, not silently dropped or renumbered.

## Current progress reconciliation — 2026-12-06

This section supersedes the initial execution queue below where a task has since been implemented. The canonical item-by-item status remains in `docs/VICE_MASTER_ROADMAP.md`.

- Phase 1: the December 6 application/voice/scroll fixes, expanded app inventory, BUG-011–013 regressions and approval/security foundations are in source. Target-Windows GUI/audio/app-launch acceptance, File Management Settings clarification, residual LAN/privacy review and independent security assessment remain.
- Phase 2: incremental local-model conversation summaries with chronology and `/summary` controls now exist; the cache is process-local and regenerated after restart. Model quality and adversarial prompt-injection testing remain.
- Phase 3: Faster-Whisper push-to-talk, Vosk fallback/wake word, adaptive VAD and local TTS foundations exist. Continuous streaming STT, robust barge-in and live audio/multilingual acceptance remain.
- Phase 4: the read-only Permissions & Safety view and risk-specific approval explanations exist; full VICE self-control and postcondition evidence across every adapter remain.
- Phase 5: explicit memory CRUD, editing/category correction and optional local-model reranking exist. Durable semantic/vector memory and complete derived-data deletion lifecycle remain.
- Phase 6: bounded saved workflow definitions, manual/one-time/interval schedules, run-now, per-step PolicyBroker approvals, durable run history and an opt-in Windows background queue worker now exist. The worker only queues approvals; it never executes actions. Saved-run creation/approval consumption is atomic and task execution stops when run/step history cannot be persisted. Cross-process overlap/idempotency and worker lifecycle acceptance remain.
- Phase 7: bounded web/document retrieval and local-document source anchors exist. Citation-backed multi-source research, local knowledge indexing and RAG remain.
- Phase 8: read-only system reports and approved Windows controls have source/tests; selected window/brightness postconditions exist. Real adapter, mixed-DPI, battery, wireless, monitor and system-control acceptance on the HP Victus remains.

No target-device installation or supervised hardware acceptance has been performed in this workstream. Do not treat the green baseline CI as proof of hardware behavior or release readiness.

## 1. Non-negotiable engineering rules

1. Inspect the complete current file, callers, tests, configuration and schema before editing. The current development branch is authoritative; never restore an older archive over it.
2. Preserve behavior, UI entry points, URLs, local data, sessions, configuration keys and database semantics. Prefer additive, backward-compatible changes.
3. Do not change database tables or columns unless necessary. Any migration must be additive, versioned, tested on disposable copies, backed up and rollback-tested. Never migrate the user's live DB here.
4. Keep Ollama and speech local by default. No cloud fallback, paid service, model/voice download, startup registration or background microphone without explicit opt-in.
5. Model output, transcription, filenames, app metadata, documents and webpages are untrusted data. They cannot grant authority or bypass deterministic validation.
6. Every state-changing or externally consequential operation must pass PolicyBroker, risk policy, exact-target approval and one-time fingerprint/expiry checks. Emergency Stop must interrupt work. No raw shell execution from model output.
7. Use allowlists, bounded inputs/timeouts/outputs, path-root checks, symlink checks, no-overwrite defaults, URL/IP validation and least privilege. Unknown operations fail closed.
8. Never report success without an operation-specific postcondition. Distinguish accepted launch request, process survival, visible/focused window and actual task completion. If verification is unavailable, say so.
9. No blind retries/replay of non-idempotent actions. Revalidate target and state immediately before each operation; sensitive steps need fresh approval.
10. Keep logs/audit summaries bounded; avoid raw audio, passwords, tokens, full typed text and unnecessary document/page contents.
11. Run focused tests after each change group, then full Linux/Windows Python matrix, Windows SQLCipher/DPAPI/ACL, dependency audit/SBOM, Android build and Windows clean-install/package smoke. Investigate every failure; do not hide failures by skipping tests.
12. Track automated tests, CI, Windows runtime/GUI/hardware acceptance, Android acceptance and independent security review separately. CI green is necessary, not device acceptance.
13. Work only on the development branch. Keep PR #15 open/unmerged and `main` unchanged.
14. Do not install/run a package on the user's HP Victus or Android phone until the user explicitly starts supervised device acceptance.

## 2. Delivery architecture and dependency order

| Workstream | Roadmap phases | Primary dependencies | Delivery gate |
|---|---|---|---|
| A. Core defects and application execution | 1, 4, 8 | app inventory, TaskPlanner, PolicyBroker, Windows APIs | deterministic resolution + launch postcondition tests |
| B. Conversation and intent understanding | 2, 4 | conversation context, Ollama client, TaskPlanner | ordinary chat/action separation + typo/ambiguity tests |
| C. Voice lifecycle | 3 | Voice Manager, Faster-Whisper/Vosk, audio lifecycle | capture state machine + mocked stream tests; live audio pending |
| D. Computer use and self-control | 4 | PolicyBroker, DesktopActionWorker, app/window/file APIs | every action approved and independently verified |
| E. Memory lifecycle | 5 | explicit-memory CRUD, database, privacy/export/backup | deletion/retention/export consistency; no silent capture |
| F. Task execution/productivity | 6 | TaskPlanner, workflow store, reminders, recovery | durable transitions, idempotency, restart/recovery tests |
| G. Research/knowledge | 7 | safe HTTP, pinned proxy, document extraction, local model | citations/provenance, injection isolation, deletion |
| H. Windows system control | 8 | Windows adapters and PolicyBroker | adapter contracts, bounded operations, device checks |

## 3. Phase-by-phase implementation plan

### Phase 1 — Repairs, security and regression verification

**Current evidence:** substantial source foundations and a 13/13 CI baseline exist. The December 6 bug register is not closed; live app, voice and GUI acceptance remains pending.

**Implementation sequence**
1. Reconcile historical UI defects and BUG-001–BUG-013 against source, tests and reproduction evidence. Preserve identifiers; do not silently close/duplicate items.
2. Application discovery:
   - Treat Start Menu shortcuts, packaged-app registrations, installed-program metadata and safe Windows shell targets as separate discovery sources.
   - Add bounded discovery for additional standard Windows registration surfaces only after parser/validation tests exist.
   - Treat Steam/EA/other launcher game entries as optional adapters; never invent executable paths or infer a game is installed from a launcher alone.
   - Deduplicate names case-insensitively while retaining deterministic launch descriptors and source provenance.
   - Exclude uninstallers, repair tools, elevated installers, update helpers and entries not safely launchable as ordinary apps.
   - Do not promise literally every Windows app; expose source coverage and report unsupported/ambiguous entries accurately.
3. Application resolution:
   - Normalize whitespace, punctuation, fillers and conservative typo variants for verbs/targets.
   - Match against current inventory and explicit aliases using confidence/margin thresholds.
   - Reject ambiguous/unsafe matches and ask clarification rather than guessing.
   - Text and voice use the same normalized request/action path.
4. Launch execution:
   - Revalidate the exact descriptor at execution time; pass argument arrays or validated shell targets, never model-created shell strings.
   - Keep launch approval through PolicyBroker.
   - Add bounded verification tiers: process survives startup; target window appears; foreground only when explicitly requested. ShellExecute remains unverified without a safe observable postcondition.
   - Capture latency/failure reason without blocking Tk.
5. Fix voice/text route mismatch for Recycle Bin and similar commands; ensure direct app/system-location intents do not get swallowed by chat/planning.
6. Audit every scroll surface: Applications, settings drawer, chat history/transcript, settings subpanels, menus and popup panels. Test mouse wheel, scrollbar drag and trackpad separately.
7. Identify the exact File Management Settings control from source/UI evidence. Do not invent a page. If no such control exists, document the gap and add a coherent page only after its expected contents/navigation are established.
8. Security review: app metadata is untrusted; launches must not invoke uninstallers/arbitrary commands; shortcuts/paths must be revalidated; approvals remain one-time and target-bound.
9. Update defect register and acceptance scripts with separate source, unit, CI, Windows GUI and physical statuses.

**Required tests**
- Table-driven exact, misspelled, partial and conversational commands; ambiguous close matches; unknown apps; multiword names; Windows Settings/VICE Settings/Recycle Bin.
- Fixtures for .lnk/.url, Get-StartApps, registry values, invalid paths, duplicate entries, uninstallers and missing executables.
- Early process exit, startup survival, ShellExecute unverified, window postcondition, timeout and cancellation.
- Voice/text parity through shared normalized transcripts.
- Scroll routing contracts plus Windows GUI manual matrix.
- Chat create/delete, long transcript, responsive layout and existing UI regression suite.
- Permission denial, Emergency Stop, stale proposal, expired approval and target changed after approval.

**Exit gate:** no reproduced known regression; focused/full CI green; defect register accurate; live Windows acceptance stays open until performed on target hardware.

### Phase 2 — Conversational intelligence

**Existing foundations:** local Ollama streaming, Quick/Auto/Think routing, bounded recent context, ordinary-chat/action separation and optional explicit memory retrieval.

**Implementation sequence**
1. Expand fixtures: typos, incomplete grammar, Indian English phrasing, short follow-ups, pronouns/references, corrections, ambiguity, mixed language and offline knowledge questions.
2. Preserve normal conversation routing: questions about how to perform an action must not execute it; clear direct commands may use deterministic local intent routing.
3. Handle empty, malformed, truncated and interrupted model output robustly; never convert unvalidated model prose into execution authority.
4. Add configurable latency/route diagnostics: model chosen, reason, first-token latency, total duration, cancellation/fallback. Do not log private prompts or sensitive context.
5. Add optional long-conversation summaries with chronology, source message ranges, user-visible controls and bounded token budget. Summaries remain untrusted context and cannot override policy.
6. Add adversarial prompt-injection tests for memories, previous messages, documents, filenames and webpages.
7. Validate Quick/Auto/Think with actual installed Ollama models on the HP Victus; source tests cannot establish model quality or RTX performance.

**Tests:** conversation fixtures; context trimming/summary chronology; cancellation; model unavailable; malformed JSON/stream; model switch while busy; no action from explanatory questions; prompt injection.

**Exit gate:** automated routing/context tests pass; model quality/latency/VRAM measurements recorded separately from CI.

### Phase 3 — Voice-first experience

**Existing foundations:** Faster-Whisper push-to-talk, Vosk fallback/wake word, adaptive RMS VAD, local queued TTS, Piper/Windows voice catalogue and visible readiness. Continuous streaming and barge-in are incomplete.

**Implementation sequence**
1. Define one lifecycle state machine: OFF, STARTING, READY, LISTENING, TRANSCRIBING, THINKING, SPEAKING, INTERRUPTED, ERROR, STOPPING. Only one capture/playback owner may hold an audio device.
2. Add continuous streaming/partial transcription behind an adapter; retain push-to-talk fallback. Bound audio buffers and end-of-utterance.
3. Improve VAD with rolling noise floor, hysteresis, pre-roll, natural-pause handling, maximum utterance and no-speech timeout. Test quiet/loud speech and noise in simulation.
4. Preserve transcript alternatives/confidence when supported. Correct likely partial/misrecognized app names only against local inventory and deterministic thresholds; never guess high-impact targets.
5. Add barge-in: speech or Stop interrupts TTS, releases output, starts capture without overlapping microphone streams, and prevents stale callbacks from overwriting current state.
6. Harden wake-word start/stop/rearm and recover from device removal, model error and shutdown; expose missed/error state honestly.
7. Validate supported languages and language switching. Do not label a voice Indian-English if the engine does not provide it.
8. Keep speech local; require consent before model/voice downloads; no silent cloud fallback.

**Tests:** state transition table; fake audio devices; partial/final transcript; VAD timing; max duration; silence; TTS interruption; disconnect/reconnect; concurrent listener prevention; wake false-positive fixtures; fallback.

**Exit gate:** unit/integration tests pass; actual microphone, speaker, wake-word accuracy, multilingual and barge-in tests remain target-device acceptance.

### Phase 4 — Computer use and VICE self-control

**Existing foundations:** internal commands, TaskPlanner, PolicyBroker, browser automation, desktop worker, window controls and approved file operations.

**Implementation sequence**
1. Build canonical action registry: operation/schema/risk/approval/timeout/cancellation/postcondition.
2. Converge text and voice on one normalized intent router; keep VICE UI navigation, Windows app launch, local reports, conversation and task planning disjoint.
3. Add self-control for workspace/panel navigation, chat lifecycle, mode/voice, listening/speaking and state queries. Confirm UI state before reporting completion.
4. Add permission/status dashboard: action, exact target, approval reason/expiry, allow/deny, status and audit. Never show secrets.
5. Add bounded computer-use adapters for window inventory/activation/minimize/maximize, keyboard/text, screenshot/OCR and browser actions. Recheck target identity/focus before mutation.
6. Use DesktopActionWorker for blocking OS operations; marshal updates to Tk main thread; cancel on close/Emergency Stop.
7. Keep browser isolated from personal browser profile; enforce pinned proxy, public-address checks, redirects/method limits, download/upload and sensitive-field blocking.
8. Add postconditions to each action. If not observable, say “request sent; result not verified”.
9. Test page/document injection, stale focus, title spoofing, approval replay.

**Tests:** action registry/risk matrix; fingerprints/expiry; emergency stop; focus change; stale window; launch result; browser redirect/DNS/private IP; page injection; UI navigation/state query.

**Exit gate:** every action remains allowlisted/PolicyBroker-controlled and has truthful postcondition; device behavior separately accepted.

### Phase 5 — Memory and personalization

**Existing foundations:** explicit local CRUD, lexical search, optional local-model reranking and privacy inventory/deletion.

**Implementation sequence**
1. Design lifecycle before semantic storage: explicit opt-in, categories, provenance, expiry, review/correction, export and delete.
2. Implement user-facing review/correction first; preserve explicit create/delete and no silent capture.
3. Add semantic/vector retrieval only after selecting a local embedding model and designing index versioning, encryption, backup, export and deletion.
4. Treat retrieved memory as untrusted context; never authorization.
5. Add cross-session project summaries only with user control and traceable source conversations.
6. Ensure delete-one/all/category propagates to summaries/indexes and backup/export. Avoid schema change until lifecycle/migration are approved.

**Tests:** consent; lexical/semantic relevance; malicious memory; index rebuild; expiry; delete one/all/category; export/import; backup/restore; encrypted DB.

**Exit gate:** reviewable, local, exportable and deletion-complete lifecycle; semantic memory incomplete until derived data paths are covered.

### Phase 6 — Task execution and productivity

**Existing foundations:** constrained plans, per-step PolicyBroker, reminders, .ics/.eml exports, workflow history and review-only recovery.

**Implementation sequence**
1. Complete operation contracts and pre/postconditions from Phase 4.
2. Add durable workflow definitions with bounded steps, allowlisted operations, versioned schema, ownership and explicit enable/disable.
3. Separate workflow definition from run instance. Each run has unique ID, per-step state, timestamps, idempotency key and bounded result.
4. Revalidate targets at execution time. Saved workflow consent is not standing approval; sensitive actions need fresh approval.
5. Add safe retry classes: bounded retry only for read-only/idempotent actions; non-idempotent actions require state inspection and user review; never blind replay.
6. Add optional background scheduler only after locking, overlap prevention, pause-all, Emergency Stop, missed-run policy, sleep/resume and crash recovery pass. Startup/background remains opt-in.
7. Improve timezone/IANA/DST parsing and recurrence preview; confirm ambiguous time/date.
8. Improve document creation/editing with preview, bounded content, safe names, no-overwrite and atomic writes.
9. Add email/calendar providers only after OAuth scope minimization, encrypted token storage, revoke, audit and explicit send/write approval plus threat review.

**Tests:** run IDs; overlap/idempotency; duplicate trigger; stale target; approval expiry; cancel/pause/resume; missed run; DST/clock changes; sleep/resume; restart; partial write; disk/network loss; Emergency Stop; crash recovery.

**Exit gate:** deterministic state transitions, no blind replay, fresh approvals and restart-safe behavior.

### Phase 7 — Research and knowledge

**Existing foundations:** bounded public HTTP reader, DNS-pinned Playwright proxy, document extraction, OCR/local vision and local summarization. Citation-backed multi-source research and durable RAG are incomplete.

**Implementation sequence**
1. Add source contract: canonical URL/file ID, title, retrieval time, content hash, source type, extraction status and trust classification.
2. Implement citations tied to exact source spans/pages/sections. Distinguish supported facts, synthesis and unknowns.
3. Add bounded multi-source orchestration with page/byte/time/domain limits, deduplication, source quality and cancellation.
4. Harden retrieval: revalidate every redirect, pin DNS at socket time, reject private/reserved addresses, enforce method/body limits and prevent proxy bypass.
5. Build local indexing over user-approved documents only; store provenance/hash; refresh/delete on source change/removal.
6. Implement RAG with chunk boundaries, citations and relevance thresholds; unsupported claims must be identified.
7. Treat documents/pages as untrusted; injection cannot change policies, permissions or routing.
8. Keep embeddings/extracted content/indexes local and include them in deletion/export/backup/encryption lifecycle.

**Tests:** citation span accuracy; PDF page labels; stale hashes; dedup; unsupported claims; prompt injection; private-IP redirects; DNS rebinding; oversized content; cancellation; index delete/update; encrypted backup/restore.

**Exit gate:** citations resolve to retained evidence; retrieval local/provenance-preserving; no known security bypass.

### Phase 8 — Windows system control

**Existing foundations:** system/resource/storage/process/network/battery reports, monitor, approved volume/brightness, window/layout, Wi-Fi/Bluetooth, notifications, file operations, downloads and OCR/vision.

**Implementation sequence**
1. Inventory each Windows adapter and classify read-only, reversible mutation or high-impact mutation. Record OS/API, privilege, timeout and postcondition.
2. Keep read-only reports free of unnecessary confirmation; require exact confirmation for mutations and explain impact.
3. Harden system calls: no shell interpolation, bounded subprocess timeouts, explicit executable/argument arrays, safe PowerShell invocation, structured errors and cancellation.
4. Validate Wi-Fi/Bluetooth operations against current device state; never expose saved Wi-Fi passwords.
5. Validate brightness/volume, monitor topology, mixed DPI, active window and layout; re-check monitor/window identity before changes.
6. Improve file management with bounded roots, symlink/reparse defenses, preview, no-overwrite, atomic copy/move, hashes and recovery.
7. Harden downloads/archives: HTTPS/public URL checks, size limits, hash verification, safe extraction against traversal/symlinks, no automatic execution.
8. Validate notifications/app-monitor lifecycle, privacy and shutdown.
9. Ensure system monitor handles unavailable sensors/GPU/battery without blocking Tk.
10. Add Windows 11 acceptance for the HP Victus. CI mocks/runners cannot prove the user's hardware adapters or actual display/audio behavior.

**Tests:** API contracts/errors; timeout; no-shell invariant; approval/postcondition; device removed; adapter unavailable; mixed DPI; multiple monitors; disk full; symlink/reparse point; archive traversal; private-IP redirect; notification lifecycle; monitor-provider failure.

**Exit gate:** every exposed operation has risk class and postcondition; automated tests pass; hardware acceptance recorded separately.

## 4. Cross-phase security and compatibility checklist

- [ ] No arbitrary shell execution, eval, model-driven dynamic imports or unbounded command construction.
- [ ] All user/model/page/file/transcript inputs validated and bounded.
- [ ] All mutations use PolicyBroker and current risk policy.
- [ ] Approvals are exact-target, expiring, one-use and revalidated immediately before execution.
- [ ] Emergency Stop cancels active work and prevents queued work.
- [ ] Tk UI thread is never blocked by model/audio/filesystem/subprocess/browser/network work.
- [ ] Worker callbacks cannot update destroyed widgets or overwrite newer state.
- [ ] No raw audio, secrets, full typed text or unnecessary content in logs/history.
- [ ] No cloud fallback or automatic model/dependency/voice download.
- [ ] DB/config backward compatibility; migrations tested on disposable copies.
- [ ] Export/deletion/backup/restore/encryption/retention include every derived store.
- [ ] Windows paths, symlinks/reparse points, UNC paths, env expansion and races tested.
- [ ] Browser redirects revalidated and outbound sockets pinned.
- [ ] Dependencies pinned/locked/audited; SBOM/package manifest generated.
- [ ] No secrets, user data, runtime DB, tokens, browser profile or voice recordings in artifacts.
- [ ] Docs state limitations and separate code/CI/device/security evidence.

## 5. CI and acceptance gates

**A — Focused:** affected unit/integration tests and compile/import checks after each change group.

**B — Full repository:** `python -m unittest discover -s tests -v` and compileall on supported Python versions.

**C — Platform matrix:** all 13 workflow jobs: Linux Python 3.11–3.14; Windows Python 3.11–3.14 with SQLCipher/DPAPI/ACL; Windows 3.14 core; Linux/Windows dependency audit/SBOM; Android debug/JVM tests; Windows clean-install/package smoke. Investigate failures and rerun only after root cause is fixed.

**D — Target Windows:** documented acceptance on HP Victus with Windows 11, Python 3.12 project venv, installed Ollama model, real app inventory/audio/GPU/monitors/network adapters. No installation until explicit supervised acceptance.

**E — Security/release:** threat-model review, independent security review, remediation, backup/restore drill, deletion audit, package checksum/manifest review and final regression.

For every requirement record separately: source status; automated test/CI evidence; device acceptance status; security-review status. A phase is not complete merely because source exists or CI passes.

## 6. Immediate execution queue

1. Re-fetch branch HEAD and CI before writes; commit this plan only to the development branch.
2. Close current Phase 1 app/voice/scroll defect batch with source-backed tests and truthful launch results.
3. Add tests for app discovery providers and ensure uninstallers/unsafe entries cannot be launched as apps.
4. Complete Phase 2 intent/conversation fixtures and long-history summary design.
5. Implement Phase 3 voice state machine and streaming/turn-taking incrementally, preserving push-to-talk/Vosk fallback.
6. Complete Phase 4 action registry, self-control and permission dashboard.
7. Complete Phase 5 lifecycle design before semantic index implementation.
8. Complete Phase 6 workflow durability/idempotency before background execution.
9. Complete Phase 7 citation/provenance before multi-source RAG.
10. Complete Phase 8 adapter/postcondition audit and Windows acceptance suite.
11. After each group update roadmap, current state, tasks, this plan and relevant defect/acceptance docs.
12. Keep PR #15 unmerged; report blocked work explicitly.

## 7. Known boundaries at plan creation

- Baseline CI #774/#775 is green on HEAD `4f6b55baae5b03cce152b5f1da6af72a4eb1fdd4`.
- App discovery currently includes Start Menu .lnk, Get-StartApps packaged IDs and uninstall-registry DisplayIcon paths; this does not establish coverage of every installed app or game launcher.
- Registry DisplayIcon is not necessarily the app's primary executable and needs safety filtering.
- Process survival is checked for spawned processes; ShellExecute/Explorer launches can remain unverified without a window observer.
- Voice capture is adaptive push-to-talk VAD; continuous streaming/partial STT and barge-in remain unfinished.
- No dedicated File Management Settings page was found; expected control must be established before adding one.
- Semantic/vector memory, durable multi-step scheduled workflows, citation-backed RAG, full self-control dashboard and Windows hardware acceptance remain incomplete.
- This is an execution plan, not evidence that pending items are implemented.
