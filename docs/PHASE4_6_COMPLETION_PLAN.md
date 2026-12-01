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
- [ ] Record operation-specific verification evidence in workflow history.
- [ ] Detect stale/incomplete workflow checkpoints and report exact next-safe actions.
- [x] Add disposable-filesystem tests for copy/move/rename/create-folder postconditions and copy-corruption detection.
- [ ] Add browser, app-launch and desktop-action postcondition tests.
- [ ] Validate interrupted workflows and recovery against disposable Windows files/apps.

### 4.3 Natural-language scheduled workflows
- [ ] Parse explicit one-time and recurring schedule expressions with timezone-aware dates.
- [ ] Clarify ambiguous date, time, timezone, recurrence or action targets.
- [ ] Show a bounded workflow preview before saving.
- [ ] Require explicit opt-in to schedule and fresh per-action approval at execution time.
- [ ] Never store credentials or execute hidden instructions from web/document content.
- [ ] Add schedule parser, timezone, DST, cancellation and malformed-input tests.

### 4.4 Recurring multi-step task definitions
- [ ] Persist user-owned workflow definitions with bounded step count and explicit supported operations.
- [ ] Validate every step against the existing planner and PolicyBroker.
- [ ] Require per-step approval for mutations and sensitive actions.
- [ ] Add edit, pause, resume, cancel, run-now and execution-history controls.
- [ ] Prevent overlapping runs and duplicate execution using durable run identifiers.
- [ ] Test partial completion, cancellation, missed occurrences and restart recovery.

### 4.5 Background scheduling
- [ ] Add an opt-in Windows per-user scheduler; disabled by default.
- [ ] Support safe execution while the VICE window is closed without elevating privileges.
- [ ] Revalidate schedule, permissions, target state and approvals at run time.
- [ ] Recover missed schedules without burst replay.
- [ ] Provide pause-all, emergency-stop, status and uninstall cleanup controls.
- [ ] Test sign-in, sleep/resume, restart, clock/timezone changes and shutdown.

### 4.6 Documents and external integrations
- [ ] Improve document creation/editing workflows with previews, bounded inputs and no-overwrite defaults.
- [ ] Add provider integrations only after OAuth scope minimization, encrypted token storage, revocation and audit are designed.
- [ ] Keep email sending, calendar writes, sharing and external mutations behind explicit confirmation.
- [ ] Test connector timeouts, revoked credentials, partial writes and idempotency keys.

## Phase 5 — Voice-first experience

### 5.1 Windows voice lifecycle
- [ ] Make microphone, wake-word and TTS state transitions observable and recoverable.
- [ ] Validate device removal/reconnection, permission denial and audio endpoint changes.
- [ ] Add bounded latency and CPU/memory measurements.

### 5.2 Speech recognition and streaming
- [ ] Evaluate Faster-Whisper or another supported local STT engine behind an optional adapter.
- [ ] Add streaming/partial transcription without sending audio to cloud services.
- [ ] Preserve Vosk fallback and explicit model installation consent.
- [ ] Add noisy-audio, silence, cancellation and transcription-timeout tests.

### 5.3 Multilingual voice
- [ ] Align supported STT languages with the existing Hindi, Marathi, Malayalam, Telugu and English TTS catalogue.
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
- [ ] Add structured health checks for AI, voice, scheduler, database, companion and integrations.
- [ ] Add crash-safe workflow/scheduler recovery and bounded diagnostics.
- [ ] Test database corruption, dependency absence, disk-full, network loss and forced shutdown.

### 6.6 Final security review and release gate
- [ ] Run complete Python regression, static/import/compile and dependency audits.
- [ ] Run Windows 10/11 host acceptance on the target laptop.
- [ ] Run Android Gradle, emulator and physical-device acceptance.
- [ ] Run browser/network/file security tests and fuzz malformed inputs.
- [ ] Complete an independent security review and remediate findings.
- [ ] Do not call VICE production-ready until all mandatory acceptance evidence is recorded.

## Final desktop milestones — after Phases 4–6
- [ ] Reuse the existing HTML/CSS/JavaScript/Tailwind frontend in Electron.
- [ ] Add system-tray, minimize-to-tray and opt-in background operation/startup.
- [ ] Produce and test a Windows installer, shortcuts, upgrade and uninstall flow.

## Working rules
- Preserve existing behavior, database schemas and URLs unless an additive change is necessary and reviewed.
- Read complete current files before editing; the current branch is authoritative.
- Work in isolated feature branches and keep main untouched.
- Do not claim a test passed without CI or device evidence.
- No hardware-dependent acceptance is marked complete until the user can test the Windows laptop and Android phone.


## Integrated roadmap linkage — 2026-12-02

This detailed Phase 4–6 subplan remains in force and is mapped into the current 10-phase roadmap by `docs/VICE_PHASE1_8_MASTER_EXECUTION.md`. Its requirements must be completed alongside the original architecture/operation requirements, not treated as an isolated phase-only branch. PR #9's risk-based permission engine is currently a sibling branch and must be integrated into the active PolicyBroker/approval path before Phase 5/6 completion. All task, schedule, recovery, voice, security, privacy and reliability items remain subject to the completion gates in the master execution map.
