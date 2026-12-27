# System Architecture — AI Finance Operations Assistant

## Overview

A multi-tenant web application where Indian MSMEs and accounting firms upload **invoices**, **purchase orders**, and **bank statements**. The system extracts structured data, runs deterministic reconciliation checks, flags mismatches with plain-English AI explanations, and exposes a SQL-backed finance assistant chat.

## High-Level Data Flow

```text
Browser (React + TypeScript + RTK Query)
   │
   ├── 1. POST /jobs ────────────────────────► FastAPI API (api/)
   │      (returns job_id + presigned URLs)        │
   │                                               ├── writes upload_job row ──► PostgreSQL
   │                                               └── signs URLs ─────────────► S3
   │
   ├── 2. PUT <presigned URL> ─────────────────────────────────────────────────► S3 (documents)
   │      (browser verifies res.ok)
   │
   ├── 3. POST /jobs/{job_id}/start ─────────► FastAPI API ──► SQS (jobs queue)
   │                                                               │
   │                                                               ▼
   │                                           Python Worker (worker/)
   │                                               ├── downloads PDF/image ────► S3
   │                                               ├── extracts JSON ──────────► GPT-4o Vision
   │                                               ├── runs deterministic match rules
   │                                               ├── explains mismatches ────► GPT-4o
   │                                               └── saves results ──────────► PostgreSQL
   │
   └── 4. GET /jobs/{id}, /matches, /chat ───► FastAPI API ──► PostgreSQL (+ GPT-4o for chat)
```

## Components

| Service / Layer | Technology | Responsibility |
|---|---|---|
| `frontend/` | React + TypeScript + Redux Toolkit (RTK Query) | Login, dashboard, presigned S3 upload flow, mismatch review, chat assistant |
| `api/` | Python 3.11 + FastAPI + Pydantic | JWT auth, presigned URL generation, job orchestration, match queries, chat API |
| `worker/` | Python 3.11 + PyMuPDF + RapidFuzz + boto3 | SQS polling loop, PDF/image extraction, deterministic matching, mismatch explanations |
| `database/` | PostgreSQL 16 | Multi-tenant relational store (`tenants`, `users`, `upload_jobs`, `invoices`, `purchase_orders`, `bank_transactions`, `match_results`, etc.) |
| `infrastructure/` | Terraform (AWS Provider `~> 5.0`) | VPC, S3, SQS + DLQ, ECR, Secrets Manager, RDS Postgres 16, IAM, ALB, ECS Fargate, CloudFront |

## Local vs. AWS Mapping

| Concern | Local (Steps 1–8) | AWS (Step 9 Terraform) |
|---|---|---|
| Database | Docker `postgres:16` | RDS PostgreSQL 16 (`db.t4g.micro`, private subnets) |
| Object storage | LocalStack S3 (`:4566`) | Private S3 bucket (+ encryption, versioning, CORS) |
| Queue | LocalStack SQS (`:4566`) | SQS queue (`300s` visibility, `20s` long polling) + DLQ (3 retries) |
| Backend compute | Local Python venvs | ECS Fargate (`api` behind ALB, `worker` polling SQS) |
| Container registry | Local Docker images | Amazon ECR (`scan_on_push`, keep last 5 images) |
| Secrets | Local `.env` files | AWS Secrets Manager (injected into ECS at startup) |
| AWS Auth | Dummy LocalStack keys | IAM Task Roles (zero access keys in containers) |
| Frontend hosting | Vite dev server (`:5173`) | Private S3 + CloudFront (OAC, HTTPS, SPA fallback) |

## Multi-Tenancy & Security

- **Strict tenant isolation:** Every table includes `tenant_id`. Every query in `api/` and `worker/` filters by `tenant_id` derived from the verified JWT (never trusted from request body).
- **Auth:** `bcrypt` password hashing + HS256 JWT tokens verified on all protected routes.
- **Direct-to-S3 uploads:** Browser uploads bytes directly to S3 via short-lived presigned `PUT` URLs, verifies `res.ok`, then calls `POST /jobs/{job_id}/start` so the worker never reads missing files.
- **Least-privilege IAM:**
  - `api` Task Role: `s3:PutObject`, `s3:GetObject`, `sqs:SendMessage` on project resources only.
  - `worker` Task Role: `s3:GetObject`, `sqs:ReceiveMessage`, `sqs:DeleteMessage`, `sqs:ChangeMessageVisibility`, `sqs:GetQueueAttributes`.
- **Network layering:** Internet → `alb-sg` (80) → `ecs-tasks-sg` (8000) → `rds-sg` (5432 in private subnets with no internet route).

## AWS Deployment Runbook (Pending Account Upgrade)

1. Set a **$5–$10 AWS Budget alert** in Billing.
2. Export `TF_VAR_db_password` (or place it in gitignored `infrastructure/terraform.tfvars`).
3. Run `terraform init && terraform plan && terraform apply` inside `infrastructure/`.
4. Populate `OPENAI_API_KEY` and `JWT_SECRET` in Secrets Manager (`finops-ai/dev/app-secrets`).
5. Build and push `api/` and `worker/` Docker images to the ECR URLs from `terraform output`.
6. Apply `database/schema.sql` to RDS PostgreSQL.
7. Build `frontend/` (`npm run build`), sync `frontend/dist/` to `frontend_bucket_name`, and invalidate CloudFront.
8. Add an ACM certificate + HTTPS listener to the ALB before pointing production traffic from CloudFront.
9. Run `terraform destroy` when finished testing to stop hourly charges.
