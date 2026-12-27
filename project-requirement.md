# Product 1 — AI Finance Operations Assistant
## Development Context Document

> Purpose: Everything you need to start building — the problem, the architecture, the data model, the build sequence, and the decisions you must document as you go.
> Stack: React + Node.js (backend API) + Python (document processor) + PostgreSQL + AWS
> Repo name suggestion: `finops-ai` or `clearledger-ai`

---

## The Product in One Paragraph

Businesses upload their invoices, purchase orders, and bank statements. The system extracts structured data from every document, matches them against each other using deterministic rules, and for every mismatch generates a plain-English AI explanation of what is wrong and what to investigate. A finance assistant lets users ask questions like "why is INV-2847 unreconciled?" and get an answer with the data trail. The goal is to save finance teams 5–10 hours per week and catch mismatches before they become payment errors.

---

## Who This Is For

**Primary:** Indian MSMEs — distributors, wholesalers, trading companies, small manufacturers.
**Secondary:** Accounting firms handling multiple clients (each client = one tenant).

**Before you write code:** Talk to 5 people. 2 accountants, 2 distributors or trading business owners, 1 finance manager. Ask how they reconcile today, how long it takes, what goes wrong, and whether they would pay ₹1,000–3,000/month to fix it. Build only if 3 of 5 say yes. This conversation is not optional.

---

## What the Product Does (Feature Scope for MVP)

### In scope for MVP

| Feature | Description |
|---|---|
| Document upload | PDF and image upload for invoices, POs, bank statements |
| Data extraction | Extract invoice number, vendor, amount, date, line items from each document |
| Invoice ↔ PO matching | Deterministic: match by invoice number + vendor + amount within tolerance |
| PO ↔ bank transaction matching | Match settled amounts against expected payments |
| Mismatch dashboard | Show matched / mismatched / needs-review counts with details |
| AI mismatch explanation | For each mismatch, explain what is wrong and what to investigate |
| Finance assistant | Chat interface: ask questions about your financial records, get answers with citations |
| Multi-tenant isolation | Each business's data is completely separated |
| Job status tracking | Upload progress shown live (processing 47 of 500 invoices) |

### Out of scope for MVP (do not build yet)

- Automated payment actions (the system explains, humans act)
- ERP integrations (Tally, Zoho Books, QuickBooks)
- Accounts payable / receivable aging reports
- Mobile app
- Email notifications
- Automated reminders to vendors

---

## Architecture

```
                        ┌─────────────────────┐
                        │   React Frontend     │
                        │  (S3 + CloudFront)   │
                        └────────┬────────────┘
                                 │ REST API
                        ┌────────▼────────────┐
                        │   Node.js API        │
                        │   (ECS Fargate)      │
                        └────────┬────────────┘
               ┌─────────────────┼──────────────────┐
               │                 │                  │
    ┌──────────▼──────┐  ┌───────▼──────┐  ┌───────▼────────┐
    │  PostgreSQL      │  │  S3 Bucket   │  │  SQS Queue     │
    │  (RDS)           │  │  (documents) │  │  (jobs)        │
    └──────────────────┘  └──────────────┘  └───────┬────────┘
                                                     │
                                           ┌─────────▼──────────┐
                                           │  Python Worker      │
                                           │  (ECS Fargate)      │
                                           │                     │
                                           │  1. Fetch doc from S3
                                           │  2. Extract via     │
                                           │     Textract / GPT  │
                                           │  3. Store in PG     │
                                           │  4. Run matching    │
                                           │  5. Update job      │
                                           └─────────────────────┘
```

**Two services, not one:**
- Node.js API handles authentication, job creation, dashboard data, the finance assistant chat.
- Python worker handles document extraction and matching. It runs async, triggered by SQS.

Why split? Document extraction with AWS Textract and OpenAI vision APIs is slow (2–10 seconds per page). If this ran synchronously in the Node API, every upload would block a request thread for minutes. The SQS queue decouples the upload from the processing — the user gets an immediate job ID, and the worker processes in the background.

---

## Database Schema

