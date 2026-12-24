# Phase 3 final-source validation milestone — 2026-12-24

**Branch:** `vice-reset`  
**Source change commit:** `9048655ed96ec387c5d13eb14b645cf94153df6d`  
**Fast validation:** Run #1165 passed on the exact source change commit.  
**Scope:** Phase 3 memory relevance false-positive hardening.

## Finding

The previous relevance filter removed conversational stop words but still allowed generic product/category terms such as “VICE” and “project” to count as lexical evidence. A generic prompt such as “Tell me about the VICE project” could therefore retrieve unrelated saved entries that happened to mention those terms.

## Correction

- Excluded generic product/category terms (`vice`, `project`, `assistant`, `memory`, `memories`, `saved`, `remember`, `user`, `thing`, `things`) from the relevance terms used for automatic prompt-context retrieval.
- Search now receives only the informative terms extracted by that filter.
- Explicit user memory save/list/recall/edit/delete operations are unchanged.
- The lexical search implementation and storage schema are unchanged.
- Retrieval remains local-only, bounded, secret-redacted, and explicitly labelled untrusted historical reference data.

## Regression coverage

Added `test_generic_product_words_do_not_pull_unrelated_memories_into_context` in `tests/test_memory_edit.py`. It verifies:
1. Generic VICE-project wording does not inject memories.
2. A more specific Ollama/local-conversation request still retrieves its matching entry.
3. An unrelated project-deadline entry is not included.

## Fast validation evidence

- Workflow: [VICE fast validation Run #1165](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51615254937)
- Exact source SHA: `9048655ed96ec387c5d13eb14b645cf94153df6d`
- Result: passed.
- Jobs: complete Python safety/action-contract regression suite and Sherpa real-model keyword/acoustic smoke both passed.

## Comprehensive validation

A full Comprehensive VICE validation is required for this milestone on the current `vice-reset` branch head. Record the resulting run number, URL, exact source SHA, all job conclusions and any skipped tests below. Do not mark Phase 3 closed from hosted CI alone; HP Victus interactive acceptance remains mandatory.

**Comprehensive run:** pending  
**Validated SHA:** pending  
**Result:** pending

## Remaining physical acceptance

The HP Victus checks in `docs/PHASE3_FINAL_EVIDENCE_MATRIX.md` remain open: startup/chat isolation, in-flight voice ownership, deletion guard behavior, restart persistence, explicit memory controls, relevance false positives/negatives, prompt-injection handling, secret redaction, manual title preservation, summary invalidation and action-state isolation.


This milestone file is intentionally committed under `validation-milestones/` to request the repository's comprehensive validation workflow for the final Phase 3 integration head.
