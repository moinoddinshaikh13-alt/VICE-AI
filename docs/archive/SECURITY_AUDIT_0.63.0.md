# VICE AI security audit snapshot — 0.63.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Image input is sent through the existing Ollama client, which restricts endpoint URLs to loopback and disables environment proxy trust.
- Explicit confirmation is required before selected image transmission.
- Image source and processed payload are bounded; EXIF orientation is normalized; image is re-encoded.
- Vision model name is explicitly configured; empty by default.
- No cloud fallback or automatic action execution from vision output.
- Seven local-vision unit tests pass.

## Open risks and limitations
- Actual model inference has not been tested with a real installed vision model.
- User-selected image content may contain private information; confirmation is shown.
- Live SQLite remains plaintext; SQLCipher migration is not complete.
- Windows wireless and monitor actions are mocked only.
- Encrypted backup restore temporarily stages plaintext DB bytes on disk.
- DPAPI calls and key ACLs are not verified.
- Browser DNS rebinding/TOCTOU, complete data deletion, SBOM/scanning and independent review remain open.
- No physical Windows/Android integration or penetration test has been run.

**Release decision: development only; not production-ready.**
