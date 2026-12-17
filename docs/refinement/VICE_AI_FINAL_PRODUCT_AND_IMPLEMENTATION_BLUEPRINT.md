# VICE AI — Final Product and Implementation Blueprint

**Document type:** Research synthesis and proposed product/engineering blueprint  
**Status:** PROPOSED FOR USER REVIEW — NOT IMPLEMENTATION AUTHORIZATION  
**Prepared:** 18 December 2026  
**Repository:** moinoddinshaikh13-alt/VICE-AI  
**Planning branch:** feature/vice-complete-refinement  
**Planning baseline HEAD reviewed:** c80821322fa96c3f301c9fce936069fa50621e16  
**Application source baseline:** vice-v1-latest-ui-upload at fa592135329b3f630cceef2c537140ab28e1daf8

> This document finalizes the research synthesis and recommended sequence before application implementation. It does not authorize source-code changes, tests, configuration changes, dependency installation, model downloads, database migration, permission changes, CI execution, branch integration or release publication. Those actions require the user's explicit approval.

---

## 1. Executive decision

VICE should continue as the existing local-first Windows personal assistant with its existing Android companion. It should not be rebuilt, replaced by another desktop framework, split into separate assistants, or expanded through a second unrestricted agent/tool loop.

The strongest direction is to make the existing system more coherent and dependable through a small number of shared, typed services:

1. One conversational orchestration path for typed chat and voice.
2. One authoritative capability/readiness registry.
3. One deterministic action broker and risk policy for Windows actions.
4. One verified workflow coordinator for modes and long-running tasks.
5. One shared conversation/task identity model, with explicit opt-in cross-device continuity.
6. One versioned, authenticated Windows–Android protocol.
7. One data-protection and retention model covering databases, backups, logs, temporary audio, notifications and exports.

Natural-language intelligence may interpret, clarify and propose. It must never authorize itself. Deterministic policy, current user intent, target revalidation, approval and verified postconditions remain the authority for computer and phone actions.

**Priority order:** privacy/security and truthful behavior first; then core assistant correctness; then broad Windows/voice capability reliability; then Android utilities and workflow/UI completion; finally performance, packaging and release acceptance. Windows and Android remain one coordinated workstream throughout.

## 2. Research and evidence used

This blueprint consolidates:

- The complete VICE master working document and refinement tracker.
- The 11 categorized problem files and the previous-test findings report.
- The Phase 1, Phase 2, Phase 3 and comprehensive final source-level audits.
- The recorded reviews of personal-agent architecture, Roamies and OpenUltron.
- Current repository workflow definitions, Android Gradle configuration, manifest, README and CURRENT_STATE.
- Current official Ollama, Android, Microsoft and Gradle documentation listed in Section 13.

### Repository state verified for this planning pass

- The refinement branch is at c80821322fa96c3f301c9fce936069fa50621e16.
- A GitHub comparison against source baseline fa592135329b3f630cceef2c537140ab28e1daf8 shows the refinement branch 65 commits ahead and 0 behind. The compared additions are planning, audit, research, tracker and requirements documentation; no application source changes were introduced by those commits.
- The current refinement HEAD has no associated push workflow run or status checks.
- The current validation workflow targets main, feature/vice-reliability-release-candidate and vice-v1-latest-ui-upload; it does not target feature/vice-complete-refinement. The current workflow definition does not contain an Android Gradle build job.
- Historical evidence must be preserved accurately: run #768 (push) and run #769 (pull request) completed successfully on older commit 617421aeff682d84276d47173c56f947fe9ebefe. The run #769 job list includes an Android companion debug build and unit tests. This proves that an earlier revision had a successful Android CI job; it does not validate the current refinement HEAD or prove that the current workflow still contains that job.
- The separate VICE v10 UI run #1168 was on older source commit 861288f2ed31012418caad10364aa62ada1d33e0. It is not current-refinement or Android device acceptance.

### Evidence boundaries

The comprehensive audit was source-level. It did not run tests, build the current Android app, execute a current-SHA dependency scan, inspect the user's live database or keys, test real Windows ACL/DPAPI state, perform hostile-LAN testing, or operate the HP Victus/Poco X6 Pro. No security certification is claimed. These remain explicit acceptance tasks.

## 3. Complete requirements inventory

The existing catalogue contains 118 recorded problem entries across 11 categories. The count is the current documented inventory, not a claim that every possible defect has been discovered.

