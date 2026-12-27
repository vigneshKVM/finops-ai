---
description: Project spec, architecture decisions, security rules, and learning-focused collaboration guidelines for the AI Finance Operations Assistant.
---

# Project Spec — AI Finance Operations Assistant

> This is the living workspace rule & spec for Antigravity. Update it as decisions change.
> Read and follow this before starting any new step.

---

## How to Work With Me (Learning Mode)

The goal of this project is not just shipping features — it is **learning software and cloud engineering by building it**:

- **Teach as you build:** Briefly explain the *why* behind each design decision, library, and code change (not just what changed).
- **Connect to familiar concepts:** Draw analogies to Node/Express, Zod, and React patterns when explaining Python, FastAPI, Pydantic, SQLAlchemy, and AWS/Terraform concepts.
- **Introduce key concepts before new steps:** Before starting each step (especially Step 9: Terraform, ECS Fargate, VPC, IAM, RDS, etc.), explain the core concepts clearly before writing config or code.
- **Keep changes incremental and testable:** Build one clear piece at a time so I can run, verify, and understand it. Tell me exactly how to test each change and what output to expect.
- **Call out mistakes & trade-offs clearly:** When debugging or reviewing code, explain the root cause (race conditions, tenant-isolation gaps, security pitfalls, etc.) and why the fix prevents it.
- **Do not skip ahead silently:** Stay aligned with the Build Sequence below and confirm big architectural changes before applying them.

---

## What We Are Building

A web app where Indian small businesses upload invoices, purchase orders, and bank statements.
The system extracts data from those documents, matches them against each other, flags mismatches,
and explains in plain English what is wrong. A chat interface lets users ask questions about their records.

**The goal is to save finance teams 5–10 hours/week and catch payment errors early.**

---

## Who It Is For

- Indian MSMEs: distributors, wholesalers, small manufacturers
- Accounting firms managing multiple clients

---

## Tech Stack

| Layer | Technology | Why |
|---|---|---|
| Frontend | React + TypeScript | Familiar, component-based |
| State management | Redux Toolkit (RTK) | Project rule — always use RTK |
| API calls | RTK Query | Built into RTK, handles caching |
| Backend API | Python + FastAPI | Learn Python properly; similar structure to Express/Fastify |
| Data validation | Pydantic | FastAPI's built-in model validation, like Zod for Python |
| ORM | SQLAlchemy | Most widely used Python ORM, good for learning |
| Database | PostgreSQL | Relational data, multi-tenant by design |
| Document processing | Python worker | Same language as API — one language to learn on the backend |
| AI extraction | GPT-4o vision | Extract structured data from PDFs/images |
| AI explanation | GPT-4o | Plain-English mismatch explanations |
| AI chat | GPT-4o + SQL retrieval | Finance assistant, SQL not vector search |
| Queue | AWS SQS (LocalStack locally) | Decouple upload from processing |
| File storage | AWS S3 (LocalStack locally) | Store uploaded documents |
| Infrastructure | Docker (local), AWS + Terraform (production) | |

---

## Repo Structure

Everything lives in one repo (monorepo). Three folders, three services.

```
AI-finance-operation/
├── frontend/          ← React app (TypeScript)
├── api/               ← Python FastAPI backend
├── worker/            ← Python document processor (SQS consumer)
├── database/          ← PostgreSQL schema (schema.sql)
├── docs/
│   ├── architecture.md
│   └── decisions/
├── .kiro/
│   └── steering/
│       └── project-spec.md   ← original Kiro steering spec
├── AGENTS.md                 ← this file (Antigravity workspace rules)
├── docker-compose.yml        ← runs postgres + localstack locally
└── README.md
```

---

## Build Sequence

We build in this exact order. Each step produces something you can run and test.
Do not skip a step. Each step is a dependency for the next.

| Step | What we build | Done when |
|---|---|---|
| 1 | Local environment setup | Python, Node, Docker installed. Postgres running. Tables created. |
| 2 | Database schema | All tables exist. One test tenant and user in DB. |
| 3 | Python worker — extraction | Given a PDF, extract structured JSON and store in DB |
| 4 | Python worker — matching engine | Given invoices + POs + bank rows, produce correct match_results |
| 5 | Python worker — SQS integration | Drop message on queue, worker picks it up and processes |
| 6 | FastAPI — auth + jobs | Register, login, create job, poll status via /docs UI |
| 7 | FastAPI — matches + chat | Query matches, resolve mismatches, finance assistant chat |
| 8 | React frontend | Full end-to-end flow in the browser |
| 9 | AWS deployment | Terraform provisions real AWS, app runs on live URL |
| 10 | Documentation | Decision docs + post-mortem written |

---

## Current Step

**All build steps written — Step 9 live AWS apply pending Free Plan upgrade**

## Completed Steps

- ✅ Step 1 — Local environment (pyenv, Python 3.11, nvm, Node 24, Docker)
- ✅ Step 2 — Database schema (all 9 tables, indexes, seed data)
- ✅ Step 3 — Python worker extraction (PDF parser, GPT-4o, DB save)
- ✅ Step 4 — Matching engine (duplicate check, invoice→PO, PO→bank)
- ✅ Step 5 — Mismatch explainer (GPT-4o explanation for each mismatch)
- ✅ Step 6 — SQS polling loop (full worker pipeline end to end)
- ✅ Step 7 — FastAPI backend (auth, jobs, matches, chat routes)
- ✅ Step 8 — React frontend (login, dashboard, upload, mismatches, assistant)
- 🟡 Step 9 — AWS Deployment (Dockerfiles + full Terraform stack in `infrastructure/` validated offline; live `terraform apply` pending AWS Free Plan upgrade)
- ✅ Step 10 — Documentation (`docs/architecture.md`, `docs/decisions/001–004`, `docs/post-mortem.md`)