Run this on a fresh PostgreSQL database. Every table has `tenant_id` — this is non-negotiable for multi-tenancy.

```sql
-- Tenants (one row per business)
CREATE TABLE tenants (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name          TEXT NOT NULL,
  plan          TEXT NOT NULL DEFAULT 'starter',  -- starter | business | professional | enterprise
  doc_count_month INTEGER NOT NULL DEFAULT 0,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Users (many per tenant)
CREATE TABLE users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id     UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  email         TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL DEFAULT 'member',   -- admin | member
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Upload jobs (one per batch upload)
CREATE TABLE upload_jobs (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id     UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  created_by    UUID NOT NULL REFERENCES users(id),
  status        TEXT NOT NULL DEFAULT 'queued',   -- queued | processing | done | failed
  doc_type      TEXT NOT NULL,                    -- invoice | purchase_order | bank_statement
  total_docs    INTEGER,
  processed_docs INTEGER NOT NULL DEFAULT 0,
  error_message TEXT,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at  TIMESTAMPTZ
);

-- Invoices (extracted from uploaded documents)
CREATE TABLE invoices (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  job_id          UUID NOT NULL REFERENCES upload_jobs(id),
  s3_key          TEXT NOT NULL,                  -- original document location
  invoice_number  TEXT,
  vendor_name     TEXT,
  vendor_gstin    TEXT,
  issue_date      DATE,
  due_date        DATE,
  subtotal        NUMERIC(14, 2),
  tax_amount      NUMERIC(14, 2),
  total_amount    NUMERIC(14, 2),
  currency        TEXT NOT NULL DEFAULT 'INR',
  line_items      JSONB,                          -- [{description, qty, unit_price, amount}]
  extraction_confidence NUMERIC(4, 3),            -- 0.000 to 1.000
  extraction_raw  JSONB,                          -- raw output from Textract / GPT for audit
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Purchase orders
CREATE TABLE purchase_orders (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  job_id          UUID NOT NULL REFERENCES upload_jobs(id),
  s3_key          TEXT NOT NULL,
  po_number       TEXT,
  vendor_name     TEXT,
  vendor_gstin    TEXT,
  issue_date      DATE,
  expected_amount NUMERIC(14, 2),
  currency        TEXT NOT NULL DEFAULT 'INR',
  line_items      JSONB,
  extraction_confidence NUMERIC(4, 3),
  extraction_raw  JSONB,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Bank transactions (extracted from bank statement)
CREATE TABLE bank_transactions (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  job_id          UUID NOT NULL REFERENCES upload_jobs(id),
  transaction_date DATE NOT NULL,
  value_date      DATE,
  description     TEXT,
  debit_amount    NUMERIC(14, 2),
  credit_amount   NUMERIC(14, 2),
  balance         NUMERIC(14, 2),
  reference_number TEXT,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Match results (output of the matching engine)
CREATE TABLE match_results (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id           UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  invoice_id          UUID REFERENCES invoices(id),
  po_id               UUID REFERENCES purchase_orders(id),
  bank_transaction_id UUID REFERENCES bank_transactions(id),
  match_status        TEXT NOT NULL,  -- matched | amount_mismatch | missing_po | missing_payment | duplicate | needs_review
  match_type          TEXT NOT NULL,  -- invoice_to_po | po_to_bank | three_way
  amount_difference   NUMERIC(14, 2),
  ai_explanation      TEXT,           -- LLM-generated explanation of the mismatch
  ai_explanation_at   TIMESTAMPTZ,
  reviewed_by         UUID REFERENCES users(id),
  reviewed_at         TIMESTAMPTZ,
  resolution_note     TEXT,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Finance assistant conversation threads
CREATE TABLE chat_threads (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id   UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  user_id     UUID NOT NULL REFERENCES users(id),
  title       TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Individual messages in a thread
CREATE TABLE chat_messages (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  thread_id   UUID NOT NULL REFERENCES chat_threads(id) ON DELETE CASCADE,
  tenant_id   UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  role        TEXT NOT NULL,   -- user | assistant
  content     TEXT NOT NULL,
  sources     JSONB,           -- [{table, record_id, excerpt}] for citations
  tokens_used INTEGER,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Indexes
CREATE INDEX idx_invoices_tenant       ON invoices(tenant_id);
CREATE INDEX idx_invoices_number       ON invoices(tenant_id, invoice_number);
CREATE INDEX idx_pos_tenant            ON purchase_orders(tenant_id);
CREATE INDEX idx_bank_tenant           ON bank_transactions(tenant_id);
CREATE INDEX idx_match_results_tenant  ON match_results(tenant_id);
CREATE INDEX idx_match_results_status  ON match_results(tenant_id, match_status);
CREATE INDEX idx_chat_threads_tenant   ON chat_threads(tenant_id, user_id);
```

