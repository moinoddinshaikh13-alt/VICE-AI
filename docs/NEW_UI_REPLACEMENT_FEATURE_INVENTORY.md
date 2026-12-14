# VICE supplied UI replacement — feature inventory

Status: source-checked implementation inventory for the approved v10 replacement. This document distinguishes wired services from intentional placeholders and remaining acceptance work.

## Non-negotiable replacement boundary

- The uploaded `vice_ai_desktop/main_window.py` is the visual and interaction source of truth.
- The supplied `ViceMainWindow` is to become the actual application window. Do not subclass, embed, instantiate behind, or visually extend the existing VICE window.
- Preserve all supplied pages, controls, theme options, interactions, and extra features, including features scheduled for later backend wiring.
- Reuse VICE's existing services, persistence, policy checks, audio ownership, and task execution. Do not substitute the ZIP's demo backend, JSON chat store, microphone stream, or TTS engine.
- Keep the existing rollback/legacy launch path available until the new launcher passes acceptance tests.
- Do not change the database schema or remove backend capabilities as a shortcut.

## Supplied UI inventory

| Area | Supplied functionality to preserve | Integration target |
|---|---|---|
| Main shell | Standalone main window, collapsible navigation, central page stack, persistent right rail | New top-level Qt window; no old-window inheritance |
| Navigation | Voice, Chats, Applications, Connectors, Skills, GFG Classes, Reminders, Profile; recent-chat submenu and profile menu | Route to the supplied pages and VICE persistence |
| Voice workspace | Neural orb, voice state, microphone controls, speech command flow, wake-word control, emergency stop and resume | Existing VICE voice manager, Core Audio endpoint resolver, ASR, wake word, speech/TTS, PolicyBroker |
| Chats workspace | Chat bubbles, composer, recent chats, create/rename/delete/load chat, model selector, think toggle, streaming response | Existing SQLite conversation store, Ollama client/model router and current streaming task pipeline |
| Applications | App discovery, selection and launch | Existing app discovery, approval/policy broker and verified launch executor |
| Connectors | Connector presentation and actions | Preserve supplied page; connect only to supported VICE connector services |
| Skills | Skills presentation and actions | Preserve supplied page; connect to existing capability/skill registry where available |
| GFG Classes | Class schedule, lecture notes and PDF-related workspace | Existing GFG scheduler, browser companion, workflow store, notifications and document generation; no fake schedule data |
| Reminders | Add/list/manage reminders | Existing reminder persistence and scheduler |
| Profile | Profile form and save interaction | Existing profile/config persistence; remove sample identity |
| Personalization | Theme presets, accent swatches, custom color picker, orb-theme synchronization and reset | Existing theme/config persistence |
| Settings | Existing settings controls and status | Existing config, privacy, notification, startup and audio settings |
| Right rail | Model selector, CPU/RAM/GPU/VRAM vitals, network, wake-word status, emergency stop/resume | Live VICE model/runtime/system/voice/policy services |
| Games | Game discovery, custom game entry, launch | Existing supported app/game discovery and policy-gated launch; retain UI even if backend support is deferred |
| Study timer | Start/stop and elapsed timer | Preserve local timer behavior; persist only if the existing product behavior requires it |
| Orb | Idle/listening/thinking/speaking shader states and audio animation | Supplied orb widget driven by existing VICE audio and speech signals; never open a second capture stream |

## Supplied UI module integration status — source checked 15 December 2026

The supplied workspace is now the launched PySide6 application window. `launch_vice.py` enters `vice.supplied_ui.main`, which constructs `ViceMainWindow`; the supplied UI is not embedded in a legacy Tk window.

- `vice_backend.py` is now the VICE production adapter, not the ZIP demo's JSON authority. It routes chat/voice requests through the shared broker and reuses the existing Ollama client, SQLite persistence, PolicyBroker, approved executor, reminder store, GFG services and runtime monitors. Remaining gaps are recorded in the reliability checklist (notably broader intent coverage, capability context and global cancellation).
- `voice_engine.py` is the UI's speech-output adapter over VICE's existing `SpeechController` and `VoiceManager`; it does not own a second microphone or wake-word capture pipeline. The orb consumes the existing voice/audio signals.
- `main.py` is the supplied Qt bootstrap used by the production launcher; it does not start the old demo JSON chat store.
- `neural_orb.py` remains the supplied visual implementation, connected to VICE's voice state and audio-level signals.

## Current supplied-page wiring and explicit gaps

