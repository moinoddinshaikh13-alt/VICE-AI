# VICE AI 0.73.0-dev — test results

Date: 2026-11-27

## Batch move and local vision tests
- `python -m unittest tests.test_batch_file_ops -v`: batch planning, preview, execution and partial-result behavior included.
- `python -m unittest tests.test_local_vision -v`: **9 passed**, including configured-root and symlink rejection.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **239 passed, 0 failed**.

## Static validation
`python -m compileall -q main.py vice tests` passed.

## Environment limitations
Windows GUI/hardware integration tests were not run. SQLCipher real driver and Windows migration remain unverified. Dependency pins were updated but full `uv.lock`, pip-audit and SBOM generation could not run because PyPI DNS resolution failed.
