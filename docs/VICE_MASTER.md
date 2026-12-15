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


## Latest verified checkpoint — 15 December 2026

- Active branch: `vice-v1-latest-ui-upload`
- Validated source commit: `a17d45c00d4b62c137d1276d5f4c19747a4f93dc`
- Main remains unchanged at `37ee16a5504980701c19fa7d67ed0abb293739c6`; branch comparison: 1,879 commits ahead and 2 behind.
- CI: VICE v10 UI validation run [#251](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49418505163) — successful.
- Validation evidence: Python 3.12 compile, supplied workspace import smoke, 340 targeted contracts, 1,088 full repository tests, tested source ZIP packaging and upload all passed.
- Artifact: [VICE-AI-v10-UI ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49418505163/artifacts/16822316322), 949,955 bytes, SHA-256 `07ae354c76d6e54d55cd4c92c1494ac3fd6d4162f52fc262eb26672332540956`, expires 28 December 2026.

### Implemented in this checkpoint

- Browser Skills now expose approval-gated navigation history (Back, Forward, Reload), opt-in persistent browser sessions and a separate approval-gated clear-profile action. The UI explains that persistence stores cookies/site data locally and that clearing permanently deletes the isolated profile.
- Browser worker operations use an explicit allowlist; stale proposals are pruned; closed-session state retains the persistence preference; history and profile operations are covered by service/UI tests.
- Document analysis now splits large extracted sources into bounded segments, reduces segment summaries hierarchically, preserves/verifies source anchors, streams through the existing Ollama response path and responds to Emergency Stop cancellation.
- Document extraction limits (PDF page count, workbook sheet/row/column/cell bounds and maximum text length) now produce explicit source-coverage warnings. The UI and generated analysis/exports identify when only part of a source was extracted.
- Document worker shutdown cancels active inference; Emergency Stop invalidates approvals and clears loaded source text and analysis state. Visible pending browser/document approvals are cleared immediately.
- The shared permission-confirmation helper used by compatibility launchers was restored, and CI path filters now include the shared permission policy and its tests.

### Remaining acceptance boundaries

- CI does not prove live Playwright navigation, login/session persistence, real site behavior, actual media-player playback, local Ollama performance, or PDF rendering quality on the target Windows laptop.
- Browser SSRF/DNS-pinning acceptance, global stop/cancellation unification, UI-thread performance work (G21–G24), complete UI/backend feature parity, GFG real scheduled execution and sleep/wake acceptance remain open.
- Connector implementation remains deferred by the user's instruction; Android APK work remains out of scope.
- Do not merge, rebase, force-push or modify `main` without explicit approval.


## Latest verified desktop build — 15 December 2026

- Branch: `vice-v1-latest-ui-upload`
- Validated commit: `40909bf717d464a497b3aab7d02a7dbf1b032f78`
- CI: [VICE v10 UI validation #277](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49421605047) — passed.
- Evidence: Python 3.12 compile/import checks, 341 targeted tests, 1,092 full repository tests, source package build and upload.
- Artifact: [VICE-AI-v10-UI ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49421605047/artifacts/16824732371), 959,003 bytes, SHA-256 `a00316909dfaf1489eed6711b83e09f46348287f89a7d23ece7e7954396c4487`, expires 28 December 2026.
- Main remains unchanged at `37ee16a5504980701c19fa7d67ed0abb293739c6`; branch comparison is 1,912 ahead and 2 behind.

### Latest implementation

- Browser workspace: approval-gated Back/Forward/Reload; opt-in persistent isolated profile; separate approval for permanently clearing stored cookies/site data; session persistence remains visible after browser close.
- Document workspace: bounded multi-segment analysis, hierarchical reduction, cancellation, extraction-coverage warnings and Emergency Stop clearing of loaded source data.
- Voice/media: explicit voice preference requests share Chat/Voice routing; TTS settings reload; allowlisted Windows media keys pass through PolicyBroker.
- UI responsiveness: system vitals, app inventory, model discovery/switching and diagnostics run in background workers; Qt signals carry results to UI slots; stale job signals are ignored; workers are joined before window destruction.
- Remaining limits: app inventory and diagnostics workers do not yet provide stage-level progress/cooperative cancellation/cache-age telemetry; G21–G24 remain partial. Real Windows GUI, media playback, local Ollama/TTS, live browser sessions and GFG scheduled-class acceptance remain unverified.
- Connectors and Android APK remain deferred/out of scope. Do not merge or modify `main` without explicit approval.