| Page / feature | Current source-checked status | Remaining work / boundary |
|---|---|---|
| Voice and Chats | Both use the shared `WindowsActionBroker.process_request` path, SQLite conversation history, response-mode routing and existing voice/TTS services. | Complete the remaining intent, streaming/cancellation and physical Windows voice acceptance items in the reliability checklist. |
| Applications | Uses discovered local app inventory and PolicyBroker-gated launch. | Broaden aliases/window matching and verify launch postconditions; game discovery is still saved-config/manual entry only. |
| Skills — Browser Automation | Connected to the isolated `BrowserAutomation` and browser workspace service with per-action approvals. | Complete adversarial/SSRF and real Windows browser acceptance. |
| Skills — Document Generator | Connected to `vice.documents`, approval-gated extraction, source-grounded analysis and PDF/Markdown export. | Complete remaining format, retention and Windows acceptance. |
| Skills — Codebase Diagnostics / Clipboard Intelligence | Explicitly labelled as not yet connected; not represented as working controls. | Do not claim completion until real services and tests exist. |
| Connectors | Presentation-only; provider OAuth and account actions are not implemented. | The requested Gmail/Calendar/Drive connector system remains outstanding. Build provider adapters, OAuth PKCE, encrypted token storage, least-privilege scopes and per-action read/write approval. Actual account connection requires configured provider client credentials and user consent. |
| GFG Classes | Connected to the existing scheduler, browser companion, wake-task, loopback/ASR, notes and export services. | Real Task Scheduler registration, scheduled launch, sleep/wake, class join and audio acceptance still require the target Windows laptop. |
| Reminders | Uses the shared reminder persistence and scheduling helpers. | Complete recurring reminder, delivery, restart and sleep/resume parity. |
| Profile / Personalization / Settings | Profile/config and theme settings are persisted; settings surface exposes runtime/privacy/notification controls. | Complete the typed settings schema/migration and inventory every legacy setting. |
| Tools / Workflows | Workflow CRUD, enable/disable, scheduling and activity history are wired to the local workflow service. | Task/session history and background execution/cancellation parity remain in the reliability checklist. |
| Right rail / Diagnostics | Model, vitals, network, wake-word and emergency-stop status are connected to local services. | Some hardware sampling and diagnostics still need worker-thread and physical-device acceptance. |
| Games / Work split-screen | Custom game entry/launch and saved game records exist. | Discovery is not a Steam/Epic/EA scanner; work split-screen remains a clearly reported unsupported broker action. |

The ZIP demo modules are not independent production authorities. Any remaining placeholder must stay visibly labelled or disabled; do not describe it as functional merely because its UI control exists.

## Existing VICE backend capability-parity audit

The current VICE backend includes more than the obvious page-level features. The following must be accounted for before the replacement is considered complete:

- Ollama client, model routing, quick/think behavior, streaming and chat persistence.
- Voice manager, speech controller, wake-word listener, microphone endpoint selection/recovery and Core Audio handling.
- PolicyBroker, explicit confirmation, approved-action execution, emergency stop and resume.
- Application discovery, process-verified launch, Windows controls, active-window inspection and browser automation.
- Natural-language task planning, interpreted multi-step requests, workflow definitions/runs/scheduling and task history.
- GFG scheduling, wake tasks, browser companion, class workflow state, loopback capture, ASR, lecture notes and PDF generation.
- Reminders, notification preferences, startup integration and background scheduler.
- System monitoring, runtime capability/status reporting, diagnostics and configuration/privacy settings.
- Document generation and citation validation.
- Database encryption/configuration and existing SQLite persistence.

### UI placement decision gate

The above list is the backend parity baseline, not permission to hide missing capabilities in unrelated pages. During implementation, any existing backend feature with no clear control or destination in the supplied UI must be listed with its purpose and proposed placement, then sent to the user for a placement decision before it is moved, hidden, merged, or omitted.

## Acceptance gates

1. The production launcher opens the supplied standalone UI as the actual main window.
2. No legacy VICE window is constructed as a hidden parent/controller or used as a widget container.
3. Every supplied UI page and extra feature remains present.
4. Chats, models, voice, policy, system metrics, applications, reminders, settings and GFG read/write through existing VICE services.
5. No duplicate microphone or TTS owner is started.
6. Missing backend-to-UI placements are explicitly approved by the user.
7. Existing regression tests pass, new UI contract tests pass, and Windows hardware acceptance is completed before declaring the replacement finished.

## User-approved placement decisions

The user approved the proposed destinations for existing VICE capabilities:

- Browser automation → Skills → Browser Automation.
- Document/PDF generation → Skills → Document Generator.
- Task planning and workflow history → Tools.
- System controls and approved actions → Voice + Applications.
- Diagnostics and runtime health → Settings.
- Email and external account integrations → Connectors.

These placements are approved for implementation; do not move, hide, merge, or omit any other capability without a separate decision.

## Connector product requirement

The Connectors page is intended to become a real provider integration experience comparable in concept to ChatGPT Connectors / Claude Integrations, not a static catalog of cards. The target experience includes provider discovery, official OAuth authorization, secure token storage and refresh, connection status, permission scopes, disconnect/revoke, and provider-backed actions. Gmail, Google Calendar, and Google Drive are the initial proposed providers, with GitHub, Notion, Outlook, and Microsoft Calendar as later candidates. This is a product requirement, not a claim that these integrations are currently implemented. Sensitive write actions (such as sending email or modifying calendar events) must use explicit user confirmation.

