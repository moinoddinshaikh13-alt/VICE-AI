# Phase 4.3 — natural-language reminder scheduling foundation

Implemented:
- Explicit relative time parser for minutes, hours and days.
- Calendar parser for "today at HH:MM" and "tomorrow at 9am", with an optional IANA timezone suffix (for example, "tomorrow at 9am America/New_York").
- IANA timezone rules use the pinned tzdata package on Windows when system zoneinfo data is unavailable.
- Nonexistent spring-forward wall times and ambiguous fall-back wall times are rejected; the user must choose a valid time or provide an ISO timestamp with an explicit UTC offset.
- ISO timestamps accepted only with an explicit UTC offset.
- Ambiguous, unsupported, invalid, past and over-365-day expressions rejected.
- UI preview includes local time, timezone and reminder text; user confirms before save.
- Reminder text is not interpreted as an action and no workflow is executed.
- Reminder delivery still depends on the VICE desktop app's existing 10-second poll loop; reminder notifications are not delivered while VICE is closed.

Examples:
- /remind in 20 minutes | Take a break
- /remind tomorrow at 9am | Submit the assignment
- /remind tomorrow at 9am America/New_York | Submit the assignment (explicit timezone)
- /remind 2026-12-04T09:00:00+05:30 | Appointment

Limitations:
- Calendar expressions without a timezone suffix use the machine's current local timezone. Add an IANA timezone suffix when a named region's DST rules must be applied.
- Existing recurring reminders remain fixed-minute intervals.
- Saved multi-step workflow definitions now support 1–5 allowlisted steps, manual/one-time/interval schedules, explicit enablement, run-now, per-step PolicyBroker approval and durable task-run history. Saved workflow schedule inputs currently require explicit-offset ISO timestamps; they do not yet accept the reminder parser's IANA natural-language syntax.
- An opt-in Windows background worker can queue due workflow approvals while the main window is closed, persist pending approvals across restart and show a generic count notification. It never executes workflow actions; the user must reopen VICE and approve each step.
- Cross-process manual/scheduled overlap guarantees, worker sleep/resume/crash acceptance and complete missed-run recovery remain open.
