# VICE AI security audit snapshot — 0.73.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Image preview/vision reads are restricted to configured search roots and reject symlinks.
- Batch move uses per-file PolicyBroker approvals, bounded file count/size, explicit confirmation and no-overwrite semantics.
- Partial completion is reported; no automatic rollback can destroy or overwrite data.
- Full Python suite: 239 passed.

## Open risks and limitations
- Phase 2 features are implemented but not tested on the target Windows machine.
- SQLCipher real driver/API/migration and encrypted backup/restore have only mocked integration tests; encryption is OFF by default.
- No full transitive lockfile, pip-audit report or CycloneDX SBOM was generated.
- No independent security review or penetration test.
- Windows ACL, Wi-Fi/Bluetooth, monitor layout, toast, process monitoring and local vision model behavior remain unverified on Windows.

**Release decision: development only; not production-ready.**
