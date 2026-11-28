# VICE AI security review snapshot — 0.77.0-dev

Date: 2026-11-27

This is a source-level development review, not an independent security audit or certification.

## Fixes and additions
- Fixed Android shared-file download HMAC canonicalization. The old code emitted literal backslash-n separators; the PC companion expects actual newline delimiters.
- Centralized Android request signing for chat, ping and shared-file download.
- Added a fixed cross-language HMAC vector and Python/Kotlin regression tests.
- Added staged SQLCipher master-key rotation. The live DB is not rekeyed in place.
- Added authenticated pre-rotation backup verification, a new separately passphrase-protected recovery file, a DPAPI-protected journal containing old/new protected keys, atomic DB/key replacement and startup recovery.
- Serialized normal VICE database transactions during rotation.
- Added clean package generation with a manifest/checksum and explicit exclusions for local config, DBs, keys, certificates, logs, browser state, caches and local models.
- Added first-run config creation without overwriting an existing user config and a non-interactive installer smoke-test mode.
- Fixed test dependency installation, malformed optional XLSX requirements and the unsupported uv lock CLI argument.

## Local validation
- Python unittest suite: 265 passed, 0 failed, 7 skipped.
- Python compileall: passed.
- Pure Kotlin request-signing helper compiled with `kotlinc`; fixed HMAC vector passed.
- Five key-rotation unit tests passed, including old/new key selection and fail-closed recovery cases.
- Clean development-source package built and verified: 206 files, `config.json` excluded, `config.example.json` included. It does not contain an Android APK and is not a test release.

## Release blockers
- Real SQLCipher driver migration, `PRAGMA rekey`, backup/restore and key-rotation tests are added to Windows CI but have not run.
- Windows DPAPI and ACL tests have not run on a Windows runner.
- Full transitive lockfile, pip-audit and CycloneDX SBOM have not been generated.
- Android Gradle build and JVM tests have not run under Gradle; no APK is available.
- Windows hardware/GUI acceptance and clean package installation tests have not run.
- Independent threat-model/security review, fuzzing and penetration testing remain outstanding.

## Safety
Database encryption remains disabled by default. Do not run `/encryptdb` or `/rotatekey` until the Windows CI real-driver tests pass. This snapshot is not install-ready.


## 0.77.0-dev release packaging additions
- Added a source package builder with an embedded SHA-256 manifest and external checksum.
- Added first-run sample-config creation that preserves an existing config.
- Added a gated Windows CI job that combines the built Android APK with the source package, runs a disposable clean-install smoke test and uploads the Phase 1 package only after all validation jobs pass.
- This job has not run yet; no Phase 1 test package has been produced.
