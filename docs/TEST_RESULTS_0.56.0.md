# VICE AI 0.56.0-dev — test results

Date: 2026-11-27

## Focused tests
Command: `python -m unittest tests.test_pairing tests.test_pairing_server -v`

Result: **22 passed, 0 failed**.

Coverage includes persistent nonce replay rejection, simulated service-restart replay rejection, per-device nonce scope, stale and malformed nonce rejection, pairing, authenticated HTTPS ping, action approval boundaries, emergency stop and file transfer. The complete Python regression suite also passed: **86 passed, 0 failed** (`python -m unittest discover -s tests -v`).

## Environment notes
- Python startup printed an unrelated spreadsheet-runtime warmup traceback. The tests still executed and passed.
- Android Gradle build and Windows/Android physical-device tests have not been run in this environment.
- Tests use temporary databases; the local development database was not used for migration testing.
- No penetration test or independent security review was performed.

## Security scope
This milestone does not encrypt SQLite or backups and does not establish production security.
