# VICE AI security audit snapshot — 0.65.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Archive operations are restricted to configured search roots.
- ZIP extraction validates entry paths and rejects traversal, absolute/drive paths, symlinks, duplicate/case-colliding entries and excessive expansion.
- Limits bound entries, per-file size, total uncompressed size and compression ratio.
- Extraction targets a new folder and stages data before publication.
- Explicit confirmation is required for create/extract.
- Twelve archive tests pass.

## Open risks and limitations
- Only ZIP is supported; no RAR/7z.
- Windows filesystem behavior and real archive use have not been validated.
- Live SQLite remains plaintext; SQLCipher migration is not complete.
- Encrypted backup restore temporarily stages plaintext DB bytes on disk.
- DPAPI calls and key ACLs are not verified.
- Browser DNS rebinding/TOCTOU, complete data deletion, SBOM/scanning and independent review remain open.
- No physical Windows/Android integration or penetration test has been run.

**Release decision: development only; not production-ready.**
