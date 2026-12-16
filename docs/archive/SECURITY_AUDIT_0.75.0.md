# VICE AI security audit snapshot — 0.75.0-dev

Static source-level review and local automated tests only. This is not an independent security audit or certification.

## Added validation coverage
- GitHub Actions workflow for Linux regression tests, Windows SQLCipher/DPAPI/ACL validation, dependency lock/audit/SBOM and Android debug build.
- Real SQLCipher integration tests for cipher version, plaintext-to-encrypted migration, encrypted readback, wrong-key rejection and standard-SQLite rejection.
- Windows-only DPAPI round-trip and ACL application smoke tests using disposable temporary data.
- Local suite: 250 passed, 0 failed, 6 skipped; compileall passed.

## Important limitations
- The CI workflow has not run because no GitHub repository is connected in this session.
- SQLCipher tests are present but skipped locally because `sqlcipher3` is not installed.
- DPAPI/ACL tests are present but skipped locally because this is not Windows.
- Android build, dependency lock, pip-audit and SBOM remain unexecuted.
- Master-key rotation remains unimplemented. Database encryption remains OFF by default.
- Windows hardware acceptance, Android physical-device tests, independent review, fuzzing and penetration testing remain outstanding.

**Release decision: development only. Do not install on the user's devices or enable database encryption.**
