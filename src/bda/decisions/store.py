"""Decision store: tenants, API keys, disputes, decisions, approvals, credits and alerts.

Two implementations behind one interface; every call names the tenant it acts for.

  PgStore      PostgreSQL with row-level security (Tenancy invariant T7). The application connects as
               `bda_app`, which does not own the tables and cannot bypass RLS; every transaction sets
               `app.tenant_id`, and each tenant table's policy admits only rows of that tenant, for reads
               and writes alike. With no tenant set, every tenant table is empty to the application.
  SQLiteStore  Zero-cost local store for the evaluation runs. Same SQL; tenant filtering by query only.

SQL in the service is portable: `?` placeholders (converted for psycopg) and ON CONFLICT upserts.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import date, datetime, timezone
from pathlib import Path

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS tenants (
  tenant_id TEXT PRIMARY KEY, display_name TEXT NOT NULL, status TEXT NOT NULL, approval_limit_minor INTEGER);
CREATE TABLE IF NOT EXISTS api_keys (
  key_sha256 TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, role TEXT NOT NULL, label TEXT NOT NULL,
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS disputes (
  dispute_id TEXT NOT NULL, tenant_id TEXT NOT NULL, customer_id TEXT NOT NULL, invoice_id TEXT NOT NULL,
  message TEXT NOT NULL, filed_at TEXT NOT NULL, channel TEXT NOT NULL, status TEXT NOT NULL,
  created_at TEXT NOT NULL, PRIMARY KEY (tenant_id, dispute_id));
CREATE TABLE IF NOT EXISTS decisions (
  dispute_id TEXT NOT NULL, tenant_id TEXT NOT NULL, invoice_id TEXT NOT NULL, session_id TEXT,
  filed_at TEXT NOT NULL, decision TEXT NOT NULL, root_cause TEXT NOT NULL, subtype TEXT,
  signature TEXT, credit_minor INTEGER NOT NULL, collected_minor INTEGER NOT NULL, remedy TEXT NOT NULL,
  duplicate_charge TEXT,
  decision_hash TEXT NOT NULL, route TEXT NOT NULL, status TEXT NOT NULL, validator TEXT NOT NULL,
  created_at TEXT NOT NULL, PRIMARY KEY (tenant_id, dispute_id));
CREATE TABLE IF NOT EXISTS approvals (
  approval_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, dispute_id TEXT NOT NULL,
  credit_minor INTEGER NOT NULL, decision_hash TEXT NOT NULL, reason TEXT NOT NULL,
  status TEXT NOT NULL, decided_by TEXT, decided_at TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS credits (
  idempotency_key TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, dispute_id TEXT NOT NULL,
  invoice_id TEXT NOT NULL, kind TEXT NOT NULL, amount_minor INTEGER NOT NULL,
  external_id TEXT, status TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS alerts (
  alert_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, signature TEXT NOT NULL,
  dispute_ids TEXT NOT NULL, count INTEGER NOT NULL, window_start TEXT NOT NULL,
  window_end TEXT NOT NULL, notify TEXT NOT NULL, created_at TEXT NOT NULL);
"""

# Area 6: the same database-level approval guard as schema_pg.sql (credits_require_approval), for SQLite.
SQLITE_GUARD = """
CREATE TRIGGER IF NOT EXISTS credits_approval_guard_ins BEFORE INSERT ON credits
WHEN NOT (COALESCE((SELECT approval_limit_minor FROM tenants WHERE tenant_id = NEW.tenant_id), -1) >= NEW.amount_minor
          OR EXISTS (SELECT 1 FROM approvals a JOIN decisions d ON d.tenant_id = a.tenant_id AND d.dispute_id = a.dispute_id
                     WHERE a.tenant_id = NEW.tenant_id AND a.dispute_id = NEW.dispute_id AND a.status = 'approved'
                       AND a.credit_minor = NEW.amount_minor AND a.decision_hash = d.decision_hash))
BEGIN SELECT RAISE(ABORT, 'credit is above the approval limit and has no matching approved approval'); END;
CREATE TRIGGER IF NOT EXISTS credits_approval_guard_upd BEFORE UPDATE ON credits
WHEN NOT (COALESCE((SELECT approval_limit_minor FROM tenants WHERE tenant_id = NEW.tenant_id), -1) >= NEW.amount_minor
          OR EXISTS (SELECT 1 FROM approvals a JOIN decisions d ON d.tenant_id = a.tenant_id AND d.dispute_id = a.dispute_id
                     WHERE a.tenant_id = NEW.tenant_id AND a.dispute_id = NEW.dispute_id AND a.status = 'approved'
                       AND a.credit_minor = NEW.amount_minor AND a.decision_hash = d.decision_hash))
BEGIN SELECT RAISE(ABORT, 'credit is above the approval limit and has no matching approved approval'); END;
"""

