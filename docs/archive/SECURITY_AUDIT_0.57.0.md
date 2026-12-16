# VICE AI security audit snapshot — 0.57.0-dev

Date: 2026-11-27. Static source-level review only; not a penetration test or certification.

## Added
- Persistent per-device request nonce uniqueness across companion restarts.
- Content-free local SQLite inventory via `/data`.
- Confirmed, category-scoped deletion via `/delete-data`.
- Chat deletion clears the visible transcript; paired-device deletion also removes associated replay nonces.

## Still open
- SQLite and ZIP backups are plaintext and not encrypted at rest.
- No protected database key lifecycle, recovery or rotation UX.
- Windows TLS private-key ACL hardening is not implemented or verified.
- Browser DNS rebinding/TOCTOU protection remains incomplete.
- Data inventory/deletion does not yet cover backups, logs, browser profiles, exported files or Android-local notification data.
- Dependency lockfile, SBOM and automated vulnerability scanning are incomplete.
- No independent security review, penetration testing or fuzzing.
- Windows and Android device-specific integration validation remains pending.

## Validation
- Focused data privacy tests: 5 passed.
- Full Python regression suite: 91 passed.
- Python compile check: passed.
- Android Gradle build and physical-device tests: not run.

**Release decision: development only. Not production-ready.**