| Category | IDs | Entries | Scope |
|---|---|---:|---|
| Conversational intelligence | CONV-001…009 | 9 | Natural, relevant, concise, honest responses; useful follow-ups; consistent Chat/Voice behavior |
| Language and intent | LANG-001…011 | 11 | Typos, ASR errors, Hinglish, intent classification, entity resolution, exact-content preservation |
| Context and memory | CTX-001…011 | 11 | Follow-ups, pronouns, clarification state, corrections, chat isolation, explicit memory, retry |
| Capability awareness | CAP-001…008 | 8 | Actual capability, connection, readiness, permission, model and result truth |
| Action planning and safety | ACT-001…010 | 10 | Typed outcomes, provenance, risk-based approvals, postconditions, cancellation, truthful results |
| Windows desktop control | DESK-001…015 | 15 | App discovery, exact identity, windows, files, known folders, media, wireless, Gaming launch |
| Voice and audio | VOICE-001…010 | 10 | Shared capture, Core Audio, wake word, ASR, TTS, interruption, language coverage, long sessions |
| Modes and workflows | MODE-001…011 | 11 | Standard, Gaming, Work, Study, Coding, Relax, transitions, restoration and scheduler |
| UI and notifications | UI-001…011 | 11 | Canonical PySide6 UI, response lifecycle, Orb, notification center, history, responsiveness |
| Reliability, privacy and release | REL-001…012 | 12 | Threads, cancellation, recovery, security, data, dependencies, packaging, CI and documentation |
| Self-interface control | SELF-001…010 | 10 | VICE controlling its own settings, panels, chats, modes, voice, Orb and window state |
| **Total** | | **118** | |

The previous test examples are regression fixtures, not the complete scope. In particular, application recognition must be measured across broad and unseen installed-app inventories. Do not patch only the named examples.

The Android companion requirements are additional cross-platform scope: secure pairing, shared conversation/task context, on-demand notifications, alarms/timers, DND, user-mediated SMS/WhatsApp, phone-call handoff, and research into call-control limits.

## 4. Product definition and non-negotiable requirements

### 4.1 One VICE assistant

- One assistant identity, one coherent conversation model and one shared Chat/Voice decision path.
- Modes are desktop environment workflows, not separate bots, personalities or duplicated chat products.
- Voice remains available while any mode is active.
- Android is a companion surface for the same assistant, not a second unrelated chatbot.
- Cross-device history sharing is explicit and authenticated; do not silently merge all phone and desktop history.

### 4.2 Privacy, security and cost

- Local processing and storage by default. No hosted LLM, paid API, mandatory subscription or cloud fallback.
- No silent telemetry, analytics, data harvesting or automatic forwarding of phone notifications.
- External browsing and user-approved downloads are visible, explicit actions, not hidden inference fallback.
- Encrypt sensitive data at rest, including databases, backups, notification content and sensitive temporary stores.
- Use Windows DPAPI/ACL and Android Keystore appropriately; protect transport with TLS and certificate pinning.
- Provide revocation, least privilege, replay protection, per-device quotas, retention and deletion controls.
- Use risk-based step-up user verification for sensitive access/actions; harmless reversible UI actions must not receive unnecessary approval prompts.
- Fail closed on authentication failure, certificate mismatch, ambiguous target, expired approval, unsupported protocol, unsafe path and uncertain high-impact action.
- Never claim absolute zero leakage. Verify egress, storage, permissions, logs, backups, temporary files and package contents; document residual risk.

### 4.3 Truthful operation

Every capability must distinguish:
- implemented in source;
- exposed in the current interface;
- configured/connected;
- ready now;
- permitted by policy;
- requested;
- dispatched;
- accepted by an API or OS;
- completed and verified.

A process launch, intent handoff, button click or accepted request is not automatically proof of completion.

### 4.4 Preserve existing working architecture

Keep the supplied PySide6 UI and launcher as canonical. Reuse the existing action broker, resolver, Core Audio capture owner, database, scheduler, notification service and Android companion. Refactor or replace a component only when source evidence shows that the current design is the root cause or cannot meet the requirement. Before replacement, map callers, data contracts, persisted state, lifecycle, platform constraints and rollback.

## 5. Target architecture

This is a logical architecture, not a demand to create a new set of classes or services. First map the existing code to these responsibilities; add or refactor only where a real gap exists.

### 5.1 Shared conversational orchestration

A single request path should handle both typed chat and voice:

1. Preserve the original user text/audio transcript and identify the input surface.
2. Perform bounded language normalization for intent only. Do not rewrite message bodies, code, URLs, paths, contact names or other exact payloads.
3. Resolve current conversation context and any active clarification.
4. Classify the request into a typed outcome: conversation, factual answer, capability question, action proposal, clarification, correction, cancellation, unsupported capability, unavailable service, policy blocked or error.
5. Use deterministic fast paths for simple local facts and unambiguous supported actions where they are demonstrably reliable.
6. Use the model for natural language interpretation and complex reasoning within a constrained schema.
7. Pass every side effect through the existing deterministic policy/broker and operation-specific executor.
8. Verify the operation's postcondition and persist its result.
9. Compose a natural response from verified facts. Voice may be shorter, but the decision and truth must match Chat.

