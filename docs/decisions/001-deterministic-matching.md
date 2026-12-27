# ADR-001: Deterministic Matching Rules Instead of AI Matching

- **Status:** Accepted
- **Date:** 2026-12-27

## Context

Finance reconciliation must compare invoices against purchase orders (POs) and bank statement rows to detect duplicates, amount discrepancies, missing POs, and unpaid invoices.

## Decision

Write all matching logic as **deterministic Python code** (`worker/matcher/`):
- Duplicate invoice detection
- Invoice → PO matching (invoice/PO number, fuzzy vendor name via RapidFuzz, amount tolerance threshold)
- PO → Bank row matching

Use **GPT-4o only to explain** mismatches after they are deterministically flagged (`worker/explainer/`).

## Consequences

- **Pros:** Auditable, repeatable, unit-testable, cheaper (no LLM call per clean match), and explainable to accountants/auditors.
- **Cons:** New edge cases (unusual vendor aliases or multi-invoice bank settlements) require explicit rule updates.
