# VICE AI security audit snapshot — 0.68.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Optional SQLCipher 4 backend helper with 256-bit key handling and cipher-version check.
- Guarded migration requires an existing encrypted VICE backup and validates source/staging integrity and table row counts.
- Staging file is created beside source for atomic replacement; no plaintext rollback copy is created by the migration helper.
- Seven mocked backend tests pass.

## Critical open issues
- The live VICE database still uses standard `sqlite3`; no data-at-rest encryption is active.
- SQLCipher driver could not be installed in this environment; real API and Windows wheel behavior are unverified.
- Migration utility is not wired into the UI and should not be run until real-driver/Windows testing is complete.
- Key recovery/rotation and encrypted backup compatibility with an encrypted live DB are incomplete.
- DPAPI and key ACLs are not verified on Windows.
- Browser/HTTP transport has unit tests but no independent SSRF/DNS-rebinding review.
- Windows radio, monitor, toast and app-monitor behavior has not been tested on target hardware.
- No physical Windows/Android integration or penetration test has been run.

**Release decision: development only; not production-ready.**
