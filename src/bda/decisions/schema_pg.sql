-- Billing Dispute Agent: decision store on PostgreSQL with row-level security (Tenancy T7).
-- Idempotent. Run as a superuser or the database owner: PgStore.migrate(owner_dsn).
--
--   bda_owner  owns every table and function; cannot log in.
--   bda_app    the application's login role. Not an owner, no BYPASSRLS, no DELETE, no access to api_keys.
--              Every tenant table admits only rows whose tenant_id equals the transaction's app.tenant_id.

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bda_owner') THEN
    CREATE ROLE bda_owner NOLOGIN;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bda_app') THEN
    CREATE ROLE bda_app LOGIN NOBYPASSRLS NOSUPERUSER NOCREATEDB NOCREATEROLE;
  END IF;
END $$;

GRANT USAGE ON SCHEMA public TO bda_app;
GRANT CREATE, USAGE ON SCHEMA public TO bda_owner;
SET ROLE bda_owner;

-- tenant of the current transaction; NULL when unset, which matches no row
CREATE OR REPLACE FUNCTION app_tenant() RETURNS text LANGUAGE sql STABLE
  AS $$ SELECT NULLIF(current_setting('app.tenant_id', true), '') $$;

CREATE TABLE IF NOT EXISTS tenants (
  tenant_id     text PRIMARY KEY,
  display_name  text NOT NULL,
  status        text NOT NULL CHECK (status IN ('active', 'suspended'))
);

-- API keys are stored as SHA-256 only. The application never reads this table; it calls resolve_api_key.
CREATE TABLE IF NOT EXISTS api_keys (
  key_sha256  text PRIMARY KEY CHECK (key_sha256 ~ '^[0-9a-f]{64}$'),
  tenant_id   text NOT NULL REFERENCES tenants,
  role        text NOT NULL CHECK (role IN ('caller', 'approver')),
  label       text NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS disputes (
  dispute_id   text NOT NULL,
  tenant_id    text NOT NULL REFERENCES tenants,
  customer_id  text NOT NULL,
  invoice_id   text NOT NULL,
  message      text NOT NULL,
  filed_at     date NOT NULL,
  channel      text NOT NULL,
  status       text NOT NULL CHECK (status IN ('received', 'running', 'decided', 'failed')),
  created_at   timestamptz NOT NULL,
  PRIMARY KEY (tenant_id, dispute_id)
);

CREATE TABLE IF NOT EXISTS decisions (
  dispute_id        text NOT NULL,
  tenant_id         text NOT NULL REFERENCES tenants,
  invoice_id        text NOT NULL,
  session_id        text,
  filed_at          date NOT NULL,
  decision          text NOT NULL CHECK (decision IN ('valid', 'partly_valid', 'invalid')),
  root_cause        text NOT NULL,
  subtype           text,
  signature         text,
  credit_minor      bigint NOT NULL CHECK (credit_minor >= 0),
  collected_minor   bigint NOT NULL CHECK (collected_minor >= 0),
  remedy            text NOT NULL CHECK (remedy IN ('credit_note', 'refund_duplicate_payment', 'none')),
  duplicate_charge  text,
  decision_hash     text NOT NULL,
  route             text NOT NULL CHECK (route IN ('auto_credit', 'approval', 'no_credit', 'blocked')),
  status            text NOT NULL CHECK (status IN ('closed', 'approved', 'awaiting_approval', 'credited',
                                                    'credit_rejected', 'rejected_by_validator')),
  validator         jsonb NOT NULL,
  created_at        timestamptz NOT NULL,
  PRIMARY KEY (tenant_id, dispute_id)
);

CREATE TABLE IF NOT EXISTS approvals (
  approval_id    text PRIMARY KEY,
  tenant_id      text NOT NULL,
  dispute_id     text NOT NULL,
  credit_minor   bigint NOT NULL CHECK (credit_minor > 0),
  decision_hash  text NOT NULL,
  reason         text NOT NULL CHECK (reason IN ('above_approval_limit', 'outside_refund_window')),
  status         text NOT NULL CHECK (status IN ('pending', 'approved', 'rejected')),
  decided_by     text,
  decided_at     timestamptz,
  created_at     timestamptz NOT NULL,
  FOREIGN KEY (tenant_id, dispute_id) REFERENCES decisions (tenant_id, dispute_id)  -- same tenant as its decision
);

CREATE TABLE IF NOT EXISTS credits (
  idempotency_key  text PRIMARY KEY,
  tenant_id        text NOT NULL,
  dispute_id       text NOT NULL,
  invoice_id       text NOT NULL,
  kind             text NOT NULL CHECK (kind IN ('credit_note', 'refund_duplicate_payment')),
  amount_minor     bigint NOT NULL CHECK (amount_minor > 0),
  external_id      text,
  status           text NOT NULL CHECK (status IN ('pending', 'issued')),
  created_at       timestamptz NOT NULL,
  FOREIGN KEY (tenant_id, dispute_id) REFERENCES decisions (tenant_id, dispute_id),
  CHECK (idempotency_key LIKE 'bda-' || tenant_id || '-%')                          -- key names its tenant
);

CREATE TABLE IF NOT EXISTS alerts (
  alert_id      text PRIMARY KEY,
  tenant_id     text NOT NULL REFERENCES tenants,
  signature     text NOT NULL,
  dispute_ids   jsonb NOT NULL,
  count         int NOT NULL CHECK (count > 0),
  window_start  date NOT NULL,
  window_end    date NOT NULL,
  notify        jsonb NOT NULL,
  created_at    timestamptz NOT NULL
);

-- Row-level security: enabled and forced on every tenant table (forced also binds the owner).
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['tenants', 'disputes', 'decisions', 'approvals', 'credits', 'alerts'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_isolation ON %I', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %I USING (tenant_id = app_tenant()) '
                   'WITH CHECK (tenant_id = app_tenant())', t);
  END LOOP;
END $$;

-- The one pre-tenant lookup: key hash -> (tenant, role) for an active tenant. Owner rights, pinned search_path.
CREATE OR REPLACE FUNCTION resolve_api_key(p_key_sha256 text)
  RETURNS TABLE (tenant_id text, role text)
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp
AS $$
  SELECT k.tenant_id, k.role FROM api_keys k
  WHERE k.key_sha256 = p_key_sha256
    AND EXISTS (SELECT 1 FROM tenants t WHERE t.tenant_id = k.tenant_id AND t.status = 'active')
$$;
-- tenants is RLS-forced, so the EXISTS above runs with no tenant set and would see nothing; give the owner a
-- read-only policy for this lookup (the application role is not the owner and gains nothing from it).
DROP POLICY IF EXISTS owner_key_lookup ON tenants;
CREATE POLICY owner_key_lookup ON tenants FOR SELECT TO bda_owner USING (true);

RESET ROLE;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC, bda_app;
REVOKE ALL ON FUNCTION resolve_api_key(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION resolve_api_key(text), app_tenant() TO bda_app;
GRANT SELECT ON tenants TO bda_app;
GRANT SELECT, INSERT, UPDATE ON disputes, decisions, approvals, credits, alerts TO bda_app;
-- no DELETE anywhere; no privilege at all on api_keys
