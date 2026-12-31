# Phase 6 — Item 4: Natural-language application control

**Branch:** `vice-reset`  
**Implementation source checkpoint:** `5515bf10905a29697c02d29b8f97e9aacec607c9`  
**Fast validation:** Run #51677949927 — passed  
**Comprehensive validation:** pending for this milestone commit  
**Physical HP Victus acceptance:** deferred until all ten Phase 6 items have been implemented, as explicitly requested.

This milestone follows only the ten Item 4 work areas agreed in the Phase 6 conversation. It does not merge or replace any other Phase 6 item.

## 1. Application aliases

- Shared inventory-driven resolution supports built-in, inventory-provided and user-saved aliases.
- User aliases are stored against stable application launch identities, with collision checks and add/list/remove support.
- The supplied UI application launcher uses the same alias store.
- Added the explicit `Google browser` and `Chrome browser` aliases for Google Chrome; exact installed names retain higher priority.

Relevant implementation: `vice/application_resolver.py`, `vice/supplied_ui/vice_backend.py`, `vice/supplied_ui/main_window.py`.

## 2. Fuzzy matching

- Normalizes Unicode, spoken letter names, bounded spoken numbers, punctuation and common ASR spacing variations.
- Supports bounded typo and truncation matching without treating a longer unrelated product name as the requested app.
- Distinct candidates that both match fuzzily now produce an ambiguous result even when one fuzzy score is numerically higher. The user must choose; VICE does not silently launch the stronger fuzzy guess.
- Exact installed names and higher-priority explicit aliases remain authoritative over fuzzy lookalikes.

Regression evidence includes misspelled WhatsApp/Notepad requests, Chrome/Chromebook false-match rejection, and competing fuzzy candidates.

## 3. Contextual application resolution

- Conversation-scoped action state retains verified last/previous application and window references.
- Follow-up resolution uses verified action state and bounded conversation context rather than treating old assistant text as new authorization.
- The current user utterance remains the only instruction authorizing a new action.

Relevant implementation: `vice/task_planner.py`, `vice/supplied_ui/vice_backend.py`.

## 4. Safe clarification

- Ambiguous installed-app matches create a conversation-scoped pending selection with stable candidate identity tokens and distinguishing labels.
- Choices are revalidated against the live inventory before preparation.
- Expired, stale, cancelled and unrelated clarification states are handled separately.
- Acknowledgements and questions about the options do not consume the pending choice.
- Storage failures fail closed; no action is prepared or executed when pending state cannot be safely read or cleared.

## 5. Reference resolution

- Supports recent verified application/window references, previous-app switching, pending target clarification, and verified file-result references.
- Numbered application choices remain bound to the exact candidate list shown for that clarification.
- Ambiguous or unverified references are not guessed.

## 6. Multiple editions and installations

- Duplicate display names are preserved as separate launch identities.
- Clarification labels use available publisher, version, package and executable/shortcut metadata to distinguish editions.
- Stable identity tokens are revalidated against the live inventory before a selected application can be prepared for launch.
- A stale or changed candidate is rejected rather than redirected to a different installation.

## 7. Intent consistency

- Shared normalization handles supported open/launch/start and window-control synonyms, common filler phrases, bounded misspelled action verbs and supported Hinglish forms.
- Explanatory questions such as “how do I open…” remain conversation, not executable actions.
- Window operations remain distinct from application launch and are routed through the existing window-action proposal path.
- Compound app launches preserve order and require every requested application to resolve uniquely.

## 8. Safety and approval

- The model proposes structured operations only; it does not provide executable shell commands or grant approval.
- Application targets are resolved against the local inventory, and selected identities are checked again before launch.
- Ambiguous targets require clarification.
- Task plans are checked against explicit user negations and exclusions.
- The deterministic policy broker remains responsible for approval and execution.

## 9. Cross-interface consistency

- Chat and Voice use the shared broker request path and action outcome contract.
- The supplied application launcher filters through `filter_application_entries` / `rank_application_entries` and launches through the broker with a stable candidate identity.
- Direct launches and task-plan `open_app` steps use the shared application resolver and policy broker.
- Existing regression coverage includes Chat/Voice outcome parity, launcher identity-bound selection, broker launch, and task-plan preparation.

## 10. Regression and comprehensive validation

Relevant regression suites:

- `tests/test_application_resolver.py`
- `tests/test_task_planner_extended.py`
- `tests/test_language_intent_refinement.py`
- `tests/test_supplied_ui_action_plan.py`
- `tests/test_supplied_ui_voice_state.py`
- `tests/test_apps.py`

Fast Validation #51677949927 passed on source commit `5515bf10905a29697c02d29b8f97e9aacec607c9`:

- Complete Python regression suite: **2,156 passed, 19 skipped**.
- Sherpa real-model keyword/acoustic smoke: **passed**.
- Source compilation and VICE RESET AST/config/process audit: **passed**.

A comprehensive 13-job validation is being triggered by this milestone record. Item 4 is not marked CI validated until that run passes on the exact milestone commit.

## Exit decision

Item 4 may be marked implementation + hosted-CI complete only after the comprehensive run passes all required jobs. Physical Windows acceptance remains deferred to the final Phase 6 acceptance pass. Item 5 must not begin before the Item 4 exit evidence is complete.
