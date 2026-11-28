# VICE AI 0.61.0-dev — test results

Date: 2026-11-27

## Windows wireless-control tests
Command: `python -m unittest tests.test_wireless_controls -v`  
Result: **9 passed, 0 failed**.

Coverage: non-Windows refusal, saved-profile parsing, refusal to connect to an unsaved profile, argument-list invocation, control-character rejection, Bluetooth inventory parsing, exact-device validation, encoded PowerShell command generation and quote escaping.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **119 passed, 0 failed**.

`python -m compileall -q main.py vice tests` passed.

## Static validation
Pending final compile check.

## Environment limitations
This build host is Linux. `netsh`, Windows PowerShell PnP cmdlets, Windows elevation and real Wi-Fi/Bluetooth hardware were not exercised. The runtime prints an unrelated spreadsheet warmup error at Python startup; test execution continues. Android build/device testing remains pending.

## Security boundary
Live SQLite and legacy ZIP backups remain plaintext. This is a development build, not a production security release.
