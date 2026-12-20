# Bounded Windows UI Automation adapter — validation checkpoint

- Feature branch: `feature/vice-complete-refinement`
- Scope: introduce a read-only Windows UI Automation control-tree adapter for an explicitly approved foreground HWND/PID.
- Implementation: `vice/ui_automation.py`
- Regression tests: `tests/test_ui_automation.py`
- Security boundaries: no control invocation, no ValuePattern/TextPattern reads, no screenshot capture, explicit approval required, foreground HWND/PID revalidated, bounded depth/node/output/timeout, static PowerShell command and decimal HWND passed through an environment variable.
- Existing app/window reuse, HWND/PID matching, native window actions and postcondition verification are reused; they are not duplicated.
- This checkpoint requests comprehensive CI against the exact documentation-inclusive branch HEAD.
- UI Automation adapter is a foundation only; it is not yet connected to the conversational action broker or supplied UI. End-to-end product behavior must not be claimed until routing, risk policy, approval and caller integration are implemented and tested.
- Physical Windows application-provider acceptance remains pending.
