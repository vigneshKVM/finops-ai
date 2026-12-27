# Full AWS Architecture & Resource Guide

A complete reference of **every AWS resource** defined in `infrastructure/`, how Terraform builds them step by step, and exactly what happens during every user action at runtime.

> **Region:** `ap-south-1` (Mumbai) · **Project prefix:** `finops-ai-dev` · **Layout:** Budget-friendly (no NAT Gateway, private subnets for RDS)

---

## 1. Visual Architecture

```mermaid
flowchart TB
  User["User Browser (React SPA)"]

  subgraph EDGE["Edge / Public Hosting"]
    CF["CloudFront CDN\n(HTTPS, OAC, PriceClass_200)"]
    WEB["S3 Frontend Bucket\n(private, frontend/dist/)"]
  end

  subgraph VPC["VPC (10.0.0.0/16) — 2 Availability Zones"]
    IGW["Internet Gateway"]

    subgraph PUB["Public Subnets (10.0.1.0/24, 10.0.2.0/24)"]
      ALB["Application Load Balancer\n(alb-sg: TCP 80 from 0.0.0.0/0)"]
      API["ECS Fargate: api\n(ecs-tasks-sg: TCP 8000 from alb-sg only)"]
      WRK["ECS Fargate: worker\n(ecs-tasks-sg: no inbound)"]
    end

    subgraph PRIV["Private Subnets (10.0.10.0/24, 10.0.11.0/24) — No Internet Route"]
      RDS["RDS PostgreSQL 16\n(db.t4g.micro, rds-sg: TCP 5432 from ecs-tasks-sg only)"]
    end
  end

  subgraph MANAGED["AWS Managed Services"]
    S3DOCS["S3 Documents Bucket\n(private, AES-256, versioned, CORS)"]
    SQS["SQS Jobs Queue\n(300s visibility, 20s long poll)"]
    DLQ["SQS Dead-Letter Queue\n(after 3 failures, 14d retention)"]
    ECR["ECR Repositories\n(api & worker, last 5 images)"]
    SM["Secrets Manager\n(OPENAI_API_KEY, JWT_SECRET)"]
    CW["CloudWatch Logs\n(14-day retention)"]
  end

  OAI["OpenAI API\n(GPT-4o / GPT-4o Vision)"]

  User -->|"HTTPS GET /*"| CF
  CF -->|"OAC SigV4"| WEB
  User -->|"HTTP API calls"| IGW --> ALB --> API
  User -->|"Presigned PUT (PDF/image)"| S3DOCS

  API -->|"SQL (5432)"| RDS
  API -->|"SendMessage"| SQS
  API -->|"Sign presigned URL"| S3DOCS
  API -->|"Chat SQL+LLM"| OAI

  SQS -->|"ReceiveMessage (long poll)"| WRK
  SQS -.->|"maxReceiveCount = 3"| DLQ
  WRK -->|"GetObject"| S3DOCS
  WRK -->|"Extract & Explain"| OAI
  WRK -->|"Save invoices & matches"| RDS

  ECR -.->|"Pull image on start"| API
  ECR -.->|"Pull image on start"| WRK
  SM -.->|"Inject secrets on start"| API
  SM -.->|"Inject secrets on start"| WRK
  API -.->|"stdout/stderr"| CW
  WRK -.->|"stdout/stderr"| CW
```

---

## 2. Step-by-Step: What Terraform Builds (Provisioning Order)

Terraform resolves dependencies automatically and creates resources roughly in this order:

