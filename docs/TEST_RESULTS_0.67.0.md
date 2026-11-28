# VICE AI 0.67.0-dev — test results

Date: 2026-11-27

## App-monitor tests
Command: `python -m unittest tests.test_app_monitor -v`  
Result: **9 passed, 0 failed**.

Coverage: watchlist persistence, process-name validation, exact watched process start/exit detection, running process filtering, malformed/oversized watchlist, non-empty watchlist requirement and start/stop lifecycle.

## Windows notification tests
Command: `python -m unittest tests.test_windows_notifications tests.test_notification_settings -v`  
Result: **8 passed, 0 failed**.

Coverage: non-Windows refusal, missing optional package, bounded toast content, explicit opt-in persistence, config preservation and malformed config handling.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **189 passed, 0 failed**.

`python -m compileall -q main.py vice tests` passed.

## Static validation
Pending final compile check.

## Environment limitations
Windows toast UI, actual psutil process inventory and lock-screen behavior have not been tested on a Windows host. Android build/device tests remain pending.

## Security boundary
Toast notifications are disabled by default; when enabled, reminder/app names may be visible on the Windows lock screen. Live SQLite remains plaintext.
