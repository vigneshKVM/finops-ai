-- ============================================================
-- AI Finance Operations Assistant — Database Schema
-- Run this once on a fresh PostgreSQL database
-- ============================================================

-- Tenants (one row per business)
-- Every other table points back to this one via tenant_id
CREATE TABLE tenants (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name          TEXT NOT NULL,
  plan          TEXT NOT NULL DEFAULT 'starter',  -- starter | business | professional | enterprise
  doc_count_month INTEGER NOT NULL DEFAULT 0,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Users (many users can belong to one tenant)
CREATE TABLE users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id     UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  email         TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL DEFAULT 'member',   -- admin | member
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Upload jobs (one row per batch of documents uploaded)
CREATE TABLE upload_jobs (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id      UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  created_by     UUID NOT NULL REFERENCES users(id),
  status         TEXT NOT NULL DEFAULT 'queued',  -- queued | processing | done | failed
  doc_type       TEXT NOT NULL,                   -- invoice | purchase_order | bank_statement
  total_docs     INTEGER,
  processed_docs INTEGER NOT NULL DEFAULT 0,
  error_message  TEXT,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at   TIMESTAMPTZ
);

-- Invoices (extracted from uploaded invoice documents)
CREATE TABLE invoices (
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id            UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  job_id               UUID NOT NULL REFERENCES upload_jobs(id),
  s3_key               TEXT NOT NULL,
  invoice_number       TEXT,
  vendor_name          TEXT,
  vendor_gstin         TEXT,
  issue_date           DATE,
  due_date             DATE,
  subtotal             NUMERIC(14, 2),
  tax_amount           NUMERIC(14, 2),
  total_amount         NUMERIC(14, 2),
  currency             TEXT NOT NULL DEFAULT 'INR',
  line_items           JSONB,
  extraction_confidence NUMERIC(4, 3),
  extraction_raw       JSONB,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Purchase orders (extracted from uploaded PO documents)
CREATE TABLE purchase_orders (
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id            UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  job_id               UUID NOT NULL REFERENCES upload_jobs(id),
  s3_key               TEXT NOT NULL,
  po_number            TEXT,
  vendor_name          TEXT,
  vendor_gstin         TEXT,
  issue_date           DATE,
  expected_amount      NUMERIC(14, 2),
  currency             TEXT NOT NULL DEFAULT 'INR',
  line_items           JSONB,
  extraction_confidence NUMERIC(4, 3),
  extraction_raw       JSONB,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Bank transactions (extracted from uploaded bank statements)
CREATE TABLE bank_transactions (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id        UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  job_id           UUID NOT NULL REFERENCES upload_jobs(id),
  transaction_date DATE NOT NULL,
  value_date       DATE,
  description      TEXT,
  debit_amount     NUMERIC(14, 2),
  credit_amount    NUMERIC(14, 2),
  balance          NUMERIC(14, 2),
  reference_number TEXT,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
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
  ai_explanation      TEXT,
  ai_explanation_at   TIMESTAMPTZ,
  reviewed_by         UUID REFERENCES users(id),
  reviewed_at         TIMESTAMPTZ,
  resolution_note     TEXT,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Chat threads (one thread per conversation in the finance assistant)
CREATE TABLE chat_threads (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id  UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  user_id    UUID NOT NULL REFERENCES users(id),
  title      TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Chat messages (individual messages inside a thread)
CREATE TABLE chat_messages (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  thread_id  UUID NOT NULL REFERENCES chat_threads(id) ON DELETE CASCADE,
  tenant_id  UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  role       TEXT NOT NULL,   -- user | assistant
  content    TEXT NOT NULL,
  sources    JSONB,           -- [{table, record_id, excerpt}]
  tokens_used INTEGER,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ============================================================
-- Indexes — speeds up the most common queries
-- ============================================================
CREATE INDEX idx_invoices_tenant       ON invoices(tenant_id);
CREATE INDEX idx_invoices_number       ON invoices(tenant_id, invoice_number);
CREATE INDEX idx_pos_tenant            ON purchase_orders(tenant_id);
CREATE INDEX idx_bank_tenant           ON bank_transactions(tenant_id);
CREATE INDEX idx_match_results_tenant  ON match_results(tenant_id);
CREATE INDEX idx_match_results_status  ON match_results(tenant_id, match_status);
CREATE INDEX idx_chat_threads_tenant   ON chat_threads(tenant_id, user_id);

-- ============================================================
-- Seed data — one test tenant and one test user
-- Password hash below is bcrypt of "password123" (for local dev only)
-- ============================================================
INSERT INTO tenants (id, name, plan)
VALUES (
  'a0000000-0000-0000-0000-000000000001',
  'Test Business Pvt Ltd',
  'starter'
);

INSERT INTO users (id, tenant_id, email, password_hash, role)
VALUES (
  'b0000000-0000-0000-0000-000000000001',
  'a0000000-0000-0000-0000-000000000001',
  'admin@testbusiness.com',
  '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj4oZ4Pn/5Hy',
  'admin'
);
