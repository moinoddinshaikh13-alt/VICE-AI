# VICE AI security audit snapshot — 0.62.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Win32 monitor work-area enumeration; no shell command is used.
- Window layout accepts only fixed presets.
- Exact window title must match exactly one visible window.
- Explicit UI confirmation before moving/resizing.
- Eight mocked tests pass.

## Open risks and limitations
- Win32 API and actual window management have not been tested on Windows.
- Monitor DPI scaling, mixed resolutions, remote desktop and app-specific minimum dimensions may affect placement.
- Live SQLite remains plaintext; SQLCipher migration is not complete.
- Encrypted backup restore temporarily stages plaintext DB bytes on disk.
- DPAPI calls and key ACLs are not verified.
- Browser DNS rebinding/TOCTOU, complete data deletion, SBOM/scanning and independent review remain open.
- No physical Windows/Android integration or penetration test has been run.

**Release decision: development only; not production-ready.**