---

## Matching Engine Rules

This runs in the Python worker after extraction is complete. It is entirely deterministic — no AI involved.

### Invoice → Purchase Order Match

A match requires ALL of the following:
1. Same `tenant_id`
2. `invoice_number` matches `po_number` OR vendor + amount match (see below)
3. `vendor_name` similarity > 85% (fuzzy match to handle "Infosys Ltd" vs "Infosys Limited")
4. `total_amount` within ±1% tolerance (rounding differences are common)
5. `issue_date` within 90 days of PO `issue_date`

If 1–4 pass but 5 fails: status = `needs_review` (not `matched`).
If amounts differ by > 1%: status = `amount_mismatch`.
If no PO found for an invoice: status = `missing_po`.

### PO → Bank Transaction Match

A match requires:
1. Same `tenant_id`
2. Bank transaction `credit_amount` matches PO `expected_amount` within ±1%
3. `reference_number` in bank transaction contains the PO number OR invoice number (substring match)
4. `transaction_date` within 30 days of invoice `due_date`

If reference number does not match but amount and date do: status = `needs_review`.
If no bank transaction found: status = `missing_payment`.

### Three-Way Match

Invoice + PO + bank transaction all linked: status = `matched`.

### Duplicate Detection

Same `tenant_id` + same `invoice_number` + same `vendor_name` + amount within 1%: status = `duplicate`.

---

## AI Components

### 1. Document Extraction

**Primary: AWS Textract**
Use `AnalyzeDocument` with `FORMS` and `TABLES` feature types. Good for structured Indian invoices with tables and form fields. Returns key-value pairs and table cells.

After Textract returns raw output, pass it to GPT-4o with a structured output prompt to normalise into the schema fields (invoice_number, vendor_name, amounts, etc.). Textract gives you the raw text; the LLM normalises it into your schema.

```
Textract raw output → GPT-4o normalisation prompt → structured JSON matching your schema
```

**Fallback: GPT-4o vision**
If Textract confidence is below 0.7 OR the document is an image (not a PDF with text layer), send the image directly to GPT-4o vision with the same structured output prompt.

**Prompt structure for extraction (store this in your codebase, not hardcoded in the function):**
```
You are a financial document extraction assistant. 
Extract the following fields from this invoice document.
Return ONLY valid JSON matching this schema. 
If a field is not found, return null for that field.
Do not guess or infer amounts — only extract what is explicitly stated.

Schema:
{
  "invoice_number": string | null,
  "vendor_name": string | null,
  "vendor_gstin": string | null,  
  "issue_date": "YYYY-MM-DD" | null,
  "due_date": "YYYY-MM-DD" | null,
  "subtotal": number | null,
  "tax_amount": number | null,
  "total_amount": number | null,
  "currency": string | null,
  "line_items": [{"description": string, "quantity": number, "unit_price": number, "amount": number}] | null
}
```

**Critical:** The LLM must never calculate totals. It extracts only. If `subtotal + tax ≠ total_amount` in the extracted data, flag it as an extraction inconsistency and store it in `extraction_raw` for audit. The matching engine works from extracted values, not recalculated ones.

### 2. Mismatch Explanation Agent

After the matching engine marks a record as anything other than `matched`, this agent generates the `ai_explanation` field.

It is a simple LLM call — not an agent loop. It receives:
- The invoice data
- The PO data (if found)
- The bank transaction data (if found)
- The `match_status` and `amount_difference`

