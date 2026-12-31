# Phase 6 Item 5 — VICE Browser Agent comprehensive validation

**Branch:** `vice-reset`  
**Source commit to validate:** `32f680011db0584277e63df92da90c8c4fcc99e8`  
**Fast validation:** [Run #51749452005](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51749452005) — passed.

## Scope

Validate the expanded general-purpose Browser Agent implementation, not only the earlier navigation-only browser work.

## Required checks

- Full Python regression suite, including browser planner, bridge, adapter, workflow integration, approval continuation, and supplied UI Chat/Voice contracts.
- Linux and Windows Python 3.11–3.14 compatibility matrices.
- Windows browser extension syntax and manifest validation.
- Windows clean-install/package smoke and supplied UI lifecycle.
- Windows SQLCipher, DPAPI, ACL, migration and recovery tests.
- Dependency audit and SBOM generation.
- Android companion build.
- Sherpa real-model wake-word/acoustic smoke.

## Browser-specific regression areas

- Connected real Chrome/Edge bridge contracts and optional website permission flow.
- Tab creation, switching, closing, active blank tabs, private/local network tab redaction.
- Structured page inspection, privacy redaction, webmail content guard.
- Search, navigation, external redirect approval and same-origin form submission.
- Safe text entry, approval-gated contact fields, dropdowns, toggles, scroll, keyboard navigation and dynamic waits.
- Workflow continuation after approval, external redirect pause, rejection, and Emergency Stop.

## Acceptance boundary

A successful CI run proves regression and platform compatibility only. It does not establish universal website support or physical-device browser acceptance. Physical Windows laptop acceptance remains deferred until the other Phase 6 items are implemented, as requested.
