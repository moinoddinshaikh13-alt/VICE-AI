# Desktop UI Automation — Scope and Acceptance

**Status:** Source implementation, automated regression coverage, release-package inclusion and Tier 2 CI are complete. Physical Windows acceptance remains required.

## Supported interaction paths

VICE uses the existing local WindowsActionBroker and PolicyBroker; this is not a second agent or a parallel execution loop.

1. **Windows UI Automation (UIA):** inspect a bounded control tree for one approved foreground window; invoke supported buttons/menu items/tabs/list items; toggle supported checkboxes/toggle buttons; select supported list/tab/tree/data items; and set a literal value in supported edit/combo-box controls.
2. **Local visual text fallback:** capture only the approved window's client area in memory, run local Tesseract OCR, and click the center of one unique exact high-confidence text match. Coordinates are calculated from OCR bounds; the model never supplies coordinates.
3. **Existing Windows/browser actions:** retain the current window, keyboard, mouse, Playwright browser DOM and application-launch pathways. UIA is preferred when a native semantic control is available; OCR is a bounded text-grounded fallback.

## Approval and target binding

- Every UIA inspection, semantic control action and visual click requires a separate explicit approval.
- Proposals bind to the resolved foreground window title, HWND and PID. The provider rechecks the same identity immediately before interaction.
- UIA selectors are exact, non-positional and must resolve to exactly one control. Missing, ambiguous, disabled, off-screen, password and unsupported controls fail closed.
- Generic SetValue text must be the exact user-supplied literal. VICE rejects values that match its credential/personal-data detector and rejects controls whose identifiers/names indicate sensitive fields.
- UIA PowerShell is static; action data is passed through standard input, not interpolated into a command. Provider traversal and runtime are bounded. Emergency Stop terminates an in-flight provider; after a side effect may have started, the outcome is treated as uncertain.

## Verification and recovery

- Toggle, Select and SetValue are reported verified only after provider read-back confirms the new state or exact literal.
- Invoke can be reported verified only when a distinct user-specified visible-text postcondition was absent before and appears exactly once afterward. Otherwise it remains accepted-but-unverified.
- OCR click uses the same absent-before/unique-after rule for an optional visible-text postcondition.
- Screenshots and OCR transcripts are not saved or transmitted by the visual-click path.
- UIA actions and visual clicks are non-idempotent. If an action is interrupted, times out or cannot be verified, VICE must not replay it automatically. It stops the remaining plan and asks for manual inspection/a fresh request.

## Known boundaries

- Icon-only controls and custom canvas widgets that expose neither UIA metadata nor readable visible text cannot be reliably targeted by this implementation. No vision model is silently downloaded or substituted.
- Elevated applications may be inaccessible when VICE runs at a lower integrity level; the expected behavior is a safe failure, not an elevation bypass.
- Multi-monitor negative-coordinate windows and mixed-DPI scaling require explicit target-device acceptance. Visual fallback rejects unsupported capture geometry rather than guessing.
- UIA providers differ across Win32, WinUI, WPF, Qt and Electron applications. A generic adapter does not guarantee that every app exposes every pattern.
- Continuous screen capture is intentionally not implemented.

## HP Victus acceptance checklist

Use a disposable test document/profile and harmless test strings; do not use passwords, account numbers or real personal data.

- [ ] Inspect a Notepad or Calculator control tree and confirm the exact title/HWND/PID and bounded metadata.
- [ ] Invoke a harmless control with a distinct visible confirmation phrase; confirm verified vs accepted-unverified reporting.
- [ ] Toggle a disposable checkbox and select a visible list/tab item; confirm read-back.
- [ ] Set a harmless literal such as `VICE UIA test` in a disposable text field; confirm exact read-back.
- [ ] Confirm email/phone/credential-like literals and password/sensitive fields are rejected before input.
- [ ] Use the explicit OCR path on a visible text label; verify unique-match behavior and optional postcondition.
- [ ] Remove Tesseract from PATH in a disposable test environment; confirm no click occurs and the setup error is clear.
- [ ] Trigger Emergency Stop during a deliberately slow test provider; confirm cancellation and no automatic replay.
- [ ] Test normal and high-DPI scaling, windows on each monitor, and app resize/minimize/restore transitions.
- [ ] Exercise representative Win32, Qt, WPF, WinUI and Electron controls; confirm unsupported/elevated/custom-canvas cases fail safely.

Automated GitHub tests validate contracts and PowerShell syntax, not the live UIA provider behavior on the HP Victus. Do not mark physical acceptance complete until this checklist is exercised on the target laptop.


## Automated validation evidence

- Tier 1 Fast Validation Run #50730638158 passed: 1,806 tests passed, 17 skipped; compileall and real-model Sherpa smoke passed.
- Tier 2 Validation Run #50730866410 passed 13/13 jobs, including the Windows clean-install/package smoke and packaged-source regression suite.
- The validation marker was commit 5d34b58a128422664a1f533b03c64a81c379ece2.

These CI results do not replace the HP Victus acceptance checklist above.
