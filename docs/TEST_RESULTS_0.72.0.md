# VICE AI 0.72.0-dev — test results

Date: 2026-11-27

## Dependency pin tests
Command: `python -m unittest tests.test_dependency_pins -v`  
Result: **4 passed, 0 failed**.

Coverage: exact core pins, exact system pins, optional SQLCipher/Winotify pins and presence of audit/lock generation workflows.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **234 passed, 0 failed**.

`python -m compileall -q main.py vice tests` passed.

## Static validation
Pending final compile check.

## Environment limitations
The new dependency versions could not be installed in this environment because PyPI DNS resolution failed. The tests exercise current preinstalled libraries, not all newly pinned versions. `uv lock`, pip-audit and CycloneDX generation were attempted/prepared but not completed.
