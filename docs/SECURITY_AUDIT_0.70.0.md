# VICE AI security audit snapshot — 0.70.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- SQLCipher-aware database connection routing behind an explicit OFF-by-default config flag.
- Missing key/driver fails closed; no new key is silently generated for an encrypted database.
- Plaintext mode refuses a file without the standard SQLite header.
- Migration requires a passphrase-encrypted pre-migration backup and separate passphrase-protected recovery file.
- Migration validates source integrity, WAL checkpoint, staging integrity and table row counts before atomic replacement.
- Encrypted backup/restore code paths support SQLCipher mode and exclude paired-device credentials/replay nonces.
- Legacy plaintext backup/restore blocked in encrypted mode.
- Recovery key import never overwrites an existing protected key.
- Full Python suite: 222 passed; SQLCipher-specific integration uses mocks.

## Critical open risks
- Actual `sqlcipher3==0.6.5` driver could not be installed/tested here.
- SQLCipher export syntax, `serialize(name="plaintext")`, migration, encrypted restore and Windows wheel loading remain unverified with the real driver.
- Database encryption is OFF by default and should remain off until real Windows validation passes.
- Key rotation is not implemented.
- Windows DPAPI/ACL behavior is mocked or platform-gated and not tested on the user's Windows host.
- No independent security review, SBOM/vulnerability scan or penetration test has been performed.

**Release decision: development only; not production-ready.**
