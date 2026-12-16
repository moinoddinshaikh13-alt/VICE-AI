# VICE AI security audit snapshot — 0.72.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Core and Windows system dependencies now use exact direct pins.
- Optional SQLCipher, Winotify and audit tooling are pinned separately.
- Added lock generation and pip-audit/CycloneDX SBOM scripts.
- Four dependency pin/workflow tests pass.

## Open risks and limitations
- No full transitive `uv.lock` was generated; PyPI DNS failed.
- pip-audit was not run; no clean vulnerability result is claimed.
- No CycloneDX SBOM was generated.
- Updated packages were not installed in this environment, so regression suite used preinstalled versions.
- SQLCipher real driver/API and Windows migration remain unverified.
- Live database encryption remains OFF by default.
- No independent security review or penetration test has been performed.

**Release decision: development only; not production-ready.**
