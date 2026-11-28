# VICE AI security audit snapshot — 0.60.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Passphrase-encrypted backup archive format using Scrypt (N=32768, r=8, p=1) and AES-256-GCM.
- In-memory SQLite snapshot for backup creation.
- Paired-device credentials and request nonces excluded from encrypted backups.
- Guarded encrypted restore with archive validation, bounded fields, SQLite integrity/schema validation, encrypted pre-restore backup and rollback.
- UI passphrase prompts are masked; passphrase is not stored.
- Full Python regression suite: 110 passed.

## Open risks and limitations
- Live SQLite database is still plaintext; SQLCipher integration and migration are not complete.
- Restore temporarily writes the decrypted database to a staging file; it is cleaned on normal success/failure but a power loss may leave it.
- DPAPI calls have not been executed on a Windows host; key file/directory ACLs are not verified.
- No recovery UI/rotation workflow.
- Browser DNS rebinding/TOCTOU, full external-store data deletion, SBOM/dependency scanning and independent security review remain open.
- No Windows/Android physical integration or penetration test has been run.

**Release decision: development only; not production-ready.**
