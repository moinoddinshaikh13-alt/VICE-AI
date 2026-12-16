# VICE AI security audit snapshot — 0.74.0-dev

Static source-level review only; not a penetration test, independent audit or certification.

## Added
- Bounded read-only review of persistent action-audit records via `/audit [1-200]`.
- Added companion integration coverage for expired action approvals and explicit action rejection; neither path executes the app launch.
- Ollama model setup validates model identifiers, uses subprocess argument arrays and requires explicit consent before pulling model weights.
- Query limit is validated in the database layer; newest events are returned first.
- UI display caps event detail length and normalizes line breaks.
- Full Python regression suite: 250 passed; compileall passed.

## Remaining material risks / release blockers
- SQLCipher driver/API, live migration, encrypted backup/restore and Windows wheel behavior are not validated with the real driver. Encryption remains OFF by default.
- Master-key rotation and crash-safe recovery are not implemented.
- No full transitive lockfile, pip-audit result or CycloneDX SBOM was generated because PyPI DNS resolution failed.
- DPAPI and ACL hardening are not validated on a real Windows host.
- Windows 10/11 acceptance and Android Gradle/emulator/physical-device testing remain pending.
- No independent security review, fuzzing or penetration test has been performed.
- Audit entries are ordinary local database records, not tamper-evident evidence; details may include local paths.

**Release decision: development only; not ready for installation on the user's devices.**
