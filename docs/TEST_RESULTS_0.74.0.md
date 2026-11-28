# VICE AI 0.74.0-dev — test results

Date: 2026-11-27

## Added audit review tests
Command: `python -m unittest tests.test_audit_events -v`
Result: **3 passed, 0 failed**.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`
Result after companion approval-expiry/rejection coverage: **250 passed, 0 failed**.

## Static validation
Command: `python -m compileall -q setup_model.py main.py vice tests`
Result: passed.

## Changes in this snapshot
- Added `vice.database.list_audit_events(limit=50)`, strictly bounded to 1–200 rows and newest-first.
- Added `/audit [1-200]` to the desktop command handler and help. Details are capped at 500 characters and line breaks are normalized.
- Added HTTPS companion integration tests proving expired phone approvals and explicit rejections never execute the requested app launch.
- Added six Ollama model setup tests covering name validation, no silent pull, explicit opt-in, skip, offline and timeout cases.
- Added Windows installer Python 3.10–3.14 preflight and existing virtual-environment version check.
- Audit output may contain local paths and is not tamper-proof.

## Environment note
`python -m pip check` reported one environment-level conflict: globally installed `moviepy 2.2.1` expects Pillow below 12 while this container has Pillow 12.3.0. MoviePy is not a VICE dependency; the VICE Windows installer uses an isolated `.venv`. The exact VICE install set still needs a fresh Windows environment build and audit.

## Not validated in this environment
- SQLCipher real driver, Windows database migration, encrypted backup/restore, and key rotation.
- Full transitive dependency lock, pip-audit result and CycloneDX SBOM; package-index DNS remains unavailable.
- Windows 10/11 GUI, hardware, DPAPI and ACL acceptance.
- Android Gradle build, emulator and physical-device tests.
- Independent security review or penetration test.

**Release status: development only. Database encryption remains OFF by default. Do not run `/encryptdb` on a real user database.**
