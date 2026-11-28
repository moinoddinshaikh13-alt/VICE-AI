# VICE AI 0.57.0-dev — test results

Date: 2026-11-27

## Data privacy tests
Command: `python -m unittest tests.test_data_privacy -v`  
Result: **5 passed, 0 failed**.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **91 passed, 0 failed**.

The suite covers the existing VICE behavior plus persistent nonce replay protection and the new local data inventory/deletion functions. Tests use temporary databases; the local development database was not used for destructive testing.

## Static validation
`python -m compileall -q main.py vice tests` passed.

## Environment limitations
The Python runtime prints an unrelated spreadsheet-runtime warmup traceback during startup; it does not prevent the tests from running. Android Gradle build, Windows GUI/runtime testing and physical Android testing were not run. No penetration test or independent security review was performed.

## Security boundary
SQLite and ZIP backups remain unencrypted. This is a development build, not a production security release.
