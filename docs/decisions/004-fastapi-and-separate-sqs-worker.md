# ADR-004: FastAPI API + Separate Python SQS Worker

- **Status:** Accepted
- **Date:** 2026-12-27

## Context

Document extraction (PDF parsing + GPT-4o Vision) and mismatch explanation take several seconds per file. Running that work inside HTTP upload handlers would cause slow requests, timeouts, and poor UX.

## Decision

Split the backend into two Python services inside the monorepo:
- **`api/` (FastAPI):** fast, synchronous HTTP handlers, auth, presigned URL generation, job status queries, matches, and chat.
- **`worker/` (Python SQS consumer):** background long-polling loop (`receive_wait_time_seconds = 20`, `visibility_timeout_seconds = 300`, DLQ after 3 retries) processing uploads asynchronously.

## Consequences

- **Pros:** Uploads return immediately with a `job_id`, failures retry automatically without losing user uploads, and API/worker scale independently in ECS Fargate.
- **Cons:** Two services to containerize and deploy, and clients must poll job status (or use SSE later) instead of waiting on one HTTP call.
