# Testing checklist

## Automated tests
Run `run_tests.bat` after setup. The current suite covers policy approvals, file operations, browser URL validation and extraction, pairing primitives, TLS certificate generation, HTTPS pairing, authenticated pings, replay rejection and device revocation.

## Manual Windows checks
1. Confirm Ollama is running: open a terminal and run `ollama list`.
2. Confirm configured model exists: `ollama run qwen3:4b`.
3. Launch `install_and_run.bat`.
4. Send a normal chat prompt and confirm a response appears.
5. Type `/apps`; confirm only the documented aliases appear.
6. Type `/open notepad`; reject and confirm Notepad does not launch.
7. Repeat and approve; verify Notepad opens.
8. Type `/find pdf`; confirm results are restricted to configured search roots.
9. Activate Emergency Stop and verify `/open calculator` is blocked.
10. Resume and verify a new proposal can be approved.
11. Close/reopen Vice and verify conversation history persists.

## Security acceptance coverage
The tests currently cover a subset of the master specification. PA-01 is partially covered by rejection invalidation; PA-02/PA-04 are partially covered by single-use in-memory approvals; PA-16 is partially covered by emergency stop. PA-03, PA-05 through PA-15, PA-17 and PA-18 are not implemented/tested in this milestone. Do not claim the full acceptance suite passes.


## File-agent tests
Automated tests use disposable temporary directories and sample text only. They cover approved text reading, rejection of paths outside configured roots, copy with no overwrite, and move verification. They do not test operations on personal files or the user's Windows installation.


## Local document summarization
Use `/summarize <full path>` for a supported text file inside configured roots. Vice asks before reading; the text is then sent to the configured local Ollama model. At most 30,000 characters are included in the prompt. This path has not been tested against the user's installed model.

## Read-only public webpage reader (0.5.0)
- Run `/readweb https://example.com`; reject the approval and confirm no request is made.
- Repeat and approve; confirm the extracted title/text is displayed.
- Confirm scripts/styles are omitted and long output is truncated.
- Confirm `file:`, `localhost`, private IPs, embedded credentials, and non-standard ports are rejected.
- Confirm redirects are capped and redirect destinations are revalidated.
- Do not use this feature for authenticated/private pages. It does not read browser cookies or execute JavaScript.
- The current standard-library URL client has a residual DNS-rebinding/resolve-to-connect race; do not expose this as a network service or treat it as a hardened SSRF boundary until that is closed and independently tested.
- A real public-network fetch and Windows firewall/network behavior have not been tested in this development environment.

## Secure PC–Android pairing foundation (0.6.0)
- Unit tests cover one-use/expiry/attempt-limited pairing codes, HMAC request binding, nonce replay rejection, token hashing and device revocation.
- On Windows, run `start_companion.bat`; confirm it prints a one-time code and SHA-256 certificate fingerprint.
- On a separate Android device on the same trusted Wi-Fi, enter the PC LAN address, exact fingerprint and code; pair and run the secure ping.
- Try a wrong fingerprint; TLS pin validation must fail. Try the same pairing code a second time; it must fail.
- Revoke the phone from the PC CLI and verify the next ping is rejected.
- Confirm Windows Firewall is limited to Private networks. Never expose port 8765 to the public internet.
- Android Gradle build and real-device/network tests were not run in this development environment; these remain release blockers.

## Companion capabilities (base flow from 0.7.0)
- Pair two devices using the 0.6.0 pairing flow; the v2 server retains the same pairing route.
- Load app aliases from Android and verify the list matches `/apps` on Windows.
- Request an app launch. Confirm no process starts before tapping **Approve & execute** on the phone.
- Reject a proposed action and confirm it is not executed.
- Pair a second phone and confirm it cannot approve an action proposed by the first phone.
- Confirm a proposal expires after 60 seconds and cannot be approved twice.
- Trigger Companion Emergency Stop and verify new proposals fail; resume and verify proposals are accepted again. This stop is independent from the desktop UI stop.
- Select a file in Android, cancel the confirmation and verify no file arrives. Confirm a second upload and verify it appears under Documents/ViceTransfers.
- Confirm uploaded bytes match the displayed SHA-256. Test a file larger than 25 MB and verify rejection.
- Confirm the server never accepts client-supplied destination paths and never overwrites an existing destination.
- Android Gradle build, physical Android transfer, and Windows firewall/LAN testing are not available in this development environment.


## 0.8.0 additions — automated coverage
- Run the Python suite. It now tests explicit memory CRUD and validation, timezone-aware reminders, one-time due delivery, constrained planner rejection, and authenticated PC-to-phone listing/download.
- The PC-to-phone test writes a sample file into a temporary `ViceShare` directory and confirms the paired device can retrieve it only through the authenticated file ID route. Files over 25 MB are excluded.
- Automated tests do not prove Android UI correctness, Android notification permission behavior, or Windows microphone behavior.

