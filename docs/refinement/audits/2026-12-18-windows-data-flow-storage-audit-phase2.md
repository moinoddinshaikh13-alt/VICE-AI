# VICE AI — Windows Data-Flow, Storage, Backup & Deletion Audit (Phase 2)

**Audit date:** 2026-12-18  
**Status:** IN PROGRESS — source-level review; not a security certification.  
**Implementation:** No application source, tests, configuration, database schema, dependencies or runtime data were changed.  
**Scope:** Windows-managed persistence and data lifecycle: configuration, SQLite/SQLCipher, key storage, backups/restores, logs, audio temporary files, exports, privacy inventory and category deletion.  
**Branch:** `feature/vice-complete-refinement`  
**Working charter:** [VICE AI Master Working & Continuity Document](../VICE_AI_MASTER_WORKING_DOCUMENT.md)

## 1. Source files inspected

The following files were fetched from the refinement branch and inspected:

| File | Blob SHA | Scope |
|---|---|---|
| `vice/config.py` | `9adb3dd896a505a486d84d93e1b549b8eef71cb0` | Config location, atomic writes, DB path, encryption flag |
| `config.example.json` | Current branch version | Default settings, database encryption default |
| `vice/database.py` | `b55a24784076a0c2587383bcae418b7a92fb6c7e` | DB connection, schema, data inventory, deletion |
| `vice/backup.py` | `ebc6a62d1f13203f0d00e9cba5b17ac27ef17338` | Legacy plaintext backup and restore |
| `vice/encrypted_backup.py` | `d08ca3d06bb93b5ebd59a30178415a0fa56b6845` | Passphrase-encrypted backup and restore |
| `vice/sqlcipher_backend.py` | Current branch version | SQLCipher connection and migration |
| `vice/key_store.py` | `7b4238a9e0147dd39b559604b20e9ee18207f4f1` | DPAPI key storage |
| `vice/windows_acl.py` | `c2834e8625b91cd1a569848e7429cab490d0f636` | Windows ACL helper |
| `vice/runtime_logging.py` | `3095a83cc8a7716b41b54cd9dc00510864c2d630` | Rotating runtime logs |
| `vice/privacy_storage.py` | Current branch version | Storage inventory and deletion categories |
| `vice/asr.py` | `3acb53ea33cbc37caad6eb854bcd17ccce17c381` | ASR temporary WAV handling and local data root |
| `vice/voice.py` | `61146c26c309cb06a272c1de6247c0267f2b955a` | Piper TTS temporary WAV handling |
| `vice/documents.py` | `7ccde2d00eebeb19976646eedd7634c2f21009db` | PDF export |
| `vice/productivity_exports.py` | Current branch version | Calendar and email draft exports |
| `vice/user_data_transfer.py` | Current branch version | Memory/reminder JSON export/import |
| `tests/test_privacy_storage.py` | `2f8e0bc9539a7e836c45db4ed72faf5eaefb133f` | Managed storage inventory/deletion tests |
| `tests/test_data_privacy.py` | `1e3f5f01bc59aba2d7d8ea86c49595e28401d041` | DB inventory and category deletion tests |
| `tests/test_encrypted_backup.py` | `26172da7bedefdc777970fbaddd0ab286ea7ea4e` | Encrypted backup round-trip/tamper tests |
| `tests/test_encrypted_database_backup.py` | `e3806c906a41c7419e777369a87b7e546c8b2f96` | Plaintext backup block and SQLCipher backup coverage |

**Important evidence boundary:** This audit inspected source and test definitions through GitHub. It did not execute these tests, inspect the user's live database, inspect private backup contents, read the user's logs, or inspect actual Windows ACLs. No private user data was downloaded or read.

## 2. Storage/data-flow map

### 2.1 Main configuration and database

- `vice/config.py::ROOT` resolves to the repository/application directory.
- `CONFIG_PATH` is `ROOT / "config.json"`; configuration therefore lives beside the application checkout/package unless the deployment changes the root.
- `database_path()` uses `%LOCALAPPDATA%\\ViceAI\\vice.db` on Windows. If `LOCALAPPDATA` is unavailable, it falls back to `ROOT / "data" / "vice.db"`.
- The config writer uses a temporary file in the same directory, flushes and fsyncs it, then atomically replaces `config.json`. The source does not call `secure_current_user_acl()` for the config directory/file.
- SQLite writes are serialized within the process using `_DATABASE_LOCK`. The default SQLite path does not call the Windows ACL helper.
- The DB contains chat messages/conversations/summaries/action state, audit events, paired-device token hashes, request nonces, user memories, reminders, battery samples, tasks/steps, workflows and notifications.
- The DB connection uses SQLCipher only when `database_encryption_enabled()` is true. The shipped example config sets this value to false, and missing config defaults false.

### 2.2 Key material

- Windows master-key location: `%LOCALAPPDATA%\\ViceAI\\security\\master-key.dpapi`.
- The key store uses Windows DPAPI with user-scoped protection and calls the ACL helper on the key directory and key file.
- The raw 32-byte key is not intentionally written to disk by the key-store module.
- SQLCipher fails closed when the encrypted DB cannot be opened with the protected key; the normal database connector refuses a non-plaintext DB when the encryption flag is false.
- This establishes source-level mechanisms, not proof that the user's actual database is encrypted or that ACLs on the target PC are correct.

### 2.3 Backups

- Both backup implementations default to `ROOT / "backups"`, which is inside the application/repository directory.
- Legacy ZIP backup contains a database snapshot, `config.json` and metadata. It excludes paired-device rows, but still contains chat, memories, reminders, device history, task history and other private data.
- Encrypted backup creates an archive using Scrypt and AES-256-GCM. When the live DB is SQLCipher-encrypted, it exports a plaintext SQLite snapshot into memory before encrypting the outer archive. When the live DB is plaintext, it snapshots to memory. Paired-device records and replay nonces are removed from the backup payload.
- Restore intentionally does not restore configuration or paired-device credentials. It creates a pre-restore backup and validates the staged database before replacing the live DB.

### 2.4 Logs

- Runtime logs are stored under `ROOT / "logs" / "vice-runtime.log"`.
- RotatingFileHandler limits each log to 1,000,000 bytes and keeps three rotated backups (up to four files under normal rotation).
- The module docstring states chat contents and secrets are never logged. The complete logger callsite/exception-data audit has not yet been performed, so this is a design claim rather than a verified guarantee.
- No log encryption, ACL hardening or age-based retention is performed in `runtime_logging.py`.

### 2.5 Voice temporary files

- ASR's `_data_root()` uses `%LOCALAPPDATA%\\ViceAI` (or `~/.viceai` fallback).
- Qwen ASR WAVs are created under `<data-root>\\temp` and removed in a `finally` block after inference.
- Piper TTS creates a WAV with the platform default temporary-file location and removes it in a `finally` block after playback.
- Normal-path cleanup is present. A process crash, forced termination or power loss can bypass Python cleanup. Piper's temp location is not explicitly routed into VICE's managed data root in the inspected code.
- No temp-directory ACL setup or startup stale-temp inventory/cleanup was found in the inspected paths.

### 2.6 User-selected exports

- PDF analysis exports are written to a user-selected destination, refuse overwrite, and remove a partially written PDF after a generation failure.
- Calendar and email draft exports are written to a user-selected destination and refuse overwrite. They do not send data automatically.
- Memory/reminder JSON export is written to a user-selected destination. It includes memory content and pending reminders. The current implementation uses `Path.write_text()` and does not refuse an existing destination, so it can overwrite an existing file.
- These exports are intentionally user-directed, but the exported files are plaintext and outside VICE's managed-storage inventory unless they happen to be in a managed directory.

## 3. Findings and risk register

### P0 — Database encryption is opt-in and OFF by default

Evidence:
- `config.example.json`: `"database_encryption_enabled": false`.
- `vice/config.py::database_encryption_enabled()`: missing flag defaults to false.
- `vice/database.py::connect_database()`: standard SQLite is used unless the flag is true.

Impact:
- Chat, saved memories, action references, notification content, reminders, task/workflow records, audit history and device-related metadata can reside in a plaintext SQLite database on disk.
- DPAPI key storage and SQLCipher code do not make the current DB encrypted unless the user has explicitly enabled and successfully migrated to it.