PG_SCHEMA_FILE = Path(__file__).with_name("schema_pg.sql")
PRE_TENANT_FUNCTIONS = {"resolve_api_key", "resolve_console_user", "resolve_widget_key", "resolve_slack_message"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def dumps(o) -> str:
    return json.dumps(o, sort_keys=True, separators=(",", ":"))


# --------------------------------------------------------------------------- SQLite
class SQLiteStore:
    def __init__(self, path: Path | str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SQLITE_SCHEMA)
        try:                                   # stores created before Area 6
            self.db.execute("ALTER TABLE tenants ADD COLUMN approval_limit_minor INTEGER")
        except sqlite3.OperationalError:
            pass
        self.db.executescript(SQLITE_GUARD)
        # One connection is shared by the orchestrator's worker threads. Every transaction and query
        # holds this re-entrant lock; the service also holds it across a whole money operation.
        self.lock = threading.RLock()

    def tx(self, tenant: str):
        return _SQLiteTx(self.db, self.lock)

    def ensure_limits(self, limits: dict[str, int]) -> None:
        """Register each tenant's approval limit, read by the database guard on credits."""
        with self.lock:
            for t, lim in limits.items():
                self.db.execute("INSERT INTO tenants (tenant_id, display_name, status, approval_limit_minor) "
                                "VALUES (?,?,'active',?) ON CONFLICT (tenant_id) DO UPDATE SET "
                                "approval_limit_minor = excluded.approval_limit_minor", (t, t, lim))

    def one(self, tenant: str, sql: str, *args) -> dict | None:
        with self.lock:
            r = self.db.execute(sql, args).fetchone()
        return dict(r) if r else None

    def all(self, tenant: str, sql: str, *args) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def credited_on_invoice(self, tenant: str, invoice_id: str) -> int:
        r = self.one(tenant, "SELECT COALESCE(SUM(amount_minor),0) AS s FROM credits WHERE tenant_id=? AND "
                     "invoice_id=? AND status IN ('issued','pending')", tenant, invoice_id)
        return int(r["s"])

    def resolve_api_key(self, key_sha256: str) -> dict | None:
        with self.lock:
            r = self.db.execute("SELECT k.tenant_id, k.role FROM api_keys k JOIN tenants t USING (tenant_id) "
                                "WHERE k.key_sha256=? AND t.status='active'", (key_sha256,)).fetchone()
        return dict(r) if r else None


Store = SQLiteStore   # name used by the orchestrator and existing tests


class _SQLiteTx:
    def __init__(self, db, lock):
        self.db, self.lock = db, lock

    def __enter__(self):
        self.lock.acquire()
        try:
            self.db.execute("BEGIN IMMEDIATE")
        except BaseException:
            self.lock.release()
            raise
        return self.db

    def __exit__(self, et, ev, tb):
        try:
            self.db.execute("ROLLBACK" if et else "COMMIT")
        finally:
            self.lock.release()
        return False


# --------------------------------------------------------------------------- PostgreSQL
def _pg(sql: str) -> str:
    return sql.replace("?", "%s")


def _plain(row: dict) -> dict:
    """Dates back to ISO strings so the service sees the same values from either store."""
    return {k: (v.isoformat() if isinstance(v, (date, datetime)) else v) for k, v in row.items()}


class PgStore:
    """Connects as the application role. Schema creation is a separate, owner-privileged step (`migrate`)."""

    def __init__(self, dsn: str):
        self._dsn = dsn
        self.lock = threading.RLock()
        self._tenant_depth = 0
        self._conn = None
        self._ensure()

    def _ensure(self):
        """(Re)connect when the connection is missing or broken: a serverless database closes idle connections."""
        import psycopg
        from psycopg.rows import dict_row
        if self._conn is None or self._conn.closed or self._conn.broken:
            self._conn = psycopg.connect(self._dsn, row_factory=dict_row, autocommit=False,
                                         keepalives=1, keepalives_idle=30, connect_timeout=15)

    def tx(self, tenant: str):
        return _PgTx(self, tenant)

    def _scoped(self, tenant: str, sql: str, args, fetch: str):
        with _PgTx(self, tenant) as cur:
            cur.execute(_pg(sql), args)
            if fetch == "one":
                r = cur.fetchone()
                return _plain(r) if r else None
            return [_plain(r) for r in cur.fetchall()]

    def one(self, tenant: str, sql: str, *args) -> dict | None:
        return self._scoped(tenant, sql, args, "one")

    def all(self, tenant: str, sql: str, *args) -> list[dict]:
        return self._scoped(tenant, sql, args, "all")

    def credited_on_invoice(self, tenant: str, invoice_id: str) -> int:
        r = self.one(tenant, "SELECT COALESCE(SUM(amount_minor),0) AS s FROM credits WHERE tenant_id=? AND "
                     "invoice_id=? AND status IN ('issued','pending')", tenant, invoice_id)
        return int(r["s"])

    def lookup(self, function: str, *args) -> dict | None:
        """Pre-tenant lookups go only through SECURITY DEFINER functions that return one narrow row."""
        if function not in PRE_TENANT_FUNCTIONS:
            raise ValueError(f"not a pre-tenant lookup: {function}")
        with self.lock:
            self._ensure()
            try:
                with self._conn.cursor() as cur:
                    cur.execute(f"SELECT * FROM {function}({', '.join(['%s'] * len(args))})", args)
                    r = cur.fetchone()
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise
        return dict(r) if r and r.get("tenant_id") else None

    def resolve_api_key(self, key_sha256: str) -> dict | None:
        """API key hash -> tenant and role, nothing else."""
        return self.lookup("resolve_api_key", key_sha256)

    def close(self):
        self._conn.close()

    def ensure_limits(self, limits: dict[str, int]) -> None:
        """The application role cannot change the limits the database guard enforces (only provisioning can), so
        here they are only verified: a difference from the policy file stops the service from starting."""
        for t, lim in limits.items():
            row = self.one(t, "SELECT approval_limit_minor FROM tenants WHERE tenant_id=?", t)
            if not row or row["approval_limit_minor"] != lim:
                raise RuntimeError(f"approval limit for {t} in the database is "
                                   f"{row and row['approval_limit_minor']}, policy says {lim}: run provisioning")

    @staticmethod
    def migrate(owner_dsn: str, app_password: str | None = None) -> None:
        """Create roles, tables, policies and grants. Runs with an owner/superuser connection."""
        import psycopg
        with psycopg.connect(owner_dsn, autocommit=True) as c:
            c.execute(PG_SCHEMA_FILE.read_text())
            if app_password:
                c.execute(psycopg.sql.SQL("ALTER ROLE bda_app LOGIN PASSWORD {}").format(psycopg.sql.Literal(app_password)))


class _PgTx:
    """One transaction scoped to one tenant: SET LOCAL app.tenant_id, so it ends with the transaction.
    Nested use inside an open transaction must name the same tenant."""

    def __init__(self, store: PgStore, tenant: str):
        if not tenant:
            raise ValueError("a tenant is required for every store operation")
        self.s, self.tenant = store, tenant

    def __enter__(self):
        self.s.lock.acquire()
        try:
            if self.s._tenant_depth == 0:
                self.s._ensure()
            self.cur = self.s._conn.cursor()
            if self.s._tenant_depth == 0:
                self.cur.execute("SELECT set_config('app.tenant_id', %s, true)", (self.tenant,))
                self.s._outer_tenant = self.tenant
            elif self.s._outer_tenant != self.tenant:
                raise RuntimeError("nested transaction for a different tenant")
            self.s._tenant_depth += 1
        except BaseException:
            self.s.lock.release()
            raise
        return _Cur(self.cur)

    def __exit__(self, et, ev, tb):
        try:
            self.s._tenant_depth -= 1
            if self.s._tenant_depth == 0:
                (self.s._conn.rollback if et else self.s._conn.commit)()
        finally:
            self.cur.close()
            self.s.lock.release()
        return False


class _Cur:
    """Cursor wrapper so the service's `?` SQL runs unchanged on psycopg."""

    def __init__(self, cur):
        self._c = cur

    def execute(self, sql, args=()):
        self._c.execute(_pg(sql), args)
        return self

    def fetchone(self):
        return self._c.fetchone()

    def fetchall(self):
        return self._c.fetchall()

    @property
    def rowcount(self):
        return self._c.rowcount
