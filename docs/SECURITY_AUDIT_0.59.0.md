# VICE AI security audit snapshot — 0.59.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Windows current-user DPAPI protected master-key storage primitive.
- Scrypt (N=32768, r=8, p=1) passphrase derivation for opt-in recovery files.
- AES-256-GCM authenticated encryption for the recovery envelope.
- Exclusive file creation, size/format validation and fail-closed authentication.
- No plaintext master-key fallback on non-Windows production platforms.

## Open risks
- Actual Windows DPAPI execution has not been tested on Windows.
- No user-facing recovery UI or key rotation workflow.
- Key is not integrated into SQLite or backup encryption; database and backups remain plaintext.
- Windows key directory/file ACLs are not explicitly hardened or verified.
- Browser DNS rebinding/TOCTOU, full data deletion across external stores, dependency SBOM/scanning and independent review remain open.
- No physical Windows/Android integration tests or penetration test have been run.

**Release decision: development only; not production-ready.**
