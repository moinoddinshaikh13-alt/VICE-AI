# Category 09 — UI, Chat Experience and Notifications

**Status:** SOURCE IMPLEMENTATION COMPLETE — TIER 1 FAST CI PASSED; Windows Tier 2 and target-display acceptance remain separate  
**Priority range:** P1–P2  
**Problem IDs:** UI-001…UI-011

## Desired experience

The canonical supplied PySide6 interface should feel coherent, responsive and consistent with the assistant's actual state. Do not replace it with legacy Tkinter or another experimental UI.

## UI-001 — Canonical supplied UI only
**Priority:** P0 · **Status:** SOURCE IMPLEMENTED — canonical launcher continues through supplied PySide6 UI; legacy fallback remains disabled

**Expected:** Normal startup continues through `launch_vice.py` and `vice.supplied_ui.main`. Legacy modules may remain for compatibility but must not silently become normal startup.

**Acceptance:** Clean package startup/import contract proves canonical entry point.

## UI-002 — Chat response lifecycle
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — asynchronous results retain originating conversation identity; deleted-chat writes fail closed instead of entering another chat

**Expected:** Clear states for sending, streaming, thinking, action proposal, waiting approval, executing, verified completion, partial failure and cancellation. No stale response insertion into a deleted/switched chat.

**Acceptance:** UI lifecycle and asynchronous race tests.

## UI-003 — Natural action feedback
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — typed request/action outcomes map to readable chat and voice feedback

**Expected:** Translate structured action results into concise conversational feedback. Do not expose internal control metadata such as `TASK_PLAN:` to users.

**Acceptance:** Every action result type maps to readable, truthful UI and voice feedback.

## UI-004 — Orb and app-launch transition
**Priority:** P2 · **Status:** SOURCE IMPLEMENTED — movable/resizable Floating Orb and app-launch transition retained; target-display acceptance pending

**Expected:** Preserve approved movable/resizable floating Orb concept and smooth app transition where implemented. Keep controls accessible and avoid losing the assistant window.

**Acceptance:** Display scaling, multi-monitor, focus and restore tests.

## UI-005 — Notifications
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — persistent notification history, unread count, toast dismissal and independent history dismissal retained

**Expected:** Persistent notification history, readable in-app list, unread count, close/dismiss, expected toast duration and accessible notification control. Distinguish Windows toast preference from VICE notification history.

**Acceptance:** Notification creation, history, unread, dismiss, expiry, restart and Windows toast preference tests.

## UI-006 — Notification and reminder capability consistency
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — natural-language and slash-command history retrieval; Windows toast setting has separate /toast-status route

**Problem:** A `/notifications` path may report Windows toast preference rather than retrieve notification history.

**Expected:** Separate “show my notifications” from “are Windows toast notifications enabled?”; each should do what its wording says. Conversational queries must read from the same authoritative notification service/store used by the Notifications section and return actual title, message, timestamp and severity. Support latest notification, recent notifications, errors and last warning queries; do not claim notification history is unavailable when it exists.

**Acceptance:** Natural-language intent tests and command tests for latest/recent notification, severity filters, empty history, persistence and unavailable storage; displayed results must match the Notifications section.

## UI-007 — Responsive and accessible layout
**Priority:** P2 · **Status:** SOURCE IMPLEMENTED — responsive layout constraints and scrollable workspace structure retained; physical scaling/multi-monitor acceptance pending

**Expected:** No overlap, clipped content, disappearing response panels or unusable controls at supported window sizes and display scaling. Keyboard navigation and readable status labels.

**Acceptance:** UI automation/screenshot checks across resolutions and scaling.

## UI-008 — Honest live status indicators
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — model, voice, microphone, wake-word and worker status use observed runtime state rather than optimistic labels

**Expected:** Model, microphone, wake word, scheduler, browser and emergency stop indicators reflect actual service state, not button selection or stale booleans.

**Acceptance:** State transition tests and hardware checks where necessary.

## UI-009 — Chat management and workspace continuity
**Priority:** P2 · **Status:** SOURCE IMPLEMENTED — recent-chat search, selection, rename/delete controls and scrollable history retained

