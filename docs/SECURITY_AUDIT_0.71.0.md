# VICE AI security audit snapshot — 0.71.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Metadata-only inventory of known VICE-managed storage locations.
- Bounded directory scan, no symlink traversal and no file-content reads.
- Confirmed category-scoped deletion limited to VICE backup patterns, VICE runtime logs, isolated browser profile/settings and app watchlist.
- Database deletion remains separate and category-scoped.
- DPAPI master key and pairing TLS identity are not deletable through generic privacy controls.
- Eight storage tests pass; full Python suite 230 passed.

## Open risks and limitations
- User-selected exports/downloads and Android-local data are not inventoried.
- Generic deletion does not provide key rotation or companion reset.
- Browser worker/log lock behavior requires Windows host testing.
- SQLCipher backend is integrated in code but real driver/API/migration are not validated; encryption remains OFF by default.
- No independent security review, SBOM/vulnerability scan or penetration test.

**Release decision: development only; not production-ready.**
