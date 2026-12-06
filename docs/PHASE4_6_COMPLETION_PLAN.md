# VICE Phases 4–6 coordinated completion plan

This plan tracks the full remaining scope for Phases 4, 5 and 6. It is separate from the final Electron desktop packaging milestones. Source code or green CI alone does not satisfy Windows/Android device acceptance.

## Phase 4 — Productivity and automation

### 4.1 Safe workflow recovery assessment
- [x] Classify completed, failed, rejected, cancelled, verification-failed, proposed, approved and unknown checkpoints.
- [x] Never automatically replay an old action.
- [x] Require a fresh user request and fresh approval for repeated actions.
- [x] Add cross-platform unit coverage.
- [ ] Validate interrupted workflows on the target Windows PC.

### 4.2 Task verification and recovery
- [x] Add conservative retry classification: read-only operations may be freshly requested; state-changing and non-idempotent operations require inspection.
- [x] Keep automatic retry disabled for every operation.
- [~] Record operation-specific verification evidence in workflow history. App/process, selected window/brightness and file-operation evidence exists; coverage is not yet complete for browser, ShellExecute/window and every adapter.
- [~] Recovery classification and conservative retry guidance exist; stale workflow detection and exact next-safe proposals still need completion.
- [x] Add disposable-filesystem tests for copy/move/rename/create-folder postconditions and copy-corruption detection.
- [~] Add browser, app-launch and desktop-action postcondition tests. Spawned-process survival, exact-window identity and selected Windows control tests exist; complete per-adapter postconditions remain.
- [ ] Validate interrupted workflows and recovery against disposable Windows files/apps.

### 4.3 Natural-language scheduled workflows
- [~] One-time reminder parsing supports IANA zones and DST ambiguity/nonexistence rejection; saved workflow schedules accept explicit-offset ISO timestamps. Full natural-language workflow recurrence parsing remains.
- [~] Schedule previews and target/action confirmation exist; natural-language workflow timezone/recurrence clarification remains.
- [x] Show bounded workflow details and a due-workflow approval preview before execution.
- [x] Saved definitions start disabled, require explicit enablement, queue for user approval, and retain fresh per-step PolicyBroker approval.
- [x] Saved workflow steps use a strict allowlist and reject unsupported/sensitive operations and unknown fields; workflow history stores bounded summaries rather than document/page contents.
- [x] Add schedule parser, IANA timezone, DST-boundary, invalid-input and due-claim tests; target Windows clock/sleep lifecycle acceptance remains.

### 4.4 Recurring multi-step task definitions
- [x] Persist user-owned workflow definitions with 1–5 bounded steps and an explicit supported-operation allowlist.
- [x] Validate saved step schemas against the operation allowlist and execute each step through the existing PolicyBroker path.
- [x] Require fresh per-step PolicyBroker approval for mutations and sensitive actions.
- [~] Add pause/enable, delete, run-now, pending-approval and task-run history controls. Editing saved definitions and richer history controls remain.
- [~] Due claims are atomic; saved-run creation and scheduled-approval consumption now share one transaction and task runs have durable IDs. Cross-process manual/scheduled overlap and idempotency remain.
- [~] Tests cover pending-approval restart recovery, missed-interval skipping and safe recovery classification. Partial execution/cancellation and target Windows crash recovery need broader acceptance.

### 4.5 Background scheduling
- [x] Add an opt-in current-user Windows background queue worker; startup registration is disabled by default.
- [~] The worker queues due approvals while VICE is closed and never executes actions; full background execution is intentionally not enabled.
- [~] Due time is checked at claim and every action still passes PolicyBroker on foreground approval; complete cross-process target-state revalidation remains.
- [x] Interval schedules advance beyond missed occurrences without burst replay; one-time due workflows persist as pending approvals.
- [~] Pause-all/master switches, worker status, sign-in registration removal and Emergency Stop for foreground actions exist; background worker lifecycle/stop coordination still needs target-Windows validation.
- [~] Unit tests cover worker polling, mutex exclusivity and shutdown on disable. Real sign-in, sleep/resume, restart, clock/timezone and shutdown acceptance remains.

### 4.6 Documents and external integrations
- [ ] Improve document creation/editing workflows with previews, bounded inputs and no-overwrite defaults.
- [ ] Add provider integrations only after OAuth scope minimization, encrypted token storage, revocation and audit are designed.
- [ ] Keep email sending, calendar writes, sharing and external mutations behind explicit confirmation.
- [ ] Test connector timeouts, revoked credentials, partial writes and idempotency keys.

## Phase 5 — Voice-first experience

### 5.1 Windows voice lifecycle
- [~] Wake-word readiness and voice readiness states are visible; complete audio-device recovery and continuous-turn lifecycle remain.
- [ ] Validate device removal/reconnection, permission denial and audio endpoint changes.
- [ ] Add bounded latency and CPU/memory measurements.