Decision:
- Do not silently flip the flag or migrate the live DB.
- Design a safe opt-in/first-run encryption path, or an explicitly approved migration for existing users.
- Before any live migration: verify SQLCipher availability; create and verify an encrypted recovery backup; close all VICE processes; validate WAL/SHM state; migrate a disposable copy; compare table/row counts and integrity; test recovery and key loss; then obtain explicit user approval.
- A later product decision may make encryption default-on for new installations, but migration and compatibility behavior must be explicitly designed and tested first.

### P0 — Legacy plaintext backup remains available while database encryption is OFF

Evidence:
- `vice/backup.py::create_backup()` refuses only when DB encryption is enabled.
- With the default configuration, it creates a plaintext ZIP containing DB snapshot and config.
- The archive metadata itself warns that it can contain chat, memories, reminders, device history and task history.
- The backup is stored under `ROOT/backups` by default.

Impact:
- A plaintext archive can expose extensive private history if the application folder is copied, synced, shared or accessed by another local account.
- The source code's exclusion of paired-device rows does not make the remaining data non-sensitive.

Decision:
- Encrypted backup should be the safe/default path.
- Legacy plaintext export should require a deliberate, clearly warned opt-in or be retired after compatibility analysis.
- Do not remove legacy restore support until migration/compatibility and recovery tests prove it is safe to do so.

### P1 — Restore staging can leave plaintext database files after a crash

Evidence:
- `restore_encrypted_backup()` decrypts the archive in memory, then writes a plaintext SQLite staging file named `vice.db.encrypted-restore-stage.tmp`.
- It validates the stage using standard SQLite and, when DB encryption is enabled, subsequently migrates the stage to SQLCipher.
- Normal exceptions pass through a `finally` block that removes stage and rollback files.
- A process crash or power loss can bypass `finally`; the plaintext stage can remain on disk.
- For plaintext live DB mode, the rollback copy is also plaintext. For encrypted DB mode, the live rollback copy is encrypted, but the pre-migration stage remains plaintext until cleanup.

Impact:
- A temporary file in the database directory can contain the entire restored user database in plaintext even when the live database is encrypted.

Recommended design:
- Use a protected temp directory with restrictive Windows ACLs and explicit startup recovery/inventory.
- Prefer a memory-backed SQLite validation path where practical, or ensure the plaintext stage is encrypted/converted before durable disk staging.
- If a plaintext staging file is unavoidable, create it only in a dedicated restricted directory, use a crash-recovery marker, and securely handle stale files. Do not claim secure deletion from ordinary unlink.
- Add crash-injection tests at each restore stage and test recovery after simulated interruption.

### P1 — Chat deletion and privacy inventory omit conversation action state

Evidence:
- `vice/database.py::_DATA_TABLES["chat"]` currently contains `messages`, `conversation_summaries` and `conversations`, but not `conversation_action_state`.
- `data_inventory()` also does not include `conversation_action_state` in its table counts.
- The table stores bounded JSON fields such as `last_app`, `last_file`, `last_search_results`, `last_plan` and `pending_question`.
- Existing `tests/test_data_privacy.py` verifies deletion of messages, conversations and summaries, but does not create/assert deletion of conversation action state.

Impact:
- A user can delete chat history while action-reference context remains in the database.
- This can leave private app/file references or prior task context behind and makes the inventory incomplete.

Recommended design:
- Include `conversation_action_state` in the chat inventory and deletion category, with a migration-safe implementation for older schemas.
- Add regression tests that create action state, call chat deletion, and assert both count and row removal.
- Review whether audit/task history should remain intentionally separate and clearly explain category semantics.

### P1 — Managed storage inventory omits important temporary and export locations

Evidence:
- `vice/privacy_storage.py::managed_storage_paths()` lists config, database, key, pairing TLS, app watchlist, browser profile/settings, backups and logs.
- It does not list the ASR temp directory, the platform temp location used by Piper, restore-stage/rollback files, config-write temp files, or user-selected exports.
- The storage inventory therefore cannot currently show all VICE-created or VICE-related data locations.

Impact:
- The user may see an incomplete storage report and cannot easily identify stale audio/database staging files or exported copies through the VICE privacy inventory.
- It can create a misleading impression that the inventory represents all local VICE data.

Recommended design:
- Define a single documented data-root policy for VICE-managed temporary data.
- Include known temp/staging paths in inventory without reading file contents; show category, path, count, bytes, sensitivity and retention.
- For arbitrary user-selected exports, clearly state that exports are outside managed storage and provide an optional export-history registry only if it can be done without silently scanning personal folders.
- Add stale temp detection and explicit cleanup confirmation. Do not automatically delete unknown files.

### P1 — Runtime logs are local and bounded by size, but ACL/retention/content audit is incomplete

Evidence:
- `runtime_logging.py` writes to `ROOT/logs` with 1 MB rotation and three backups.
- No ACL helper, encryption, age-based expiry or explicit log cleanup schedule appears in this module.
- The privacy storage manager can inventory and delete the VICE runtime logs.
- The module docstring says chat content/secrets are never logged; all callsites and exception formatting have not yet been reviewed.

Impact:
- If the application directory has permissive inherited ACLs or resides in a synced/shared location, logs may be exposed to other local users or sync clients.
- Sensitive data could leak through exception text or callsite formatting despite the intended logging rule.

Recommended design:
- Audit every log callsite and exception path for message content, prompts, file paths, notification text, tokens, headers and personal data.
- Apply restrictive ACLs to the logs directory/file on Windows.
- Define bounded size and age retention, with a user-visible cleanup policy.
- Keep diagnostic logs useful without including message bodies or secrets.

### P2 — Configuration, backup and log storage live under the application root

Evidence:
- `ROOT` is the application/repository directory.
- Config, backups and logs are stored under that root.
- The exact location of the user's installation is not available in this source audit.

Impact:
- If the user extracts/runs VICE under a synced directory (for example a cloud-sync folder), application configuration, plaintext backups and logs may be copied by that external sync client. This is a conditional risk, not a confirmed fact about the user's machine.

Recommended design:
- Prefer a stable per-user data root under `%LOCALAPPDATA%\\ViceAI` for private runtime data.
- Keep user-selected export destinations explicit.
- Plan a compatibility-preserving migration that does not strand existing backups/config or break portable installations.

### P2 — User memory/reminder JSON export can overwrite an existing destination

Evidence:
- `vice/user_data_transfer.py::export_user_data()` writes JSON with `Path.write_text()` without checking whether the destination already exists.
- PDF, calendar and email draft exporters have explicit no-overwrite checks; this JSON exporter does not.

Impact:
- An existing file selected by mistake can be overwritten. The exported JSON also contains plaintext personal memory and pending reminders.

Recommended design:
- Use exclusive creation/no-overwrite semantics consistent with other exporters, or add a clear explicit replace confirmation at the UI/action layer.
- Add tests for destination collision and partial-write cleanup.
- Explain that exported JSON is plaintext and should be stored privately.

### P2 — Storage deletion categories are intentionally incomplete and must be explained clearly

Evidence:
- `privacy_storage.delete_storage_category()` supports backups, logs, browser profile/settings and app watchlist only.
- Database, master key and pairing/TLS categories are deliberately not deletable through this generic helper.
- Database content has separate category-scoped deletion via `database.delete_data()`.
- The generic storage inventory currently reports some non-deletable sensitive paths without an integrated guided recovery/deletion workflow.

Impact:
- This is safer than casually deleting keys/databases, but the UI must distinguish "not deletable here" from "not removable at all" and explain safe reset/recovery steps.

Recommended design:
- Keep database/key removal out of a generic one-click delete.
- Provide a separate guided reset/export/backup/revoke workflow with explicit confirmation and recovery safeguards if the user requests full reset.

## 4. Positive controls confirmed in source

