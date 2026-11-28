# VICE AI 0.78.0-dev — test results

Date: 2026-11-27

## Python regression suite
Command: `python -m unittest discover -s tests -v`

Result: **263 passed, 0 failed, 9 skipped**.

Expected skips in this Linux environment:
- Seven SQLCipher real-driver integration tests (the `sqlcipher3` driver is not installed), including the new actual database key-rotation test.
- Two Windows-only DPAPI/ACL smoke tests.

## Python compilation
Command: `python -m compileall -q main.py setup_model.py vice tests`

Result: passed.

## Kotlin protocol helper
The pure JVM `ViceRequestSigning.kt` helper was compiled with `kotlinc` and executed against the fixed Python companion HMAC vector.

Result: passed.

This does not compile the complete Android application or replace Gradle unit tests.

## Release package smoke
A development source archive was built and verified with `package_release.py`; the archive's own manifest and adjacent SHA-256 file are authoritative for its exact contents.
- `config.json` excluded; `config.example.json` included
- No APK included because Gradle has not run

This is a development source archive, not the Phase 1 test package.

## Not executed
- GitHub Actions workflow (repository is not connected).
- Windows CI / SQLCipher migration and key rotation / DPAPI / ACL.
- Android Gradle build, APK packaging or emulator tests.
- Full dependency lock, pip-audit and SBOM.
- Physical Windows hardware acceptance and clean Windows install smoke.

## Release decision
**Development only. Not test-ready and not for installation.**


## Packaging pipeline
- `package_release.py` successfully built and verified a development source archive before this 0.78.0-dev packaging-job addition.
- The gated CI Windows package + installer smoke job has not executed; no Android APK is available in this environment.


## 0.78.0-dev additions
- Added strict authenticated VICE backup ZIP validation before key rotation.
- Added a negative test for an authenticated but structurally invalid backup.
- Added three package-generator tests; the full suite now runs 272 tests total: 263 passed, 9 skipped, 0 failed.
- The package generator can now embed the universal lockfile, platform-resolved requirements, pip-audit reports and CycloneDX SBOMs. This evidence-bearing path is unit-tested with fixture artifacts; actual CI artifacts are still unavailable.
