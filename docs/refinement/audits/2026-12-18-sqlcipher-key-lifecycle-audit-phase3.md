# VICE AI — SQLCipher Key Lifecycle, Rotation & Recovery Audit (Phase 3)

**Audit date:** 2026-12-18  
**Status:** IN PROGRESS — source/test inspection only; not a security certification.  
**Implementation:** No source, tests, settings, key files, databases or dependencies changed.  
**Branch:** `feature/vice-complete-refinement`

## 1. Scope inspected

- `vice/sqlcipher_backend.py`
- `vice/key_store.py`
- `vice/key_rotation.py`
- `vice/key_recovery.py`
- `vice/encrypted_backup.py` (backup and restore interactions)
- `tests/test_sqlcipher_backend.py`
- `tests/test_sqlcipher_integration.py`
- `tests/test_key_rotation.py`
- `tests/test_key_recovery.py`

Tests were read but not executed. No target Windows machine, real DPAPI profile, live database, user recovery file or user backup was accessed.

## 2. Key lifecycle as implemented in source

### Initial key creation and encrypted database access
- Windows creates a random 32-byte master key.
- The key is protected with Windows DPAPI using user-scoped protection; the raw key is not intentionally written to disk.
- Protected key path is `%LOCALAPPDATA%\\ViceAI\\security\\master-key.dpapi`.
- Key directory and key file are passed to the Windows ACL helper.
- SQLCipher connection applies a 256-bit key, sets cipher compatibility 4, checks SQLCipher availability and forces schema access so a wrong key fails closed.
- When an encrypted DB is expected but the protected key is missing, VICE refuses to create a replacement key automatically.

### Plaintext-to-SQLCipher migration
- Migration requires a pre-existing `.vicebackup` recovery archive with the VICE encrypted-backup magic header.
- It rejects symlink DB/backup paths and bounds database size.
- It validates plaintext SQLite integrity and table row counts, checkpoints WAL, switches journal mode to DELETE, exports to an encrypted same-directory stage file, verifies encrypted integrity and table counts, then atomically replaces the live DB.
- It does not create a plaintext rollback copy. The encrypted backup is the recovery route after replacement.
- Stage and WAL/SHM sidecars are cleaned in a finally block on normal process exit.

### Key rotation
- Rotation does not rekey the live DB in place. It copies the encrypted DB to a same-directory stage, rekeys the stage, verifies the new key opens and the old key no longer opens, and compares table row counts.
- It creates a separately passphrase-protected recovery file for the new key.
- It writes a journal containing old and new DPAPI-protected keys before replacing the live database.
- On next encrypted DB open, recovery tests which key opens the DB and finalizes the protected key file. If neither or both keys uniquely validate, it fails closed and preserves evidence.
- The rotation journal and protected key temp files receive ACL hardening. The encrypted DB stage is created with `shutil.copy2`; the inspected path does not explicitly apply `secure_current_user_acl()` to that stage file.

### Recovery envelope
- Recovery files use Scrypt + AES-256-GCM, require a passphrase of at least 12 characters, use bounded parameters and refuse overwriting an existing file.
- The passphrase is not saved by the module.
- Import authenticates the payload before returning a 32-byte key.

## 3. Findings

### Positive controls
- No plaintext fallback is present in the Windows master-key store.
- A missing encrypted DB key does not silently generate a replacement.
- SQLCipher helper validates the cipher driver and encrypted schema access.
- Migration requires a recognized encrypted backup and validates source/staged data.
- Migration and rotation use staged replacement rather than in-place live rekey.
- Rotation journal contains DPAPI-protected keys, not raw keys.
- Rotation recovery handles simulated interruption before and after database swap.
- Recovery file and encrypted backup use separate passphrases during rotation.
- Recovery files are authenticated and no-overwrite.
- Tests cover wrong keys, integrity, row-count preservation, backup/restore with real SQLCipher when available, rotation recovery paths and recovery-envelope tampering.

### P1/P2 — Encrypted DB staging ACL is not explicitly hardened
Evidence:
- `key_rotation.py` copies the encrypted DB to `<db>.key-rotation-stage.tmp` with `shutil.copy2()`.
- Unlike key/journal writes, the stage path does not explicitly call `secure_current_user_acl()`.
- The database parent directory is not explicitly ACL-hardened by the inspected DB connection path.

Impact:
- The stage is encrypted, so this is lower sensitivity than a plaintext stage, but file metadata and access control should still be protected consistently. Actual inherited ACL behavior is not verified.