- Config writes are atomic and preserve unknown keys during migration.
- SQLite transactions use a process-wide reentrant lock and rollback on exceptions.
- SQLCipher connection helpers fail closed and verify encrypted schema access.
- Windows DPAPI key storage uses a random 256-bit key, no plaintext fallback and ACL hardening for the key directory/file.
- SQLCipher migration validates the source, checkpoints WAL, exports to a staged encrypted DB, compares table row counts, validates integrity and atomically replaces the live DB. It requires a recognized encrypted recovery backup and does not create a plaintext rollback copy.
- Encrypted backups use Scrypt + AES-256-GCM with authenticated decryption and bounded archive sizes.
- Encrypted backup tests cover round-trip, tamper, wrong passphrase, existing destination and pairing/nonces exclusion.
- Legacy plaintext backups refuse to run when DB encryption is enabled.
- Backups omit paired-device rows and replay nonces; restores do not restore pairing credentials/config.
- Backup restore validates archive entries and staged DB, creates a pre-restore backup and uses rollback.
- Privacy inventory counts storage without reading file contents.
- Storage deletion refuses symlinks and restricts deletion to named VICE-owned files/categories.
- Chat, memory, reminder, task, paired-device, device-history, notification and audit data have category-scoped deletion primitives.
- ASR and Piper temporary WAV files are removed in normal finally paths.
- PDF export refuses overwrite and removes partial output after a failed generation.
- Calendar/email draft exports are local-only and do not send automatically.

These controls are meaningful but do not eliminate the findings above.

## 5. Test coverage inspected (not executed in this audit)

- `tests/test_privacy_storage.py`: inventory counts without reading contents; deletion is category-scoped; backup/log deletion only targets VICE filenames; browser profile/settings/watchlist deletion; database/key/TLS not generic-delete categories; symlink refusal.
- `tests/test_data_privacy.py`: row-count inventory; category-scoped DB deletion; chat deletion of messages/summaries/conversations; task/reminder cleanup; paired-device deletion includes replay nonces.
- `tests/test_encrypted_backup.py`: encrypted archive round-trip, pre-restore encrypted backup, wrong passphrase, destination collision, weak passphrase and tamper rejection.
- `tests/test_encrypted_database_backup.py`: legacy plaintext backup/restore blocked when encryption enabled; SQLCipher in-memory export preserves schema, data and sequence; paired-device/nonces excluded.
- `tests/test_sqlcipher_backend.py` and `tests/test_sqlcipher_integration.py` exist and should be read during the next migration-focused review.

No tests were executed during this source review. The identified missing action-state deletion assertion is a test gap, not a test failure observed at runtime.

## 6. Prioritized remediation candidates (not implemented)

1. **P0:** Decide and design safe database encryption defaults and existing-user migration. Keep explicit user approval for live data migration.
2. **P0:** Make encrypted backup the normal safe route; prevent accidental plaintext backup creation and communicate any legacy compatibility.
3. **P1:** Include conversation action state in chat inventory/deletion; add tests.
4. **P1:** Harden encrypted restore staging against crash-left plaintext files.
5. **P1:** Centralize VICE temp files and include them in storage inventory/retention.
6. **P1:** Audit log callsites and apply ACL/retention controls.
7. **P2:** Move private runtime data under a stable per-user data root with migration compatibility.
8. **P2:** Make user-data JSON export no-overwrite by default.
9. **P2:** Improve privacy UI explanations for managed, exported, temporary, non-deletable and externally synced data.

No remediation was performed in this audit.

## 7. Next audit steps

Continue the broader audit before implementation:
1. Read SQLCipher migration, key rotation and key recovery tests/source end-to-end.
2. Trace every logger callsite and exception path for accidental personal-data disclosure.
3. Audit all temp-file producers and cleanup paths, including browser/document workers, file transfers, installers and failed/cancelled jobs.
4. Trace data export/import entry points and UI approvals; inspect file overwrite and path-boundary protections.
5. Review data-deletion callers/UI semantics and all DB tables, including action state, task steps, audit history, notification history and paired-device state.
6. Review Windows ACL application and test evidence for config, DB, backups, logs, temp and exports; distinguish source mocks from actual target-PC ACL acceptance.
7. Update the master risk register and implementation roadmap only after the full data lifecycle is mapped.

**Exit condition:** A complete data-flow and retention map, tested deletion semantics, crash-safe encrypted backup/restore design, log/temp handling review, and target-PC ACL acceptance plan. Do not migrate live user data or change defaults before explicit approval.


## 8. Follow-up source audit: migration, temporary files, transfers, exports, deletion and ACL scope (2026-12-18)

This addendum supersedes earlier open findings where noted. It is a source review on `feature/vice-complete-refinement`; it is not a physical Windows acceptance test.

### 8.1 Migration and recovery follow-up

- Reviewed `vice/sqlcipher_backend.py`, `vice/encrypted_backup.py`, `vice/key_rotation.py`, `vice/key_recovery.py` and their migration/rotation/backup tests.
- SQLCipher migration validates the source DB, checkpoints WAL, creates and validates an encrypted stage, checks integrity and table row counts, then atomically publishes it. It does not create a plaintext rollback copy. The migration API checks the encrypted-backup marker/extension but does not itself authenticate the archive; its contract says the caller must create and verify the backup first. Caller verification must be established before treating this as a vulnerability. Existing tests use a marker fixture at this boundary, so they do not independently prove authentication at the migration API boundary.
- Key rotation verifies backup cryptographic authentication and archive structure, then uses a protected DPAPI journal and staged DB/recovery flow. The authenticated backup is not compared to the current DB state; a valid but stale backup may therefore be a weaker recovery point. Trace the backup creation timing and caller contract before deciding remediation.
- Recovery tests simulate interruption states; they do not prove durability under actual Windows power loss. Real HP Victus power-loss testing remains out of scope for this source audit.

### 8.2 Temporary and transfer files

- Browser persistence preference writes a fixed sibling `browser_settings.tmp` then replaces `browser_settings.json`. It is not unique/exclusive and does not fsync; a crash may leave the temporary file. The browser profile is VICE-owned and persistent cookies/storage are explicitly opt-in. Browser downloads are disabled and download events are cancelled; browser shutdown closes the context/proxy. No persistent-browser-profile ACL hardening was found in the reviewed path.
- Config writes use a unique same-directory `mkstemp`, flush/fsync and atomic replace, with best-effort cleanup. The config directory/file has no explicit call to the Windows ACL helper.
- Phone-to-PC uploads use an exclusive temporary file, fsync, hard-link publication to prevent overwrite, and cleanup on normal exception paths. A process crash can leave hidden `.uploading` files. The upload directory is under Documents/ViceTransfers and is not hardened by the VICE private-key ACL helper; its intended user-visible share semantics need to be documented. PC-to-phone downloads read only manually placed regular non-symlink files from Documents/ViceShare.
- Public URL downloads write directly to a user-selected destination with exclusive create, fsync and failure cleanup; no hidden temp copy. Destination must be within configured roots and existing files are not overwritten.
- Document PDF export uses exclusive create and removes a partially created output on exceptions; Markdown export uses exclusive create and removes the result if cancellation is detected immediately after writing. Calendar and email-draft exports check existence then write directly (not atomic exclusive create), leaving a race between check and write. These are user-selected export destinations and are not included in managed storage inventory.
- Install scripts invoke pip/Playwright installers into the project virtual environment and Playwright's browser cache; this source review did not find a VICE-managed temporary payload directory in those scripts. Installer/package cache retention and ACLs remain platform-managed and are not represented in VICE privacy inventory.

### 8.3 Export/import and UI approval

- Encrypted backup is the default visible action and uses Scrypt + AES-256-GCM, exclusive create and fsync. Legacy plaintext ZIP requires an explicit checkbox plus a separate warning confirmation, and is blocked when DB encryption is enabled. Restore is busy-task gated and requires a separate destructive confirmation; it creates an encrypted pre-restore backup. Pairing credentials are excluded from ordinary user backups; internal recovery backups include them.
- `vice/user_data_transfer.py::export_user_data` writes JSON with `Path.write_text` after creating the parent directory. It can overwrite an existing destination and is not atomic/exclusive. This is a concrete no-overwrite gap and a candidate for a narrow source/test fix after the audit decision gate.
- User-data import validates the full payload and every record before writes; it is additive and does not replace existing data. However, records are inserted one at a time through separate database calls, so a runtime failure midway can leave a partial import; no single transaction wraps the batch. Confirm intended atomicity before changing behavior.
- Calendar/email draft exports check for existing files but use non-exclusive writes; a concurrent creation can be overwritten. PDF/Markdown and backup/download paths have stronger no-overwrite publication.