| Order | Layer | Files | What gets created & why |
|---|---|---|---|
| **1** | Foundation | [main.tf](../infrastructure/main.tf), [variables.tf](../infrastructure/variables.tf) | Configures Terraform `>= 1.5`, AWS provider `~> 5.0`, region (`ap-south-1`), and `default_tags` (`Project`, `Environment`, `ManagedBy`). |
| **2** | Network (VPC) | [vpc.tf](../infrastructure/vpc.tf) | Creates the isolated `10.0.0.0/16` VPC, Internet Gateway, **2 public subnets** (for ALB & tasks), public route table (`0.0.0.0/0` → IGW), **2 private subnets** (no internet route), and the RDS DB Subnet Group. |
| **3** | Security Groups | [alb.tf](../infrastructure/alb.tf), [rds.tf](../infrastructure/rds.tf) | Creates the 3-tier firewall chain: `alb-sg` → `ecs-tasks-sg` → `rds-sg`. |
| **4** | Storage & Queue | [s3.tf](../infrastructure/s3.tf), [sqs.tf](../infrastructure/sqs.tf), [ecr.tf](../infrastructure/ecr.tf), [secrets.tf](../infrastructure/secrets.tf) | Creates the private documents S3 bucket (+ encryption, versioning, CORS), SQS DLQ + main jobs queue, ECR repos for `api` & `worker` (+ lifecycle policy), and the Secrets Manager container. |
| **5** | Database | [rds.tf](../infrastructure/rds.tf) | Provisions encrypted **RDS PostgreSQL 16** (`db.t4g.micro`, 20 GB gp3, `publicly_accessible = false`) inside the 2 private subnets. |
| **6** | IAM & Logs | [iam.tf](../infrastructure/iam.tf), [logs.tf](../infrastructure/logs.tf) | Creates CloudWatch log groups (14-day retention) and 3 least-privilege IAM roles (Execution Role, API Task Role, Worker Task Role). |
| **7** | Load Balancer | [alb.tf](../infrastructure/alb.tf) | Creates the public ALB, target group (`target_type = "ip"`, health check `GET /health` on port `8000`), and HTTP listener on port `80`. |
| **8** | Compute (ECS) | [ecs.tf](../infrastructure/ecs.tf) | Creates the ECS cluster, task definitions for `api` & `worker` (injecting env vars + Secrets Manager values), and launches 1 Fargate task for each service. |
| **9** | Frontend CDN | [frontend.tf](../infrastructure/frontend.tf) | Creates the private S3 frontend bucket, CloudFront OAC, CloudFront distribution (HTTPS + SPA fallback), and the bucket policy allowing **only** CloudFront to read objects. Also feeds the CloudFront URL into S3 documents CORS and API `ALLOWED_ORIGINS`. |

---

## 3. Complete Inventory of All AWS Resources

### Networking (`vpc.tf`)
| Terraform Resource | AWS Resource | Purpose |
|---|---|---|
| `aws_vpc.main` | VPC (`10.0.0.0/16`) | Private virtual network isolating all project resources. |
| `aws_internet_gateway.main` | Internet Gateway | Connects the VPC to the public internet. |
| `aws_subnet.public[0..1]` | 2 Public Subnets (2 AZs) | `10.0.1.0/24`, `10.0.2.0/24` with auto public IPs. Hosts ALB and (no-NAT layout) ECS tasks. |
| `aws_route_table.public` | Route Table | Sends `0.0.0.0/0` traffic from public subnets to the IGW. |
| `aws_route_table_association.public[0..1]` | Route Table Associations | Attaches the public route table to both public subnets. |
| `aws_subnet.private[0..1]` | 2 Private Subnets (2 AZs) | `10.0.10.0/24`, `10.0.11.0/24` with **no** internet route. Houses RDS PostgreSQL. |
| `aws_db_subnet_group.main` | DB Subnet Group | Tells RDS it may run inside the 2 private subnets. |

