# VICE Phase 1 — test-ready release gate

Current development baseline: **0.78.0-dev**. This document defines when the first Windows + Android test package can be called ready. A Python unit-test pass alone is not enough.

## Implemented in source
- Windows read-only system intelligence, process/network/storage/battery reports.
- Approved volume and brightness controls; window management and multi-monitor tiling.
- Wi-Fi saved-profile controls and Bluetooth device enable/disable with confirmation.
- Screenshot/OCR foundations, local vision model integration and image previews.
- File inventory, duplicate detection, bounded batch copy/move, safe ZIP workflows and DNS-pinned downloads.
- Secure local companion service: TLS 1.2+, certificate pinning in Android, one-time pairing, HMAC authentication, persistent nonce replay protection, device revocation and per-device action approvals.
- Encrypted backup/recovery tooling and SQLCipher-aware database routing, OFF by default.
- User-facing security status, privacy inventory/deletion, data counts and bounded action-audit review.

## Completed in this development pass
- Baseline 0.73.0-dev verified: 239 Python tests passed and compileall passed.
- Added `/audit [1-200]` with a strict database-side result bound and capped display details.
- Added explicit-consent Ollama model setup and Python 3.10–3.14 installer preflight.
- Added staged SQLCipher master-key rotation with authenticated pre-rotation backup, new recovery envelope, DPAPI-protected journal, atomic swap and startup recovery.
- Added `/rotatekey`, serialized DB maintenance, six unit tests and three real SQLCipher rotation integration tests for Windows CI.
- Fixed Android PC-to-phone download HMAC canonicalization; all Android signed paths now share one signer and a cross-language fixed vector.
- Added config-safe first-run setup, clean package generation, Windows installer smoke mode, Windows dependency audit/SBOM and a final CI package job gated on all checks.
- Latest Python suite: 263 passed, 0 failed, 9 skipped; compileall passed. Pure Kotlin signer compiled with kotlinc and matched the Python HMAC vector.

## Must pass before the first test-ready package
1. **SQLCipher:** install the exact pinned driver on supported Windows Python versions; verify actual cipher version, wrong-key failure, plaintext-to-encrypted migration, WAL handling, encrypted backup/restore and crash recovery on disposable databases. Never use the user's live database for this.
2. **Key lifecycle:** staged crash-safe master-key rotation/recovery is implemented in source and requires an authenticated, structurally valid VICE backup. The real SQLCipher `PRAGMA rekey` and interrupted-swap test must pass on Windows CI; verify DPAPI key restore and lost-profile behavior.
3. **Supply chain:** produce the full transitive lock for the target Windows/Python environment, run pip-audit, remediate high/critical findings, and produce the matching CycloneDX SBOM.
4. **Windows security:** verify DPAPI and `icacls` permissions with a normal non-admin account and a disposable Windows profile; exercise rotation recovery across simulated process interruption on the Windows runner.
5. **Windows feature acceptance:** run the detailed checks in `docs/TESTING.md` for Windows 10/11, including hardware without Bluetooth or brightness support.
6. **Android:** build the companion in Android Studio/Gradle, run emulator checks and physical phone pairing/transfer/approval/notification tests.
7. **Release hygiene:** verify the new clean package, first-run config creation, install-only smoke, install/upgrade/uninstall behavior and ensure no development secrets, local DB, keys, logs or browser profile are packaged.
8. **Independent review:** complete threat-model and security review before sensitive or public-network use.

## Environment note
The container's global Python environment has an unrelated `moviepy`/Pillow version conflict reported by `pip check`; MoviePy is not a VICE dependency. Validate VICE in its own fresh Windows `.venv` rather than relying on global packages.

## Current environment blockers
- `sqlcipher3` and `pip-audit` are not installed in this workspace; package-index access currently fails DNS resolution. The Linux and Windows CI jobs are configured to install and audit them on network-enabled runners.
- `uv.lock` is not present; offline resolution fails because pinned packages are not cached.
- Android Gradle wrapper, system Gradle and Android SDK are unavailable in this environment, so APK build cannot be run here. The pure JVM HMAC helper was separately compiled with kotlinc; this does not replace an Android Gradle build.
- This environment is not Windows and cannot verify Windows GUI, DPAPI, ACL, Wi-Fi, Bluetooth, display or microphone behavior.
- The new CI workflow is prepared but has not executed because this workspace is not connected to a GitHub repository. The final package job is gated on both Linux and Windows dependency audits and embeds their lock/audit/SBOM evidence.

## Install policy
Do not install this development snapshot on the user's devices. The first test-ready package will be explicitly labelled and accompanied by its hash, exact test results, known limitations and step-by-step installation plan. Then perform the real Windows + Android test session and fix issues found before any stable release claim.