It returns a 2–4 sentence plain-English explanation of what is wrong and what the finance team should check.

**Example output for `amount_mismatch`:**
> "Invoice INV-4821 from Sharma Traders shows a total of ₹1,24,500, but the linked purchase order PO-2047 was raised for ₹1,20,000. The ₹4,500 difference may be a price revision not reflected in the PO, or a tax calculation discrepancy. Check whether a PO amendment was issued and whether the GST amount was included in the original PO value."

**Prompt template:**
```
You are a finance operations assistant helping a business reconcile their financial documents.

Invoice:  {{invoice_json}}
Purchase Order: {{po_json}}
Bank Transaction: {{bank_transaction_json}}
Match Status: {{match_status}}
Amount Difference: {{amount_difference}}

Write 2–4 sentences explaining:
1. What specific discrepancy was found
2. What the most likely cause is
3. What the finance team should check or do next

Be specific about amounts and dates. Do not speculate beyond the data provided. Do not suggest the data is wrong — only explain what to verify.
```

### 3. Finance Assistant (RAG)

The chat interface uses RAG over the tenant's own financial records stored in Postgres. This is not vector search — the data is structured, so retrieval is SQL-based, not similarity search.

Flow:
1. User asks a question: "Why is INV-2847 not reconciled?"
2. Parse the question for entities: invoice number, vendor name, date range, amounts
3. Run targeted SQL queries against that tenant's tables
4. Pass the query results + question to the LLM
5. LLM generates a plain-English answer with citations (which records it used)

**Why SQL retrieval, not vector search:**
Financial records have unique identifiers (invoice numbers, amounts, dates). A similarity search over embeddings would return "similar" invoices, not the specific one the user asked about. SQL gives you exact retrieval. Use vector search only if the user is asking open-ended questions like "show me all invoices with unusual discrepancies last month" — save that for a later iteration.

---

## Repository Structure

```
finops-ai/
├── frontend/                  # React app
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx       # Matched / mismatched / review counts
│   │   │   ├── Upload.tsx          # Document upload with job status
│   │   │   ├── Mismatches.tsx      # Mismatch list with AI explanations
│   │   │   ├── Assistant.tsx       # Finance assistant chat
│   │   │   └── Settings.tsx        # Tenant settings
│   │   ├── components/
│   │   ├── store/                  # Redux Toolkit slices
│   │   │   ├── uploadSlice.ts
│   │   │   ├── matchSlice.ts
│   │   │   └── chatSlice.ts
│   │   └── api/                    # RTK Query endpoints
│   └── package.json
│
├── api/                       # Node.js backend
│   ├── src/
│   │   ├── routes/
│   │   │   ├── auth.ts             # Login, register, JWT
│   │   │   ├── jobs.ts             # Create upload job, poll status
│   │   │   ├── documents.ts        # Presigned S3 URLs, document list
│   │   │   ├── matches.ts          # Match results, review/resolve
│   │   │   └── chat.ts             # Finance assistant messages
│   │   ├── middleware/
│   │   │   ├── auth.ts             # JWT verification + tenant injection
│   │   │   └── tenantGuard.ts      # Ensures every query has tenant_id
│   │   ├── services/
│   │   │   ├── sqs.ts              # Publish job messages to SQS
│   │   │   ├── s3.ts               # Presigned URLs, file metadata
│   │   │   └── db.ts               # Postgres client (pg or drizzle-orm)
│   │   └── index.ts
│   └── package.json
│
├── worker/                    # Python document processor
│   ├── main.py                     # SQS polling loop
│   ├── extractor/
│   │   ├── textract.py             # AWS Textract calls
│   │   ├── gpt_vision.py           # GPT-4o vision fallback
│   │   └── normaliser.py           # LLM normalisation prompt
│   ├── matcher/
│   │   ├── invoice_to_po.py        # Invoice → PO matching rules
│   │   ├── po_to_bank.py           # PO → bank transaction matching
│   │   └── duplicate_check.py     # Duplicate detection
│   ├── explainer/
│   │   └── mismatch_explainer.py  # LLM mismatch explanation
│   ├── db/
│   │   └── client.py               # psycopg2 or asyncpg client
│   ├── requirements.txt
│   └── Dockerfile
│
├── infrastructure/            # Terraform
│   ├── main.tf
│   ├── variables.tf
│   ├── outputs.tf
│   ├── modules/
│   │   ├── rds/
│   │   ├── ecs/
│   │   ├── sqs/
│   │   ├── s3/
│   │   └── cloudfront/
│   └── terraform.tfvars.example
│
├── .github/
│   └── workflows/
│       ├── deploy-api.yml
│       ├── deploy-worker.yml
│       └── deploy-frontend.yml
│
├── docs/
│   ├── architecture.md             # Architecture diagram + decisions
│   ├── decisions/                  # One file per architectural decision
│   │   ├── 001-deterministic-matching.md
│   │   ├── 002-textract-vs-gpt-vision.md
│   │   ├── 003-sql-retrieval-vs-vector-search.md
│   │   └── 004-node-api-python-worker-split.md
│   └── postmortems/                # Filled in as things break
│
└── README.md
```

