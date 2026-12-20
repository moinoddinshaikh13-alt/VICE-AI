# Approval-bound UI Automation inspection — validation checkpoint

- Branch: `feature/vice-complete-refinement`
- Scope: implement read-only UI Automation control metadata inspection and route it through VICE's existing task proposal/approval/execution lifecycle.
- Adapter: `vice/ui_automation.py`
- Policy: `PolicyBroker.propose_ui_inspection` resolves one exact visible window and binds title, HWND and PID into a one-use approval proposal.
- Execution: `execute_approved` accepts only the matching operation/parameter shape, performs no control invocation or text/value-pattern reads, and records a bounded audit event.
- Task routing: `inspect_ui_controls` is a supported task operation; the supplied UI broker prepares the proposal using the existing approval flow.
- Privacy/safety: explicit approval required; foreground HWND/PID checked before and after inspection; password-control names are suppressed; output is bounded by depth, element count, bytes and timeout; no screenshot, clipboard, ValuePattern or TextPattern data is collected.
- Tests: adapter safety tests plus policy/task-operation/executor integration tests.
- Remaining acceptance: comprehensive CI must pass; Windows UIA provider behavior still requires a physical Windows acceptance run against representative apps. No physical-device validation is claimed.
- No changes to main branch, encryption settings, database migration, network/cloud services, or paid dependencies.
