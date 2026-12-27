# Engineering Post-Mortem & Lessons Learned

This document captures real bugs, operational gotchas, and trade-offs encountered while building the AI Finance Operations Assistant (Steps 1–9).

---

## 1. Presigned Upload Race Condition (S3 → SQS)

- **Symptom:** The worker could pick up a job message from SQS before the browser finished uploading the PDF bytes to S3, causing failed reads.
- **Root Cause:** Enqueuing the SQS message during `POST /jobs` (before the client executed the presigned `PUT` requests).
- **Fix:** Split job creation from enqueueing. The browser uploads all files to S3, checks `res.ok` on every `PUT`, and only then calls `POST /jobs/{job_id}/start` to enqueue the SQS message.
- **Lesson:** Never publish an async message referencing an external artifact until the artifact is confirmed written.

## 2. Docker Container Startup Failure Without `.env`

- **Symptom:** `finops-api:local` built cleanly but crashed on `docker run` with:
  1. `botocore.exceptions.NoRegionError` (`api/src/routes/jobs.py` creating SQS client at import time)
  2. `openai.OpenAIError` (`api/src/routes/chat.py` creating OpenAI client at import time)
- **Root Cause:** `.dockerignore` rightly excluded `.env` so secrets aren't baked into images, and module-level client initialization requires `AWS_DEFAULT_REGION` and `OPENAI_API_KEY` at startup.
- **Fix:** Pass runtime env vars via `-e` / `--env-file` locally and via ECS Task Definitions + Secrets Manager in AWS.
- **Lesson:** Fail-fast on missing required configuration is desirable in production so broken containers never silently pass `/health` checks.

## 3. AWS Free Plan SCP Blocking Terraform (`p-p1jrfdev`)

- **Symptom:** Even after attaching a scoped IAM policy to the deployer user (`vignesh`), `terraform plan` and CLI calls (`ec2`, `s3`, `sqs`, `ecr`) failed with `explicit deny in a service control policy`.
- **Root Cause:** AWS's newer Free Plan places projects inside an AWS-managed Organization with an SCP blocking services outside the Free Plan until upgraded. An explicit Deny in an SCP overrides every IAM Allow.
- **Fix / Mitigation:** Validated the full Terraform stack offline with `terraform fmt` and `terraform validate`, kept the deploy runbook ready in `docs/architecture.md`, and avoided committing any secrets or state files.
- **Lesson:** Always distinguish **IAM identity policies** from **Organization SCPs** when debugging 403 errors on AWS.

## 4. Production Hardening Backlog (Before Live Traffic)

- Add an **ACM certificate + HTTPS listener (443)** on the ALB so CloudFront (HTTPS) does not hit browser mixed-content errors calling an HTTP ALB.
- Move `DATABASE_URL` from ECS `environment` into **AWS Secrets Manager** alongside `OPENAI_API_KEY` and `JWT_SECRET`.
- Switch VPC from budget-friendly public-subnet ECS (no NAT Gateway, saves ~$32–35/mo during learning) to **private subnets + NAT Gateway** for strict production isolation.
- Enable **RDS Multi-AZ**, **deletion protection**, and **7+ day backup retention** for `prod`.
- Add automated CI/CD checks (`pytest`, `npm run build`, `terraform validate`) on pull requests.
