# VICE AI 0.66.0-dev — test results

Date: 2026-11-27

## Safe HTTP transport tests
Command: `python -m unittest tests.test_safe_http -v`  
Result: **9 passed, 0 failed**.

Coverage: private DNS answers, mixed public/private DNS answers, numeric-IP pinning, redirect re-resolution/repinning, private redirect rejection, HTTPS downgrade blocking, default-port restrictions, response-size validation and URL control-character/backslash rejection.

## Download tests
Command: `python -m unittest tests.test_download_manager -v`  
Result: **5 passed, 0 failed**.

Coverage: download write/hash, no-overwrite, configured-root restriction, empty-response rejection and network failure cleanup.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **172 passed, 0 failed**.

`python -m compileall -q main.py vice tests` passed.

## Static validation
Pending final compile check.

## Environment limitations
Transport is tested with mocked DNS and HTTP responses, not against live public endpoints. Windows firewall/proxy behavior and actual target-PC network operation remain untested. Android build/device testing remains pending.

## Security boundary
Live SQLite remains plaintext. Independent penetration testing has not been performed.
