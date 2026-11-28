# VICE AI 0.65.0-dev — test results

Date: 2026-11-27

## Archive tests
Command: `python -m unittest tests.test_archive_manager -v`  
Result: **12 passed, 0 failed**.

Coverage: archive preflight, create/inspect/extract round-trip, no-overwrite, no-merge, ZIP-slip, absolute/drive path rejection, duplicate/case-collision rejection, symlink rejection, allowed-root restriction, unsafe pattern rejection and symlink source rejection.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **158 passed, 0 failed**.

`python -m compileall -q main.py vice tests` passed.

## Static validation
Pending final compile check.

## Environment limitations
Windows filesystem behavior and real archive workflows have not been exercised on the target PC. Android build/device tests remain pending.

## Security boundary
Live SQLite remains plaintext. This is a development build, not a production security release.
