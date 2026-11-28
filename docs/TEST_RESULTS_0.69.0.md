# VICE AI 0.69.0-dev — test results

Date: 2026-11-27

## Windows ACL tests
Command: `python -m unittest tests.test_windows_acl -v`  
Result: **6 passed, 0 failed**.

Coverage: non-Windows no-op, current-user/SYSTEM grants, directory inheritance, missing account failure, icacls error handling and symlink rejection.

## TLS certificate tests
Command: `python -m unittest tests.test_tls -v`  
Result: **3 passed, 0 failed**.

Coverage: certificate/key creation, existing-pair reuse with ACL call and partial-pair refusal.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **205 passed, 0 failed**.

`python -m compileall -q main.py vice tests` passed.

## Static validation
Pending final compile check.

## Environment limitations
Windows `icacls.exe` was mocked, not executed. Windows domain account names, UAC/elevation and post-hardening access have not been validated. SQLCipher real driver remains unavailable in this environment.

## Security boundary
Live SQLite remains plaintext. This is a development build, not a production security release.