The planner's unsupported result must not automatically become a generic failure. If a supported action is missing a detail, ask one concise clarification. If a capability is genuinely unsupported or unavailable, explain that exact reason. Do not turn conversational context or model suggestions into permission.

### 5.2 Typed clarification and reference state

For a pending clarification, retain a conversation-scoped record containing the original request, missing slot, stable candidate IDs, user-visible descriptions, expiry and state. A short answer such as “the second one” fills only the outstanding slot. Then revalidate the candidate, request provenance and policy. Consume the clarification once. Invalidate it on cancellation, timeout, new unrelated request, chat switch, inventory change or superseding correction.

Conversation history and summaries are context only. They never grant authorization.

### 5.3 Capability registry and runtime truth

Create one authoritative structured capability description (or extend the existing capability service) that records interface availability, configuration, live readiness, permission requirements, policy class, supported inputs and verification method. UI, help text, system prompt, mode descriptions and dispatch should derive from the same facts. State that can change—model, microphone, scheduler, pairing, emergency stop—must be refreshed or timestamped.

### 5.4 Action lifecycle and idempotency

Use typed operation outcomes and stable operation/task IDs. Record plan version, target identity, policy decision, approval state, dispatch state, verification state and terminal result. On timeout or crash, reconcile the real world before retrying. Never blindly repeat a file move, message send, launch or other non-idempotent side effect.

Keep current one-use, action-bound approval fingerprints and emergency-stop behavior. Define low/medium/high risk by effect, reversibility, privacy and external impact—not by whether the request came from voice or chat.

### 5.5 Workflow coordinator

Modes and durable tasks should use a common workflow lifecycle with preconditions, ordered steps, checkpoints, cancellation, postcondition verification, rollback and recovery. Reuse the existing scheduler and worker abstractions. Do not add a second scheduler, unrestricted ReAct loop, cloud worker or new task framework unless the existing one is proven insufficient.

### 5.6 Windows–Android protocol

Keep the PC as the local authority for desktop actions and, where selected, persistent conversation history. Use a versioned API contract, authenticated paired-device identity, TLS fingerprint pinning, HMAC/replay defense, per-device rate limits, revocation, bounded request/file sizes and explicit user consent for shared data. Pairing and certificate pinning alone are not ongoing step-up authentication.

The default remains PC loopback. Android access requires explicit private-LAN enablement and a restricted firewall rule. No router port forwarding, public listener or cloud relay is part of this blueprint.

## 6. Research decisions by capability

### 6.1 Qwen3 4B and Think behavior

**Decision:** Keep the user's selected Qwen3 4B model stable. Do not switch between qwen3:4b and a separate instruct model just to change thinking behavior. Do not download or replace models.

Ollama's current API supports a boolean think parameter for thinking-capable models. The intended mapping is:
- Quick: same selected model, think=false, with a deliberately bounded response budget.
- Think: same selected model, think=true.
- Auto: an explicit separate policy state that selects whether thinking is enabled for a request. It must never be silently substituted for the user's explicit Think OFF state.

If the user prefers only a Think switch, OFF must map directly to think=false and ON to think=true; Auto can remain a separate optional mode rather than being hidden behind OFF.

Before implementation, query the installed model's local /api/show metadata, confirm the model advertises supported thinking values, send controlled /api/chat requests and inspect the actual payload/result. If the installed tag does not support the expected control, report that limitation instead of switching models. Benchmark latency, response quality and VRAM on the HP Victus before changing context or resource defaults.

### 6.2 Windows application discovery and desktop control

**Decision:** Improve the generic inventory and identity pipeline, not a growing hardcoded list.

- Audit supported discovery sources and coverage: Start Menu shortcuts, registered applications/App Paths, installed package identities, per-user and machine-wide installs, and explicitly configured portable-app roots.
- Preserve publisher, package identity, canonical executable/shortcut target, install source and freshness.
- Classify target types: application, folder, document, installer, maintenance shortcut, command shell, game launcher and distinct application variant.
- Deduplicate only when canonical identity proves two entries are the same target.
- Rank exact names/aliases and trustworthy metadata ahead of fuzzy similarity. Ask when candidates remain ambiguous.
- Keep a stable candidate identity through clarification, launch and verification. Never select the first result by inventory order.
- Use Windows known-folder APIs for Pictures, Documents, Downloads, Desktop and Videos; do not construct paths from guessed usernames.
- Route ordinary close/minimize/restore/focus operations through the existing window broker and risk policy. Exact, explicit, reversible actions should not trigger redundant high-risk approval. Preserve unsaved-work and ambiguity safeguards.
- Verify the actual process/window/folder after launch or navigation.