### 8.4 Deletion and inventory coverage

- DB inventory currently reports all 15 application tables: messages, conversations, summaries, conversation action state, audit events, paired devices, request nonces, memories, reminders, recurring reminders, battery samples, task runs, task steps, workflow definitions and notifications.
- Category deletion is scoped to chat, audit, tasks, memories, reminders, paired devices, device history and notifications. Chat deletion includes summaries and conversation action state; tasks deletion removes workflow definitions and orphan steps; paired-device deletion includes replay nonces. This supersedes the earlier report's action-state deletion gap, which was fixed in commit `b44ab916bcb91d506e8c2ff31aa8771034e7556c`.
- File inventory currently covers config, DB, master key, pairing TLS, app watchlist, browser profile/settings, backups and logs. It does not include user-selected exports, phone transfer/share folders, VICE recovery directory, browser settings temp leftovers, upload `.uploading` leftovers, ASR/Piper temp audio, installer caches or all arbitrary user-selected export paths. Storage deletion does not cover temp files or recovery archives.
- File deletion supports only backups, logs, browser profile/settings and app watchlist. DB, master key and pairing TLS are intentionally non-deletable through this category API. Backup deletion patterns omit some recovery archive naming patterns (for example the current `vice-restore-recovery-*` and `vice-legacy-restore-recovery-*` names), so encrypted recovery files can accumulate and are not covered by the normal backup deletion UI path.

### 8.5 Windows ACL application evidence

- Explicit `secure_current_user_acl` calls are present in DPAPI master-key storage and TLS certificate/key storage. The helper removes inherited ACLs and grants full control to the current account and SYSTEM, failing closed on Windows errors.
- The ACL test suite mocks `icacls` and validates command construction/failure handling; it does not query effective ACLs on a real Windows installation.
- No explicit ACL application was found in the reviewed config, DB, logs, backups, browser profile/settings, temporary audio, exports or phone transfer directories. Some may inherit protections from their parent/user profile, but that is not proven by source or mocks. Actual HP Victus ACL verification is still required.

### 8.6 Updated risk disposition

- **P0 (unchanged):** database encryption remains opt-in/off by default; do not flip the live setting or migrate live data without explicit approval and a tested recovery plan.
- **P1:** user-data JSON export can overwrite; calendar/email exports have check-then-write races; user-data import can partially commit; browser settings and phone upload crash leftovers need stale-file handling; recovery archives are missing from inventory/deletion; storage inventory omits transfer/export/temp/recovery locations; ACL coverage beyond key/TLS is unproven.
- **P1 investigation:** establish the authenticated-backup caller contract for plaintext-to-SQLCipher migration and ensure key rotation selects a sufficiently fresh recovery snapshot.
- **P2:** document retention/ownership of Playwright browser cache and installer caches, and clarify privacy UI scope for user-selected exports and externally managed folders.

### 8.7 Corrected next steps

The Windows storage source audit is now sufficiently mapped to move to the next ordered audit area, while implementation candidates remain pending the full product audit and user review. Do not treat source mapping as proof of effective ACLs or crash durability. Preserve these implementation candidates for prioritization: exclusive/atomic user-data export; transactional import; exclusive calendar/email export; crash-safe stale-temp cleanup; recovery archive inventory/retention; broader ACL design; migration caller authentication contract and backup freshness evidence.

No application source or test code was changed in this follow-up.


## 9. Companion server end-to-end source audit (2026-12-18)

Reviewed `vice/pairing_server.py`, `vice/pairing.py`, `vice/pairing_admin.py`, `vice/tls.py`, Android `VicePairingClient.kt`, and tests `test_pairing.py`, `test_pairing_server.py`, `test_tls.py`, `test_security_hardening.py`, `test_android_protocol_contract.py`. This is source/test inspection only; tests were not executed in this review and no live LAN or physical Android test was performed.

### 9.1 Controls confirmed

- Server and CLI default to `127.0.0.1`; all-interface binding requires explicit `--host 0.0.0.0`/IPv6 equivalent and prints a firewall/trusted-LAN warning.
- Production server uses a bounded worker semaphore (8 concurrent request threads), request queue size 16 and 20-second socket timeout. TLS server context enforces TLS 1.2 minimum.
- Pairing code is 8 digits, one-use, 5-minute lifetime, with per-client and total attempt limits. Paired-device token is stored as SHA-256 hash; request HMAC binds method, path, timestamp, nonce and body digest.
- Authenticated requests validate device existence/revocation, token, signature and timestamp/nonce. Nonce is checked in memory and inserted into SQLite under a unique key with expiry pruning, so replay rejection survives service restart.
- Phone app pins the exact SHA-256 certificate fingerprint and checks certificate validity dates. Token is encrypted using Android Keystore AES-GCM. The Android client disables redirects and bounds connection/read timeouts.
- Phone app launch uses a one-use, fingerprint-bound, 60-second approval proposal scoped to the originating device. The server removes expired proposals and checks device ownership. Action execution is not performed by phone chat.
- Uploads are authenticated, bounded to 25 MiB, SHA-256 checked, filename/path sanitized, written to an exclusive temporary file, fsynced and hard-linked to a generated final name to avoid overwrite. PC-to-phone sharing exposes only manually placed regular non-symlink files with bounded size and revalidates size/mtime before download.
- Revoked devices are rejected on subsequent authenticated requests. Pairing and server tests cover one-use code, replay, timestamp, revocation, cross-device action approval, expiry, action replay, emergency stop, upload hash/path and shared-file mutation.

### 9.2 Gaps and residual risks

- Rate limiting is not comprehensive: pairing has per-IP/total attempt bounds and chat has a 1.5-second per-device throttle, but other authenticated routes (ping, apps, system/storage reports, action proposals/approval, share listing/download and upload) have no per-device rate/quota policy. Global concurrency limits bound simultaneous handlers, not request volume or cumulative upload disk usage. Chat sessions are capped at 32 but inactive sessions are not evicted; reaching the cap requires service restart.
- Tests instantiate standard `ThreadingHTTPServer`, not production `BoundedThreadingHTTPServer`; therefore the production 8-worker cap, socket timeout and overload rejection are not directly regression-tested. No stress/slow-client test was found.
- Malformed JSON, invalid/missing/negative/oversized Content-Length, incomplete bodies, unsupported transfer encoding/content types, and route-specific error status behavior do not have end-to-end regression tests. The handlers do parse/validate JSON and cap bodies, but error mapping is inconsistent (for example oversized body maps to 400 on some action/pair routes and 413 on chat/upload). No general handler wrapper normalizes malformed request failures.
- Several authenticated error paths return truncated raw exception text: share listing/download, upload and action failures. Filesystem or execution exceptions can include local path or implementation detail. Chat has a generic 503 response; other endpoints should be reviewed for safe public error contracts.
- Shutdown path catches KeyboardInterrupt and calls `server.server_close()`, but does not explicitly stop the broker, reject/clear pending actions, or wait for daemon request workers. Production workers are daemon threads. Tests call `shutdown()` and join a separate serve thread on a different server class, so they do not verify production shutdown semantics or in-flight upload/action handling.
- Certificate rotation deletes the local certificate/key and regenerates on next start; Android's exact old pin will reject the new certificate until the user re-pairs with the new fingerprint. No certificate-rotation/pin-mismatch integration test exists. Rotation does not revoke existing paired-device rows/tokens; the admin CLI can revoke devices individually. Android `unpairLocal()` deletes only local token/pin state and does not revoke the server-side device. Remote credential revocation therefore requires the PC admin path, and stale active rows can remain after local unpair or certificate rotation.
- No certificate revocation protocol/endpoint exists. This is distinct from pinning: a revoked device token is blocked server-side, while a rotated certificate invalidates old Android pins. The lifecycle and UI must explain these separate operations.
- Android tests found here are protocol signing contract tests; no instrumentation coverage was found for exact pin mismatch, expired certificate, certificate rotation/re-pair, local unpair versus server revoke, or transfer interrupted/crash behavior.
- Server binds to LAN only when explicitly requested, but actual Windows Firewall profile/rule scope and hostile-LAN behavior have not been validated. No IP allowlist is applied to authenticated API requests. TLS pinning and HMAC are important protections but do not replace firewall scoping or physical LAN acceptance.
- Upload directory and shared folder are in user Documents, outside VICE-managed ACL enforcement/inventory. The 25 MiB per-file bound does not cap cumulative disk usage. Crash-left `.uploading` files remain possible and were noted in §8.