### Storage & Messaging (`s3.tf`, `sqs.tf`, `ecr.tf`, `secrets.tf`)
| Terraform Resource | AWS Resource | Purpose |
|---|---|---|
| `aws_s3_bucket.documents` | S3 Bucket (`finops-ai-dev-docs-*`) | Stores uploaded invoices, POs, and bank statements. |
| `aws_s3_bucket_public_access_block.documents` | Public Access Block | Blocks all public ACLs/policies — access only via presigned URLs or IAM. |
| `aws_s3_bucket_server_side_encryption_configuration.documents` | SSE-S3 (AES-256) | Encrypts every stored file at rest. |
| `aws_s3_bucket_versioning.documents` | Versioning | Protects against accidental overwrites/deletes. |
| `aws_s3_bucket_cors_configuration.documents` | CORS Policy | Allows browser `PUT`/`GET`/`HEAD` from `localhost:5173` and CloudFront HTTPS URL. |
| `aws_sqs_queue.jobs_dlq` | SQS Dead-Letter Queue | Holds messages that fail 3 times (14-day retention) to prevent infinite OpenAI retries. |
| `aws_sqs_queue.jobs` | SQS Main Queue | `300s` visibility timeout (matches `worker/main.py`) + `20s` long polling + DLQ redrive (`maxReceiveCount = 3`). |
| `aws_ecr_repository.api` & `.worker` | 2 ECR Repositories | Private Docker registries with `scan_on_push = true`. |
| `aws_ecr_lifecycle_policy.api` & `.worker` | 2 Lifecycle Policies | Automatically expires old images beyond the latest 5. |
| `aws_secretsmanager_secret.app` | Secrets Manager Secret | Empty container (`finops-ai/dev/app-secrets`) for `OPENAI_API_KEY` & `JWT_SECRET`. |

### Database (`rds.tf`)
| Terraform Resource | AWS Resource | Purpose |
|---|---|---|
| `aws_security_group.rds` | Security Group (`rds-sg`) | Allows TCP `5432` **only** from `ecs-tasks-sg`. |
| `aws_db_instance.postgres` | RDS PostgreSQL 16 | `db.t4g.micro`, 20 GB encrypted gp3, private-only, single-AZ in dev, `skip_final_snapshot = true` in dev. |

### Identity & Logging (`iam.tf`, `logs.tf`)
| Terraform Resource | AWS Resource | Purpose |
|---|---|---|
| `aws_cloudwatch_log_group.api` & `.worker` | 2 Log Groups | Captures stdout/stderr from both containers (14-day retention). |
| `aws_iam_role.ecs_execution` | Execution Role | Used by **AWS ECS itself** to pull ECR images, write logs, and read `app-secrets`. |
| `aws_iam_role.api_task` | API Task Role | Used by **FastAPI (`boto3`)** — `s3:PutObject`, `s3:GetObject`, `sqs:SendMessage` only. |
| `aws_iam_role.worker_task` | Worker Task Role | Used by **Worker (`boto3`)** — `s3:GetObject`, `sqs:ReceiveMessage`, `DeleteMessage`, `ChangeMessageVisibility`, `GetQueueAttributes` only. |

### Load Balancer & Compute (`alb.tf`, `ecs.tf`)
| Terraform Resource | AWS Resource | Purpose |
|---|---|---|
| `aws_security_group.alb` | Security Group (`alb-sg`) | Allows inbound HTTP (`80`) from `0.0.0.0/0`. |
| `aws_security_group.ecs_tasks` | Security Group (`ecs-tasks-sg`) | Allows inbound TCP `8000` **only** from `alb-sg`. |
| `aws_lb.api` | Application Load Balancer | Public HTTP entry point across 2 AZs. |
| `aws_lb_target_group.api` | Target Group (`target_type = ip`) | Routes requests to Fargate API task IPs; checks `GET /health` every 30s. |
| `aws_lb_listener.http` | HTTP Listener (port 80) | Forwards all incoming traffic to the API target group. |
| `aws_ecs_cluster.main` | ECS Cluster | Logical group running both Fargate services (`containerInsights` disabled for low dev cost). |
| `aws_ecs_task_definition.api` | Task Def (`256` CPU / `512` MB) | Defines container image, port `8000`, env vars, secrets, logs, and IAM roles. |
| `aws_ecs_service.api` | Fargate Service (`desired_count = 1`) | Keeps 1 healthy API task running and registered with the ALB. |
| `aws_ecs_task_definition.worker` | Task Def (`256` CPU / `512` MB) | Defines worker image, env vars, `OPENAI_API_KEY` secret, logs, and IAM roles. |
| `aws_ecs_service.worker` | Fargate Service (`desired_count = 1`) | Keeps 1 worker task running and polling SQS. |