---

## Build Sequence

Build in this order. Do not skip steps or build out of sequence — each step is a dependency for the next.

### Step 1 — Local infrastructure (Day 1–2)

Set up everything locally before writing any product code.

```bash
# docker-compose.yml at the root
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: finops
      POSTGRES_USER: finops
      POSTGRES_PASSWORD: localdev
    ports: ["5432:5432"]

  localstack:
    image: localstack/localstack
    environment:
      SERVICES: s3,sqs,textract
    ports: ["4566:4566"]
```

Run the schema SQL. Seed one test tenant, one test user. Confirm you can query the tables.

**Done when:** `psql` connects, all tables exist, one row in `tenants`.

---

### Step 2 — Python worker: extraction only (Day 3–5)

Write the Python worker. Start with extraction only — no matching, no SQS yet. Just: given an S3 key pointing to a PDF, extract structured JSON and print it.

Build this order inside the worker:
1. `extractor/textract.py` — call AWS Textract, return raw output
2. `extractor/normaliser.py` — pass raw Textract output to GPT-4o, return structured JSON matching your invoice schema
3. `extractor/gpt_vision.py` — same normaliser but with image input, as fallback
4. Write the extraction result to the `invoices` table

Test with 3–4 real Indian invoice PDFs. Check that the extracted amounts match the actual invoice values. If they don't, fix the prompt before moving on.

**Done when:** Given any Indian invoice PDF, the worker writes a correct row to `invoices` with the right amounts.

---

### Step 3 — Python worker: matching engine (Day 6–8)

Add the matching engine on top of the extraction output.

Build in this order:
1. `matcher/duplicate_check.py` — run first, before anything else
2. `matcher/invoice_to_po.py` — fuzzy vendor match + amount tolerance + date window
3. `matcher/po_to_bank.py` — reference number substring + amount + date
4. Write all results to `match_results`

Test by inserting matching and mismatching sets manually. Verify that a matching invoice + PO produces `status = matched`. Verify that a ₹500 amount difference on a ₹50,000 invoice produces `status = amount_mismatch` (1% threshold).

**Done when:** Given 10 test invoices, 10 test POs, and 10 test bank transactions with known matches and mismatches, the matching engine produces the correct `match_results` rows for all 10.

---

### Step 4 — Python worker: mismatch explanation (Day 9–10)

For every row in `match_results` where `match_status != 'matched'`, call the mismatch explainer and write the result to `ai_explanation`.

This is a simple GPT-4o call with the mismatch context. Test that the explanation is factually grounded in the data — it should mention specific amounts and dates, not generic advice.

**Done when:** Every mismatch row in `match_results` has an `ai_explanation` that correctly describes the specific discrepancy.

---

### Step 5 — Python worker: SQS integration (Day 11–12)

Add the SQS polling loop in `main.py`. The worker polls SQS, picks up a job message (which contains the `job_id` and `tenant_id`), fetches the documents for that job from S3, runs extraction + matching + explanation, and updates the `upload_jobs` table as it goes.

