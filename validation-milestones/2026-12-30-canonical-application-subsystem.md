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
