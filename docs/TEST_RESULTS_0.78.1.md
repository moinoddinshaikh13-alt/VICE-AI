# VICE AI 0.78.1-dev — CI test results

Date: 2026-11-28

## Authoritative CI run

- Workflow: VICE validation
- Result: **completed successfully**
- Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46145862223
- Commit: `e6691c7e8a78878ea74b9298a5327e1cfbd652a8`

## Python regression matrix

Each listed job ran **274 tests with zero failures**.

| Platform | Python | Result |
|---|---:|---|
| Linux | 3.11 | Passed |
| Linux | 3.12 | Passed |
| Linux | 3.13 | Passed |
| Linux | 3.14 | Passed |
| Windows core compatibility | 3.14 | Passed |
| Windows + SQLCipher/DPAPI/ACL | 3.11 | Passed |
| Windows + SQLCipher/DPAPI/ACL | 3.12 | Passed |
| Windows + SQLCipher/DPAPI/ACL | 3.13 | Passed |
| Windows + SQLCipher/DPAPI/ACL | 3.14 | Passed |

The Windows SQLCipher tests use the real pinned driver and disposable databases. Coverage includes plaintext-to-encrypted migration, wrong-key rejection, encrypted backup/restore, key rotation/recovery, DPAPI and ACL checks. The encrypted-backup tests verify pairing credentials and request nonces are excluded from backup data while the required table schemas remain available for restore.

## Android

- Gradle debug APK build: passed.
- Android JVM unit tests: passed.
- Physical Android device/emulator integration: not performed.

## Dependency and supply-chain evidence

- Universal `uv.lock` and platform-resolved dependency sets generated.
- Linux pip-audit: 61 dependency records, **0 known vulnerability findings**.
- Windows pip-audit: 64 dependency records, **0 known vulnerability findings**.
- Linux and Windows CycloneDX JSON SBOMs generated and included in the package.

A clean pip-audit result does not replace a source-code security review or penetration test.

## Installer and package

- Windows clean install-only smoke: passed using Python 3.12.
- First-run config creation: passed without overwriting an existing config.
- Source + Android APK package generated and verified.
- Package contains 229 files, including the Android debug APK and release evidence.
- ZIP integrity: passed.
- Embedded SHA-256 sidecar: verified.
- Runtime `config.json`, database files, master keys, logs and browser profile data: excluded.

## Not tested

- Installation on the user's actual Windows PC.
- Physical Android pairing/transfer/notification integration.
- Windows hardware-specific behavior (microphone, wake word, Bluetooth adapters, monitors, display controls).
- Upgrade/uninstall acceptance on the target machine.
- Independent security review.

**Decision:** Phase 1 CI test package is ready for a supervised Stage 7 test session. It is not a stable production release.
