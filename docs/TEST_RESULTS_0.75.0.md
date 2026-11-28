# VICE AI 0.75.0-dev — test results

Date: 2026-11-27

## Changes in this development pass
- Added a GitHub Actions validation workflow with Linux Python regression jobs, Windows SQLCipher/DPAPI/ACL jobs, dependency lock/audit/SBOM generation, and an Android Gradle debug build.
- Added real SQLCipher integration tests for cipher availability, plaintext-to-encrypted migration, encrypted readback, wrong-key rejection and rejection by standard SQLite.
- Added Windows-only DPAPI protect/unprotect and disposable-file ACL smoke tests.
- Added `requirements-core.txt` for cross-platform Python regression jobs that do not need the Windows SQLCipher wheel.

## Local test results
Command: `python -m unittest discover -s tests -v`

Result: **250 passed, 0 failed, 6 skipped**.

The six skips are expected in this Linux environment: four tests require the real `sqlcipher3` driver, and two require Windows DPAPI/ACL APIs. Those tests are specifically assigned to the Windows CI job.

Command: `python -m compileall -q main.py setup_model.py vice tests`

Result: passed.

## Not yet executed
- GitHub Actions has not run because this source directory is not connected to a GitHub repository in this session.
- Real SQLCipher tests have not run locally because the driver is unavailable.
- Windows DPAPI and ACL tests have not run locally because this is not Windows.
- Android Gradle build has not run locally because Gradle/Android SDK are unavailable.
- Dependency lock, vulnerability audit and SBOM have not been generated locally because package-index DNS is unavailable.

## Release decision
**Development only. Not test-ready and not for installation.** The workflow and tests are prepared, but their remote results must be reviewed before Phase 1 can pass its release gate.