```python
# main.py structure
while True:
    messages = sqs.receive_message(QueueUrl=QUEUE_URL, MaxNumberOfMessages=1)
    for message in messages.get('Messages', []):
        job_id = json.loads(message['Body'])['job_id']
        process_job(job_id)         # extraction → matching → explanation
        sqs.delete_message(...)     # only delete after success
```

Message deleted only after the job completes successfully. If the job fails, the message returns to the queue after the visibility timeout. After 3 retries, it moves to the DLQ.

**Done when:** You can drop a message on the SQS queue manually, and the worker picks it up, processes the job, and updates `upload_jobs.status` to `done`.

---

### Step 6 — Node.js API: auth + job creation (Day 13–15)

Build the Node.js API. Start with just what the frontend needs to upload documents.

Endpoints to build first:
```
POST /auth/register     → create tenant + admin user, return JWT
POST /auth/login        → verify password, return JWT
POST /jobs              → create upload_job row, return presigned S3 URLs for each file, publish SQS message
GET  /jobs/:id          → return job status + processed_docs count (frontend polls this)
GET  /jobs              → list all jobs for this tenant
```

Every route after `/auth` goes through the `auth` middleware that:
1. Verifies the JWT
2. Extracts `tenant_id` from the token payload
3. Attaches it to `req.tenant_id`

Every database query uses `WHERE tenant_id = req.tenant_id`. No exceptions. If a query ever touches the database without a `tenant_id` filter, it is a bug.

**Done when:** You can register, log in, create a job, and poll its status via curl or Postman.

---

### Step 7 — Node.js API: match results + chat (Day 16–19)

Build the remaining API endpoints:
```
GET  /matches               → list match results for this tenant, filterable by status
GET  /matches/:id           → single match result with full context
PATCH /matches/:id/resolve  → mark as resolved, add resolution_note

POST /chat/threads          → create a new chat thread
GET  /chat/threads          → list threads for this user
POST /chat/threads/:id/messages  → send a message, get back a streaming response
```

The chat endpoint is the most complex. When a message arrives:
1. Parse the question for financial entities (invoice numbers, vendor names, date ranges)
2. Run SQL queries against `invoices`, `purchase_orders`, `bank_transactions`, `match_results` for this tenant
3. Build a context string from the query results
4. Stream the LLM response back using SSE (`text/event-stream`)

**Done when:** You can ask "show me all unmatched invoices from last month" and get a correct answer with specific invoice numbers cited.

---

### Step 8 — React frontend (Day 20–28)

Build the frontend last. By this point the API is working — you are just building UI on top of verified data.

**Page order to build:**

1. **Login / Register** — simple form, store JWT in memory (not localStorage for security)
2. **Upload page** — file picker (invoices, POs, bank statement), upload to presigned S3 URLs directly from browser, poll job status, show progress bar
3. **Dashboard** — summary cards: X matched, Y mismatched, Z needs review. Trend chart if you have time.
4. **Mismatches page** — table of mismatch records, expandable rows showing AI explanation, resolve button
5. **Finance Assistant** — chat interface, message history, streaming responses

**Redux slices to create:**
- `uploadSlice` — job status, upload progress
- `matchSlice` — mismatch list, filter state, resolve optimistic updates
- `chatSlice` — thread list, message history, streaming state

**Done when:** End-to-end flow works: register → upload 5 invoices + 5 POs + a bank statement → see matches and mismatches in the dashboard → ask a question in the assistant and get a correct answer.

---

### Step 9 — Terraform + deployment (Day 29–35)

Deploy what you have built. Do not start Terraform before the application code is working locally.

**Terraform resources to provision:**

```hcl
# modules/rds — RDS Postgres, parameter group, subnet group
# modules/s3  — document bucket, CloudFront for frontend
# modules/sqs — processing queue + DLQ, visibility timeout = 300s
# modules/ecs — two task definitions: api service + worker service
#               API: Node.js image, ALB target group
#               Worker: Python image, no load balancer (SQS consumer)
# modules/iam — task execution roles, least-privilege policies
#               Worker role: Textract, S3 read, SQS receive/delete, RDS access
#               API role: S3 presigned URL generation, SQS send, RDS access
```