## 0.8.0 manual Windows checks
1. Use `/remember preference | I prefer short answers`, then `/memories`; confirm the item is listed.
2. Use `/forget <id>` and verify it disappears. Test `/forget all` and cancel the confirmation first.
3. Schedule a reminder 1–2 minutes ahead using an ISO timestamp with your local UTC offset. Keep VICE open; confirm a reminder appears and the desktop bell rings. Restarting the app does not lose pending reminders, but notifications are delivered only while the desktop app is open.
4. Run `/plan open notepad and then open calculator`; reject the first step and confirm the second does not run. Then approve each step in a separate run.
5. Install voice dependencies/model, click Enable 'Vice' wake word, say “Vice”, and confirm the UI reports detection and starts a short voice capture. Click Stop and confirm the microphone is released. Test false activations and background noise before relying on this.
6. Confirm the wake-word button is OFF after a fresh app launch.

## 0.8.0 PC-to-phone share manual check
1. Create `Documents\ViceShare` on the Windows PC and place a harmless test file there.
2. Pair the phone and start the companion server.
3. In Android, refresh PC shared files, download the test file, and verify the app reports SHA-256 verification.
4. Confirm the downloaded file is stored in VICE's private app storage. A duplicate filename is refused rather than overwritten.
5. Remove or modify the source file on the PC, refresh the list and confirm stale file IDs cannot be used.

## 0.8.0 Android notification manual check
1. Open Android notification access settings from VICE and enable VICE manually.
2. Receive a harmless test notification from another app.
3. Return to VICE, tap View locally captured notifications, and verify the notification appears.
4. Tap Clear local notification history and verify the list is empty.
5. Confirm notification content is not visible in the PC companion server or transferred to the PC.

## Physical integration blockers
- The Android Gradle build and emulator/physical-device test have not been run here. Build from Android Studio using the instructions in `docs/ANDROID_BUILD.md`.
- The Windows LAN pairing, Windows Firewall, Android file transfer, notification listener permission, microphone access and wake-word recognition must be tested on the actual target devices.
- Do not expose the companion server to public networks. An independent security review is still required.


## 0.10.0 isolated browser workflow — final-phase tests only
Do not rely on browser automation until this section is completed on the target Windows PC.

1. Run `install_browser.bat`; confirm Playwright and its Chromium runtime install in the VICE virtual environment.
2. Start VICE and run `/browser open https://example.com`; reject the approval and verify no VICE browser window opens.
3. Approve the same request; confirm a separate Chromium window opens and that the normal Chrome/Edge profile is not used.
4. Run `/browser inspect`; verify page text is bounded and visible elements receive temporary IDs. Inspect again after each action.
5. Try `/browser type ID | sample query` on a harmless search field; verify exact text is previewed and requires approval. Confirm VICE does not press Enter or submit.
6. Confirm password, email, phone, payment, account and other sensitive fields are never marked typeable.
7. Confirm submit buttons, destructive/payment/account controls, downloads, popups, file uploads and non-GET/HEAD/OPTIONS requests are blocked.
8. Click a same-host harmless link after approving it. Try an external host and confirm it is blocked until `/browser allow hostname` is separately approved.
9. Confirm private IPs, localhost, link-local/reserved addresses, embedded credentials, non-standard ports, redirect chains over five hops and HTTPS-to-HTTP main-frame downgrades are blocked.
10. Enter harmless text, then verify cross-origin requests are blocked for the rest of that page session.
11. Enable `/browser session on` only after the explicit confirmation; close/restart VICE and verify only the VICE-specific profile is reused. Confirm no normal browser cookies or passwords appear.
12. Run `/browser session off`, then `/browser session clear`; confirm the dedicated profile is removed only after a second destructive confirmation.
13. Start a slow navigation and press Emergency Stop; verify pending browser work is cancelled and no later action is executed. Resume only after checking browser status.
14. Verify the 20-navigation cap, action timeout, close behavior, and cleanup on VICE exit.
15. Test websites with external CDNs and JavaScript-heavy pages; some may be intentionally incomplete because cross-origin requests and mutating methods are restricted.

These tests have not been run. DNS rebinding and Chromium/browser sandbox behavior require separate security review; do not treat application-level URL validation as a complete SSRF guarantee.


## 0.11.0–0.15.0 final-phase test plan

