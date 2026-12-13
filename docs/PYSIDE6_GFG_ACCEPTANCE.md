# PySide6 GFG end-to-end acceptance plan

## Scope

Validate the existing GFG scheduled-class runner through the PySide6 interface on the target Windows laptop. This is a device acceptance plan, not a claim that unattended attendance has already passed on a real GFG class.

## Required setup

- Windows user session is signed in at the scheduled class time. WakeToRun cannot power on a fully shut-down PC; verify firmware and Windows power settings support waking from sleep.
- VICE is installed with its shared Python 3.12 environment and the current PySide6 package.
- GFG optional dependencies are installed: Playwright/browser runtime, `winotify`, `reportlab`, `soundcard` and `numpy` when lecture audio is separately opted in.
- The selected local ASR engine/model is downloaded and passes `vice.asr.get_asr_status()`.
- Windows toast notifications are enabled for unattended attendance.

## One-time sign-in preparation

1. Open **GFG Classes** in PySide6.
2. Click **Prepare GFG sign-in** and explicitly approve the separate VICE-only persistent browser profile.
3. Sign in manually in the VICE browser. VICE must not read, import, store or log the password.
4. Click **Verify sign-in**. Continue only when the state is reported as `DASHBOARD_OR_COURSES`.
5. Save a test schedule with the exact course, class title and timezone-aware start time.
6. Select it and click **Prepare selected class**. This stage must stop at `CLASS_FOUND`; it must not click Join.
7. Click **Close browser / release profile** before enabling unattended attendance.

## Explicit opt-ins

- Enable **Windows WakeToRun**. Confirm the least-privilege per-user task registration and verify the saved future class has a registered task.
- Enable **Automatic attendance** only after the VICE profile is verified and released, required notification/PDF dependencies are present, and the user confirms the course/platform permits automated attendance.
- Keep **Lecture audio notes** off unless the course/provider permits audio processing and the user explicitly opts in. The separate audio confirmation must explain that loopback captures all output-device audio, not only the GFG tab. It must never use a microphone or retain a complete recording.

## Real-device acceptance sequence

- [ ] Save a test schedule using the exact displayed course/class title and local timezone offset.
- [ ] Confirm the WakeToRun task exists for the exact schedule ID and start instant.
- [ ] Put Windows to sleep (not shutdown) and verify the PC wakes only if supported by the laptop/firmware power configuration.
- [ ] Verify the scheduled helper opens the VICE-only persistent profile and reaches the correct GFG account.
- [ ] Verify My Courses, exact course, class title, date and time before any Join attempt.
- [ ] Verify camera, microphone and screen-capture permission prompts are denied and the in-page media guard is active before Join.
- [ ] Verify exactly one scoped Join attempt is made and joined state requires independent classroom/session evidence.
- [ ] Verify session monitoring continues at the configured 30–60 second interval.
- [ ] If audio opt-in is enabled, verify WASAPI output loopback opens on the selected speaker, timestamps are preserved, ASR chunks are processed locally, and consent revocation stops capture and discards pending chunks.
- [ ] Verify notes Markdown and PDF are created without overwriting an existing file.
- [ ] Verify capture/browser cleanup and a completion or needs-user-action notification.

## Mandatory negative tests

- [ ] With automatic attendance disabled, the wake task shows a reminder only and never opens or joins the class.
- [ ] With persistent sign-in unavailable, class discovery ambiguous, or privacy verification uncertain, the runner stops and reports `NEEDS_USER_ACTION`.
- [ ] A Join click without independent joined-state evidence is not reported as attendance success and is never repeated automatically.
- [ ] Camera/microphone/screen-capture permission denial remains enforced before and after joining.
- [ ] No poll, quiz, answer or other assessment interaction is attempted.
- [ ] With audio permission or user opt-in absent/revoked, no loopback audio is captured or transcribed.
- [ ] Browser/audio recovery is bounded to three attempts; uncertain recovery never creates another Join attempt.
- [ ] A class-end signal must be explicit; reaching the maximum monitoring duration is not treated as completion.

## Evidence to retain

Record the VICE version/commit, schedule ID, workflow run ID, sanitized state transitions, Windows task registration result, privacy verification result, audio opt-in state, note/PDF paths, cleanup result and notification result. Do not retain passwords, cookies, complete lecture recordings or raw audio chunks.

## Release gate

Do not mark GFG complete until the Windows device tests above pass with a real scheduled class or a controlled test class. CI and mocked unit tests are necessary but do not replace browser, Windows Task Scheduler, WASAPI loopback, ASR and PDF acceptance on the target laptop.
