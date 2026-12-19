# VICE AI — Current State

Last updated: 20 December 2026. This page reflects the active refinement branch, not the older source-branch snapshot.

## Repository and checkpoint

- Repository: `moinoddinshaikh13-alt/VICE-AI`
- Active development branch: `feature/vice-complete-refinement`
- Current source/test HEAD: `b744c8b80a5d971bcb5f9b877c594a0aac1ba1a8` (`fix(android): auto-hide decrypted notification history`).
- Latest fast validation: [Run #50546875902](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50546875902) passed on exact source/test SHA — **1,573 tests**, 13 skipped; compileall passed. This is Tier 1 Linux/Python 3.12 evidence and does not compile the Android app.
- Latest completed comprehensive validation: [Run #50544523798](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50544523798) passed **13/13 jobs** on earlier milestone HEAD `8ccd9d7947330c3f26d3307360457444684d2c4e`. Run #50546111016 is still in progress on older resume-recovery SHA `813fcc29b29bfe328b4e6e2180ac67509fbdef17`; it does not validate the Android notification-history change. A new Tier 2 milestone is being requested for the current source/test checkpoint. Linux and Windows Python 3.11–3.14 matrices, Windows SQLCipher/DPAPI/ACL, Windows 3.14 core compatibility, Android assembleDebug/unit tests, Linux/Windows dependency audits and SBOM, and Windows clean-install/package smoke all passed. The Windows package smoke ran 1,570 tests and uploaded the Phase 1 test package.
- Phase 1 test package: [artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50544523798/artifacts/17333285507), SHA-256 `75bb40c7b6ec26c29ac30f09815335f28fe7d1ca4d28f3a2fe6559c23d7bfb3b`, 2,171,349 bytes. This is a test package, not a final release candidate.
- No merge/rebase to `main` is authorized or performed.

## Desktop architecture and supported scope

Normal startup remains `launch_vice.py` → `vice.supplied_ui.main.main()` → PySide6 `ViceMainWindow`. Chat and Voice share the existing broker, conversation and policy path. Continue the existing architecture; do not create a parallel assistant or action framework.

Current implemented areas include local Ollama chat, shared Chat/Voice routing, bounded context and explicit memory, risk-based approvals, installed-app/window/file/system operations, browser/document workspaces, reminders/workflows, desktop modes, wake-word/Core Audio recovery, local ASR/TTS, encrypted backups, notifications and the Android companion foundation. Capability-specific limitations remain documented in the refinement tracker and category specifications.

## Category checkpoint

- Category 06 — Windows/Desktop Control: source batch and fast validation closed; physical Windows inventory, wireless, Explorer and redirected-folder acceptance remain pending.
- Category 07 — Voice and Audio: source batch and fast validation closed; actual headset/device switching, language quality, long-session and HP Victus acceptance remain pending.
- Category 08 — Modes and Workflows: source batch and fast validation closed; hardware acceptance and final comprehensive release validation remain separate.
- Category 10 — Reliability, Privacy, Security and Release: active. Release provenance, biometric-protected Android notification history, filtered privacy storage inventory, authenticated SQLCipher migration guard, Android companion biometric step-up and Windows resume capture resynchronization have source changes. Tier 1 passed on the latest source/test SHA; current-HEAD Tier 2 and physical acceptance remain pending. Category 10 is not complete.

## Security and privacy posture — important limits

- VICE remains local-first; no silent cloud AI fallback or telemetry is authorized.
- Encrypted backups are the recommended default; plaintext legacy ZIP backup requires explicit opt-in.
- **The active Windows database is not encrypted by default.** Encrypted backups do not encrypt the live SQLite database. Do not change the existing setting or migrate live user data automatically; use a separately approved, recoverable migration.
- The database-encryption setting helper now checks the on-disk database mode before persisting a change: enabling requires an existing SQLCipher database that opens with the protected key and passes `PRAGMA quick_check`; disabling refuses an encrypted database. This is a safety guard, not a migration. The live database has not been migrated.
- Plaintext-to-SQLCipher migration now requires an authenticated AES-GCM `.vicebackup`, validates the VICE archive/config/metadata and SQLite integrity, and checks the backup schema and row counts before SQLCipher staging. Fast Run #47 passed the migration regression tests. No live user database has been migrated.
- Android notification history now uses per-record AES-GCM with fresh data keys wrapped by an RSA-OAEP Android Keystore key whose private half requires strong biometric authentication. Viewing triggers BiometricPrompt; the decrypted list is hidden after 60 seconds. Background capture uses only the public key; notification contents remain on the phone and are not forwarded to the PC. Changing enrolled biometrics can invalidate the key and make existing history inaccessible. Physical Poco acceptance and current-HEAD Android build validation remain pending.
- Android companion PC-app approvals now require a device-bound P-256 signature released by strong biometric authentication for each approval. The private signing key stays in Android Keystore; the PC verifies the signature over a short-lived device/action/fingerprint-bound challenge. Existing paired phones without this key must be re-paired. Android build/unit tests passed; physical Poco biometric/Keystore acceptance remains pending.
- Android companion biometric step-up is implemented and CI-validated. Windows Hello step-up for sensitive local desktop actions remains open; it must not be conflated with the companion-phone implementation.
- The package manifest records source ref, full commit SHA, build ID, version, package type and payload SHA-256 hashes. Run #50544523798 passed Windows clean-install/package smoke and uploaded the Phase 1 test package with SHA-256 recorded above; final release-candidate artifact inspection remains.
- REL-003 now includes a native Windows power-broadcast filter: suspend/resume messages are classified, resume is debounced, and active Core Audio capture owners are signalled to reopen against current endpoints. Fast Run #50546111086 passed the exact milestone with 1,573 tests and compileall. Network-change resynchronization and physical HP Victus sleep/resume acceptance remain open.
- REL-012 has a source-level correction: periodic notification/reminder SQLite work and notification-history reads now run in background workers, with cached unread count and GUI-thread-only widget updates. Tests cover Qt heartbeat during a blocked worker and 25 repeated microphone start/stop cycles. This is a credible fix for a GUI-thread/database-lock stall path, but the exact long-session HP Victus failure has not been reproduced or accepted; hardware testing remains pending.

## Validation rules

- Fast validation runs the complete Python unittest suite on Linux/Python 3.12 and compiles application/test sources. It is not cross-platform validation.
- Comprehensive validation covers Linux and Windows Python 3.11–3.14, Windows native security tests, dependency audits/SBOM, Android build/unit tests and Windows clean-install/package smoke.
- Physical HP Victus GUI/audio/sleep-resume and Poco Android acceptance must be recorded separately. CI does not certify hardware behavior or independent security review.
- The checked-in source manifest is synchronized at the release/package milestone; historical run references remain historical evidence.

## Canonical references

- [Master project and continuity document](docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md)
- [Complete refinement tracker](VICE_COMPLETE_REFINEMENT_TRACKER.md)
- [Category-batched CI protocol](docs/refinement/CATEGORY_BATCHED_WORK_AND_CI_PROTOCOL.md)
- [Category 10 specification](docs/refinement/problems/10-reliability-privacy-release.md)