### 6.3 UI Automation and screen understanding

**Decision:** UI Automation is a targeted capability candidate behind the existing WindowsActionBroker, not a second automation framework.

Use deterministic Win32/application APIs first where reliable. Where a gap remains, evaluate UI Automation control patterns (Invoke, Value, Selection, Toggle, Expand/Collapse, Focus) with fresh observation, bounded trees and stable window/control identity. UIA trees are dynamic; cached element references must expire after transitions. Re-resolve and verify before acting. UI text is untrusted content, never instructions.

Use screenshots/OCR only when the user explicitly asks for screen understanding or a specific selected region. No continuous screen capture by default. Do not assume the existing Qwen3 4B text model is a vision model. Microsoft Windows.Media.Ocr has package-identity requirements for desktop apps; VICE's current source-package workflow must not assume that API is directly available without a packaging decision. Compare local OCR options only if a demonstrated UIA gap requires them.

### 6.4 Voice and audio

**Decision:** Preserve the existing Windows Core Audio endpoint resolver and single microphone owner.

- Wake word and push-to-talk use the same endpoint identity and capture coordinator.
- Trace the exact Sherpa bytes-like exception at the capture/conversion/inference boundary on the target PC. Do not guess a fix or replace the audio stack.
- A listener is Ready only when the stream is actually open and valid frames are arriving.
- Separate wake-word enabled, listener alive, stream open, frames flowing, push-to-talk active, ASR, generation and TTS states.
- Reconnect is bounded, idempotent and observable; no duplicate streams or contradictory Ready/reconnect notifications.
- Faster-Whisper and all ASR providers must be installed-cache-only by default. Downloads are separate, explicit user-approved setup actions.
- Benchmark existing installed ASR providers on the same English, Hindi and Hinglish corpus, with accents/noise/technical terms; measure WER/CER, latency, CPU/RAM and recovery. Do not download Parakeet or replace a model without approval.
- Keep audio temporary files in a controlled location with restrictive ACLs, short retention and crash-safe stale-file cleanup.
- Stop Speech and Emergency Stop must remain immediate and usable. Voice output should not read raw code, URLs or paths unnecessarily, while the full transcript remains intact.

### 6.5 Modes and self-interface control

Modes remain workflows over shared services and one assistant identity:

| Mode | Intended workflow |
|---|---|
| Standard | General conversation and supported everyday PC control; safe default |
| Gaming | Validate selected game, checkpoint eligible work, pause only appropriate background tasks, unload/release model resources when safe, launch and verify game, then perform the approved VICE/Orb transition |
| Work | Open the selected ChatGPT surface and VS Code, arrange a configurable side-by-side layout where supported, and restore prior layout on exit |
| Study | Activate focus workflow and preserve timer state across entry, pause, resume, switching and restart |
| Coding | Prepare selected development tools and project context; detect missing tools but do not install without approval |
| Relax | Apply a configurable power profile, open Videos/media location and use only installed, observable players; restore prior settings on exit |

Every mode needs entry, active, exit, failure and recovery states. Never close VICE merely because a launcher accepted a request; verify the game window first. Preserve the approved movable/resizable floating Orb and app-transition behavior. VICE should remain recoverable while the main window minimizes and the Orb stays available.

Self-interface commands should use typed Qt/controller methods and signals/slots, not arbitrary coordinate clicks or model-generated scripts. UI changes run on the Qt main thread. VICE should be able to open its own Settings, Notifications, Recent Chats, voice controls and supported panels, and verify the actual state change.

### 6.6 Notifications

Maintain one authoritative notification store and one visible Notifications section:
- transient toast behavior remains short-lived (the requested five-second presentation) with a close control;
- persistent history is for important warnings, approvals, background completion and actionable errors;
- routine successful app open/close actions remain in chat, not persistent notification history;
- equivalent repeated warnings are deduplicated;
- conversational queries read the same store as the Notifications section;
- remove only obsolete duplicate renderers, not the working history or dismiss controls.

Retention must be explicit and bounded. Exact retention periods are a product setting to approve before implementation.

## 7. Android capability feasibility and product boundary