### 5.2 Speech recognition and streaming
- [x] Add Faster-Whisper push-to-talk behind the voice adapter, with Vosk fallback and CUDA-to-CPU fallback.
- [~] Push-to-talk uses Faster-Whisper; continuous streaming/partial turn-taking remains incomplete and speech stays local.
- [ ] Preserve Vosk fallback and explicit model installation consent.
- [ ] Add noisy-audio, silence, cancellation and transcription-timeout tests.

### 5.3 Multilingual voice
- [~] Faster-Whisper multilingual recognition and the local TTS catalogue exist; mixed-language and language-switch acceptance remains.
- [ ] Detect or let the user select input language without silently changing preferences.
- [ ] Validate language switching, mixed-language input and fallback behavior on-device.

### 5.4 Android voice companion
- [x] Add explicit, user-triggered Android TTS controls that select only an installed offline system voice and provide Stop speech; no network voice fallback.
- [ ] Validate offline TTS language selection and interruption on a physical Android phone.
- [ ] Add foreground-service voice capture only with visible notification and explicit opt-in.
- [ ] Respect Android microphone/background execution restrictions.
- [ ] Keep audio local; no cloud speech fallback without a separate explicit decision.
- [ ] Test permissions, app lifecycle, battery restrictions and physical devices.

### 5.5 Natural turn-taking
- [ ] Support barge-in/stop while VICE is speaking.
- [ ] Separate listening, thinking, speaking and interrupted states.
- [ ] Prevent microphone capture and TTS playback from racing.
- [ ] Add wake-word false-trigger, interruption, rearming and audio-device recovery tests.

## Phase 6 — Security, privacy and reliability

### 6.1 Threat model and permission architecture
- [x] Draft the internal trust-boundary and threat model in `docs/THREAT_MODEL_PHASE6.md`.
- [ ] Independent review of trust boundaries and permission architecture.
- [ ] Centralize permission visibility and review.
- [ ] Test prompt injection, policy bypass, replay, race conditions and privilege boundaries.

### 6.2 Data protection and key lifecycle
- [ ] Complete SQLCipher/DPAPI key lifecycle and encrypted live-database acceptance.
- [ ] Validate encrypted backup/restore, rotation, recovery and rollback on disposable Windows databases.
- [ ] Protect TLS private keys, database, backups and logs with restrictive Windows ACLs.
- [ ] Never enable encryption migration on a live user database without backup and explicit confirmation.

### 6.3 Network and companion security
- [ ] Revalidate TLS, certificate pinning, HMAC, replay prevention, pairing expiry and revocation.
- [ ] Test local-only defaults, explicit LAN exposure and firewall behavior.
- [ ] Review DNS rebinding, redirects, request limits and concurrent requests.

### 6.4 Privacy and data lifecycle
- [ ] Complete data inventory, export, retention and category-scoped deletion.
- [ ] Ensure logs and workflow history do not store secrets, raw audio, typed sensitive values or page contents.
- [ ] Test deletion, backup exclusion and recovery semantics across desktop and Android.

### 6.5 Reliability and observability
- [~] Diagnostics and component readiness checks exist; unified health reporting across AI, voice, scheduler, database and companion remains.
- [~] Pending approvals survive restart; atomic run/approval creation and bounded history are implemented. Worker crash recovery and full interrupted-run handling remain.
- [ ] Test database corruption, dependency absence, disk-full, network loss and forced shutdown.

### 6.6 Final security review and release gate
- [~] The preceding baseline matrix passed 13/13 jobs; current atomic workflow-history changes require the pending latest push/PR matrix to pass.
- [ ] Run Windows 10/11 host acceptance on the target laptop.
- [ ] Run Android Gradle, emulator and physical-device acceptance.
- [ ] Run browser/network/file security tests and fuzz malformed inputs.
- [ ] Complete an independent security review and remediate findings.
- [ ] Do not call VICE production-ready until all mandatory acceptance evidence is recorded.

## Final desktop milestones — after Phases 4–6
- [ ] Reuse the existing HTML/CSS/JavaScript/Tailwind frontend in Electron. The current desktop UI remains Tkinter.
- [~] Opt-in startup/background approval-queue worker exists; system tray and minimize-to-tray are not implemented.
- [ ] Produce and test a Windows installer, shortcuts, upgrade and uninstall flow.

## Working rules
- Preserve existing behavior, database schemas and URLs unless an additive change is necessary and reviewed.
- Read complete current files before editing; the current branch is authoritative.
- Work in isolated feature branches and keep main untouched.
- Do not claim a test passed without CI or device evidence.
- No hardware-dependent acceptance is marked complete until the user can test the Windows laptop and Android phone.


## Integrated roadmap linkage — 2026-12-02

This detailed Phase 4–6 subplan remains in force and is mapped into the current 10-phase roadmap by `docs/VICE_PHASE1_8_MASTER_EXECUTION.md`. Its requirements must be completed alongside the original architecture/operation requirements, not treated as an isolated phase-only branch. PR #9's risk-based permission engine is currently a sibling branch and must be integrated into the active PolicyBroker/approval path before Phase 5/6 completion. All task, schedule, recovery, voice, security, privacy and reliability items remain subject to the completion gates in the master execution map.
