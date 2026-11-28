# VICE AI 0.62.0-dev — test results

Date: 2026-11-27

## Window-layout tests
Command: `python -m unittest tests.test_window_layouts -v`  
Result: **8 passed, 0 failed**.

Coverage: layout geometry stays inside work areas, unsupported layouts rejected, exact unique title requirement, duplicate/missing window handling, monitor-index validation, control-character rejection, restore/move/resize sequence and non-Windows refusal.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **127 passed, 0 failed**.

`python -m compileall -q main.py vice tests` passed.

## Static validation
Pending final compile check.

## Environment limitations
This build host is Linux. Win32 monitor enumeration and actual `pygetwindow` actions were not executed. Real DPI/mixed-resolution validation is pending. Android build/device tests remain pending.

## Security boundary
Live SQLite and legacy ZIP backups remain plaintext. This is a development build, not a production security release.