### 9.3 Prioritized follow-up

- **P1:** Add production-server integration tests for bounded concurrency/slow clients and graceful shutdown; define per-device route rate limits and upload disk quotas; sanitize filesystem/action error responses; add malformed-body/content-length tests; add explicit server-side revoke flow or clearly document/use the PC admin revocation path; test certificate rotation and Android pin mismatch/re-pair; add stale chat-session cleanup.
- **P1 physical acceptance:** Verify Windows Firewall rule scope on the HP Victus and test from a controlled private LAN with a paired Poco X6 Pro; validate certificate pin mismatch, re-pair, device revoke and network loss/recovery.
- **P2:** Add crash-left upload cleanup and include transfer folders in privacy inventory; document local unpair versus server-side revocation and certificate rotation semantics.

No source/test code was changed in this audit. Do not interpret this review as security certification or actual hostile-LAN testing.


## 10. Windows Chat/Voice request-path cancellation and uncertain outcomes audit (2026-12-18)

Reviewed the current shared request path in `vice/supplied_ui/vice_backend.py`, structured planner in `vice/task_planner.py`, Ollama client in `vice/ai.py`, action executor in `vice/agent.py`, shared cancellation coordinator and existing planner/backend tests. This is a source review; no application source or tests were changed in this audit pass.

### 10.1 Controls confirmed

- Chat and Voice use the shared `WindowsActionBroker.process_request()` entry point. The broker passes the ordinary response cancellation event into `ollama.respond()`; streaming response generation checks it and can close the active response.
- The execution path checks cancellation before a task step and again before the approved action starts. The executor receives a combined event that observes both the broker emergency-stop event and the request cancellation event.
- Remaining proposals are rejected when cancellation is observed between task steps. The task planner remains a proposal parser; PolicyBroker approval and deterministic execution remain separate.
- An `ActionVerificationError` is recorded as `uncertain`, and the user is told to inspect the target before making a fresh request. Repeat-last-plan resolution is restricted to plans whose app-launch steps all completed.

### 10.2 Confirmed gaps

- **CHATVOICE-01 — P0: task-planning LLM request is not cancellable through normal Stop.** `process_request()` calls `NaturalLanguageTaskPlanner(...).interpret()` without forwarding the request cancellation event. `NaturalLanguageTaskPlanner.interpret()` calls synchronous `chat_json()`, whose current API has no cancellation event or active-response callback. If Stop arrives while structured planning is in progress, that request can continue; after it returns, the current code does not recheck the request cancellation event before preparing the resulting plan. This leaves a race in which a plan may be prepared after the user has pressed Stop. The correction must cancel/close the planning request and recheck cancellation immediately before any proposal/approval callback; no plan may be emitted after cancellation.
- **CHATVOICE-02 — P1: interruption after a possible side effect can be mislabeled failed.** `execute_task_plan()` handles `ActionVerificationError` as uncertain, but its generic exception branch marks the step failed. An `InterruptedError` raised after an operation may have begun can therefore be presented as failed even when the resulting PC/filesystem state is unknown. The correction must distinguish cancellation before side effects from interruption after a possible side effect, inspect/verify the resulting state where possible, and otherwise persist/report `uncertain` rather than invite an immediate retry.
- **CHATVOICE-03 — P1: uncertain state is not fully preserved in planner context.** The persisted task state can contain `uncertain`, but `NaturalLanguageTaskPlanner.interpret()` currently filters prior plan statuses to proposed/completed/failed/cancelled/rejected/unverified and omits `uncertain`. Add the status to the bounded untrusted context and ensure it never becomes authorization. Any repeat/retry request must require a fresh explicit request and must not automatically replay an uncertain operation.

### 10.3 Required focused tests

- Stop during a blocked structured `chat_json` request closes/cancels the active request and returns a cancelled outcome.
- If cancellation is set just before the planner returns, no proposal is prepared or surfaced for approval.
- Stop before execution marks the step cancelled and rejects all remaining proposals without side effects.
- Interruption after a simulated side effect is recorded as uncertain; the follow-up advises inspection and does not auto-retry.
- Interruption before any side effect remains cancelled/failed as appropriate, not uncertain by default.
- Prior uncertain state is passed to the planner only as untrusted context; repeat-last-plan cannot replay it.
- Existing risk-based approval behavior, especially ordinary explicit window open/close/minimize/maximize/restore/focus without redundant prompts and sensitive/destructive approval gates, remains unchanged.

**Disposition:** CHATVOICE-01 through CHATVOICE-03 are source-confirmed gaps, not implemented corrections. Next implementation batch should address these three related cancellation/state-integrity issues together, with focused regression tests and exact-HEAD CI. Do not alter the finalized risk-based approval boundary or introduce a second action/voice architecture.


## 11. Source reconciliation and Chat/Voice remediation checkpoint (2026-12-19)

A fresh source-and-test pass found that several Phase 2 findings had already been corrected in later commits and must not remain listed as open defects:

- User-data JSON export uses exclusive safe publication through `write_new_file`; existing destinations are preserved. Tests cover overwrite refusal.
- User-data import validates all records before writes and delegates to a single database transaction. Tests inject a reminder-insert failure and verify the earlier memory insert rolls back.
- Calendar and email-draft exports also use exclusive safe publication. Tests cover overwrite refusal, concurrent writers and symlink destinations.
- Browser persistence settings use a unique temporary file, flush/fsync and atomic replacement; stale VICE-generated preference temp files are cleaned without touching recent or unrelated files.
- Companion uploads use exclusive temp creation, fsync, atomic hard-link publication, cleanup on failure and startup cleanup of stale VICE-generated partial uploads.
- Storage inventory includes recovery archives and phone transfer/share folders; recovery deletion is restricted to VICE-generated recovery archive patterns.
- Companion request handling uses the bounded production server in tests; malformed body framing is tested; action/upload/share errors are sanitized; shutdown clears pending approvals; stale per-device chat sessions are bounded/expired. These supersede the corresponding stale findings in §9.

Evidence files include `vice/user_data_transfer.py`, `tests/test_user_data_transfer.py`, `vice/productivity_exports.py`, `tests/test_productivity_exports.py`, `vice/browser_automation.py`, `tests/test_browser_automation.py`, `vice/pairing_server.py`, `tests/test_pairing_server.py`, `vice/privacy_storage.py` and `tests/test_privacy_storage.py`.

The PC-side Android unpair/revocation contract is now implemented: Android confirms the request, sends an authenticated `POST /v1/unpair`, and only clears its Keystore token after the PC confirms revocation. The PC revokes the server token and clears device-scoped pending approvals/chat state. A follow-up race fix serializes same-device proposal/approval against unpair; in-flight chat responses are suppressed after revocation. Keep end-to-end physical Android/PC acceptance pending.

Remaining companion-server work is narrower: per-device rate limits on non-chat routes, cumulative upload-storage quota, overload/slow-client and in-flight shutdown tests, certificate-rotation/pin-mismatch/re-pair acceptance, and physical Windows Firewall/LAN acceptance. Do not claim those closed.

### Chat/Voice correction disposition

- **CHATVOICE-01:** already implemented in current source before this batch. Structured `chat_json` planning receives the request cancellation event and response-handle callback; Stop closes the active response. Cancellation is checked before proposal preparation. `tests/test_ai_streaming.py` covers structured-stream cancellation and response closure.
- **CHATVOICE-03:** already implemented in current source before this batch. Uncertain prior-step status is preserved in bounded untrusted context, and repeat-last-plan refuses to replay uncertain/unknown steps. `tests/test_task_planner_extended.py` covers the no-replay boundary.
- **CHATVOICE-02:** implemented on the preceding refinement HEAD. The executor marks supported side-effect boundaries; generic post-dispatch exceptions persist as `uncertain`, instruct inspection before a fresh request, and reject remaining plan steps. Errors before side-effect start remain `failed`. Regression tests cover both classifications and uncertain persistence.