### Frontend Hosting (`frontend.tf`)
| Terraform Resource | AWS Resource | Purpose |
|---|---|---|
| `aws_s3_bucket.frontend` | S3 Bucket (`finops-ai-dev-web-*`) | Stores built React static assets (`frontend/dist/`). |
| `aws_s3_bucket_public_access_block.frontend` | Public Access Block | Prevents direct public S3 access. |
| `aws_cloudfront_origin_access_control.frontend` | CloudFront OAC (SigV4) | Signs CloudFront → S3 requests securely. |
| `aws_cloudfront_distribution.frontend` | CloudFront Distribution | Serves the SPA over HTTPS (`*.cloudfront.net`), redirects HTTP → HTTPS, maps `403`/`404` → `/index.html` (200) for React Router. |
| `aws_s3_bucket_policy.frontend` | S3 Bucket Policy | Grants `s3:GetObject` **only** to this exact CloudFront distribution ARN. |

---

## 4. Step-by-Step: What Happens at Runtime

```mermaid
sequenceDiagram
  actor U as User (Browser)
  participant CF as CloudFront + S3 (Web)
  participant ALB as ALB
  participant API as ECS API (FastAPI)
  participant S3 as S3 (Documents)
  participant SQS as SQS (Jobs Queue)
  participant W as ECS Worker
  participant DB as RDS Postgres
  participant AI as OpenAI GPT-4o

  U->>CF: 1. Open app URL (HTTPS)
  CF-->>U: Serve React app (index.html + JS/CSS)

  U->>ALB: 2. POST /auth/login
  ALB->>API: Forward to :8000
  API->>DB: Verify bcrypt hash
  DB-->>API: User + tenant_id
  API-->>U: Return signed JWT

  U->>ALB: 3. POST /jobs (file list + JWT)
  ALB->>API: Forward
  API->>DB: Insert upload_job (status=pending, tenant_id)
  API->>S3: Sign presigned PUT URLs (via API Task Role)
  API-->>U: Return job_id + presigned URLs

  U->>S3: 4. PUT files directly to S3 (check res.ok)
  S3-->>U: 200 OK

  U->>ALB: 5. POST /jobs/{job_id}/start
  ALB->>API: Forward
  API->>SQS: SendMessage({job_id, tenant_id, files})
  API-->>U: 200 OK (queued)

  loop Long poll (20s)
    W->>SQS: 6. ReceiveMessage
    SQS-->>W: Job message (hidden for 300s)
    W->>S3: 7. Download PDF/image (via Worker Task Role)
    W->>AI: 8. Extract structured JSON (GPT-4o Vision)
    W->>DB: 9. Save records & run deterministic matching
    W->>AI: 10. Explain mismatches (plain English)
    W->>DB: 11. Save match_results + mark job completed
    W->>SQS: 12. DeleteMessage
  end

  U->>ALB: 13. Poll GET /jobs/{id} & view /matches or /chat
  ALB->>API: Forward
  API->>DB: Tenant-scoped SQL query
  API-->>U: Results / GPT-4o chat answer
```

### What happens if the worker crashes mid-job?
1. The worker **never calls `DeleteMessage`**.
2. After `visibility_timeout_seconds = 300` (5 min), SQS automatically makes the message visible again for retry.
3. If it fails **3 times** (`maxReceiveCount = 3`), SQS moves it to the **Dead-Letter Queue (`jobs-dlq`)** so it doesn't loop forever or waste OpenAI credits.

---

## 5. Security Group Matrix (Who Can Talk to Whom)