---

## Step 1 Detail — Local Environment

### What needs to be installed

| Tool | Purpose | How |
|---|---|---|
| pyenv | Manages Python versions | Install pyenv first, then Python via pyenv |
| Python 3.11 | Runs both the API and the worker | Via pyenv |
| nvm | Manages Node.js versions | Needed only for the React frontend build |
| Node.js v20 LTS | Runs the frontend dev server | Via nvm |
| Docker Desktop | Runs Postgres and LocalStack locally | Install Docker Desktop |
| psql | PostgreSQL CLI client | Comes with Docker Postgres image — no separate install needed |

### Why Python for both the API and the worker

You want to learn Python properly. Having it in two places (API + worker) means you'll
write Python every day across different problem types — HTTP handling, DB queries,
file processing, calling external APIs, async jobs. That's the fastest way to get comfortable.

FastAPI is the right framework to learn on because:
- Routes look almost identical to Express: `@app.get("/users")` vs `app.get("/users")`
- Pydantic models are like Zod schemas — define the shape of data, get validation for free
- Auto-generated Swagger UI at `/docs` — test every endpoint without Postman
- Async support built in — same `async/await` concept you know from Node

### Why Node.js only for the frontend build

Node.js is still needed to run Vite (React build tool) and npm.
But you won't write Node.js application code — only Python on the backend.

### docker-compose.yml

This file tells Docker what to run locally:

```yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: finops
      POSTGRES_USER: finops
      POSTGRES_PASSWORD: localdev
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data

  localstack:
    image: localstack/localstack:4.0
    environment:
      SERVICES: s3,sqs
      DEFAULT_REGION: ap-south-1
    ports:
      - "4566:4566"
    volumes:
      - localstack_data:/var/lib/localstack

volumes:
  postgres_data:
  localstack_data:
```

**Note on Textract:** LocalStack does not support AWS Textract in the free tier.
We skip Textract for now and use GPT-4o vision directly. This simplifies local development.
We can add Textract later when deploying to real AWS.

### Done Criteria for Step 1

- [ ] pyenv installed, `pyenv --version` works
- [ ] Python 3.11 installed via pyenv, `python3 --version` shows 3.11.x
- [ ] nvm installed, `nvm --version` works
- [ ] Node.js 20 installed, `node -v` shows v20.x.x
- [ ] Docker Desktop installed and running
- [ ] `docker compose up` starts Postgres and LocalStack
- [ ] Can connect to Postgres: `psql postgresql://finops:localdev@localhost:5432/finops`

---

## Architectural Decisions (Summary)

Full decision documents go in `docs/decisions/`. These are the summaries.

### Why deterministic matching, not AI matching

Matching rules are written as code (invoice number match, vendor fuzzy match, amount within 1%).
AI is used only to *explain* mismatches, not to *find* them.
Reason: deterministic rules are auditable, testable, and consistent.
An AI model deciding "is this a match?" would produce different answers on different runs
and you could not explain why to a finance auditor.

### Why GPT-4o vision for extraction (not Textract first)

Textract is powerful but adds AWS-specific complexity during local dev.
GPT-4o vision handles both PDFs and images in one API call.
We start with GPT-4o, add Textract as a production optimization later.

### Why SQL retrieval for the finance assistant (not vector search)

Financial records have exact identifiers (invoice numbers, amounts, dates).
When a user asks "why is INV-2847 unreconciled?", they want that specific record.
A vector similarity search returns *similar* records, not the exact one.
SQL gives exact retrieval. Vector search is a future feature for open-ended queries.

### Why FastAPI API + separate Python worker (two services, not one)

Document extraction takes 2–10 seconds per page.
If this ran inside the FastAPI request handler, every upload would block for minutes.
SQS queue decouples the upload from the processing.
User gets an immediate job ID. Worker processes in the background.
Both are Python — same language, different responsibilities.

### Why monorepo (not separate repos)

One developer, one project, shared git history.
Separate repos make sense when separate teams deploy independently.
We are not at that stage.

---

## Multi-tenancy Rule (Non-Negotiable)

Every database table has a `tenant_id` column.
Every database query in the API filters by `tenant_id`.
Every database query in the worker filters by `tenant_id`.
If any query touches the database without a `tenant_id` filter, it is a bug.

This means one business can never see another business's data, even if they share a database.

---

## Security Rules

- Passwords: bcrypt hashed, never stored in plain text
- Auth: JWT tokens, verified on every API request after `/auth` routes
- S3 uploads: presigned URLs only — the browser uploads directly to S3, the API never receives the file bytes. The client must verify `res.ok` on each `PUT` upload, then call `POST /jobs/{job_id}/start` so SQS is only enqueued after the files exist in S3.
- Secrets: in environment variables, never in code or committed to git
- Tenant isolation: `tenant_id` in every query — see multi-tenancy rule above

---

## Key Concepts to Understand Before Each Step

These will be explained at each step as we reach them:
- Step 1: What is Docker, what is a container, what is docker-compose, what is a virtual environment in Python
- Step 2: What is a database schema, what is a UUID, what is a foreign key
- Step 3: What is an async worker, what is a job queue, how Python calls OpenAI
- Step 4: What is fuzzy matching, what is a tolerance threshold
- Step 5: What is SQS, what is a message queue, what is visibility timeout
- Step 6: What is JWT, what is middleware, what is a presigned URL, how FastAPI routes work
- Step 7: What is SSE (Server-Sent Events), what is streaming in FastAPI
- Step 8: What is RTK Query, what is optimistic update
- Step 9: What is Terraform, what is ECS Fargate, what is a VPC
- Step 10: How to write clear ADRs (Architecture Decision Records) and post-mortems
