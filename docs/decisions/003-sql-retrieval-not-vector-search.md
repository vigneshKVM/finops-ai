# ADR-003: SQL Retrieval for Finance Assistant Instead of Vector Search

- **Status:** Accepted
- **Date:** 2026-12-27

## Context

Users ask exact, record-specific questions in the chat assistant such as *"Why is INV-2847 unreconciled?"* or *"Which invoices from Acme are unpaid?"*.

## Decision

Retrieve relevant records using **parameterized, tenant-scoped SQL queries** against PostgreSQL and pass exact matching rows into GPT-4o to compose the answer. Do not add a vector database for MVP.

## Consequences

- **Pros:** Exact identifier and numeric retrieval (invoice numbers, amounts, dates), strict `tenant_id` isolation using existing DB indexes, fewer moving parts to operate.
- **Cons:** Less suited for vague semantic searches across unstructured policy documents — vector search can be added later as a complementary layer if needed.