| Capability | Research result | Recommended VICE behavior |
|---|---|---|
| Phone notifications on PC | Feasible through user-enabled NotificationListenerService and a new authenticated API | Off by default; on-demand retrieval only; app/content filters; encrypted local storage; bounded retention; no automatic forwarding |
| Alarms/timers | System Clock supports ACTION_SET_ALARM and ACTION_SET_TIMER handoff | Prefer system Clock handoff. A VICE-owned exact alarm needs special access, revocation checks and reboot/reschedule handling |
| DND/silent | Notification Policy Access is user-granted. Newer Android behavior changes how global interruption filters are applied | Implement only with explicit access, current-state readback and restoration of prior state; test on the actual Poco/OS build |
| SMS | SEND_SMS is dangerous and hard-restricted; Google Play restricts SMS/call-log permissions to qualifying default handlers or exceptions | Default to opening the SMS app with recipient/body prefilled; user reviews and taps Send. Direct send is conditional and not assumed |
| WhatsApp text | A user-mediated app/deep-link handoff can prefill text; no verified consumer send receipt is available to VICE | Open WhatsApp with recipient/text where supported; user reviews and sends. Never claim sent without evidence |
| Missed calls/call logs | Sensitive call-log permissions are restricted, particularly for Play distribution/default-handler use | Defer until distribution path, permissions and Poco behavior are proven; no broad permission by default |
| Initiate normal call | ACTION_DIAL user handoff is feasible; direct ACTION_CALL has additional permission implications | Default to dialer handoff and user confirmation |
| Answer/reject/end cellular call | A default Phone app using InCallService can manage call UI/control, subject to role and OEM behavior | Optional major feature only after role design and real Poco testing; no promise based only on emulator/source |
| WhatsApp call control | WhatsApp is a separate app-controlled call stack; no general VICE API for arbitrary call control | Unsupported except a user-mediated app launch when an intent is available |
| AI call receptionist | Ordinary third-party apps cannot use CAPTURE_AUDIO_OUTPUT; CallScreeningService is a screening API with a short response deadline, not general two-way call audio | Do not promise or implement autonomous cellular/WhatsApp call conversation on the current public APIs. Revisit only if a lawful, supported, consent-based, zero-mandatory-cost audio route is demonstrated |

### Important receptionist conclusion

The desired receptionist would need genuine two-way call audio, transparent AI disclosure, lawful recording/transcription consent, pre-authorized response boundaries, escalation and reliable call termination. The inspected public Android APIs do not provide the general cellular/WhatsApp call audio access required. Becoming the default dialer or call-screening app does not itself grant that audio stream. A paid/cloud telephony relay would violate the current zero-mandatory-cost and local-first constraints. Therefore this feature is explicitly blocked, not silently approximated by speaker/microphone recording.

### Android security design notes

- Keep the current narrow PC API; do not expose arbitrary shell, remote desktop or unrestricted file access.
- Add protocol version negotiation before expanding routes.
- Add per-device quotas to all authenticated endpoints and TTL/revoke cleanup for in-memory sessions.
- Encrypt notification content at rest and provide clear/delete/retention controls.
- Design Android Keystore usage carefully: a key that requires biometric authentication for every use can prevent a background notification listener from encrypting newly received notifications. Separate background at-rest encryption from step-up-gated access to sensitive content; verify the exact key policy and lifecycle before implementation.
- Use BiometricPrompt/device credential for sensitive user-facing actions. Do not prompt for harmless actions.
- Shared chat should be opt-in per conversation/device, with revocation and deletion semantics. PC remains authoritative for its desktop action history.
- LAN access is explicit, local-network-only and firewall-restricted. No cloud relay or public exposure.

## 8. Security and privacy remediation design

The comprehensive audit identifies two P0 findings and multiple P1 gaps. They must be resolved before VICE is treated as suitable for highly sensitive personal data.

### P0 — Database encryption and backups

1. Make encrypted storage the safe default for new installations, after confirming the SQLCipher driver can be installed and packaged reproducibly on supported Windows Python versions.
2. Do not silently migrate an existing live database. Test migration, backup, restore, wrong-key, corruption, interruption and rollback on disposable copies first.
3. Keep DPAPI-protected key storage and fail-closed missing-key behavior. No plaintext key fallback.
4. Make encrypted backup the normal backup path. Prevent accidental plaintext ZIP creation; any exceptional plaintext export must be an explicit, strongly warned user action.
5. Eliminate durable plaintext restore staging where possible. If a stage is unavoidable, use a protected directory, explicit ACL, unique names, crash recovery and verified cleanup.
6. Verify SQLCipher schema/integrity, row counts, WAL/SHM behavior and recovery after process termination or power loss.
7. Preserve a verified, user-controlled recovery path before any live migration or key rotation.

