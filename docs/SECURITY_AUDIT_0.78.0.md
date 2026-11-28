# VICE AI security review snapshot — 0.78.0-dev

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
- Python unittest suite: 263 passed, 0 failed, 9 skipped.
- Python compileall: passed.
- Pure Kotlin request-signing helper compiled with `kotlinc`; fixed HMAC vector passed.
- Six key-rotation unit tests passed, including old/new key selection and fail-closed recovery cases.
- Clean development-source package built and verified with an embedded file manifest and adjacent SHA-256 checksum. `config.json` is excluded and `config.example.json` is included. It does not contain an Android APK or CI security evidence and is not a test release.

## Release blockers
- Real SQLCipher driver migration, `PRAGMA rekey`, backup/restore and key-rotation tests are added to Windows CI but have not run.
- Windows DPAPI and ACL tests have not run on a Windows runner.
- Full transitive lockfile, pip-audit and CycloneDX SBOM have not been generated.
- Android Gradle build and JVM tests have not run under Gradle; no APK is available.
- Windows hardware/GUI acceptance and clean package installation tests have not run.
- Independent threat-model/security review, fuzzing and penetration testing remain outstanding.

## Safety
Database encryption remains disabled by default. Do not run `/encryptdb` or `/rotatekey` until the Windows CI real-driver tests pass. This snapshot is not install-ready.


## 0.78.0-dev release packaging additions
- Added a source package builder with an embedded SHA-256 manifest and external checksum.
- Added first-run sample-config creation that preserves an existing config.
- Added a gated Windows CI job that combines the built Android APK with the source package, runs a disposable clean-install smoke test and uploads the Phase 1 package only after all validation jobs pass.
- This job has not run yet; no Phase 1 test package has been produced.


## Additional 0.78.0-dev safeguards
- Rotation now verifies that the encrypted backup decrypts to a valid VICE backup ZIP containing exactly the expected database/config/metadata entries, checks CRCs and bounds entry sizes, rejects symlinks/path traversal and validates the SQLite file header before allowing a key swap.
- Added a negative test proving that authenticated arbitrary ciphertext is not accepted as a VICE pre-rotation backup.
- The Windows SQLCipher/DPAPI/ACL job now includes Python 3.14, for which the pinned SQLCipher release publishes a Windows wheel.
- Final packaging now embeds the universal lockfile, Linux and Windows resolved requirements, both pip-audit reports and both CycloneDX SBOMs. The package job requires both platform audit jobs.
