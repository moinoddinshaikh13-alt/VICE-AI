# Canonical application subsystem validation milestone

Date: 2026-12-30

Code commit to validate: 063e9489a74d27b80816426acb7dbbcd7b6512eb

This milestone requests the comprehensive validation workflow for the canonical application subsystem and its compatibility adapters.

## Scope

- Canonical Windows application/game discovery, identity, aliases, launch targets and ambiguity handling.
- ApplicationManager proposal/approval/execution boundary and working-directory binding.
- Canonical launcher/game search with no runtime dependency on the legacy application_resolver.
- Exact process/window identity, packaged-app/AUMID handling, Control Panel shell-host identity, same-window/new-window behavior, fullscreen monitor-bounds verification, and exact-window close.
- Seven lifecycle statuses and truthful Chat/Voice task-plan outcome wording.
- Existing compatibility API behaviour, metadata conflict handling and regression coverage.

## Baseline before the full matrix

GitHub Actions fast validation run #1932: 2,390 passed, 0 failed, 0 errors, 19 skipped. Python compilation, browser extension validation and AST/config/process audit passed. Sherpa real-model smoke passed in that run.

## Required acceptance

Run the full configured Linux/Windows Python-version matrix, Windows SQLCipher/DPAPI/ACL checks, dependency audits/SBOM, and clean-install/package smoke tests. Do not treat this workflow as a substitute for physical acceptance on the user's Windows laptop; that remains a separate required sign-off.

## First Windows matrix outcome and correction

- Full matrix run `52809686916` passed Linux Python 3.11–3.14 (2,390 tests each), Android companion assembly, and Linux/Windows dependency audit/SBOM jobs.
- Windows Python 3.11, 3.12, 3.13, and Python 3.14 core compatibility exposed the same single test-fixture failure: `test_unverified_app_launch_in_plan_is_uncertain_and_stops_remaining_steps` mocked the legacy executor but did not disable the active `ApplicationManager`, so Windows used the real manager path and did not exercise the mocked unverified result.
- No other failing test was reported in those Windows suites. This is a test isolation defect, not evidence of a production execution defect; the production manager path correctly bypassed the unrelated legacy executor mock.
- Commit `a1b0fc634b2cbe6e8b41d49aa1fe7af23cdf7d65` updates the test to explicitly set `_active_app_manager()` to `None` while mocking the executor, making the intended unverified-result scenario deterministic on every OS.
- Rerun the full configured Windows/Linux/Android matrix against this commit before claiming comprehensive validation.