# VICE AI security audit snapshot — 0.58.0-dev

Date: 2026-11-27. Static source-level review only; not a penetration test or certification.

## Added in this milestone
- Windows current-user DPAPI master-key protect/unprotect backend.
- Cryptographically random 256-bit key generation.
- Protected blob stored outside the source tree under the current user's LOCALAPPDATA.
- Exclusive-create semantics, flush/fsync and fail-closed handling for malformed key data.
- No plaintext fallback on non-Windows systems.
- Five isolated key-store tests and a 96-test full Python regression pass.

## Important limitations
- Actual Windows DPAPI API execution has not been validated on a Windows host.
- The key store is not yet connected to SQLite or backup encryption.
- No recovery/export or rotation workflow exists yet. Losing the Windows user profile may make a DPAPI-protected key unrecoverable.
- Windows ACLs on the key file/directory are not explicitly hardened or verified.
- SQLite database and ZIP backups remain plaintext.
- Browser DNS rebinding/TOCTOU protection, complete data deletion, dependency SBOM/scanning and independent security review remain open.
- Windows and Android physical integration testing remains pending.

## Release decision
**Development only. No claim of encrypted-at-rest data or production readiness.**