### P1 — Complete data lifecycle

- Include conversation_action_state in inventory and deletion semantics.
- Inventory SQLite WAL/SHM sidecars, ASR/Piper temporary audio, restore and key-rotation stages, logs, exports, browser profiles and user-selected copies where VICE can reliably identify them.
- Define retention for notifications, audit events, task history, temporary audio, transcripts and Android notification content.
- Apply and verify ACLs for database, config, logs, backups, temp files, transfer directories and rotation stages.
- Review all logger callsites and exception payloads for prompts, transcripts, phone content, secrets and sensitive paths.
- Prevent accidental overwrite of existing export destinations.
- Detect stale temporary files after crash without deleting files owned by a live worker.

### P1 — Step-up authentication

Use platform user verification where available:
- Windows: evaluate the desktop-app Windows Hello/UserConsentVerifier interop path and confirm support on the actual Windows 11 installation.
- Android: BiometricPrompt with strong biometric or device credential, backed by appropriate Keystore key policy.
- For sensitive remote PC actions, require a fresh authenticated approval tied to the exact operation, target, expiry and device identity.
- Keep harmless reversible UI actions friction-light.
- If step-up is unavailable or fails, high-risk actions fail closed; do not silently downgrade to ordinary approval.

Pairing is not MFA. Windows Hello or Android device verification must be tested on the target device and accurately described as user re-authentication; do not claim enterprise-grade MFA unless the implemented factors and threat model justify that term.

### P1 — Companion security

Version negotiation, certificate rotation/revocation, per-device rate limits, session TTL, upload cleanup, destination ACL, hostile-LAN tests, device revocation and shared-history access checks are release requirements.

## 9. Recommended implementation roadmap

This is the recommended sequence after the user approves the blueprint. Each phase is a gate: finish and verify one coherent unit before beginning dependent work. Windows and Android are checked together wherever a shared contract or privacy boundary is affected.

### Phase 0 — Product and design freeze (this document)

- Review this blueprint against the user's priorities.
- Confirm open decisions in Section 11.
- Freeze acceptance criteria and threat model for the first implementation batch.
- No application source changes in this phase.

### Phase 1 — Validation and evidence foundation

- Reconcile current branch, source SHA, workflow triggers and historical CI records.
- Add refinement-branch validation without accidentally running duplicate matrices.
- Restore an Android Gradle build/unit-test job in the current workflow; add instrumentation/emulator tests where practical.
- Establish a reproducible Gradle wrapper/dependency lock and reviewed Python lock strategy for all optional runtime sets.
- Add license inventory/compatibility checks alongside vulnerability scanning and SBOM.
- Add package provenance: branch, source SHA, build ID, version, package type and payload hashes.
- Run local validation first. GitHub Actions execution is subject to available free quota and explicit approval; do not trigger workflows or consume runner minutes without approval.

**Exit gate:** baseline test matrix and exact source SHA recorded; no new application behavior changes hidden in CI work.

### Phase 2 — P0 data protection and privacy

- Design SQLCipher-on-by-default for new installs and a safe, explicit migration for existing user data.
- Encrypted backup default; remove accidental plaintext backup path.
- Protected restore stage and crash recovery.
- Complete inventory/deletion, retention, logs, temp cleanup and export overwrite protection.
- Encrypt Android notification storage and define local retention.
- Design and test Windows/Android step-up authentication.
- Add security regression and failure-injection tests.

**Exit gate:** disposable-copy migration/backup/restore and crash tests pass; no live DB migration occurs without a separate explicit approval.

### Phase 3 — Truthful AI, capabilities and action outcomes

- Correct model discovery/readiness and distinguish installed, configured, selected, loaded and inference-ready.
- Align Quick/Auto/Think with the same selected Qwen3 4B model and actual Ollama think payload.
- Remove silent ASR model-download fallback.
- Add typed capability states and structured action outcomes.
- Verify Gaming launch postconditions before VICE minimizes/exits.
- Preserve risk-based approval and exact user-intent provenance.

**Exit gate:** capability UI, runtime facts, router, request payload and verified outcomes agree under tests.

### Phase 4 — Conversational intelligence and language

- Unify Chat/Voice orchestration.
- Improve English/Hinglish, spelling, abbreviation and ASR-noise handling.
- Add structured clarification, correction, cancellation and retry state.
- Generalize pronoun/reference resolution with stale-target protection.
- Keep exact payloads unchanged.
- Add natural concise response composition and optional useful follow-ups.
- Build a labelled evaluation corpus including unseen app names and negative/ambiguous examples.

