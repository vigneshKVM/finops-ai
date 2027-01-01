# FinOps AI — AI Finance Operations Assistant

Upload invoices, purchase orders, and bank statements. The system extracts structured data from every document, matches them against each other with deterministic rules, and generates a plain-English AI explanation for every mismatch. A finance assistant lets users ask questions like *"why is INV-2847 unreconciled?"* and get an answer grounded in their own records with the data trail.

Built for Indian MSMEs and accounting firms, where reconciliation is still done by hand in spreadsheets and mismatches become payment errors.

## How it works

1. **Upload** — the browser uploads documents directly to S3 via presigned URLs; the API never handles file bytes
2. **Queue** — the API creates a job row and publishes an SQS message, returning a job ID immediately
3. **Extract** — a Python worker pulls the job off SQS, downloads the documents, and extracts structured JSON (invoice number, vendor, GSTIN, amounts, line items) using GPT-4o vision, with a text-layer path for digital PDFs and a vision path for scans and images
4. **Match** — a deterministic engine links Invoice → PO → bank transaction using fuzzy vendor matching (rapidfuzz), ±1% amount tolerance, and date windows; duplicates are detected before any other matching runs
5. **Explain** — every mismatch gets a GPT-4o explanation stating exactly what differs and what to verify
6. **Ask** — a chat assistant answers questions over the tenant's records using SQL retrieval, not vector search — financial data has exact identifiers, so exact retrieval beats similarity search

Job progress is tracked live (`processing 47 of 500`), and every table is tenant-scoped.

## Architecture

Three services, one repo:

| Service | Stack | Responsibility |
|---|---|---|
| `frontend/` | React 18 + TypeScript + Redux Toolkit + RTK Query | Login, dashboard, upload with live job progress, mismatch review, assistant chat |
| `api/` | Python + FastAPI + Pydantic | Auth (JWT), presigned uploads, job status, match results, chat endpoints |
| `worker/` | Python (SQS consumer) | Document extraction, deterministic matching engine, mismatch explanations |

Shared infrastructure: PostgreSQL (multi-tenant, every query filtered by `tenant_id`), S3 (documents), SQS + DLQ (job queue with visibility timeout and retry).

AWS production topology (VPC, ECS Fargate for API and worker, RDS, S3, SQS, Secrets Manager, least-privilege IAM) is defined in Terraform under `infrastructure/`. See [docs/architecture.md](docs/architecture.md) and [docs/aws-architecture.md](docs/aws-architecture.md).

```
Browser ──presigned PUT──▶ S3 ──▶ SQS ──▶ Python worker ──▶ PostgreSQL
   │                        ▲                │
   └──REST──▶ FastAPI ──────┘  GPT-4o extraction / matching / explanation
```

## Engineering decisions worth reading

The full ADRs live in [docs/decisions/](docs/decisions/):

- [001 — Deterministic matching over AI matching](docs/decisions/001-deterministic-matching.md): rules are auditable and testable; AI explains mismatches, it never decides them
- [002 — GPT-4o vision extraction before Textract](docs/decisions/002-gpt4o-vision-extraction.md): one code path for PDFs and images; Textract is a later cost optimization
- [003 — SQL retrieval, not vector search, for the assistant](docs/decisions/003-sql-retrieval-not-vector-search.md): invoice numbers are identifiers, not embeddings
- [004 — FastAPI API plus a separate SQS worker](docs/decisions/004-fastapi-and-separate-sqs-worker.md): extraction takes seconds per page; the queue keeps uploads instant

Plus a real debugging post-mortem in [docs/post-mortem.md](docs/post-mortem.md).

## Multi-tenancy

Every table carries a `tenant_id`. Every query in the API and the worker filters by it — no exceptions. S3 keys are prefixed by tenant so bucket policies can enforce isolation at the storage layer too. Presigned upload URLs are scoped to a single tenant/job/file path.

## Running locally

Requirements: Docker, Python 3.11, Node 20+.

```bash
# 1. Infrastructure: Postgres + LocalStack (S3/SQS emulation)
docker compose up -d
docker exec -i <postgres-container> psql -U finops -d finops < database/schema.sql

# 2. Create the S3 bucket + SQS queue in LocalStack (see worker README comments)

# 3. API
cd api && python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn src.main:app --reload --port 8000     # Swagger UI at /docs

# 4. Worker (separate terminal)
cd worker && python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python3 main.py                               # SQS polling loop

# 5. Frontend (separate terminal)
cd frontend && npm install && npm run dev      # http://localhost:5173
```

Set `OPENAI_API_KEY` and `JWT_SECRET` in `api/.env` and `worker/.env` (see the `.env` files for every variable used; they are git-ignored).

## Repo layout

```
├── frontend/        React + TypeScript + RTK Query
├── api/              FastAPI service
├── worker/           SQS consumer — extraction, matching, explanations
├── database/         PostgreSQL schema + seed data
├── infrastructure/   Terraform — VPC, ECS Fargate, RDS, S3, SQS, IAM
└── docs/             Architecture, ADRs, post-mortem
```
