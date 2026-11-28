# VICE AI 0.60.0-dev — test results

Date: 2026-11-27

## Encrypted backup tests
Command: `python -m unittest tests.test_encrypted_backup tests.test_backup_restore -v`  
Result: **9 passed, 0 failed**.

Coverage includes encrypted archive creation/inspection, restore round-trip, encrypted pre-restore backup, wrong passphrase, ciphertext tampering, no-overwrite behavior, short passphrase rejection, plaintext ZIP rejection and legacy backup restore compatibility.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **110 passed, 0 failed**.

## Static validation
`python -m compileall -q main.py vice tests` passed.

## Environment limitations
The Python runtime emits an unrelated spreadsheet-runtime warmup traceback at startup; tests still pass. Windows DPAPI API calls have not been run on Windows. Android Gradle and physical-device tests have not been run. No penetration test or independent security review was performed.

## Security boundary
Encrypted backups are implemented, but the live SQLite database remains plaintext. This is a development build, not a production security release.