**Expected:** Search, select, rename, delete and scroll chats consistently. Switching chat must not redirect active asynchronous responses or action approvals.

**Acceptance:** Chat CRUD and in-flight request tests.

## UI-010 — Remove the obsolete duplicate bottom notification renderer
**Priority:** P2 · **Status:** AUDIT VERIFIED — canonical UI contains one transient top-right NotificationToast and one persistent history dialog; no duplicate bottom renderer exists

**Problem:** The Notifications section is working, but the same notification is also rendered in a separate obsolete area at the bottom of the VICE interface.

**Expected:** Keep the working Notifications section and remove only the duplicate bottom rendering path/container. A notification must appear once. Do not remove the persistent history, unread count, dismiss controls or legitimate transient toast behaviour without checking the component ownership.

**Acceptance:** Success, warning and error events each appear once; no duplicate bottom item after repeated events or restart.

## UI-011 — Keep routine application actions out of notification history
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — routine app/wake-word/resume success states are excluded; equivalent unread warning/error events deduplicate for 60 seconds

**Problem:** Routine successful actions such as opening or closing applications are being added to Notifications, alongside repeated warnings for the same unresolved request. This turns the notification centre into an activity log and duplicates ordinary chat feedback.

**Expected:** Keep routine action confirmations in the conversation. Reserve persistent notifications for events that genuinely need attention, such as errors, security/approval requests, background-task completion, important system warnings and voice/microphone failures. Deduplicate repeated equivalent warnings while preserving timestamps, severity, unread state, dismissal and history. Do not suppress actionable failures or approval requests.

**Acceptance:** Event-policy matrix for routine success, recoverable error, repeated warning, approval, background completion and voice failure; verify one event/one notification and correct history/unread behaviour.


## 2026-12-20 — Category 09 UI and notification implementation batch

The notification history is now conversationally accessible through “show my notifications”, “what are my latest notifications”, and severity-filtered requests. \`/notifications\` lists history; \`/notifications errors\` and \`/notifications warnings\` filter it. The read-only Windows toast preference has a separate \`/toast-status\` command and natural-language query (“Are Windows toast notifications enabled?”). History responses use the same SQLite notification store as the Notifications panel and include severity, read/unread state and timestamp. Queries run in the existing broker worker path, not the Qt GUI thread.

The central notification dispatcher suppresses routine application-success, wake-word starting/listening and “VICE actions resumed” status events. Actionable failures/warnings and important background completions remain. Repeated equivalent unread warning/error notifications from the same source are deduplicated for 60 seconds; read or dismissed events may be recorded again, and a toast-dismissed unread record does not reappear as a new toast. Optional Windows toast-provider failure no longer causes a successfully saved local notification to be reported as failed.

The canonical supplied UI was audited for UI-010: it has one five-second transient top-right \`NotificationToast\` and one persistent Notification History dialog. No obsolete duplicate bottom notification renderer exists in the current canonical UI, so no second renderer was introduced or retained. Routine app launch success and wake-word status notifications were removed; failures and reconnect warnings remain.

Regression coverage is in \`tests/test_notification_history_policy.py\`, updated \`tests/test_command_router.py\`, and \`tests/test_ui_notification_contract.py\`.

**Validation:** source/test HEAD `eb352bd76ebf3a1d48a2b82399b24d861808e4ac` passed Tier 1 Fast Run #77 (1,628 tests passed, 14 skipped; compileall passed): https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50556122533. Physical display scaling, multi-monitor and Floating Orb transition acceptance remain separate.


### Category 09 Tier 1 validation closeout — 2026-12-20

- Exact source/test HEAD: `eb352bd76ebf3a1d48a2b82399b24d861808e4ac`.
- Fast validation Run #77: [#50556122533](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50556122533) — **passed**.
- Complete Python regression suite: **1,628 tests run, 1,628 passed, 14 skipped**; compileall passed.
- The first attempt exposed one outdated UI contract expecting a routine application-success notification; the assertion was updated to match the new attention-only policy. The corrected exact-HEAD run passed.
- Windows Tier 2, physical display scaling/multi-monitor and Floating Orb transition acceptance remain separate.
