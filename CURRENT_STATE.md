# VICE AI — Current State

Last updated: 20 December 2026. This page reflects the active refinement branch, not the older source-branch snapshot.

## Repository and checkpoint

- Repository: `moinoddinshaikh13-alt/VICE-AI`
- Active development branch: `feature/vice-complete-refinement`
- Current Category 10 source/test checkpoint: `786d71d7ccae91cbbb68e9c20d86b91870f92143`
- Fast validation: [Run #47](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50542494224) passed on that exact SHA — 1,563 Python tests, 13 skipped; compileall passed.
- Latest comprehensive validation after the Category 10 source changes: [Run #50539847853](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50539847853) passed **13/13 jobs** on exact branch HEAD `560021f2d16249f74e4b11406c8b4cd7ddf36084`. It includes Linux/Windows Python matrices, Windows SQLCipher/DPAPI/ACL, Android build, dependency audits/SBOM and Windows clean-install/package smoke. Physical device acceptance and independent security review remain separate.
- No merge/rebase to `main` is authorized or performed.

## Desktop architecture and supported scope

Normal startup remains `launch_vice.py` → `vice.supplied_ui.main.main()` → PySide6 `ViceMainWindow`. Chat and Voice share the existing broker, conversation and policy path. Continue the existing architecture; do not create a parallel assistant or action framework.

Current implemented areas include local Ollama chat, shared Chat/Voice routing, bounded context and explicit memory, risk-based approvals, installed-app/window/file/system operations, browser/document workspaces, reminders/workflows, desktop modes, wake-word/Core Audio recovery, local ASR/TTS, encrypted backups, notifications and the Android companion foundation. Capability-specific limitations remain documented in the refinement tracker and category specifications.

## Category checkpoint

- Category 06 — Windows/Desktop Control: source batch and fast validation closed; physical Windows inventory, wireless, Explorer and redirected-folder acceptance remain pending.
- Category 07 — Voice and Audio: source batch and fast validation closed; actual headset/device switching, language quality, long-session and HP Victus acceptance remain pending.
- Category 08 — Modes and Workflows: source batch and fast validation closed; hardware acceptance and final comprehensive release validation remain separate.
- Category 10 — Reliability, Privacy, Security and Release: active. Release provenance, encrypted Android notification history and filtered privacy storage inventory are implemented and fast-validated. Category 10 is not complete.

## Security and privacy posture — important limits

- VICE remains local-first; no silent cloud AI fallback or telemetry is authorized.
- Encrypted backups are the recommended default; plaintext legacy ZIP backup requires explicit opt-in.
- **The active Windows database is not encrypted by default.** Encrypted backups do not encrypt the live SQLite database. Do not change the existing setting or migrate live user data automatically; use a separately approved, recoverable migration.
- The database-encryption setting helper now checks the on-disk database mode before persisting a change: enabling requires an existing SQLCipher database that opens with the protected key and passes `PRAGMA quick_check`; disabling refuses an encrypted database. This is a safety guard, not a migration. The live database has not been migrated.
- Plaintext-to-SQLCipher migration now requires an authenticated AES-GCM `.vicebackup`, validates the VICE archive/config/metadata and SQLite integrity, and checks the backup schema and row counts before SQLCipher staging. Fast Run #47 passed the migration regression tests. No live user database has been migrated.
- Android notification history is encrypted with AES-GCM using Android Keystore and is retained locally on the phone; it is not forwarded to the PC. The key is not user-auth-bound and physical Poco acceptance remains pending.
- Step-up MFA/Windows Hello/Android biometric authorization is not yet implemented.
- The package manifest now records source ref, full commit SHA, build ID, version, package type and payload SHA-256 hashes. Comprehensive artifact/checksum verification is still required for the Category 10 source.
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
