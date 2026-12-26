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

-- A managed database's owner (e.g. Neon's) is not a superuser: since PostgreSQL 16 the creator of a role is not
-- automatically allowed to SET ROLE to it, so grant that explicitly (no-op for a superuser).
DO $$ BEGIN
  IF NOT pg_has_role(current_user, 'bda_owner', 'SET') THEN
    EXECUTE format('GRANT bda_owner TO %I WITH SET TRUE, INHERIT FALSE', current_user);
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

-- grants are made by the owner of the objects (a managed database's owner holds no rights on them)
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC, bda_app;
REVOKE ALL ON FUNCTION resolve_api_key(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION resolve_api_key(text), app_tenant() TO bda_app;
GRANT SELECT ON tenants TO bda_app;
GRANT SELECT, INSERT, UPDATE ON disputes, decisions, approvals, credits, alerts TO bda_app;
-- no DELETE anywhere; no privilege at all on api_keys
RESET ROLE;

-- ---------------------------------------------------------------- Area 5: front ends
SET ROLE bda_owner;
ALTER TABLE disputes ADD COLUMN IF NOT EXISTS subject text NOT NULL DEFAULT 'Billing dispute';
ALTER TABLE decisions DROP CONSTRAINT IF EXISTS decisions_route_check;
ALTER TABLE decisions ADD CONSTRAINT decisions_route_check
  CHECK (route IN ('auto_credit', 'approval', 'no_credit', 'blocked', 'already_credited'));
ALTER TABLE disputes DROP CONSTRAINT IF EXISTS disputes_channel_check;
ALTER TABLE disputes ADD CONSTRAINT disputes_channel_check CHECK (channel IN ('rest', 'console', 'widget', 'slack', 'email'));

-- what the agents produced for a dispute filed through the API
CREATE TABLE IF NOT EXISTS dispute_results (
  tenant_id       text NOT NULL,
  dispute_id      text NOT NULL,
  session_id      text,
  stop_reason     text,
  resolution      jsonb,
  customer_reply  text,
  internal_note   text,
  validator       jsonb,
  decision_action jsonb,
  grader          jsonb,
  cost_cents      numeric(10, 2),
  tokens          jsonb,
  elapsed_s       numeric(10, 1),
  created_at      timestamptz NOT NULL,
  PRIMARY KEY (tenant_id, dispute_id),
  FOREIGN KEY (tenant_id, dispute_id) REFERENCES disputes (tenant_id, dispute_id)
);

-- append-only timeline per dispute (console, walkthrough, audit). Keyed by tenant + dispute id without a foreign key
-- to disputes: decisions recorded by evaluation runs have no API dispute row but still get approval events.
CREATE TABLE IF NOT EXISTS dispute_events (
  event_id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tenant_id   text NOT NULL,
  dispute_id  text NOT NULL,
  kind        text NOT NULL,
  detail      jsonb NOT NULL DEFAULT '{}'::jsonb,
  at          timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS dispute_events_by_dispute ON dispute_events (tenant_id, dispute_id, event_id);

-- outbound webhooks (REST integrations)
CREATE TABLE IF NOT EXISTS webhook_endpoints (
  endpoint_id  text PRIMARY KEY,
  tenant_id    text NOT NULL REFERENCES tenants,
  url          text NOT NULL CHECK (url ~ '^https://'),
  secret       text NOT NULL,
  events       jsonb NOT NULL,
  active       boolean NOT NULL DEFAULT true,
  created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS webhook_deliveries (
  delivery_id  text PRIMARY KEY,
  tenant_id    text NOT NULL REFERENCES tenants,
  endpoint_id  text NOT NULL REFERENCES webhook_endpoints,
  event        text NOT NULL,
  dispute_id   text,
  attempts     int NOT NULL DEFAULT 0,
  status_code  int,
  delivered    boolean NOT NULL DEFAULT false,
  last_error   text,
  created_at   timestamptz NOT NULL DEFAULT now(),
  updated_at   timestamptz NOT NULL DEFAULT now()
);

-- links to records in other systems (helpdesk ticket, Slack message)
CREATE TABLE IF NOT EXISTS external_links (
  tenant_id    text NOT NULL,
  dispute_id   text NOT NULL,
  system       text NOT NULL CHECK (system IN ('freshdesk', 'slack')),
  external_id  text NOT NULL,
  detail       jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at   timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, dispute_id, system)
);

ALTER TABLE dispute_events DROP CONSTRAINT IF EXISTS dispute_events_tenant_id_dispute_id_fkey;
ALTER TABLE external_links DROP CONSTRAINT IF EXISTS external_links_tenant_id_dispute_id_fkey;

-- per-tenant integration settings (no secrets: secrets stay in Secret Manager, referenced by name)
CREATE TABLE IF NOT EXISTS tenant_settings (
  tenant_id            text PRIMARY KEY REFERENCES tenants,
  daily_dispute_limit  int NOT NULL DEFAULT 20 CHECK (daily_dispute_limit >= 0),
  freshdesk_domain     text,
  freshdesk_key_ref    text,
  slack_channel        text,
  widget_origins       jsonb NOT NULL DEFAULT '[]'::jsonb
);

-- Slack users allowed to approve for a tenant
CREATE TABLE IF NOT EXISTS slack_approvers (
  tenant_id      text NOT NULL REFERENCES tenants,
  slack_user_id  text NOT NULL,
  display_name   text NOT NULL,
  PRIMARY KEY (tenant_id, slack_user_id)
);

-- Pre-tenant lookups. Like api_keys, the application cannot read these tables; it calls narrow functions.
CREATE TABLE IF NOT EXISTS console_users (
  email          text PRIMARY KEY CHECK (email = lower(email)),
  tenant_id      text NOT NULL REFERENCES tenants,
  role           text NOT NULL CHECK (role IN ('caller', 'approver')),
  password_hash  text NOT NULL,
  display_name   text NOT NULL,
  created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS widget_keys (
  key_id      text PRIMARY KEY,
  tenant_id   text NOT NULL REFERENCES tenants,
  public_key  text NOT NULL,              -- Ed25519, base64; the tenant keeps the private key
  active      boolean NOT NULL DEFAULT true,
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS slack_messages (
  channel      text NOT NULL,
  ts           text NOT NULL,
  tenant_id    text NOT NULL REFERENCES tenants,
  approval_id  text NOT NULL,
  created_at   timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (channel, ts)
);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['dispute_results', 'dispute_events', 'webhook_endpoints', 'webhook_deliveries',
                           'external_links', 'tenant_settings', 'slack_approvers'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_isolation ON %I', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %I USING (tenant_id = app_tenant()) '
                   'WITH CHECK (tenant_id = app_tenant())', t);
  END LOOP;
END $$;

CREATE OR REPLACE FUNCTION resolve_console_user(p_email text)
  RETURNS TABLE (tenant_id text, role text, password_hash text, display_name text)
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp
AS $$
  SELECT u.tenant_id, u.role, u.password_hash, u.display_name FROM console_users u
  WHERE u.email = lower(p_email)
    AND EXISTS (SELECT 1 FROM tenants t WHERE t.tenant_id = u.tenant_id AND t.status = 'active')
$$;
CREATE OR REPLACE FUNCTION resolve_widget_key(p_key_id text)
  RETURNS TABLE (tenant_id text, public_key text)
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp
AS $$
  SELECT k.tenant_id, k.public_key FROM widget_keys k
  WHERE k.key_id = p_key_id AND k.active
    AND EXISTS (SELECT 1 FROM tenants t WHERE t.tenant_id = k.tenant_id AND t.status = 'active')
$$;
-- Slack: the tenant of an approval message is whatever this server recorded when it posted it.
CREATE OR REPLACE FUNCTION resolve_slack_message(p_channel text, p_ts text)
  RETURNS TABLE (tenant_id text, approval_id text)
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp
AS $$
  SELECT m.tenant_id, m.approval_id FROM slack_messages m WHERE m.channel = p_channel AND m.ts = p_ts
$$;
-- Recording a posted message needs the tenant context to match the approval's tenant.
CREATE OR REPLACE FUNCTION record_slack_message(p_channel text, p_ts text, p_approval_id text)
  RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
DECLARE t text;
BEGIN
  SELECT a.tenant_id INTO t FROM approvals a WHERE a.approval_id = p_approval_id AND a.tenant_id = app_tenant();
  IF t IS NULL THEN RAISE EXCEPTION 'approval not found for this tenant'; END IF;
  INSERT INTO slack_messages (channel, ts, tenant_id, approval_id) VALUES (p_channel, p_ts, t, p_approval_id)
  ON CONFLICT (channel, ts) DO NOTHING;
END $$;
-- approvals is RLS-forced; the owner needs to read it inside record_slack_message
DROP POLICY IF EXISTS owner_slack_lookup ON approvals;
CREATE POLICY owner_slack_lookup ON approvals FOR SELECT TO bda_owner USING (tenant_id = app_tenant());
REVOKE ALL ON console_users, widget_keys, slack_messages FROM PUBLIC, bda_app;
REVOKE ALL ON FUNCTION resolve_console_user(text), resolve_widget_key(text), resolve_slack_message(text, text),
  record_slack_message(text, text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION resolve_console_user(text), resolve_widget_key(text), resolve_slack_message(text, text),
  record_slack_message(text, text, text) TO bda_app;
GRANT SELECT, INSERT, UPDATE ON dispute_results, dispute_events, webhook_endpoints, webhook_deliveries,
  external_links TO bda_app;
GRANT SELECT ON tenant_settings, slack_approvers TO bda_app;
RESET ROLE;

-- ---------------------------------------------------------------- Area 6: approval limit enforced by the database
-- A credit above the tenant's approval limit can be recorded only with an approved approval for the same dispute,
-- the same amount and the dispute's current decision. The service records a credit (status 'pending') before it
-- calls Stripe, so this refusal happens before any money moves, whatever the application code does.
-- The limit lives in tenants, which the application role can read but not change. No limit recorded = every
-- credit needs approval (fail closed). The service refuses to start if these limits differ from the policy file.
SET ROLE bda_owner;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS approval_limit_minor bigint CHECK (approval_limit_minor >= 0);

CREATE OR REPLACE FUNCTION credits_require_approval() RETURNS trigger LANGUAGE plpgsql
  SET search_path = public, pg_temp
AS $$
DECLARE
  lim bigint;
BEGIN
  SELECT t.approval_limit_minor INTO lim FROM tenants t WHERE t.tenant_id = NEW.tenant_id;
  IF lim IS NOT NULL AND NEW.amount_minor <= lim THEN
    RETURN NEW;
  END IF;
  IF EXISTS (SELECT 1 FROM approvals a JOIN decisions d ON d.tenant_id = a.tenant_id AND d.dispute_id = a.dispute_id
             WHERE a.tenant_id = NEW.tenant_id AND a.dispute_id = NEW.dispute_id AND a.status = 'approved'
               AND a.credit_minor = NEW.amount_minor AND a.decision_hash = d.decision_hash) THEN
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'credit of % on dispute % is above the approval limit (%) and has no matching approved approval',
    NEW.amount_minor, NEW.dispute_id, coalesce(lim::text, 'not set') USING ERRCODE = 'check_violation';
END $$;
REVOKE ALL ON FUNCTION credits_require_approval() FROM PUBLIC;
DROP TRIGGER IF EXISTS credits_approval_guard ON credits;
CREATE TRIGGER credits_approval_guard BEFORE INSERT OR UPDATE ON credits
  FOR EACH ROW EXECUTE FUNCTION credits_require_approval();
RESET ROLE;
