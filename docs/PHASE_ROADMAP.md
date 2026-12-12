# VICE Phase 1–6 roadmap status — legacy 0.52.0-dev snapshot

> Historical roadmap snapshot. Its phase numbering predates the current security/Windows phase split. Use `PHASE_ROADMAP_0.56.0.md` and `PHASE1_TEST_READINESS.md` for current status.

This document separates implemented foundations from remaining work. A checked foundation is not a claim that the entire phase is production-complete.

## Phase 1 — Windows intelligence and control

**Implemented foundations**
- Read-only OS/CPU/RAM/uptime/battery/storage/process/network reports.
- Optional approved master-volume and primary-display-brightness changes.
- Read-only open-window inventory and approved minimize/maximize/restore/activate actions.
- Explicit-confirmation screenshots and local OCR.
- Bounded file inventory and exact SHA-256 duplicate scan.

**Still required**
- Wi-Fi and Bluetooth state changes with device-specific validation.
- Full visual desktop understanding and OCR-to-assistant image context.
- More advanced window tiling/layout management and safe process controls.
- Stronger file-manager previews, batch operations and recovery UI.

## Phase 2 — Android companion

**Implemented foundations**
- Secure pairing, TLS certificate pinning, HMAC request authentication, replay protection and device revocation.
- Approved allowlisted PC app launches, emergency stop, two-way bounded file transfer.
- Local Android status, launcher app discovery, optional local notification history.
- User-triggered authenticated read-only PC system and storage reports.

**Still required**
- Android-native voice interaction and foreground-service lifecycle.
- Optional user-controlled notification forwarding to PC.
- Broader remote operations with the same proposal/approval/fingerprint model.
- Android build, permission, lifecycle and physical-device validation.

## Phase 3 — Assistant intelligence

**Implemented foundations**
- Local Ollama chat and JSON task-intent parsing.
- Constrained task planning, per-action approval, task history and review-only recovery.
- Explicit persistent local memory and bounded lexical recall of relevant memories.

**Still required**
- Semantic/vector memory, user-editable memory ranking and expiry controls.
- Adaptive model routing and local small/large model selection.
- Stronger multi-step planning, state verification and safe retry policies.
- Proactive suggestions with explicit opt-in and clear controls.

## Phase 4 — Productivity and automation

**Implemented foundations**
- One-time and recurring local reminders; missed recurrence occurrences are skipped rather than replayed in a burst.
- Isolated browser automation with bounded safe actions and approvals.
- Local `.ics` calendar-event and unsent `.eml` email-draft exports.
- Existing document extraction, file operations and workflow history.

**Still required**
- Real email/calendar provider connectors, OAuth, permission scoping and send/write approvals.
- Natural-language scheduled workflows and recurring multi-step task execution.
- More document creation/editing and application integrations.
- Background scheduling while VICE is closed.

## Phase 5 — Voice-first experience

**Implemented foundations**
- Optional local Vosk wake-word, push-to-talk, local queued TTS, stop speech, configurable capture and wake rearming.

**Still required**
- Android voice assistant experience.
- Better speech models, multilingual support, streaming turn-taking and latency improvements.
- Voice-context controls, interruption validation and robust audio-device recovery.
- Always-available background listening only where platform rules and user opt-in permit.

## Phase 6 — Security and reliability

**Implemented foundations**
- Per-action approvals, expiring single-use action fingerprints, emergency stop, TLS pinning, HMAC, replay protection and revocation.
- Bounded uploads/downloads, no-overwrite file operations, local backups and data export/import.
- Local diagnostics, workflow history and rotating exception logs that omit exception messages and local variables.

**Still required**
- Opt-in startup/background service and restart/recovery orchestration.
- Full backup restore with migration and rollback safeguards.
- Centralized permission dashboard, retention controls and key-rotation UX.
- Independent security review, threat modeling and complete regression/integration testing.

## Final gate

This is a development snapshot. Do not call it stable or production-ready until Python regression tests, static/import checks, Windows runtime tests, Android Gradle/emulator/physical-device tests, browser/security tests and an independent security review have passed.


## 0.49.1-dev incremental improvement
- Natural-language local status questions now route directly to read-only system reports before task planning.
- This improves discoverability, but does not close the remaining Phase 1–6 gaps listed above.


## 0.50.0-dev incremental improvement
- Added guarded SQLite backup restore with validation, automatic pre-restore backup and rollback attempt.
- Startup orchestration, key rotation UX, independent security review and full platform validation remain outstanding.


## 0.51.0-dev incremental improvement
- Added opt-in per-user startup registration with explicit confirmation and a disable command. Startup remains off by default.
- Background service orchestration, crash recovery and platform validation remain outstanding.


## 0.52.0-dev incremental improvement
- Added a local read-only security status summary. It improves visibility but does not replace threat modeling, key rotation, permission management or independent security review.


## Development snapshot 0.54.0-dev — partial Phase 1–6 progress

- Android companion: authenticated chat to the PC's local Ollama model and opt-in on-device speech transcription (API 31+), with no cloud speech fallback. Still missing Android TTS and full always-on voice UX.
- Intelligence: configurable local fast/reasoning model routing; optional local-model memory relevance reranking with lexical fallback. This is not a vector database or durable semantic embedding index.
- Security: strict loopback Ollama validation, proxy environment bypass disabled for Ollama requests, bounded companion worker pool, pairing attempt throttling, nonce cache fail-closed behavior, certificate validity checking and manual certificate rotation command.
- Productivity: local .eml and .ics export remains; provider OAuth/send integrations are not implemented.
- Background: optional Windows sign-in startup exists; durable background scheduler/notification service is not implemented.
- Windows wireless: network status is read-only; Wi-Fi/Bluetooth radio controls are not implemented.

Phases 1–6 remain in progress. This snapshot is not feature-complete or verified.


## 0.79.0-dev — Phase 2 and Phase 3 implementation increment

- Phase 2: Quick, Auto and Think response modes, quick-first model routing, explicit Think-to-reasoning selection, conservative complex-request routing, and missing-model fallback are implemented with regression tests. A bounded recent-context window is included; model-generated long-history summaries and actual model latency/quality validation remain pending.
- Phase 3: Piper-first local TTS with Windows TTS fallback, English and Indian-language voice profiles, isolated preview/selection, persisted speed/style/language preferences, delivery presets and explicit spoken voice controls are implemented. Target Windows audio/device acceptance remains pending.
- This increment does not close model-generated long-history summaries, semantic-memory lifecycle work, Faster-Whisper, Android voice/TTS, pitch control, or independent acceptance testing.
- See docs/VOICE_SETTINGS.md for setup and docs/PHASE2_3_STATUS.md for the complete scope and remaining acceptance gates.
