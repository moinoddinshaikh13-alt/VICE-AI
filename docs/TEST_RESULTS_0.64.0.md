# VICE AI 0.64.0-dev — test results

Date: 2026-11-27

## File manager tests
Commands: `python -m unittest tests.test_batch_file_ops tests.test_file_manager_preview -v`  
Result: **12 passed, 0 failed**.

Coverage: non-recursive glob matching, manifest preview, no mutation during planning, no-overwrite preflight, path pattern rejection, source/destination folder checks, configured-root enforcement, symlink-folder rejection, partial-failure stop/report, metadata preview, folder rejection and symlink-file rejection.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **146 passed, 0 failed**.

`python -m compileall -q main.py vice tests` passed.

## Static validation
Pending final compile check.

## Environment limitations
Windows UI and device tests remain pending. The Python runtime prints an unrelated spreadsheet warmup error at startup; tests continue. No physical Windows/Android integration has been performed.

## Security boundary
Live SQLite remains plaintext; legacy backups are plaintext ZIP. This is a development build, not a production security release.
