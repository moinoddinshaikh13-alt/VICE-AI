# VICE AI security audit snapshot — 0.66.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Direct HTTP/HTTPS connections use validated numeric IP addresses to mitigate DNS rebinding/TOCTOU.
- Every DNS answer must be globally routable; mixed public/private results are rejected.
- Redirects are bounded, re-resolved and repinned; HTTPS downgrade is blocked.
- Environment proxies are bypassed; TLS hostname SNI and certificate validation are retained.
- Downloads are explicitly confirmed, restricted to configured roots, capped at 100 MB, written exclusively and hashed.
- Fourteen safe-transport/download tests pass.

## Open risks and limitations
- No independent SSRF/DNS-rebinding penetration test or live Windows networking test.
- Live SQLite remains plaintext; SQLCipher migration and key lifecycle are incomplete.
- Encrypted backup restore temporarily stages plaintext DB bytes on disk.
- DPAPI calls and key ACLs are not verified on Windows.
- Full data deletion across external stores, SBOM/scanning and independent security review remain open.
- Windows wireless/monitor operations and local vision inference are not validated on target hardware.
- No physical Windows/Android integration has been run.

**Release decision: development only; not production-ready.**
