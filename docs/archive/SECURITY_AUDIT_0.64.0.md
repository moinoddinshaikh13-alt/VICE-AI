# VICE AI security audit snapshot — 0.64.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Document preview reuses existing configured-root and read approval policy.
- Batch copy is bounded, non-recursive, no-overwrite, symlink-aware and preflighted before confirmation.
- Each copy reuses PolicyBroker approval and SHA-256 verification.
- Pending proposals are rejected on cancellation/failure.
- Partial completion is reported explicitly.
- Twelve new tests pass.

## Open risks and limitations
- Batch copy can partially complete before an error; completed copies remain and are reported.
- No general file-manager UI, archive extraction or batch move is provided.
- Live SQLite remains plaintext; SQLCipher migration is not complete.
- Encrypted backup restore temporarily stages plaintext DB bytes on disk.
- Windows wireless/monitor operations and local vision model are not validated on target hardware.
- DPAPI calls and key ACLs are not verified.
- Browser DNS rebinding/TOCTOU, full data deletion, SBOM/scanning and independent review remain open.
- No physical Windows/Android integration or penetration test has been run.

**Release decision: development only; not production-ready.**
