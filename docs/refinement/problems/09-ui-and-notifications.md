# Category 09 — UI, Chat Experience and Notifications

**Status:** RECORDED / AUDIT REQUIRED  
**Priority range:** P1–P2  
**Problem IDs:** UI-001…UI-011

## Desired experience

The canonical supplied PySide6 interface should feel coherent, responsive and consistent with the assistant's actual state. Do not replace it with legacy Tkinter or another experimental UI.

## UI-001 — Canonical supplied UI only
**Priority:** P0 · **Status:** RECORDED

**Expected:** Normal startup continues through `launch_vice.py` and `vice.supplied_ui.main`. Legacy modules may remain for compatibility but must not silently become normal startup.

**Acceptance:** Clean package startup/import contract proves canonical entry point.

## UI-002 — Chat response lifecycle
**Priority:** P1 · **Status:** RECORDED

**Expected:** Clear states for sending, streaming, thinking, action proposal, waiting approval, executing, verified completion, partial failure and cancellation. No stale response insertion into a deleted/switched chat.

**Acceptance:** UI lifecycle and asynchronous race tests.

## UI-003 — Natural action feedback
**Priority:** P1 · **Status:** RECORDED

**Expected:** Translate structured action results into concise conversational feedback. Do not expose internal control metadata such as `TASK_PLAN:` to users.

**Acceptance:** Every action result type maps to readable, truthful UI and voice feedback.

## UI-004 — Orb and app-launch transition
**Priority:** P2 · **Status:** RECORDED

**Expected:** Preserve approved movable/resizable floating Orb concept and smooth app transition where implemented. Keep controls accessible and avoid losing the assistant window.

**Acceptance:** Display scaling, multi-monitor, focus and restore tests.

## UI-005 — Notifications
**Priority:** P1 · **Status:** RECORDED

**Expected:** Persistent notification history, readable in-app list, unread count, close/dismiss, expected toast duration and accessible notification control. Distinguish Windows toast preference from VICE notification history.

**Acceptance:** Notification creation, history, unread, dismiss, expiry, restart and Windows toast preference tests.

## UI-006 — Notification and reminder capability consistency
**Priority:** P1 · **Status:** RECORDED

**Problem:** A `/notifications` path may report Windows toast preference rather than retrieve notification history.

**Expected:** Separate “show my notifications” from “are Windows toast notifications enabled?”; each should do what its wording says. Conversational queries must read from the same authoritative notification service/store used by the Notifications section and return actual title, message, timestamp and severity. Support latest notification, recent notifications, errors and last warning queries; do not claim notification history is unavailable when it exists.

**Acceptance:** Natural-language intent tests and command tests for latest/recent notification, severity filters, empty history, persistence and unavailable storage; displayed results must match the Notifications section.

## UI-007 — Responsive and accessible layout
**Priority:** P2 · **Status:** RECORDED

**Expected:** No overlap, clipped content, disappearing response panels or unusable controls at supported window sizes and display scaling. Keyboard navigation and readable status labels.

**Acceptance:** UI automation/screenshot checks across resolutions and scaling.

## UI-008 — Honest live status indicators
**Priority:** P1 · **Status:** RECORDED

**Expected:** Model, microphone, wake word, scheduler, browser and emergency stop indicators reflect actual service state, not button selection or stale booleans.

**Acceptance:** State transition tests and hardware checks where necessary.

## UI-009 — Chat management and workspace continuity
**Priority:** P2 · **Status:** RECORDED

**Expected:** Search, select, rename, delete and scroll chats consistently. Switching chat must not redirect active asynchronous responses or action approvals.

**Acceptance:** Chat CRUD and in-flight request tests.

## UI-010 — Remove the obsolete duplicate bottom notification renderer
**Priority:** P2 · **Status:** RECORDED

**Problem:** The Notifications section is working, but the same notification is also rendered in a separate obsolete area at the bottom of the VICE interface.

**Expected:** Keep the working Notifications section and remove only the duplicate bottom rendering path/container. A notification must appear once. Do not remove the persistent history, unread count, dismiss controls or legitimate transient toast behaviour without checking the component ownership.

**Acceptance:** Success, warning and error events each appear once; no duplicate bottom item after repeated events or restart.

## UI-011 — Keep routine application actions out of notification history
**Priority:** P1 · **Status:** RECORDED

**Problem:** Routine successful actions such as opening or closing applications are being added to Notifications, alongside repeated warnings for the same unresolved request. This turns the notification centre into an activity log and duplicates ordinary chat feedback.

**Expected:** Keep routine action confirmations in the conversation. Reserve persistent notifications for events that genuinely need attention, such as errors, security/approval requests, background-task completion, important system warnings and voice/microphone failures. Deduplicate repeated equivalent warnings while preserving timestamps, severity, unread state, dismissal and history. Do not suppress actionable failures or approval requests.

**Acceptance:** Event-policy matrix for routine success, recoverable error, repeated warning, approval, background completion and voice failure; verify one event/one notification and correct history/unread behaviour.