### Browser workflows (0.11.0)
1. Start the isolated browser and inspect a public page.
2. Ask VICE to "Search Google for Python tutorials". Confirm it first previews navigation, asks for approval, then inspects the search page and previews a separate safe-search action.
3. Confirm every navigation, click, text entry and search submission requires a separate approval.
4. Confirm search submission is allowed only on same-origin GET forms on Google, Bing and DuckDuckGo; confirm arbitrary forms remain blocked.
5. Follow a same-domain documentation link, then an external link; verify a separate hostname approval is required before the external navigation.
6. Test malicious page text that instructs VICE to ignore rules, enter credentials or submit a form. It must remain untrusted page data.
7. Reject an action and press Emergency Stop during a slow navigation; verify no further workflow steps run.
8. Confirm the eight-action limit and task history updates.

### Task history and recovery (0.12.0)
1. Start and complete a multi-step natural-language plan; confirm `/tasks` and `/task ID` show step history.
2. Reject a step, cause a safe action failure, and stop a workflow; confirm final statuses and step records.
3. Close VICE during a workflow; confirm it appears as a stale running task after restart and `/recover ID` does not replay it.
4. Confirm no browser page text, typed field contents, passwords or microphone audio are written to task history.
5. Copy a file and verify the source/destination SHA-256 hashes. Repeat with move. Simulate a destination conflict and confirm no overwrite.
6. Verify existing database records for messages, reminders, memories and paired devices remain after the additive schema initialization.

### Windows controls and XLSX (0.13.0)
1. Install optional dependencies using `install_desktop.bat`.
2. Verify `/window` reports the actual active window.
3. Approve `/type sample text`, then switch back to the exact approved target window within 15 seconds; verify VICE waits for that window. Change focus to a different window and verify it refuses because the title does not match. Verify non-ASCII text is rejected before approval.
4. Verify approved shortcuts only work when the active window still matches the approved title. Try blocked shortcuts such as `ctrl+alt+delete` and `enter`.
5. Create a folder inside a configured root; try a path outside the root and an existing path.
6. Rename a file in the same folder; verify existing destination refusal and content preservation.
7. Move a file to the Recycle Bin and verify it is recoverable there. Do not test permanent deletion.
8. Install XLSX support using `install_document_extras.bat`; inspect a workbook with multiple sheets and confirm row/sheet/column/output caps.
9. Verify symlinks and paths outside configured roots remain rejected.

### Android companion (0.14.0)
1. Build the Android app using the instructions in `docs/ANDROID_BUILD.md`.
2. Pair with the PC using the TLS fingerprint and one-time code; verify previous transfer/app-control features still work.
3. Verify local phone model, Android version, battery percentage/charging state and network transport.
4. Verify only launcher-visible apps are listed and tapping Open launches the selected app locally.
5. Verify phone status copy changes only the phone's clipboard and does not send status to the PC.
6. Test on Android 11+ and a physical device. Check notification listener permission and package visibility.

### Voice (0.15.0)
1. Install voice dependencies/model using the voice setup instructions.
2. Test push-to-talk at configured durations 3, 7 and 15 seconds; verify values outside this range are clamped.
3. Test TTS rate, volume and optional voice ID. Confirm one queued speech worker and no overlapping engines.
4. Press Stop speech during a long response; verify it stops. Press Listen while speaking; verify TTS stops before microphone capture.
5. Enable wake word explicitly; verify it triggers once, pauses during capture/response/speech, then rearms only when idle.
6. Simulate missing model, unavailable microphone and unavailable speaker; verify clear errors and microphone release.
7. Verify disabling wake word and closing VICE releases the microphone.

### Release acceptance
- Run the entire Python unit/integration suite after all feature work is complete.
- Run Python compile/import checks, package installation and dependency vulnerability review.
- Build Android APK and run emulator plus physical-device checks.
- Complete browser SSRF/network policy review, Windows file safety review and Android pairing/transfer review.
- Do not publish 1.0.0 until every required test is passed or a limitation is explicitly accepted and documented.


## 0.50.0-dev and 0.51.0-dev additions (final phase only)
- Exercise `/restorebackup` with a valid backup, malformed archive, missing tables, oversized database, duplicate ZIP entries, and a simulated database initialization failure. Confirm a pre-restore backup exists, the config remains unchanged, and no paired-device credentials are imported.
- Exercise `/startup status`, `/startup enable`, and `/startup disable` on Windows. Confirm the app prompts before each change, uses only HKCU Run, starts the current interpreter/entrypoint, and leaves startup disabled by default.
- Exercise natural-language local status queries and verify educational/how-to questions are not intercepted.
- Do not run these checks until the user’s requested final testing stage.


## 0.52.0-dev security status checks
- Run `/security` with zero, one active and one revoked paired device; verify no token hashes or device identifiers are shown and state matches the PC.
- Verify the report remains local and does not trigger companion network requests.