Run #2072 platform matrices and dependency audits passed, but its final package-smoke job was cancelled when the branch advanced to the Android revocation commit. The new Android revocation/race-fix commit requires its own exact-HEAD CI. No approval-policy expansion, live PC/data/config/key change, model download, branch merge or main update was performed.


## 12. Companion request limits and transfer-storage quota (2026-12-19)

The companion server now applies authenticated per-device sliding-window limits: 120 general requests/minute, 30 action requests/minute, 60 transfer downloads/minute, and 20 uploads/hour. The existing stricter chat-specific pacing remains in force. Unpair removes the revoked device's in-memory rate windows. Rejected requests return HTTP 429 before route execution.

Phone uploads now share a 512 MiB transfer-folder cap. The quota check and exclusive temp-file/fsync/hard-link publication run under one lock so concurrent uploads cannot overcommit the limit. A quota rejection returns HTTP 507 and preserves all existing user files; VICE never auto-deletes uploads. Focused tests cover per-device/route-class limits, cleanup on unpair, and quota refusal without overwriting or deleting prior transfers. Exact-HEAD CI is pending.


## 13. Companion TLS rotation and pin lifecycle hardening (2026-12-19)

The explicit `--rotate-certificate` path previously unlinked the active certificate and private key before generating a replacement. It now uses `rotate_certificate()`: generate a fresh pair under unique same-directory staging names, apply the existing key ACL, validate the staged pair with the TLS stack, move the prior pair to rollback names, publish the new key/certificate, and validate the active pair. Ordinary publication/validation errors restore the prior pair; if rollback itself fails, backup files are retained and their paths are reported. A partial existing pair is refused without deleting either file.

Rotation necessarily changes the SHA-256 certificate fingerprint. Existing Android pins therefore reject the rotated certificate by design; the operator must verify the new fingerprint out-of-band and explicitly pair again. The command now prints this warning and new fingerprint. Automated regression tests cover fingerprint change, partial-pair refusal and rollback after simulated publication failure.

This is a source-level correction. Physical Android pin-mismatch/re-pair acceptance and Windows ACL verification remain required; do not mark them complete from mocked/unit tests alone.


## 14. Companion overload and strict Android pin regression coverage (2026-12-19)

- Added a bounded-worker integration test that occupies both slots of a two-worker companion server, verifies a third connection is closed instead of spawning another worker, releases the first two requests, and verifies the worker semaphore returns to capacity.
- Extracted Android certificate fingerprint normalization/comparison into a small internal helper used by the actual X509 trust manager. Android unit tests now verify exact-pin acceptance (including colon-separated display format), reject a different fingerprint after certificate rotation, and reject malformed pins.
- These tests improve automated coverage but do not replace physical Android-to-PC pin mismatch/re-pair, LAN overload, slow-client and Windows Firewall acceptance. Exact-HEAD CI pending.


## 15. Voice-capture lifecycle audit — initial source reconciliation (2026-12-19)

The next ordered audit was started against the current refinement branch. This is an initial source/test pass, not physical microphone acceptance or a complete voice audit.

### Controls confirmed in current source

