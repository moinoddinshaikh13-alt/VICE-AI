# VICE AI 0.58.0-dev — test results

Date: 2026-11-27

## Key-store tests
Command: `python -m unittest tests.test_key_store -v`  
Result: **5 passed, 0 failed**.

Tests cover protected key creation, reload without replacement, corrupt-file rejection, invalid unprotected key rejection and refusal to use a plaintext fallback on non-Windows systems.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **96 passed, 0 failed**.

## Static validation
`python -m compileall -q main.py vice tests` passed.

## Environment limitations
- The runtime prints an unrelated spreadsheet-runtime warmup traceback during Python startup; test execution still succeeds.
- The DPAPI calls themselves could not be executed on this Linux build host; real Windows validation is required.
- Android Gradle build and physical-device tests were not run.
- No penetration test or independent security review was performed.

## Security boundary
The master key is not yet used by SQLite or backup code. Local VICE data and backups remain unencrypted. This is a development milestone, not a production security release.