**Exit gate:** multi-turn scenarios produce equivalent Chat/Voice decisions and never turn context/model output into authorization.

### Phase 5 — Windows desktop control and self-operation

- Audit discovery coverage and improve generic app inventory/identity/deduplication.
- Fix duplicate-name choices and short-answer clarification continuation.
- Correct ordinary app close and known-folder navigation.
- Verify window controls, file operations, wireless/media and display controls.
- Evaluate a narrow UIA adapter only for demonstrated gaps.
- Add typed self-interface commands for panels, settings, chats, modes, Orb and voice controls.
- Preserve canonical PySide6 UI and Qt thread affinity.

**Exit gate:** broad representative and unseen-app tests, exact target verification, no unnecessary approval for explicit harmless window actions.

### Phase 6 — Voice and long-session reliability

- Reproduce and fix the Sherpa buffer boundary issue.
- Make wake-word state truthful and recovery idempotent.
- Validate shared Core Audio ownership across wake-word and push-to-talk.
- Benchmark installed ASR providers on the same language/noise corpus.
- Improve TTS interruption and speakable-text presentation.
- Fix GUI event-loop/worker responsiveness, cancellation, shutdown, sleep/resume and stale callbacks.
- Add crash-safe audio-temp cleanup.

**Exit gate:** repeated and long-duration Windows tests pass; HP Victus hardware acceptance is recorded separately.

### Phase 7 — Android protocol and feasible phone utilities

- Add API version negotiation and cross-language compatibility tests.
- Harden pairing, rate limits, sessions, revocation and transfer cleanup.
- Add opt-in shared conversation context and on-demand notification retrieval.
- Add AlarmClock handoff and DND with permission/state restoration.
- Add user-mediated SMS/WhatsApp composition and normal-call dialer handoff.
- Investigate call-log/default-dialer roles only if the distribution path and actual Poco behavior justify them.
- Do not implement the AI receptionist unless the blocked audio capability is genuinely solved through supported APIs and consent.

**Exit gate:** Windows and Android contract tests pass together; notification sharing remains off by default; Poco X6 Pro acceptance is recorded separately.

### Phase 8 — Modes, notifications and UI completion

- Implement the shared mode workflow coordinator.
- Complete Standard, Gaming, Work, Study, Coding and Relax workflows.
- Fix notification duplication, event policy, deduplication and history queries.
- Complete Orb transitions, layout responsiveness and chat management.
- Ensure voice and shared conversation work in every mode.
- Restore prior environment state after mode exit/failure.

**Exit gate:** each mode's entry/active/exit/recovery workflow is verified; UI state matches real service state.

### Phase 9 — Release and acceptance

- Reconcile README, CURRENT_STATE, tracker, problem catalogue and historical CI records.
- Build the exact package from the refinement commit and verify its source/build identity and hashes.
- Test clean install and upgrade without overwriting user data.
- Run full regression, dependency/license scans and security checks.
- Complete HP Victus Windows 11 and Poco X6 Pro acceptance.
- Record unresolved risks and only then consider a release or branch integration, which requires separate approval.

## 10. Verification and definition of done

For every coherent implementation batch:

1. Inspect complete source files, callers, tests, dependencies and persisted data contracts.
2. Record the observed defect, root cause, expected behavior, security impact and affected features.
3. Add focused tests without deleting or weakening valid tests.
4. Run focused tests first, then subsystem and full regression tests.
5. Run Windows–Android contract tests for shared changes.
6. Test failures, cancellation, timeouts, duplicate events, stale identities, crash/restart and recovery.
7. Review diffs for unrelated changes, generated files, secrets and data leakage.
8. Record exact branch, before/after SHA, commands, pass/fail/skip counts, CI run, artifact digest and remaining risks.
9. Mark hardware acceptance separately; source tests and CI are not physical-device tests.
10. Update the master document, tracker and relevant problem IDs only with evidence.

No task is complete merely because code exists or a test was added.

## 11. Decisions to confirm before implementation

These are product decisions, not reasons to stop the research. Recommended defaults are shown; the user may change them before the relevant phase.

