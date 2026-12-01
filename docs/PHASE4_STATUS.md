# Phase 4 — Workflow recovery and productivity automation

## Milestone 4.1 — Safe recovery assessment

- [x] Classify completed, failed, rejected, cancelled, verification-failed, proposed and approved checkpoints.
- [x] Treat proposed/approved steps as uncertain because a crash can occur between approval and recording the result.
- [x] Never automatically replay an old action during recovery.
- [x] Require a fresh user request and fresh approval for any action that needs to be repeated.
- [x] Add deterministic unit tests for recovery classification and malformed history.
- [ ] Run the complete cross-platform regression matrix.
- [ ] Validate interrupted workflows on Windows using disposable test tasks.

## Next milestones

- [ ] Natural-language scheduled workflows with explicit user approval at execution time.
- [ ] Recurring multi-step task definitions with bounded step counts and per-step permissions.
- [ ] State verification and carefully scoped retry rules for idempotent operations only.
- [ ] Background scheduling while VICE is closed, opt-in and disabled by default.
- [ ] Additional document and application integrations.
- [ ] Provider integrations only after OAuth scopes, token storage, revocation and send/write approval are designed.