- \`vice/microphone_capture.py\` provides one in-process exclusive capture owner. Wake-word capture and speech/dictation capture acquire and release the same coordinator; cancellation while waiting does not take the lock. \`tests/test_microphone_capture.py\` covers exclusivity, cancellable waiting and owner-only release.
- \`vice/core_audio.py\` resolves Windows capture endpoints through Core Audio identity, maps to WASAPI/PortAudio endpoints, and registers endpoint-change notifications. \`tests/test_core_audio.py\` covers default endpoint resolution, identity mapping, ambiguity rejection and notification cleanup. The wake-word listener resolves again on each stream open and reopens after default-device changes.
- \`vice/wakeword.py\` normalizes the capture result with \`bytes(data)\` before NumPy and \`array.frombytes\` conversion. \`tests/test_wakeword.py\` includes a byte-coercible wrapper without the buffer protocol, confirming the previously reported bytes-like boundary is already corrected in current source. Run #2092 passed 13/13 on exact HEAD \`ac11fb76df88d2c6d71606981d3a6f767c424bcc\`, which includes this source/test path. Do not duplicate this correction.
- Wake-word recovery is bounded to three retries, checks for actual audio frames before announcing readiness, and has tests for default-device change, silent stream, retry exhaustion and exact wake phrase matching.
- \`listen_once()\` uses the same capture coordinator, bounded read watchdog, cancellation event, endpoint-change retry and a finally path that closes the monitor and releases capture ownership before ASR begins.
- Local ASR selection is explicit; Faster-Whisper cache resolution is local-only, and the current Windows Auto policy does not enable Parakeet by default pending device acceptance.
- The canonical supplied UI waits for capture workers during shutdown and refuses to destroy the window if a worker does not stop within its timeout.

### New confirmed defect — TTS idle-stop queue barrier

\`SpeechController.stop()\` sets \`_stop_requested\` and drains the queue. If Piper is selected and the worker is idle waiting on an empty queue, the next newly enqueued utterance can be consumed while the stale stop flag is still set and discarded. The Windows TTS loop clears the flag before reading its next item, so this behavior differs between the two engines.

Correction started:
- Piper/Windows TTS queue now receives a \`None\` barrier after pending items are drained. The Piper worker consumes the barrier and clears the cancellation flag before it can consume a later fresh utterance; the Windows worker safely ignores the marker.
- Added \`test_idle_stop_does_not_discard_the_next_piper_utterance\` with a fake local Piper worker, without downloading or loading a real voice model.
- Source commit: \`d5f8b74e7fa60b7e0113064440051461a347978b\`.
- Regression-test commit: \`ade7c3218685d4d0e019ed957f82f10f1e268471\`.
- Exact-HEAD CI for the combined source/test change is pending; do not mark VOICE-006 closed until it passes.

### Additional confirmed gap — truthful capture-state presentation

\`ViceMainWindow._start_voice_capture_now()\` currently changes the orb and status label to “Listening” before the capture worker has opened the stream or received its first frame. \`SpeechCaptureWorker\` updates the shared lifecycle state only when \`listen_once()\` receives its first-frame callback; that callback does not currently drive a corresponding UI-ready signal. This does not meet VOICE-008's requirement to distinguish startup from live audio capture. The wake-word button also displays ON while the listener is still starting; a separate live-listening status is emitted only after the first accepted frame.

Keep VOICE-008 open. Next inspect the full supplied-UI voice state flow and tests, then add a UI signal/state transition that reports “starting” until a real first frame arrives, and accurately reports error/stop/device recovery. Do not claim listening from thread existence or successful stream-open alone.

### Disposition and acceptance boundary

- Shared capture ownership and Core Audio identity mapping are present and automatically tested; physical Windows endpoint switch/unplug/replug acceptance remains pending.
- The previously reported wake-word bytes-like mismatch is already fixed and covered; do not count it as a new correction.
- The Piper idle-stop defect has a source correction and regression test; exact-HEAD CI is pending.
- VOICE-008 remains an open UI-state correctness issue.
- TTS engine interruption, overlapping utterances, temporary WAV crash cleanup, full ASR quality/language benchmarking, long-session recovery and HP Victus/Poco acceptance remain to be audited.
- No model was downloaded, no live user audio was captured, no user configuration/default was changed, and no hardware test was performed.


## 16. Voice lifecycle UI implementation and CI closeout (2026-12-19)

### VOICE-006 — Piper Stop Speech idle-state defect validated

Run #2099 passed **13/13 jobs** on exact source/test SHA `08857e1269ccb975a0e1baff92630cee15f775f9`. The Windows clean-install/package job passed, including configuration and supplied-workspace imports, Sherpa-ONNX/Pycaw runtime imports, isolated neural-orb lifecycle, and package/checksum generation. The packaged-source suite reported **1,434 tests passed**.

This run validates the Piper queue-barrier correction and fake-Piper regression. It also includes two test-only portability corrections: normalized speech output includes a trailing period, and Windows may signal an immediate rejected-socket close with `ConnectionAbortedError`/`ConnectionResetError` rather than POSIX EOF. The bounded-server implementation was not changed for that test failure.

### VOICE-008 — truthful microphone state presentation validated and closed by Run #2113

The supplied workspace now receives explicit capture lifecycle signals:

- `listen_once()` accepts an optional `on_stream_reconnecting` callback. It is invoked only when Core Audio reports a confirmed default-endpoint change and the capture loop is retrying. Callback exceptions are isolated from audio cleanup.
- `SpeechCaptureWorker` emits `listening_started` only from `listen_once()`'s first accepted audio-frame callback. It emits a separate `reconnecting` signal on endpoint recovery and publishes the shared lifecycle transition to INTERRUPTED before a new first frame returns it to LISTENING.
- The main Voice orb, microphone indicator and status label remain idle/Starting until the first frame; they transition to live only after that callback. Recovery returns them to reconnecting/idle; errors remain visible; a normal stop returns the label to Ready without overwriting an error or active response.
- Chat dictation follows the same Starting/Listening/Reconnecting/Stopped presentation.
- Wake-word control distinguishes STARTING, ON, RECONNECTING, STOPPING and OFF. ON is set only when the worker's listener status reports actual listening, not from thread creation or message substring alone.

Regression coverage added/extended:
- `tests/test_voice.py::test_push_to_talk_reopens_stream_after_default_endpoint_change` now verifies the recovery callback.
- New `tests/test_supplied_ui_voice_state.py` covers worker first-frame gating, reconnect-to-error lifecycle, reconnect notification, voice orb/mic state, explicit voice/chat stop state, chat dictation state, wake-word STARTING/ON/RECONNECTING/STOPPING/OFF transitions and a “not listening” message. Static source-contract tests were updated to assert the new first-frame and listener-status contract.
- Source/test commits: `b9dc6bf73db173f9604fe45d8c18878871aad16a`, `0fcc751bc8e393ac093e85024f30e61748ecf6b2`, `dcf94ed14e4309b491b8543f4a908d4a2e08cb6d`, `8075ac40a58e2414e81808bc3386f5a82a339ecf`, `9418ec2f388d3073bebcfa6273fb16357f65fbef`, `87b448a0486323806df98322dd713ac6c23529fe`, `72eb600f7040e8a64312c01b78ca8a53a7fd930e`, `4315d70ba2fec29ec0f645b1a67d99a8ca2340bf`, `f99529e44ee77e71adaf9ae6264b50856fc299ab`, `cc7db8d80d38c1ffaf90bfc026c0d876f447e992`, `818b7262b51782052c94f2fc44b3acfe4c29ec6e`, `f8d341c13770627755fc6af091f5e4156e19b0b7`.
- Exact source/test SHA: f8d341c13770627755fc6af091f5e4156e19b0b7. Run #2113 passed 13/13 jobs, all eight Python matrices at 1,442 tests each, plus Android, dependency audits/SBOM, Windows 3.14 core compatibility and clean-install/package smoke. Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50387586669.

### Acceptance boundary

VOICE-008 is source-implemented and CI-validated by Run #2113 (13/13). Physical HP Victus microphone endpoint switching, headset unplug/replug, sustained capture and shutdown/recovery acceptance remain untested. No live user audio was captured, no ASR/TTS model was downloaded, and no user configuration or database was changed.

## 17. TTS interruption, queue ordering and completion ownership (2026-12-19)

The next TTS audit found a concurrency defect beyond the idle-stop bug. A response submitted while Stop Speech was flushing the queue could be drained by that stop operation. In addition, the shared _on_finished callback could be replaced while an older Piper utterance was still synthesizing; its late callback could incorrectly mark the replacement utterance finished.

Corrections:
- SpeechController serializes producer enqueue and stop flush/barrier insertion with a queue lock. A response either enters before the stop and is cancelled, or enters after the barrier and remains eligible.
- Every queued utterance carries the completion callback that belongs to it. Piper and Windows workers call that callback for the matching utterance; Piper synthesis failure defers completion until Windows fallback completes.
- TTSSpeaker uses a monotonically increasing generation and a Qt signal for worker completion. A stale completion is ignored, and worker shutdown does not block waiting for a UI lock held by the caller.
- Windows TTS clears its speaking event when the engine becomes idle even if no callback was configured.

Regression coverage:
- test_speak_started_during_stop_is_ordered_after_the_stop_barrier
- test_replaced_utterance_keeps_its_own_completion_callback
- test_stale_completion_cannot_end_replacement_utterance
- test_piper_temporary_wav_is_removed_when_synthesis_raises

Run #2123 passed 13/13 jobs on exact SHA 9b27a73a8140b2547104b454253c80a09b4563d7. The eight Linux/Windows Python 3.11–3.14 matrices passed with 1,446 tests each; Windows clean-install/package smoke passed with 1,446 packaged-source tests and artifact upload. Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50391315985.

## 18. Stale audio residue and unsupported Qwen language fallback (2026-12-19)

### Crash-residue cleanup

Normal Piper and ASR WAV paths already remove their temporary files in finally, but process termination can bypass Python cleanup. Added vice/audio_temp.py::cleanup_stale_audio_files:
- Scans only the exact caller-supplied directory and a fixed VICE-owned filename prefix.
- Deletes only regular files older than 24 hours.
- Leaves fresh files, unrelated files, directories, symlinks and (on POSIX) files owned by another user untouched.
- Piper uses the vice-tts- prefix in the OS temp directory; ASR uses vice-asr- under %LOCALAPPDATA%/ViceAI/temp. Cleanup runs before the next Piper worker start or ASR audio write. A crash residue is removed on the next use after it ages beyond the 24-hour safety window; no broad temp-directory purge occurs.

### ASR language routing

Qwen3-ASR does not list Marathi (mr) in its supported language catalogue. Auto previously accepted any usable Qwen transcript even if Qwen identified a language outside that catalogue. Auto now routes that result to Faster-Whisper and supplies the detected language as a hint. Explicit Qwen selection returns an actionable unsupported-language error. The language-name normalizer maps Marathi to mr.

### Piper fallback ordering

Piper's failure fallback now reacquires the same queue lock used by Stop Speech and checks cancellation/shutdown flags before requeueing. This prevents a failed old utterance from being resurrected behind the stop barrier.

Regression tests added:
- tests/test_audio_temp.py — safe age/prefix/regular-file cleanup and unsafe path guard.
- test_audio_wav_writer_cleans_only_stale_vice_asr_temp_files
- test_piper_startup_cleans_only_stale_vice_tts_wavs
- test_auto_routes_qwen_output_in_unsupported_language_to_faster_whisper
- test_explicit_qwen_rejects_unsupported_detected_language

Run #2129 on SHA 89915d7f9888edc85b032e65f4264b506f7a8479 exposed one test-only mock assertion omission: the expected Faster-Whisper adapter call omitted its leading transcriber argument (None). The implementation routed the detected Marathi language correctly; the assertion is fixed. Latest source/test SHA: fe6a88205ed650358955ef4335b48532bb3732d9. Run #2130 is queued for exact-HEAD CI. VOICE-010 remains open until 13/13 pass. No real ASR/TTS model was downloaded or benchmarked; physical HP Victus endpoint, sustained-capture and shutdown acceptance remain separate hardware tests.


### Category 10 comprehensive validation and package inspection — 2026-12-20

Comprehensive Tier 2 Run #50549792809 (workflow Run #2148) passed 13/13 jobs on exact milestone HEAD 50d9b76537bf77561d9cf7bb256ef052419bbd9d: Linux and Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Windows 3.14 core compatibility, Android assembleDebug/unit tests, Linux and Windows dependency audits/SBOM, and Windows clean-install/package smoke. [Run #50549792809](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50549792809).

The full Windows 3.11, 3.12, 3.13, 3.14 core and 3.14 SQLCipher jobs each passed 1,588 tests; Linux Python 3.11–3.14 and the packaged clean-install smoke also passed. The Windows 3.14 core job exercised the actual IP Helper interface/address/route notification registration and cancellation smoke test. The package job additionally passed clean-install import/config, supplied VICE workspace import, Sherpa-ONNX/Pycaw runtime import, an isolated PySide6 Neural Orb lifecycle test, and 1,588 packaged-source tests.

The uploaded Phase 1 test artifact is artifact ID 17335200860, size 2,209,168 bytes, outer artifact ZIP SHA-256 c86d57309e3ce1a607c015ce31167c5a09a7fb4be5744f163abe695353515b0d. Its contained VICE_AI-Phase1-Test.zip is 2,244,521 bytes with verified SHA-256 ed95a16280848f02acc0422c67adffca3a01bbd406176bc1241b978a38ae60c9. The embedded release manifest records source commit 50d9b76537bf77561d9cf7bb256ef052419bbd9d, build ID github-50549792809.1, version 0.85.0.dev0, package type phase1-test-source-and-security-evidence, and 474 manifest entries. The package contains vice/windows_hello.py, vice/windows_network.py, tests/test_windows_hello.py, tests/test_windows_network.py and the updated canonical UI. This is a Phase 1 test package, not a final release candidate.

**Category 10 is not closed.** Windows Hello's native desktop interface activation and actual user-consent prompt have not been exercised on the HP Victus. A public report on Windows 26300.9711 describes E_NOINTERFACE in one environment, while another independent unpackaged test succeeded; VICE now reports interface_unavailable and blocks the sensitive action without fallback. Physical HP Victus Windows Hello verification, real network-transition/browser/companion continuity, REL-012 long-session responsiveness, physical Poco acceptance, the Windows active-database encryption decision/migration under an approved recovery plan, and independent security review remain release gates. Active Windows database encryption stays OFF by default; no live user database was migrated. Do not mark CI as physical acceptance.

## 2026-12-21 — Security audit continuation checkpoint

The Work Mode refinement Tier 2 workflow #2172 (ID `50686778569`) completed **13/13 jobs successfully** on marker SHA `f770020d2536bdba894ca36fdd9384266c099eda`. It includes the Windows SQLCipher/DPAPI/ACL matrix, dependency audit/SBOM, Android build and Windows clean-install/package smoke. [Run #2172](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50686778569). The branch HEAD at the first Tier 2 reconciliation checkpoint was `8d725f0440ec68aa174b1b8fb32f7f86c760018a`; subsequent audit reconciliation commits are documentation-only descendants of the validated checkpoint.

This is CI evidence, not security certification or physical-device acceptance. The source-level P0 findings in this audit remain open: active database encryption is OFF by default and must not be enabled by changing a flag alone; the legacy plaintext backup path remains a concern; filesystem ACL coverage for database/config/log/export/temp locations requires verification; and crash residue/retention and logger callsites need full review. Do not migrate or inspect the user's live database, read private backups/logs, or upload personal data. Continue with read-only source review and regression tests first; any behavior-changing remediation must have a backup/recovery design and explicit approval before it can affect live user data.

## 2026-12-21 — Reconciliation against current refinement source

The original findings above are retained as the 2026-12-18 baseline. A read-only comparison against the current refinement branch found that several items have since been corrected; they must not be reported as current unresolved defects:

| Baseline finding | Current source evidence | Current disposition |
|---|---|---|
| P0 legacy plaintext backup can be created without an explicit choice | `vice/backup.py::create_backup(..., allow_plaintext=False)` refuses by default, requires the literal `allow_plaintext=True`, and refuses entirely when database encryption is enabled. | **Mitigated; residual risk remains.** Explicit legacy opt-in still creates a sensitive plaintext ZIP. Encrypted backup remains the preferred path. |
| P1 restore may leave a plaintext SQLCipher restore stage after a crash | `vice/encrypted_backup.py::_write_encrypted_restore_stage()` deserializes the backup into memory and builds the durable stage through SQLCipher; its docstring explicitly states decrypted bytes are never written to a plaintext stage when the live DB is encrypted. Plaintext-mode restore validates and restores from an in-memory SQLite image. | **Source-level correction present.** Crash-injection/physical storage verification remains useful; do not claim secure deletion of old residue. |
| P1 chat deletion omits `conversation_action_state` | `database._DATA_TABLES["chat"]` and `data_inventory()` include the table; `tests/test_data_privacy.py::test_chat_privacy_deletion_includes_saved_conversation_summaries` verifies inventory and deletion. | **Resolved in current source and regression-covered.** |
| P1 managed inventory omits important VICE temporary/export paths | Current inventory includes recovery, phone transfer/share folders, database sidecars and VICE-prefixed temporary ASR/TTS WAVs. | **Partially resolved.** Arbitrary user-selected exports remain outside managed storage by design; the UI must explain that boundary. |
| P2 memory/reminder export can overwrite an existing file | `export_user_data()` uses `safe_file_write.write_new_file()` with exclusive-create semantics; `tests/test_user_data_transfer.py::test_export_refuses_to_overwrite_existing_file` verifies existing content is preserved. | **Resolved in current source and regression-covered.** |

### Findings that remain open

1. **P0 — Active database encryption remains OFF by default.** `config.example.json` sets `database_encryption_enabled: false`; missing configuration also defaults false. The existing encryption setting API verifies the on-disk header and key/integrity before persisting a flag, but it does not migrate a database. This is not safe to fix by flipping a config value. A separate new-install/default decision and a fully tested, user-approved migration/recovery workflow are still required.
2. **P1 — ACL coverage is incomplete.** The key and pairing TLS paths use the Windows ACL helper, but the DB/config/log/export/temp directories are not all hardened by the same source-level mechanism. Actual target-PC ACLs have not been inspected.
3. **P1 — Runtime logging audit is incomplete.** `runtime_logging.py` redacts common credential patterns, bearer values, URL credentials/query strings and local paths; exception detail is suppressed and rotation is bounded to 1 MB × three backups. Tests cover these behaviors. A complete callsite review and Windows ACL/age-retention review have not yet been completed.
4. **P2 — Runtime data remains split between the application root and LocalAppData.** Config, backups, recovery and logs still live under `ROOT`; the actual installation path and any cloud-sync exposure are unknown. Do not relocate these paths without a compatibility-preserving migration.
5. **P2 — User-selected exports are plaintext and outside managed-storage inventory.** This is an explicit export boundary, not an accidental scan omission. UI copy should make the destination and sensitivity clear.

**Evidence boundary:** This reconciliation is source/test-definition inspection through GitHub. The referenced tests were not executed locally in this session. The successful comprehensive Run #2172 validates the broad regression/package matrix on its marker SHA, but does not prove actual user-PC ACLs, active database encryption, private backup contents, cloud-sync behavior or independent security posture. No user database, config, backup, logs or audio was opened or modified.

### Additional P0 implementation dependency — encrypted first-run is not wired into the installer

A further read-only check of the installer and Python packaging metadata found:

- `sqlcipher3==0.6.5` is declared only in `security-requirements.txt` and the optional `security` extra in `pyproject.toml`; it is not in `requirements-core.txt` / `requirements.txt`.
- `install_and_run.bat` installs the normal desktop environment and copies `config.example.json` to `config.json`; it does not install the SQLCipher security extra.
- `install_security_extras.bat` is a separate manual action and explicitly says encryption is not enabled automatically.
- The example config sets database encryption false. In encrypted mode, `database.connect_database()` calls `load_existing_master_key()`, which intentionally refuses to create a replacement key. A new encrypted install therefore needs a deliberate bootstrap step that creates and protects the key before the first database initialization; simply changing the example flag would fail closed.

**Decision/design required before default-on:** define a supported Windows SQLCipher install path for Python 3.11–3.14 and the target architecture; validate dependency installation and import at install time; bootstrap a DPAPI key exactly once for a genuinely empty new profile; distinguish fresh profiles from existing plaintext databases; and make existing-profile migration a separate explicit, backup-backed workflow. The installer must never mistake an existing plaintext database for a fresh install or generate a replacement key for an encrypted database. Add crash/retry, missing-key, key-loss, rollback and clean-install tests. No installer, dependency or encryption-default change was made in this audit.