1. **Cross-device conversation sharing:** recommended OFF by default, with explicit per-conversation/device opt-in and revocation.
2. **Phone notification scope:** recommended OFF by default, user-selected app allowlist, on-demand PC retrieval and short configurable retention.
3. **Sensitive-data retention:** approve concrete periods for Windows notifications, audit events, task history, logs and temporary audio before implementing pruning.
4. **Step-up verification:** use Windows Hello/device verification where supported and Android biometric/device credential; decide the fallback if either device lacks it. High-risk actions must fail closed if no approved step-up exists.
5. **Android messaging:** accept user-mediated SMS/WhatsApp handoff as the safe baseline, rather than requiring silent/direct sending.
6. **Android calls:** accept dialer handoff first; decide whether taking the default Phone role is worth the permission, UI and OEM support burden after Poco testing.
7. **Work Mode browser surface:** choose whether to open the user's default browser (which may already be signed in) or VICE's isolated browser (which may require sign-in). Do not access browser account data without explicit permission.
8. **Mode-specific apps and settings:** confirm the exact apps, power profile and window arrangement for each mode before those workflows are implemented.
9. **CI execution budget:** confirm whether GitHub-hosted Actions may be used within the available free quota. No workflow will be triggered by this plan.
10. **Call receptionist:** current recommendation is to mark it BLOCKED/NOT SUPPORTED under current third-party Android APIs and zero-cost/local-first constraints, not to approximate it with covert audio capture.

## 12. Explicitly rejected shortcuts

- Rebuilding VICE or replacing PySide6/Tauri/Node/Rust wholesale.
- Creating a second Android app or a second agent/action loop.
- Replacing Qwen3 4B, pulling new models or silently downloading ASR assets.
- Hardcoding a list of app names instead of fixing discovery and identity.
- Using model output, webpage text, screen text or conversation summaries as authorization.
- Coordinate-only UI automation as the default.
- Continuous screen capture or covert call recording.
- Automatic permanent memory consolidation or a vector database without measured need.
- Cloud-first workers, paid AI APIs, mandatory hosted services or silent cloud fallback.
- Broad SMS/call-log permissions without a supported distribution/use case.
- Reporting success from a shell/intent handoff without postcondition verification.
- Blanket approval prompts for harmless reversible actions.
- Blind retries of operations that may already have succeeded.
- Running GitHub Actions, changing permissions, migrating live data, merging branches or publishing releases without explicit approval.

## 13. External technical references

### Ollama and Qwen3
- Ollama thinking API and model metadata: https://github.com/ollama/ollama/blob/main/docs/capabilities/thinking.mdx
- Ollama thinking overview: https://ollama.com/blog/thinking
- Qwen3 model family and available 4B tag: https://ollama.com/library/qwen3

### Android
- Notification listener service: https://developer.android.com/reference/android/service/notification/NotificationListenerService
- Notification policy/DND access: https://developer.android.com/reference/android/app/NotificationManager
- SMS and call-log default-handler restrictions: https://developer.android.com/guide/topics/permissions/default-handlers
- SEND_SMS permission classification: https://developer.android.com/reference/android/Manifest.permission#SEND_SMS
- AlarmClock intents: https://developer.android.com/reference/android/provider/AlarmClock
- Exact alarm behavior and permission lifecycle: https://developer.android.com/develop/background-work/services/alarms
- In-call service/default dialer role: https://developer.android.com/reference/android/telecom/InCallService
- Call screening response contract: https://developer.android.com/reference/android/telecom/CallScreeningService
- CAPTURE_AUDIO_OUTPUT restriction: https://developer.android.com/reference/android/Manifest.permission#CAPTURE_AUDIO_OUTPUT
- Keystore user-authentication controls: https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec.Builder
- Biometric prompt: https://developer.android.com/reference/androidx/biometric/BiometricPrompt

### Windows
- Microsoft UI Automation overview: https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-uiautomationoverview
- UI Automation tree behavior: https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-treeoverview
- UI Automation control patterns: https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-controlpatternsoverview
- Windows.Media.Ocr package-identity requirement: https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr
- Windows Hello for desktop-app user verification: https://learn.microsoft.com/en-us/windows/apps/develop/security/windows-hello
- UserConsentVerifier desktop interop: https://learn.microsoft.com/en-us/uwp/api/windows.security.credentials.ui.userconsentverifier

### Build and database
- Gradle on GitHub Actions: https://docs.gradle.org/current/userguide/github-actions.html
- SQLCipher Android documentation: https://github.com/sqlcipher/sqlcipher-android/wiki

## 14. Final status

- Research synthesis: COMPLETE for the current documented requirements and inspected sources.
- Product/implementation blueprint: PROPOSED; awaiting user review and approval.
- Application source changes: NONE.
- Test execution during this planning pass: NONE.
- GitHub Actions triggered during this planning pass: NONE.
- Model downloads or dependency installs: NONE.
- Database/key/permission changes: NONE.
- HP Victus and Poco X6 Pro acceptance: PENDING.
- Security certification: NOT CLAIMED.

**Next step:** review this blueprint and confirm or adjust the decisions in Section 11. Only after the user approves the product plan should a separate, explicitly authorized implementation phase begin.
