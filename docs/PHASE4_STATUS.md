# Phase 4 — Workflow recovery and productivity automation

## Milestone 4.1 — Safe recovery assessment

- [x] Classify completed, failed, rejected, cancelled, verification-failed, proposed and approved checkpoints.
- [x] Treat proposed/approved steps as uncertain because a crash can occur between approval and recording the result.
- [x] Never automatically replay an old action during recovery.
- [x] Require a fresh user request and fresh approval for any action that needs to be repeated.
- [x] Add deterministic unit tests for recovery classification and malformed history.
- [~] Run the complete cross-platform regression matrix for the latest atomic workflow-history changes; the preceding baseline passed 13/13 and the latest run is pending.
- [ ] Validate interrupted workflows on Windows using disposable test tasks.

## Next milestones

- [x] Persisted multi-step workflow definitions with 1–5 bounded allowlisted steps, manual/one-time/interval schedules, explicit enablement and due-approval preview.
- [x] Per-step PolicyBroker approval, run-now, task-run history, pause/delete and restart-persistent pending approvals.
- [~] Saved-run creation and scheduled-approval consumption are atomic; cross-process overlap/idempotency and complete fresh target-state validation remain.
- [x] Opt-in Windows background queue worker can persist due approvals while VICE is closed; it never executes actions and requires foreground user approval.
- [~] Validate worker sign-in, shutdown, sleep/resume, crash recovery and Emergency Stop coordination on target Windows.
- [ ] Additional document and application integrations.
- [ ] Provider integrations only after OAuth scopes, token storage, revocation and send/write approval are designed.
