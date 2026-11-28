# VICE AI 0.71.0-dev — test results

Date: 2026-11-27

## Privacy storage tests
Command: `python -m unittest tests.test_privacy_storage -v`  
Result: **8 passed, 0 failed**.

Coverage: metadata-only inventory, byte/file counts, VICE-only backup deletion patterns, VICE runtime log deletion patterns, browser profile recursive deletion, browser settings/watchlist deletion, protected key/database/TLS category refusal and symlink rejection.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **230 passed, 0 failed**.

## Static validation
`python -m compileall -q main.py vice tests` passed.

## Environment limitations
Windows browser worker, log-file locking and Windows filesystem behavior were not exercised on Windows. SQLCipher real driver and Windows migration remain unverified. Android-local inventory is not implemented.

## Security boundary
Generic privacy deletion cannot delete the master key or TLS identity. Live DB encryption is OFF by default and real SQLCipher validation remains pending.
