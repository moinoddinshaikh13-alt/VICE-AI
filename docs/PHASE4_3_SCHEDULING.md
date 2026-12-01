# Phase 4.3 — natural-language reminder scheduling foundation

Implemented:
- Explicit relative time parser for minutes, hours and days.
- Calendar parser for "today at HH:MM" and "tomorrow at 9am".
- ISO timestamps accepted only with an explicit UTC offset.
- Ambiguous, unsupported, invalid, past and over-365-day expressions rejected.
- UI preview includes local time, timezone and reminder text; user confirms before save.
- Reminder text is not interpreted as an action and no workflow is executed.
- Delivery still depends on the VICE desktop app's existing 10-second poll loop; it is not delivered while VICE is closed.

Examples:
- /remind in 20 minutes | Take a break
- /remind tomorrow at 9am | Submit the assignment
- /remind 2026-12-04T09:00:00+05:30 | Appointment

Limitations:
- Calendar expressions use the machine's current local timezone offset. For jurisdictions with daylight-saving transitions, use an ISO timestamp with explicit offset until IANA timezone support is added.
- Existing recurring reminders remain fixed-minute intervals.
- Scheduled multi-step workflows, per-step runtime approvals, durable background execution and missed-run recovery remain later Phase 4 milestones.
