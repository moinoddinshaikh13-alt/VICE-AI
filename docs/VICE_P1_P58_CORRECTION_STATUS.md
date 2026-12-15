# VICE P1–P58 correction status

Last updated: 2026-12-15

This tracker records only corrections with evidence from the working branch and the prior conversation. A correction is not marked complete until its required regression tests and full CI validation pass. Real Windows acceptance remains separate where the problem register requires it.

## Previously validated corrections

| ID | Correction | Evidence recorded in the continuation log |
|---|---|---|
| P13 | Curated website routing | CI run #413 passed |
| P14 | Compound application requests | CI run #440 passed |
| P15 | Planner reliability and bounded context | CI run #426 passed |
| P17 | Window approval consistency | CI run #426 passed |
| P19 | Multi-step approval behavior | CI run #426 passed |
| P20 | Shared approval flow | CI run #440 passed |
| P21 | Runtime capability context | CI run #440 passed |
| P22 | Prompt wording and false refusals | CI run #452 passed |
| P23 | Capability questions and paraphrases | CI run #452 passed |
| P24 | Versioned prompt migration | CI run #452 passed |
| P47 | Running applications use open-window inventory | CI run #404 passed |

## Current batch: P25–P27

| ID | Correction | Implementation evidence | Status |
|---|---|---|---|
| P25 | Consistent failure messages and reason codes | Added `vice/action_feedback.py`; wired shared reason-coded feedback into the supplied UI backend's failure paths; added `tests/test_action_feedback.py` | Implemented; CI pending |
| P26 | No unverified action-success claims | Empty executor results now fail closed; verified empty file-search results remain a valid no-matches result; task-plan failures use shared failure feedback; added `tests/test_verified_action_results.py` | Implemented; CI pending |
| P27 | Local date, time and timezone | Fixed malformed clock-intent declaration and word-boundary escaping; added deterministic IST timezone regression test | Implemented; CI pending |

### Latest commits

- P27 clock-intent source correction: `be50a171`
- P27 deterministic timezone test: `516e07a5`
- P25 shared feedback builder: `5e745e28`
- P25/P26 backend integration: `e9cb3a6d`
- P26 verified empty-result handling: `f60d42fb`
- P25 feedback tests: `71dc7816`
- P26 executor-result tests: `54e95106`

No workflow run is currently associated with the latest commit `54e951066a329abb919552f563bc2dbfd45a879f` for push, pull_request or workflow_dispatch events. P25–P27 therefore remain open pending full validation.

## Next batch

- P28 — Weather and other live facts: either connect an opt-in verified source through the safe HTTP layer or clearly state that no live source is available.
- P29 — Timers and alarms: route clear timer/alarm language through the existing reminder scheduler and confirm the parsed time.
- P30 — Media and volume: validate the existing approved system-control and media-key path end to end; do not expose disconnected controls.

## Guardrails

- Working branch: `vice-v1-latest-ui-upload`.
- Do not merge to `main`.
- Preserve the approved VICE v10 UI and existing architecture.
- Keep real Windows acceptance separate from headless CI evidence.
- Never mark a correction complete based only on source changes or targeted unit tests.
