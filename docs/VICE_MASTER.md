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

The user's preferred ten-phase roadmap and the three separate requirements are tracked in [VICE_MASTER_ROADMAP.md](VICE_MASTER_ROADMAP.md). That file is the canonical phase checklist and records repository evidence, implementation status, automated-test/CI evidence, device acceptance still required, and release blockers.

The original architecture and trust-boundary principles in this document remain authoritative. The historical operation-level checklist in [VICE_TASKS.md](VICE_TASKS.md), implementation notes in [VICE_CURRENT_STATE.md](VICE_CURRENT_STATE.md), and the coordinated branch integration map in [VICE_PHASE1_8_MASTER_EXECUTION.md](VICE_PHASE1_8_MASTER_EXECUTION.md) remain supporting records. The Phase 1–8 integration map has a different phase grouping/order; do not use its phase labels to replace the user's preferred ten-phase order.

## Integrated branch checkpoint — 2026-12-06

The active development branch is `feature/phase1-8-integrated-completion`. PR #15 remains open, draft and unmerged. The latest integrated source commit is `ec9cb933715ff4fad30b49d8a27019e5265dbd6d`; GitHub Actions push run [#735](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47590604141) passed 13/13 jobs, including the Windows clean-install/package smoke. The source + Android APK test package and checksum were uploaded. `main` remains untouched. This does not constitute Windows/Android physical-device acceptance or an independent security review.

The `main` branch remains untouched. No PR merge is authorized by this document.