Recommendation:
- Apply/verify restrictive ACLs for the database directory and stage/sidecar files, or document and test a trusted inherited ACL model.
- Add tests that assert ACL hardening is attempted on key-rotation stage and DB directories where Windows is supported.
- Verify real ACLs on the HP Victus; mocked ACL tests alone are insufficient.

### P2 — A recovery file can remain after a rotation that never commits
Evidence:
- Rotation creates the new-key recovery file before writing the journal and swapping the DB.
- If a later step fails or the process stops before DB replacement, the recovery file can remain even though the live DB still uses the old key.
- Recovery files are deliberately no-overwrite, so an orphan can block a later attempt using the same destination.

Impact:
- User may retain a validly encrypted recovery file containing a key that is not active for the current database, with no clear indication that the rotation did not complete.

Recommendation:
- Make rotation status explicit and bind the recovery envelope to a rotation identifier/database identity and intended state, or stage the recovery file and publish it only after successful DB/key installation.
- On failure before commit, safely remove the just-created recovery file when possible; on crash, detect/report orphaned recovery artifacts without deleting user data automatically.
- Add crash-injection tests before journal, after journal, after DB swap and after key-file replacement.

### P2 — Recovery and migration crash cleanup is only partially exercised
Evidence:
- Rotation tests simulate interruption before/after database swap and verify recovery.
- The migration and restore tests exercise successful and error paths, but the inspected test coverage does not establish all power-loss points, filesystem/ACL behavior or Windows file-lock behavior on the target machine.
- Normal finally cleanup does not run after process termination or power loss.

Recommendation:
- Add fault-injection tests at each durable-write/replace boundary and test restart recovery.
- Test locked database, stale stage, partial journal, WAL/SHM remnants, missing key, corrupt recovery file and interrupted ACL application.
- Keep encrypted backup and key recovery artifacts separate from the machine being protected.

## 4. Approval and implementation boundary

No code changes are recommended in this audit report itself. The source supports a robust foundation, but actual DB encryption remains off by default and real target-device ACL/DPAPI behavior is unverified. Do not rotate, migrate, generate or replace any live key/database without explicit user approval and a verified recovery plan.

## 5. Next audit work

1. Complete logger callsite/content audit and review temp-file producers across browser, document, transfer and worker code.
2. Review Windows ACL tests and identify which actual runtime directories/files are protected versus merely mocked.
3. Inspect key rotation UI/command flow and ensure users understand active key state, backup passphrases and recovery file lifecycle.
4. Complete all data deletion/inventory semantics and confirm no sensitive table is omitted.
5. Prepare target Windows acceptance plan for DPAPI, SQLCipher, ACL, backup, restore and rotation.


## 6. Follow-up remediation — staged database ACL (2026-12-19)

The key-rotation path now applies `secure_current_user_acl(stage, is_directory=False)` immediately after copying the encrypted live database and before SQLCipher opens/rekeys the stage. On Windows, ACL failure aborts before recovery export, journal creation or live-database replacement; the existing pre-journal cleanup removes the stage. A focused regression assertion verifies that the staging database receives the file ACL.

This is a source-level correction only: no live database/key rotation was run. The separate orphan-recovery-file cleanup path and effective/inherited ACL verification on the HP Victus remain open. Exact-HEAD CI for this follow-up is pending.


## 7. Follow-up remediation — orphan recovery-envelope cleanup

The rotation journal now uses a backward-compatible v2 format that records the absolute path and SHA-256 identity of the exact recovery envelope created by the rotation. A v1 journal remains readable. If recovery proves the live database still uses the old key, VICE removes the new-key recovery envelope only when it is still a regular, non-symlink file with the exact recorded digest; a changed/replaced file is preserved. If recovery proves the new key is active, the recovery envelope is retained.

Normal exceptions before the journal is committed also clean the newly-created recovery envelope using the same identity check. The stage ACL correction remains in place. Tests cover old-key orphan cleanup and preservation of a file changed after journaling. A hard process/power loss in the tiny interval after exporting the recovery envelope but before its identity is journaled can still leave an orphan; the recovery report must continue to preserve unknown artifacts rather than guess or delete user files. Exact-HEAD CI and real Windows/DPAPI acceptance remain pending.


## 8. Additional rotation recovery compatibility tests

Added regression coverage that a successful new-key recovery retains the matching recovery envelope and that existing v1 journals remain recoverable after the journal format moved to v2. The v2 orphan cleanup tests also verify that a file modified after journaling is not deleted. Exact-HEAD CI pending.