**IAM principles:**
- API service cannot call Textract (only the worker can)
- Worker cannot receive API requests (no ALB attachment)
- Neither service can access another tenant's S3 prefix (bucket policy enforces `tenant_id` path prefix)

**Done when:** `terraform apply` on a clean AWS account produces a working deployment. The live URL loads the React app. You can register, upload a document, and see it processed.

---

### Step 10 — Document everything (Day 36–38, non-negotiable)

Before this product is "done," write four decision documents in `docs/decisions/`. One page each. Use this template:

```markdown
# Decision: [title]

**Date:** 
**Status:** Decided

## Context
What was the problem or question?

## Options Considered
**Option A:** [name]
- What it is
- Pros
- Cons

**Option B:** [name]
- What it is  
- Pros
- Cons

## Decision
Chose Option [X] because [specific reason tied to this product's constraints].

## What Would Change This Decision
If [condition], I would reconsider and choose Option [Y] instead.
```

Write these four decisions:
1. `001-deterministic-matching.md` — why matching rules are deterministic, not AI-based
2. `002-textract-vs-gpt-vision.md` — primary vs fallback extraction, cost per document
3. `003-sql-retrieval-vs-vector-search.md` — why the finance assistant uses SQL, not embeddings
4. `004-node-api-python-worker-split.md` — why two services instead of one

Also write one post-mortem in `docs/postmortems/`. Pick the worst thing that broke during development. Use this template:

```markdown
# Post-mortem: [what broke]

**Date:**
**Severity:** 

## What Happened
Timeline of events.

## Root Cause
Why it actually broke (not "I made a mistake" — the specific mechanism).

## What I Did Wrong First
The surface-level thing I checked that turned out to be the wrong direction.

## How I Found the Real Cause
The investigation steps that led to the actual answer.

## Fix
What I changed.

## What I Would Catch Earlier Next Time
The signal I missed that was there all along.
```

This post-mortem is an interview answer. When an FDSA interviewer asks "tell me about a production issue you investigated," this is what you say — with specific details, a timeline, and a lesson.

---

## Decisions You Need to Make Before Day 1

These affect the entire codebase. Decide now, not mid-build.

**1. Node.js framework for the API**
Recommendation: Fastify over Express. Faster, built-in schema validation, better TypeScript support. You know Express — Fastify takes one day to learn and is worth it.

**2. ORM vs raw SQL for Node.js**
Recommendation: Drizzle ORM. Type-safe, close to raw SQL, no magic. Avoid Prisma — the generated query layer is a black box that makes debugging harder, and you need to understand your SQL for FDSA work. Alternatively, use `pg` directly with parameterised queries and write your own thin query layer.

**3. Python database client**
Recommendation: `psycopg2` (synchronous) for the worker. The worker is a batch processor — sync is fine and simpler. Use `asyncpg` only if you have specific concurrency needs in the worker.

**4. JWT storage on the frontend**
Recommendation: Store JWT in memory (a React context variable), not `localStorage`. Refresh tokens go in an `httpOnly` cookie. This protects against XSS stealing the token. For an MVP this is a reasonable security baseline.

**5. AWS region**
Use `ap-south-1` (Mumbai). Lower latency for Indian customers, and AWS Textract is available here.

---

## Environment Variables

Keep these in `.env` for local development. In production, store in AWS Secrets Manager and inject at ECS task startup.

```bash
# API service
DATABASE_URL=postgresql://finops:localdev@localhost:5432/finops
JWT_SECRET=change-this-in-production
AWS_REGION=ap-south-1
S3_BUCKET_NAME=finops-documents-dev
SQS_QUEUE_URL=http://localhost:4566/000000000000/finops-jobs
OPENAI_API_KEY=sk-...

# Worker service
DATABASE_URL=postgresql://finops:localdev@localhost:5432/finops
AWS_REGION=ap-south-1
S3_BUCKET_NAME=finops-documents-dev
SQS_QUEUE_URL=http://localhost:4566/000000000000/finops-jobs
SQS_DLQ_URL=http://localhost:4566/000000000000/finops-jobs-dlq
OPENAI_API_KEY=sk-...
TEXTRACT_CONFIDENCE_THRESHOLD=0.70
```

