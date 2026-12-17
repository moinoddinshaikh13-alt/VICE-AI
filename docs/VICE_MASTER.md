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

## Initial implementation baseline (historical)
The original starter was a Windows/Tkinter foundation with local Ollama chat, SQLite history, explicit allowlisted application launching and emergency stop. The current implementation is substantially broader; use `VICE_CURRENT_STATE.md` and `VICE_MASTER_ROADMAP.md` for the audited state.

## Current architecture status
Secure PC-phone pairing foundations, authenticated API, phone-side approval and bounded transfer foundations exist. Local voice, wake word, ASR/VAD/TTS, browser interaction, Windows controls, scheduling, explicit memory and advanced task planning have partial or substantial implementations. Physical Windows/Android acceptance and the remaining roadmap gates are tracked in `VICE_MASTER_ROADMAP.md`; do not infer completion from source presence alone.

## Technology decisions
- Python 3.11–3.14 validated in CI; Python 3.12 is the recommended Windows target environment
- Tkinter for the initial desktop UI (standard library)
- Ollama loopback HTTP API
- SQLite
- Kotlin + Jetpack Compose starter for Android
- `requests` for the Ollama HTTP client

## Security boundaries
- No unrestricted shell or model-generated command execution; state-changing actions remain allowlisted and PolicyBroker/approval-gated.
- External pages, documents, filenames, transcripts and memory are untrusted input.
- Wake-word listening is opt-in; no silent cloud fallback or automatic model installation.
- Sensitive local storage uses DPAPI/SQLCipher-capable paths, but encryption remains OFF by default and requires supervised migration/backup testing.
- ShellExecute launches without an observable process/window postcondition are reported as unverified, not confirmed.
- Screenshot/OCR and bounded browser/system-control features exist behind explicit policy; they are not unrestricted desktop surveillance.

## Current execution roadmap linkage

The user's preferred ten-phase roadmap and the three separate requirements are tracked in [VICE_MASTER_ROADMAP.md](VICE_MASTER_ROADMAP.md). That file is the canonical phase checklist and records repository evidence, implementation status, automated-test/CI evidence, device acceptance still required, and release blockers.

The original architecture and trust-boundary principles in this document remain authoritative. The historical operation-level checklist in [VICE_TASKS.md](VICE_TASKS.md), implementation notes in [VICE_CURRENT_STATE.md](VICE_CURRENT_STATE.md), and the coordinated branch integration map in [VICE_PHASE1_8_MASTER_EXECUTION.md](VICE_PHASE1_8_MASTER_EXECUTION.md) remain supporting records. The Phase 1–8 integration map has a different phase grouping/order; do not use its phase labels to replace the user's preferred ten-phase order.

## Integrated branch checkpoint — 2026-12-10

The active development branch is `feature/phase1-8-integrated-completion`. PR #15 remains open, draft and unmerged. The validated source HEAD is `668287f711fc5ff5164db8f6e0ae707aa0706a60`. GitHub Actions PR run [#1386](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/48553408710) passed 13/13 jobs, with 702 tests passing in each Linux/Windows Python regression suite and in the clean Windows package test. Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Android debug build, dependency audits/SBOMs and Windows clean-install/package smoke all passed. Four artifacts were generated, including the Phase 1 test package and checksum.

Phase 2 now includes digest-bound persistent local conversation summaries, manual summary editing, summary deletion tied to chat/privacy deletion, backup compatibility, and tested untrusted-content boundaries for chat/task/browser planning. Target-device model-quality and voice acceptance remain open.

The branch remains two commits behind main; do not merge or rebase without explicit history review. Main remains untouched. This CI result does not constitute physical Windows/Android acceptance or an independent security review.

Electron conversion, full background/system-tray operation and final signed Windows installer/release hardening remain separate requirements outside the ten numbered phases. See `VICE_MASTER_ROADMAP.md`.
