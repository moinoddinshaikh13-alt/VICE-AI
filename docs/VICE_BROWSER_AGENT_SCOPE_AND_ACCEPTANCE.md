# VICE Browser Agent — Scope and Acceptance Plan

**Repository:** `moinoddinshaikh13-alt/VICE-AI`  
**Branch:** `vice-reset`  
**Purpose:** General-purpose, goal-driven browser automation inside the user's explicitly connected Chrome or Edge profile.

## Product goal

VICE should accept a natural-language goal, inspect the user's current browser state, plan a sequence of actions, execute only permitted actions, recover from changing pages, and verify the result. The examples supplied during planning are acceptance scenarios, not the boundary of the feature.

VICE must use the user's selected Chrome or Edge profile through the VICE extension. It must not silently launch an isolated browser, switch to a different user tab, read browser profile files, export cookies, or access saved passwords.

## Current architecture

1. **Browser extension:** runs inside the connected Chrome/Edge profile and performs tab and page operations.
2. **Loopback bridge:** authenticated local command channel with single-profile ownership, bounded messages and cancellation.
3. **Browser adapter:** validates destinations, maintains tab/element identity, applies navigation limits and exposes a stable action interface.
4. **Page perception:** returns visible text, headings, tables, form metadata and eligible interactive controls. Sensitive field values are not returned.
5. **Browser planner:** chooses one next action from inspected page state and untrusted conversation/page context.
6. **Policy and approval broker:** validates each operation, pauses sensitive/risky actions and resumes the original workflow after approval.
7. **Chat/Voice integration:** both surfaces use the same local browser worker and planner.
8. **Emergency Stop:** cancellation is checked before and after planning and browser operations.

## Implemented interaction primitives in this branch

- Navigate to public HTTP/HTTPS destinations.
- List, open, activate, switch and close tabs.
- Search supported public search engines and verify the query/results.
- Inspect visible text, headings, tables, forms and common DOM/ARIA controls.
- Click eligible links and controls; external domains require approval when not already allowed.
- Fill eligible non-sensitive text fields without submitting.
- Enter explicitly supplied contact details into eligible email/phone/address/name fields only after approval. Values must appear verbatim in the current user request; VICE does not infer them from memory or prior messages.
- Submit eligible same-origin forms only after explicit approval; password/file forms and GET forms that could place contact details in the URL are excluded. Completion requires a recognized confirmation on the resulting page.
- Select enabled native dropdown options.
- Toggle eligible checkboxes, radio buttons and ARIA switches.
- Scroll, use a restricted keyboard-navigation key set, and wait for dynamic content before reinspecting.
- Navigate back, forward and reload.
- Request browser geolocation only through the browser permission system.
- Pause risky actions and automatically continue the same workflow after approval.
- Use a bounded 40-action workflow budget; stop safely if the goal is not verified.

## Explicit safety boundaries

The following must not be silently automated or falsely reported as successful:

- Passwords, one-time codes, API keys, session tokens, payment/card/bank credentials.
- Private Gmail/email content (currently hidden by the privacy guard).
- Arbitrary file upload/download and local-file access.
- Arbitrary form submission outside the dedicated same-origin approval path; forms containing password or file inputs; submissions whose result has no recognizable confirmation.
- CAPTCHA, anti-bot challenges, browser-internal pages, extension pages, and pages Chrome/Edge does not permit extensions to inspect.
- Cross-origin embedded frames and custom/shadow-DOM controls that are not exposed through the current inspection path.
- Actions whose target is stale, ambiguous, sensitive, or outside the approved public destination policy.

When a capability is unavailable, VICE must explain the limitation and ask for user involvement rather than guess or claim completion.

## Acceptance matrix

| Area | Required acceptance evidence |
|---|---|
| Natural-language goals | Paraphrased commands, follow-ups, pronouns, multi-part goals, ambiguity handling |
| Real browser/session | Operates the selected Chrome/Edge profile and existing tabs; never falls back to a separate browser or unrelated tab |
| Multi-tab workflows | Create, name/identify, switch, inspect and close several tabs in requested order; preserve pre-existing tabs unless approved |
| Navigation/search | Domain aliases, redirects, query preservation, result verification and safe recovery |
| Page understanding | Text, headings, tables, links, forms, accessible labels and refreshed state after dynamic changes |
| Interactions | Links, buttons, native and ARIA controls, dropdowns, checkboxes, radio buttons, contenteditable fields, scrolling and safe keyboard navigation |
| Forms | User-provided data only; sensitive contact fields require approval; never expose existing field values; explicit submission must be separately approved and verified |
| Research/extraction | Gather information across pages/tabs, retain source URLs, extract structured results, compare and summarize without fabricating missing facts |
| Dynamic pages | Wait, scroll, lazy-loaded content, SPA changes, redirects, stale element recovery |
| Security/privacy | Prompt-injection resistance, origin checks, private-network protections, least-privilege permissions, no credential/cookie access |
| Approval | Clear target/action details, one-use approval, automatic continuation, rejection and expiry handling |
| Reliability | Extension disconnect, tab closure, browser restart, timeouts, failed navigation and partial workflow recovery |
| Emergency Stop | Stop during planning, wait, navigation and interaction; no later action runs after cancellation |
| Chat/Voice | Same workflow behavior, approval continuation and completion reporting from both surfaces |
| Device acceptance | Real Chrome/Edge tests on the target Windows laptop; CI alone is not sufficient |

## Exit criteria

Item 5 must not be marked complete until:

1. Every implemented action has unit and integration coverage, including negative/security cases.
2. Fast validation passes on the exact branch head.
3. Comprehensive Linux and Windows CI passes on the exact source commit.
4. The extension package and optional website-permission flow are validated.
5. A diverse browser acceptance suite passes against ordinary public websites and realistic multi-step tasks.
6. Physical Windows laptop acceptance passes after the remaining Phase 6 items are implemented, as previously planned.
7. The completion report accurately lists both supported capabilities and limitations.

A green test suite is evidence of regression correctness, not proof of universal compatibility with every website. The Browser Agent remains incomplete while any exit criterion is outstanding.
