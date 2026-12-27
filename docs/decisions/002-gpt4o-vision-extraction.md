# ADR-002: GPT-4o Vision for Extraction Before AWS Textract

- **Status:** Accepted
- **Date:** 2026-12-27

## Context

Uploaded documents arrive as PDFs and images with varying layouts from Indian vendors and banks. We needed structured JSON extraction that also works cleanly in local development with LocalStack.

## Decision

Use **GPT-4o Vision** (via OpenAI API) directly for structured extraction (`worker/extractor/`) instead of AWS Textract.

## Consequences

- **Pros:** Handles both PDFs and images in a single API call, requires no AWS-only service during local dev (LocalStack free tier does not include Textract), and extracts semantic fields directly into our schema.
- **Cons:** Higher per-page token cost at large scale and external API dependency. Textract can be introduced later as a production optimization for high-volume OCR.
