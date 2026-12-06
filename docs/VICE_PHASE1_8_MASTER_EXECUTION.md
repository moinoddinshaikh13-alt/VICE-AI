# VICE Phase 1–8 Master Execution Map

**Status:** Integrated completion workstream — active  
**Baseline:** `ecabdc785ca246c1fdf53f1d9587d40a77f93ff1` (PR #14 head)  
**Execution branch:** `feature/phase1-8-integrated-completion`  
**Latest application/test commit:** `efef62fae1b00b7aec8608af931fa1bccb1d6d51`  
**Latest fully successful baseline:** run [#883](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47676528537) passed 13/13 jobs on `bc16e92219cc4fd8761e73548aaf61a802942d0a`. Validation of the latest workflow-history fixes is pending in push run [#898](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47678095919) and PR run [#899](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47678102680); do not mark the current code head green until both finish. PR #15 remains open and unmerged.  
**Main branch:** unchanged at `37ee16a5504980701c19fa7d67ed0abb293739c6`; must remain untouched until the user explicitly authorizes a merge.

## Purpose and source-of-truth rules

This file is the execution map for the user's current 10-phase roadmap. It does not replace or rewrite the original VICE architecture/requirements documents. The original documents retain their architecture, wiring, integration and feature-intent details; this file organizes that work into the user's current phase structure.

Requirements must be mapped from the original plan into the current 10-phase roadmap without dropping, renaming away, reordering or silently narrowing them. The original plan and current roadmap are both required inputs. Where a requirement appears in both, implement it once and link the same evidence from both records.

Authoritative supporting records:
- `docs/VICE_MASTER.md` — original vision, architecture principles, trust boundaries and initial/deferred architecture.
- `docs/VICE_TASKS.md` — historical milestone and operation-level checklist.
- `docs/VICE_CURRENT_STATE.md` — current implemented behavior and explicit limitations.
- `docs/PHASE1_TEST_READINESS.md` — platform CI/package evidence and device acceptance gates.
- `docs/PHASE2_3_STATUS.md`, `docs/PHASE2_3_ACCEPTANCE.md` — intelligence and voice implementation/acceptance.
- `docs/PHASE4_6_COMPLETION_PLAN.md`, `docs/PHASE4_STATUS.md`, `docs/PHASE4_3_SCHEDULING.md` — workflow, voice lifecycle, security and reliability subplans.
- `docs/THREAT_MODEL_PHASE6.md` — security trust boundaries and threat model.

## Delivery rules

1. Deliver Phases 1–8 as one coordinated program, not as isolated single-bug stopping points. Work may be split into parallel workstreams/PRs for reviewability, but phase completion is judged against the complete integrated scope.
2. Before editing a file, inspect its complete current authoritative version and its callers/tests. Preserve existing functionality, URLs, sessions, database behavior and user data.
3. Do not rewrite working systems merely to simplify integration. Prefer additive, backward-compatible changes. Database changes must be additive, migrated safely, tested on disposable copies, backed up and explicitly confirmed where live data could be affected.
4. Preserve the existing permission architecture. The risk-based permission engine in PR #9 must be integrated with the Phase 4–6 work, not left as a sibling branch. No model output, page content or discovered application may bypass PolicyBroker/approval.
5. Keep all work off `main`. Do not merge any PR or change `main` without the user's explicit authorization.
6. CI green is necessary, not sufficient. Track automated tests, Windows runtime/GUI/hardware acceptance, Android acceptance where relevant, security review and remaining limitations separately.
7. Never claim an operation succeeded until a real postcondition is checked. Recovery must not blindly replay non-idempotent or state-changing actions.
8. Update this map, `VICE_TASKS.md`, `VICE_CURRENT_STATE.md` and the relevant original detailed plan after each completed task group with implementation, tests, status and remaining acceptance. Do not mark a feature complete from source presence alone.
9. Keep an explicit regression ledger for every historical bug, user-reported defect, failed test and previously broken feature. A fix is not complete until a regression test or documented hardware acceptance proves it.
10. Do not install software on the user's Windows PC or Android phone until the user explicitly starts the supervised installation/acceptance stage.
11. Each GitHub Actions run has a unique concurrency group so a later push cannot supersede an active or pending validation run. Batch related commits to avoid redundant full-matrix runs.

## Current 10-phase roadmap — exact user-defined order

### Phase 1 — Repairs, bug fixes, security and regression verification

**Goal:** Stabilize the existing product and close historical defects without losing existing features.

- [x] CI baseline from PR #13 and PR #14 passes on the current integrated ancestry; PRs remain unmerged.
- [x] Dedicated Applications workspace implemented on PR #13, with search/filter, scroll, refresh and approved launch path.
- [x] Responsive sidebar and resize-aware Orb/response split implemented on PR #14.
- [ ] Run full GUI/runtime acceptance on target Windows laptop: application discovery/filter/launch, narrow/wide resizing, response split, long transcripts and no overlap.
- [ ] Complete remaining historical UI/UX defect ledger: chat/history freezing and long-history rendering; sidebar navigation and chat controls; Orb idle/active transitions; system vitals refresh and accuracy; bottom-bar duplication/clutter; response panel scroll/close; half-screen and minimum-window layouts.
- [x] BUG-011 implementation: distinct display-only labels for empty chats, deletion-result/error handling, stale-selection clearing, active-chat fallback and sidebar resynchronization; no schema change and first-message auto-titling preserved.
- [x] BUG-011 regression tests added for multiple empty chats, unique labels, auto-titling, repeated deletion, message cascade, database reinitialization and UI synchronization contracts.
- [x] BUG-012: batched chat-history rendering now measures and expands every wrapped message widget before recalculating the transcript scroll region; regression tests cover long/empty display-line sizing.
- [x] BUG-013: selecting a different chat while VICE is responding now restores the active-chat highlight in both the Chats list and recent-chat list; regression tests cover both busy-state paths.
- [x] BUG-011 GitHub Actions matrix passed: [run #683](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46846320192), 13/13 jobs successful on commit `fc33aeceb99761715e3959f07cec19571ac13853` (Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Android debug build, dependency/SBOM and clean-install/package smoke).
- [ ] BUG-011 target-Windows GUI acceptance: create four chats, delete active and inactive chats in sequence, verify selection and list immediately, restart VICE and confirm deleted rows stay deleted.
- [x] Add bounded local battery history (five-minute same-state sampling throttle, seven-day/500-sample retention), charge/discharge rate estimates, truthful calculating/unavailable states and a historical remaining-time fallback when Windows has no reliable estimate; preserve rejection of implausible OS estimates. Samples are collected when the user requests `/battery`; background sampling remains a separate enhancement.
- [ ] Complete Vosk model, microphone permission/device readiness, wake-word and speech setup validation on target hardware.
- [ ] Verify Python 3.11–3.14 support, clean install, dependency integrity, packaging, SQLCipher/DPAPI/ACL behavior, encryption migration/rollback, backup/recovery/key rotation and database integrity.
- [ ] Close remaining security/privacy defects: permissions, audit visibility, retention/deletion coverage, TLS/private-key ACL, browser DNS-rebinding/TOCTOU review, LAN/firewall validation, sensitive-data/log handling and independent security review.
- [ ] Run complete regression suite after integration; no known failed tests or unresolved regressions may be hidden by skipped tests.

### December 6 user-reported bug batch — implementation and acceptance status

The detailed 13-item list is maintained in [USER_REPORTED_BUG_REGISTER_2026-12-06.md](USER_REPORTED_BUG_REGISTER_2026-12-06.md).

- [x] Explicit Windows Settings, VICE Settings and Recycle Bin routing.
- [x] Expanded Windows app discovery, cache/warm-up and typo-tolerant direct launch resolution.
- [x] Adaptive variable-length voice capture and wake-listener readiness reporting.
- [x] Mouse-wheel routing for Applications, settings drawer and chat transcript content.
- [x] Automated regression coverage; push run #769 and PR run #768 passed all 13 jobs.
- [ ] Actual Windows app/window postconditions, installed WhatsApp/FC 26 visibility, launch latency and GUI scrolling acceptance.
- [ ] Microphone acceptance for wake word, VAD, transcription errors and natural speech.
- [ ] File Management Settings cannot be mapped to a page in the current branch; request the exact control/screen before implementing.
- [ ] ShellExecute window-level verification remains a partial item.

### Phase 2 — ChatGPT-level conversational intelligence

- [x] Local Ollama chat, streaming response foundations, typo/informal-language handling and direct conversation routing.
- [x] Follow-up context and bounded recent conversation window.
- [ ] Validate conversational quality, first-token latency, interruption and memory/context behavior with the configured local models on the target laptop.
- [~] Optional incremental local-model summaries for long conversation histories now preserve chronology and keep recent messages verbatim, with `/summary` controls. Cache is process-local and regenerated after restart; durable/user-editable summaries remain open.
- [ ] Improve intent understanding, ambiguity handling, uncertainty, truthful action reporting and recovery from malformed/partial model output.
- [ ] Ensure chat remains conversational for ordinary questions and does not turn every sentence into a tool/task plan.
- [ ] Regression-test prompt injection and untrusted content boundaries across chat, documents, web pages and task plans.

### Phase 3 — Intelligent Quick / Think system

- [x] Quick, Auto and Think mode foundations and persisted settings.
- [x] Quick-first routing, complexity-based Auto routing, explicit Think reasoning-model selection and missing-model fallback without automatic model downloads.
- [ ] Validate actual Ollama model selection, thinking behavior, latency and GPU/VRAM use on the user's HP Victus (i5-14450HX, 24 GB RAM, RTX 4050 6 GB).
- [ ] Tune quick responses to avoid unnecessary long reasoning; ensure complex tasks use Think when appropriate.
- [ ] Add timing/route diagnostics and regression coverage for short, ambiguous, complex, follow-up and unavailable-model cases.
- [ ] Ensure switching modes while busy, model changes and failures do not corrupt chat state.

### Phase 4 — Complete voice-first experience

- [x] Windows push-to-talk, opt-in Vosk wake-word foundation, queued local TTS, Stop Speech and configurable voice catalogue/preferences.
- [x] Piper-first TTS with Windows fallback and English/Hindi/Malayalam/Marathi/Telugu voice profiles.
- [x] Android explicit offline system-TTS Speak/Stop controls.
- [ ] Validate Windows microphone lifecycle, wake-word accuracy/false triggers, model installation, audio-device removal/reconnect, permissions and TTS driver recovery.
- [x] Add Faster-Whisper push-to-talk with model caching, language/prompt configuration and CUDA-to-CPU fallback, retaining Vosk fallback and explicit model setup.
- [~] Add continuous streaming/partial STT and robust barge-in; push-to-talk is implemented, but continuous turn-taking remains incomplete.
- [ ] Align STT language selection/detection with supported languages; validate mixed-language and language-switch behavior.
- [ ] Implement robust barge-in, stop while speaking, clean listening/thinking/speaking/interrupted states and no microphone/TTS race.
- [ ] Validate voice selection, speed/style/language persistence, previews, fallback, voice commands and pitch only where the selected engine supports it.
- [ ] Keep all speech local by default; no cloud speech fallback without a separate explicit user decision.
- [ ] Keep Android foreground-service capture and always-available listening under the separate Android phase and platform permission rules.

### Phase 5 — Complete VICE self-control and internal interface control

- [x] Internal commands for Voice Core, Chats, settings and Quick/Think/Auto foundations.
- [ ] Make VICE reliably control its own interface: navigate workspaces, open/close panels, manage chats, change settings/modes/voices, control listening/speaking and report state.
- [x] Reconcile PR #9's risk-based permission engine into the active Phase 1–8 branch with provenance-aware direct-action checks; do not blindly cherry-pick the sibling branch.
- [x] Keep action proposals on PolicyBroker with approval fingerprints, expiry, one-time use, audit evidence and Emergency Stop. Directly requested low-impact read-only actions may skip a redundant second dialog; mutations, desktop input, browser interactions, external submissions, ambiguous targets and unknown operations still require confirmation.
- [x] Add a read-only Permissions & Safety status view with bounded pending-approval metadata and risk-specific approval explanations; the view cannot approve or execute actions.
- [ ] Test voice-driven self-control, UI race conditions, stale controls, focus changes, emergency stop and attempts to bypass policy.

### Phase 6 — Advanced computer control and computer-use capabilities

- [x] Application discovery and explicit approved app launching.
- [x] Bounded file search/read/preview/summarize/copy/move/rename/folder creation/Recycle Bin, batch operations and safe ZIP/download foundations.
- [x] Window inventory/control, monitor tiling, screenshots/OCR and optional local vision foundations.
- [x] Isolated Playwright browser workflow with bounded inspection and separately approved safe actions.
- [~] Spawned-process launch verification now checks survival over a bounded startup window; shortcut launches without a process handle are explicitly unverified. Five regression tests cover this helper. End-to-end Notepad launch and Windows shortcut/Start Menu behavior still require target-PC acceptance.
- [~] Add operation-specific postcondition evidence across every adapter. Current coverage includes bounded spawned-process survival checks, explicit unverified ShellExecute results, exact-window-bound desktop input, and selected window/brightness readback; browser/file/app completeness remains.
- [ ] Complete stale workflow detection, state inspection and safe recovery proposals; no blind replay.
- [ ] Validate browser security boundaries, DNS pinning/rebinding/redirect handling, prompt injection, download restrictions and sensitive-field protection.
- [ ] Validate Windows focus, keyboard safety, Recycle Bin, Wi-Fi/Bluetooth, brightness, volume, multi-monitor and mixed-DPI behavior on actual hardware.
- [ ] Expand computer-use only through explicit supported operations, PolicyBroker approvals, bounded targets and observable outcomes; no unrestricted shell/PowerShell/script execution.

### Phase 7 — Long-term memory and personalization

- [x] Explicit local memory CRUD, delete-one/delete-all confirmation and lexical recall foundations.
- [x] Explicit memory content editing/category correction through `/edit-memory` and `/memories` controls.
- [x] Optional local-model relevance reranking (not vector embeddings).
- [ ] Design and implement durable local semantic/vector memory only with encryption, deletion, export, backup and retention lifecycle defined first.
- [ ] Add long-term conversation/project summaries and reliable recall across sessions.
- [ ] Add user-editable memory categories, ranking, expiry, correction and provenance.
- [ ] Add opt-in preference/project/goal personalization and explicit memory review controls.
- [ ] Test deletion across database, indexes, summaries, backups and exports; no secret/sensitive data should be silently stored.
- [ ] Preserve explicit consent and local-first privacy; no hidden automatic memory capture.

### Phase 8 — Intelligent task execution and productivity

- [x] Constrained task planning, per-action approvals, task history and review-only recovery foundations.
- [x] One-time/recurring reminder foundations and natural-language one-time schedule parsing.
- [x] Local calendar `.ics` and unsent email `.eml` export foundations.
- [~] Reminder parsing supports explicit IANA timezone/DST rules and rejects ambiguous/nonexistent wall times; saved workflow schedules use explicit-offset ISO timestamps rather than natural-language IANA recurrence expressions.
- [x] Persist user-owned multi-step workflow definitions with 1–5 bounded steps and an explicit operation allowlist; unsupported/sensitive operations and unknown fields are rejected.
- [x] Add edit, pause, resume, cancel and status controls for recurring reminders; paused reminders are excluded from due claims, edits require confirmation, and overdue schedules resume at now + interval rather than replaying missed occurrences.
- [x] Add `/workflow run id` run-now and task-run IDs/history linkage; richer edit and execution-history controls remain.
- [x] Per-step PolicyBroker approval and durable run IDs; saved-workflow run creation consumes scheduled approval atomically, and task execution stops when run/step history cannot be persisted.
- [~] Cross-process overlap/idempotency and fresh target/state validation for every adapter remain.
- [x] Add opt-in current-user Windows background queue worker, sign-in registration, single-instance mutex, pause/master switches, generic due-count notifications and restart-persistent approvals. The worker only queues; it never executes actions.
- [~] Validate background worker shutdown/crash recovery, sleep/resume, uninstall cleanup and Emergency Stop coordination on target Windows.
- [x] Support due-approval queueing while the VICE window is closed through the opt-in worker; actions still require reopening VICE and approving each step. System tray/minimize-to-tray and full background task execution are not implemented.
- [ ] Improve document creation/editing with previews, bounded inputs and no-overwrite defaults.
- [ ] Add external email/calendar/application providers only after OAuth scope minimization, encrypted token storage, revocation, audit, idempotency and explicit send/write approval are designed.
- [ ] Test sleep/resume, restart, timezone/DST changes, clock changes, network loss, revoked credentials, partial writes, cancellation and crash recovery.

## Three separate requirements — do not merge into phase numbering

### Separate requirement A — Electron desktop conversion
- [ ] Reuse the existing HTML/CSS/JavaScript/Tailwind frontend in Electron; do not discard the approved UI design.
- [ ] Integrate the Python/local-AI backend safely with the Electron shell.
- [ ] Preserve local-only Ollama access, approval/policy boundaries, chat history and existing workflows.
- [ ] Validate Windows packaging, process lifecycle, updates and security boundaries.

### Separate requirement B — Background operation
- [ ] Add system tray, minimize-to-tray and clear running/listening status.
- [ ] Make background operation and startup opt-in, visible and reversible.
- [ ] Coordinate with Phase 8 scheduler so reminders/workflows can run while the main window is closed without enabling microphone capture by default.
- [ ] Add crash recovery, shutdown handling, emergency stop and clean uninstall.

### Separate requirement C — Windows installation and packaging
- [x] Existing launcher, Python selection, clean-install smoke, source/APK package, manifest and checksum foundations; PR #13/#14 CI ancestry includes the Windows package gate.
- [ ] Produce a polished installer with shortcuts, first-run setup, optional components, upgrade, repair and uninstall.
- [ ] Preserve existing config/data during upgrades; never silently delete an incompatible environment or user data.
- [ ] Validate clean install, upgrade from supported previous version, rollback, uninstall and reinstall on target Windows 10/11.
- [ ] Sign release artifacts when signing infrastructure is available; retain manifests, checksums and SBOM evidence.

## Integration and branch reconciliation ledger

- PR #7 (voice-first UI/chat workspace), PR #8 (black/emerald UI), PR #10 (Quick/Auto/Think and voice catalogue), PR #11 (workflow recovery), PR #12 (Phases 4–6), PR #13 (Applications workspace) and PR #14 (responsive workspace) form the current ancestry leading to this branch.
- PR #9 (risk-based permission engine) was a sibling branch based on the UI branch. Its requirements have now been deliberately reconciled into this active branch through `vice/permission_policy.py`, direct-user-request provenance checks, app-display-name resolution and regression tests. The implementation is safer than a blind cherry-pick: model output cannot self-authorize; browser clicks/typing, desktop input, mutations and unknown operations still require confirmation; all proposals remain subject to PolicyBroker. PR #9 itself remains open/unmerged.
- PR #15 remains open, draft and unmerged. Earlier PRs #7–#14 are historical integration inputs; their current review state is not treated as a release criterion. Do not assume a feature branch is part of the final release merely because its CI passed.
- PR #13 and PR #14 automated validation passed. The latest fully successful full matrix is run #883 (13/13 jobs) on commit `bc16e92219cc4fd8761e73548aaf61a802942d0a`. Current application/test HEAD is `efef62fae1b00b7aec8608af931fa1bccb1d6d51`; push/PR runs #898/#899 are pending. The latest changes add atomic saved-workflow run/approval transitions and fail-closed execution-history handling. Device acceptance remains separate.
- The current branch is the integrated completion workspace tracked by PR #15. It remains a supervised development branch, not a production/release branch.

## Completion definition

A phase is complete only when:
- all mapped original-plan and current-roadmap requirements are implemented or explicitly documented as unsupported with user agreement;
- every operation has policy/approval and verified postconditions appropriate to its risk;
- automated tests pass across supported Python/Windows/Android build matrices;
- Windows runtime/GUI/hardware and Android device tests pass where applicable;
- security/privacy tests and independent review gates are satisfied;
- documentation and changelog/checklists are updated with exact evidence;
- no known regression, failed test or unresolved critical defect is concealed.

**Do not label Phases 1–8 complete until all of these conditions are met.**
