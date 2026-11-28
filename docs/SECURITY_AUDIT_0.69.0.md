# VICE AI security audit snapshot — 0.69.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- DPAPI master-key storage directory/file ACL hardening through `icacls`.
- Companion TLS private-key directory/file ACL hardening through `icacls`.
- Inheritance is removed; current account and SYSTEM receive full control.
- ACL commands use argument arrays and fail closed on errors.
- Partial TLS key/certificate pairs are not silently overwritten.
- Six ACL and three TLS tests pass.

## Open risks and limitations
- ACL behavior has not been tested on Windows; actual `icacls` commands are mocked.
- Windows account names/domain policies and recovery after user profile migration remain unverified.
- SQLCipher backend exists but is not integrated into live database connections; SQLite remains plaintext.
- SQLCipher package/API and migration behavior have not been validated with the real driver.
- Key recovery/rotation and encrypted backup compatibility with encrypted live DB remain incomplete.
- Independent security review, SBOM/dependency scanning and full data deletion remain open.
- Windows wireless/monitor/toast/process monitoring and Android physical integration remain untested.

**Release decision: development only; not production-ready.**
