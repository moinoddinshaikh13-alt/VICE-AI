# PySide6 GFG end-to-end acceptance plan

## Scope

Validate the existing GFG scheduled-class runner through the PySide6 interface on the target Windows laptop. This is a device acceptance plan, not a claim that unattended attendance has already passed on a real GFG class.

## Required setup

- Windows user session is signed in at the scheduled class time. WakeToRun cannot power on a fully shut-down PC; verify firmware and Windows power settings support waking from sleep.
- VICE is installed with its shared Python 3.12 environment and the current PySide6 package.
- Run `setup_gfg.bat` from the VICE installation after `install_and_run.bat`. It installs the pinned Playwright/browser runtime, `winotify`, `reportlab`, `soundcard` and `numpy`, then verifies the imports. It does not enable attendance or audio capture.
- For lecture notes only, run `setup_asr_models.bat`, download the selected local ASR model, and confirm `vice.asr.get_asr_status()` reports that engine as ready. Do not enable audio notes until this check passes.
- Windows toast notifications are enabled for unattended attendance.

## Installation and one-time sign-in preparation

1. Run `install_and_run.bat` once to create/update the shared VICE Python environment.
2. Run `setup_gfg.bat` and wait for its dependency and Chromium checks to finish. Restart VICE afterward.
3. Keep automatic attendance and lecture audio disabled during setup and sign-in preparation.
4. Open **GFG Classes** in PySide6.
5. Click **Prepare GFG sign-in** and explicitly approve the separate VICE-only persistent browser profile.
   - VICE prefers the installed Google Chrome browser through Playwright, using only VICE's dedicated profile. If Chrome is unavailable, it falls back to the Playwright Chromium runtime installed by `setup_gfg.bat`; the sign-in result reports which engine was selected. Both paths use the VICE-only profile, pinned loopback proxy, request guard and camera/microphone/screen-capture denial controls. VICE does not attach to your normal Chrome process or import its cookies.
   - The current sign-in policy permits the supported same-origin GFG login flow only. If GFG redirects to Google or another external identity provider, VICE deliberately blocks that redirect and reports that sign-in needs user action; do not bypass the guard or broaden the domain allowlist. External SSO needs a separately reviewed, narrowly scoped implementation.
6. Sign in manually in the VICE browser. VICE must not read, import, store or log the password.
7. Click **Verify sign-in**. Continue only when the state is reported as `DASHBOARD_OR_COURSES`.
8. Save a test schedule with the exact course, class title and timezone-aware start time.
9. Select it and click **Prepare selected class**. This stage must stop at `CLASS_FOUND`; it must not click Join.
10. Click **Close browser / release profile** before enabling unattended attendance.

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
- [ ] Verify browser permission grants are cleared and the in-page camera, microphone and screen-capture API guards are active before Join; deny any native permission prompt that appears.
- [ ] Verify exactly one scoped Join attempt is made and joined state requires independent classroom/session evidence.
- [ ] Verify session monitoring continues at the configured 30–60 second interval.
- [ ] If audio opt-in is enabled, verify WASAPI output loopback opens on the selected speaker, timestamps are preserved, ASR chunks are processed locally, and consent revocation stops capture and discards pending chunks.
- [ ] Verify notes Markdown and PDF are created without overwriting an existing file.
- [ ] For Hindi/Marathi ASR, verify the exported PDF renders Devanagari matras and conjuncts correctly using Nirmala UI or Noto Sans Devanagari with HarfBuzz shaping.
- [ ] Verify capture/browser cleanup and a completion or needs-user-action notification.

## Mandatory negative tests

- [ ] With automatic attendance disabled, the wake task shows a reminder only and never opens or joins the class.
- [ ] With persistent sign-in unavailable, class discovery ambiguous, or privacy verification uncertain, the runner stops and reports `NEEDS_USER_ACTION`.
- [ ] A Join click without independent joined-state evidence is not reported as attendance success and is never repeated automatically.
- [ ] Browser permission grants remain cleared and the camera/microphone/screen-capture API guards remain active before and after joining; any native permission prompt is denied.
- [ ] No poll, quiz, answer or other assessment interaction is attempted.
- [ ] With audio permission or user opt-in absent/revoked, no loopback audio is captured or transcribed.
- [ ] Browser/audio recovery is bounded to three attempts; uncertain recovery never creates another Join attempt.
- [ ] A class-end signal must be explicit; reaching the maximum monitoring duration is not treated as completion.

## Evidence to retain

Record the VICE version/commit, schedule ID, workflow run ID, sanitized state transitions, Windows task registration result, privacy verification result, audio opt-in state, note/PDF paths, cleanup result and notification result. Do not retain passwords, cookies, complete lecture recordings or raw audio chunks.

## Release gate

Do not mark GFG complete until the Windows device tests above pass with a real scheduled class or a controlled test class. CI and mocked unit tests are necessary but do not replace browser, Windows Task Scheduler, WASAPI loopback, ASR and PDF acceptance on the target laptop.
