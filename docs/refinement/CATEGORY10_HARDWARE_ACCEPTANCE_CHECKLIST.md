# Category 10 — Target-device acceptance checklist

**Status:** Required before Category 10 can be closed. CI is not physical-device acceptance.

**Latest comprehensive source/test milestone:** `90d90da8f84bf57bb861c915183d632bdfff9a11`  
**Comprehensive CI:** [Run #50594024962 — 13/13 jobs passed](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50594024962)  
**Latest Phase 1 test package:** artifact ID `17352688831`; inner package SHA-256 `53068d1e86ae4da000a39ca647367147400d69e9feb746dc1359af28aa7ecf35`; outer artifact SHA-256 `728724966431fda73062e67ed12d765e03aaffae44d662c0f0fbc56696065a6f`. The package smoke passed 1,651 tests (14 skipped). This is not a final release candidate.

## 1. HP Victus — Windows Hello

Record the exact Windows version/build using `winver` before testing. The user's previously recorded build family is 26300; a public report on 26300.9711 describes an `E_NOINTERFACE` result for the desktop interop interface, but another independent unpackaged test succeeded. Treat the result as unresolved until tested on this exact device.

- [ ] Confirm Windows Hello PIN or biometric sign-in is configured in Windows Settings.
- [ ] Launch VICE normally in the interactive desktop session.
- [ ] Run an ordinary low-impact action (minimize/restore a window or change volume). Confirm no additional Windows Hello prompt appears.
- [ ] In a disposable test folder, propose a sensitive/destructive action against a disposable test file. Confirm VICE asks for its normal explicit approval first and then displays the Windows Hello system prompt.
- [ ] Complete Windows Hello verification. Confirm only the exact approved action executes once.
- [ ] Repeat and cancel the Windows Hello prompt. Confirm the action does not execute.
- [ ] Repeat with Emergency Stop while the prompt is pending. Confirm the proposal is invalidated and no action executes.
- [ ] If VICE reports `interface_unavailable`, `NotConfiguredForUser`, `DisabledByPolicy`, timeout or any native error, record the status and stop. Do not bypass the step-up or substitute a weaker confirmation.
- [ ] Confirm no PIN, biometric template or credential material is written to VICE logs/config/database.

## 2. HP Victus — sleep/resume and network transitions

Use a non-sensitive browser page and do not leave a payment, message or form submission pending.

- [ ] Start VICE voice capture and verify the selected Windows Core Audio endpoint.
- [ ] Suspend/resume Windows. Confirm capture re-synchronizes and the microphone control remains responsive.
- [ ] Disconnect/reconnect the active Wi-Fi adapter or move between two trusted networks.
- [ ] Renew the DHCP address and exercise a default-route change where safe.
- [ ] Confirm VICE debounces the interface/address/route notification, refreshes local model discovery and browser-session status, and does not reload the current page or replay an upload/form/action.
- [ ] Perform a new, explicit browser navigation after connectivity returns and confirm the browser can establish a fresh connection.
- [ ] Confirm the paired companion can reconnect using the configured private-network policy; do not widen the server bind address or firewall scope for testing.

## 3. HP Victus — REL-012 long-session responsiveness

- [ ] Leave VICE running for a representative extended session.
- [ ] Repeat microphone and Neural Orb start/stop interactions, including at least 25 consecutive cycles.
- [ ] Exercise wake-word, push-to-talk, TTS interruption, notification dismissal, reminder updates and chat switching.
- [ ] Disconnect/reconnect the selected headset and switch the Windows default input endpoint.
- [ ] Run a backup/restore or other serialized database operation in a disposable test profile while monitoring UI responsiveness.
- [ ] Confirm the Qt event loop remains responsive, controls remain connected, worker errors recover visibly, and no stale worker callback mutates a newer chat/session.
- [ ] Record duration, device/driver details, any UI stall and sanitized logs. Do not retain complete voice recordings unless explicitly authorized.

## 4. Poco X6 Pro — Android companion acceptance

- [ ] Install the exact companion APK from the validated package/build.
- [ ] Pair and verify the P-256 step-up public key registration.
- [ ] Approve a test PC action with strong biometric authentication; verify the action/device/fingerprint-bound challenge.
- [ ] Reject/cancel a prompt and confirm no PC action executes.
- [ ] Verify three invalid signatures cancel the pending proposal.
- [ ] Verify notification history decrypts only after strong biometric authentication and hides after the 60-second window.
- [ ] Verify biometric enrollment changes invalidate the protected key without silently deleting encrypted history.
- [ ] Verify unpair/revoke invalidates the PC token and pending device-scoped actions.

## 5. Database encryption — explicit migration gate

- [ ] Keep active Windows database encryption OFF until a separately approved migration plan is executed.
- [ ] Create and verify an encrypted recovery backup.
- [ ] Close all VICE processes and inspect WAL/SHM state.
- [ ] Migrate a disposable copy first; compare SQLite integrity, schema, table/row counts and configuration.
- [ ] Test restore, key loss and rollback on the disposable copy.
- [ ] Only after all checks pass, obtain explicit user approval before changing the live database setting or migrating live data.

## 6. Independent security review and release closeout

- [ ] Have an independent reviewer examine the Windows Hello COM boundary, Android Keystore/biometric flow, action approval provenance, network exposure, database migration/recovery and deletion semantics.
- [ ] Record findings, severity, remediation commit and retest evidence.
- [ ] Run Tier 3 against the exact final release-candidate SHA; inspect the manifest, package checksum, dependency audit/SBOM and clean-install/upgrade behavior.
- [ ] Close Category 10 only when every applicable physical/security gate above has recorded evidence. Do not infer device acceptance from GitHub Actions.

## Safety boundaries

- Do not use real user files, accounts, messages, payment methods or personal voice recordings in these tests.
- Do not disable Windows Hello, Emergency Stop, PolicyBroker checks, firewall protections or privacy safeguards to make a test pass.
- Do not enable active database encryption or migrate the live database without explicit approval and a verified recovery plan.
- No paid service, hosted API, telemetry or automatic external-network retry is introduced by this acceptance procedure.