| Source | Destination | Port | Protocol | Allowed? |
|---|---|---|---|---|
| Internet (`0.0.0.0/0`) | `alb-sg` (ALB) | `80` | TCP | Yes (add `443` with ACM cert for prod) |
| Internet (`0.0.0.0/0`) | `ecs-tasks-sg` | `8000` | TCP | **No** |
| Internet (`0.0.0.0/0`) | `rds-sg` (RDS) | `5432` | TCP | **No** (also no internet route in private subnet) |
| `alb-sg` (ALB) | `ecs-tasks-sg` (API) | `8000` | TCP | Yes |
| `ecs-tasks-sg` (API/Worker) | `rds-sg` (RDS) | `5432` | TCP | Yes |
| `ecs-tasks-sg` (API/Worker) | Internet (S3/SQS/ECR/OpenAI) | any | egress | Yes |

---

## 6. How Secrets & Config Reach Containers

| Variable | Source in AWS | Injected into |
|---|---|---|
| `AWS_DEFAULT_REGION` | `ecs.tf` (`environment`) | `api`, `worker` |
| `S3_BUCKET_NAME` | `ecs.tf` (from `aws_s3_bucket.documents.id`) | `api`, `worker` |
| `SQS_QUEUE_URL` | `ecs.tf` (from `aws_sqs_queue.jobs.url`) | `api`, `worker` |
| `DATABASE_URL` | `ecs.tf` (`locals.database_url`) *(harden to Secrets Manager for prod)* | `api`, `worker` |
| `JWT_EXPIRY_HOURS` | `ecs.tf` (`"24"`) | `api` |
| `ALLOWED_ORIGINS` | `ecs.tf` (`localhost:5173` + CloudFront URL) | `api` |
| `OPENAI_API_KEY` | **Secrets Manager** (`app-secrets`) | `api`, `worker` |
| `JWT_SECRET` | **Secrets Manager** (`app-secrets`) | `api` |
| AWS Credentials | **IAM Task Roles** (auto-rotated by ECS) | `api`, `worker` |

> **Never set** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, or `AWS_ENDPOINT_URL` inside ECS task definitions — omitting them tells `boto3` to use real AWS endpoints and the Task Role automatically.

---

## 7. Estimated Monthly Cost (`ap-south-1`, Learning/Dev)

*(Rough ballpark — always confirm in the AWS Pricing Calculator and set a **$5–$10 Budget alert** before running `terraform apply`.)*

| Resource | Est. Cost / Month | Notes |
|---|---|---|
| VPC, Subnets, IGW, Route Tables, SGs | **$0** | Free |
| S3 + CloudFront (low dev traffic) | **~$0–1** | Tiny storage & requests |
| SQS + DLQ | **$0** | First 1M requests/mo free |
| ECR (last 5 images) | **~$0.10–0.50** | $0.10/GB-month |
| Secrets Manager (1 secret) | **~$0.40** | Per secret/month |
| CloudWatch Logs (14d retention) | **~$0–1** | Small dev logs |
| **RDS PostgreSQL (`db.t4g.micro`)** | **~$13–15** | Largest single item (often free-tier eligible on eligible plans) |
| **ALB (Application Load Balancer)** | **~$16–18** | Fixed hourly charge even when idle |
| **ECS Fargate (2 × 0.25 vCPU / 512 MB)** | **~$18–20** | Running 24/7 (much less if up for a few hours & destroyed) |
| **NAT Gateway** | **$0 (omitted)** | Saved **~$32–35/mo** via our public-subnet + SG layout |

> **Learning tip:** Running `terraform apply` for a 2-hour live test and then `terraform destroy` typically costs **under $1 total**.

---

## 8. Before Production Checklist

1. Upgrade AWS Free Plan account so SCP `p-p1jrfdev` is lifted.
2. Attach an **ACM TLS certificate** + HTTPS listener (`443`) to the ALB (prevents mixed-content errors from HTTPS CloudFront).
3. Move `DATABASE_URL` into **Secrets Manager**.
4. Switch ECS tasks to **private subnets + NAT Gateway** for strict enterprise network isolation.
5. Enable **RDS Multi-AZ**, **deletion protection**, and **7+ day backup retention** (`environment = "prod"`).
6. Add CI/CD checks (`pytest`, `npm run build`, `terraform validate`) on pull requests.
