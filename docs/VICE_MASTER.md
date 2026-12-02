# VICE_MASTER

## Vision
Vice is a privacy-first personal assistant across Windows and Android. The user remains in control.

## Permanent architecture principles
- Windows is the initial primary AI host; Android has a separate native agent.
- Ollama is accessed only through loopback on the PC.
- Planning, policy enforcement, approval and execution are separate concerns.
- The AI model never receives unrestricted shell access.
- Each action requires an exact, single-use approval.
- External content is untrusted input.
- Prefer local/free software; no paid service without explicit consent.
- Never claim success without verification.

## Initial implementation
See `VICE_CURRENT_STATE.md`. Current code is a Windows foundation with local Ollama chat, SQLite history, explicit command-based allowlisted application launching, read-only filename search and emergency stop.

## Deferred architecture
Secure pairing and an initial authenticated PC-phone API are implemented. The API supports allowlisted app launch with phone-side approval and phone-to-PC uploads. PC-to-phone transfer, broader Android operations, voice/wake word, browser interaction, scheduling, approved memory and advanced task planning remain future milestones. They are not implemented by this starter.

## Technology decisions
- Python 3.10+
- Tkinter for the initial desktop UI (standard library)
- Ollama loopback HTTP API
- SQLite
- Kotlin + Jetpack Compose starter for Android
- `requests` for the Ollama HTTP client

## Security boundaries
No arbitrary command execution, no deletion or overwrite tools, no public network listener, no screenshot capture, no background microphone, no credentials storage.


## Current execution roadmap linkage

The original architecture and trust-boundary principles in this document remain authoritative and are not replaced by newer phase numbering. The current user-defined 10-phase execution structure and the coordinated Phase 1–8 delivery checklist are tracked in [VICE_PHASE1_8_MASTER_EXECUTION.md](VICE_PHASE1_8_MASTER_EXECUTION.md). That map cross-references this original plan, the operation-level [VICE_TASKS.md](VICE_TASKS.md), and the current implementation record. Requirements and integration/wiring intent in the original plan must be preserved when mapped to the current roadmap.


## Current integration checkpoint — 2026-12-02

The original architecture and trust-boundary principles above remain authoritative. The current 10-phase execution order and full requirement mapping are maintained in `VICE_PHASE1_8_MASTER_EXECUTION.md`; this document is not replaced by that map.

The integrated Phase 1–8 branch has reconciled the PR #9 permission-policy requirements and added bounded local battery history with privacy deletion and backup compatibility. These changes are validated by [GitHub Actions run #660](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46769960244), 13/13 jobs passed. This is a development checkpoint only: Phases 1–8, Electron conversion, background operation, Windows installer lifecycle and physical-device acceptance are not declared complete. The `main` branch remains untouched.


## Phase 8 reminder-management implementation checkpoint — 2026-12-02

Recurring reminder lifecycle controls now include pause, resume, confirmed edit, cancellation and status display. The additive `paused_at` migration preserves existing reminder rows; overdue reminders do not burst-replay after resume. This work is validated by [integrated CI run #665](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46771453911), 13/13 jobs passed. Multi-step workflow definitions, run-now, background scheduling and physical-device acceptance remain outstanding; no phase-completion claim is made.


## Phase 1 BUG-011 — chat lifecycle repair checkpoint — 2026-12-02

The integrated Phase 1–8 branch now distinguishes empty chat rows using stable conversation IDs, checks the database deletion result before reporting success, clears stale sidebar selection, and selects a valid remaining conversation after deletion. The database schema and persisted default title are unchanged; automatic title generation on the first user message is preserved. Regression coverage has been added for multiple empty chats, repeated deletions, cascade deletion and restart persistence. CI and target-Windows GUI acceptance are pending; this is not yet a completed Phase 1 acceptance gate.