---

## Cost Per Document (Track This From Day 1)

FDSA interviewers ask "what does it cost to run?" You need a real answer.

| Step | Service | Approx Cost |
|---|---|---|
| Textract extraction | AWS Textract AnalyzeDocument | ~$0.015 per page |
| GPT-4o normalisation (after Textract) | OpenAI GPT-4o | ~$0.005–0.010 per invoice (small prompt) |
| GPT-4o vision fallback | OpenAI GPT-4o vision | ~$0.03–0.08 per page (image input) |
| Mismatch explanation | OpenAI GPT-4o-mini | ~$0.001–0.003 per explanation |
| S3 storage | AWS S3 | ~$0.023 per GB/month |
| RDS Postgres | AWS RDS t3.micro | ~$15–25/month (shared across tenants) |
| ECS Fargate | API + Worker | ~$20–40/month at low load |

**Blended cost per document (Textract path):** ~₹2.50–4.00

Your Starter plan charges ₹999 for 200 documents = ₹5.00 per document. Margin exists. At the Business plan (₹2,999 for 1,000 documents = ₹3.00 per document), you are near breakeven on compute — but infrastructure is shared, so it works at scale.

---

## README Template (Write This Last)

```markdown
# FinOps AI — AI-Powered Invoice Reconciliation

> Automates invoice matching and reconciliation for Indian businesses. 
> Upload invoices, POs, and bank statements — the system matches them, 
> explains every mismatch, and answers questions about your financial records.

## What It Does
- Extracts data from PDF/image invoices using AWS Textract + GPT-4o
- Matches invoices against purchase orders and bank transactions using deterministic rules
- Explains mismatches in plain English with specific amounts and dates
- Finance assistant: ask questions about your records in natural language

## Architecture
[diagram here]

## Key Technical Decisions
1. Deterministic matching, not AI matching — financial accuracy requires auditability
2. AWS Textract primary, GPT-4o vision fallback — cost vs. flexibility trade-off
3. SQL-based retrieval for the finance assistant — exact record lookup, not similarity search
4. Node.js API + Python worker split — async document processing without blocking the API

## Stack
- Frontend: React, TypeScript, Redux Toolkit, RTK Query
- API: Node.js, Fastify, Drizzle ORM
- Worker: Python, FastAPI, LangChain, AWS Textract
- Database: PostgreSQL (RDS)
- Infrastructure: Terraform, AWS ECS Fargate, SQS, S3, CloudFront
- CI/CD: GitHub Actions

## Running Locally
[instructions]

## Deployment
[instructions]

## Cost to Run
~₹2.50–4.00 per document processed. 
Full infrastructure at low load: ~₹3,000–5,000/month on AWS.
```

---

## What You Are Proving to an FDSA Interviewer

By the end of this product, you can answer every one of these questions from code you wrote:

| Interviewer Question | Your Answer Source |
|---|---|
| "How did you handle multi-tenancy?" | Row-level tenant_id on every table, enforced in middleware and DB |
| "Why is the matching engine deterministic?" | Decision doc 001 — financial accuracy, auditability, trust |
| "How did you handle 500 invoices without blocking the API?" | SQS + async worker, job status polling |
| "What does it cost to process 1,000 invoices?" | Cost tracking table — specific numbers |
| "How does the finance assistant retrieve data?" | SQL retrieval, not vector search — decision doc 003 |
| "What broke during development and how did you find the root cause?" | Post-mortem in docs/postmortems/ |
| "How would you scale this to 10x the volume?" | More ECS Fargate tasks consuming from SQS — horizontal scale, no architecture change |
| "How do you prevent one tenant's data from leaking to another?" | tenant_id on every query, DB-level row security, IAM S3 path policy |
