# VICE AI 0.59.0-dev — test results

Date: 2026-11-27

## Recovery-envelope tests
Command: `python -m unittest tests.test_key_recovery -v`  
Result: **7 passed, 0 failed**.

Coverage: authenticated round-trip, wrong passphrase, tampered ciphertext, no-overwrite behavior, weak passphrase rejection, invalid master-key length and malformed file rejection.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **103 passed, 0 failed**.

Python compile check: `python -m compileall -q main.py vice tests` passed.

## Environment limitations
The runtime prints an unrelated spreadsheet-runtime warmup traceback at Python startup. Actual Windows DPAPI calls still require Windows-host testing. Android Gradle and physical-device tests have not been run.

## Security boundary
Master-key recovery is opt-in utility code only. SQLite and ZIP backups remain unencrypted; this is not a production security release.
