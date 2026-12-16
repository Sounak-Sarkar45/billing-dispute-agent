"""Decision store: decisions, approvals, credits and alerts.

SQLite for the build (zero cost, file-based, transactional). Every row carries
tenant_id and every query filters by it; the schema maps one-to-one onto the
Postgres tables in Architecture §4.5 for the later move to Cloud SQL.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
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


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path | str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        # One connection is shared by the orchestrator's worker threads. Every transaction and query
        # holds this re-entrant lock; the service also holds it across a whole money operation.
        self.lock = threading.RLock()

    def tx(self):
        return _Tx(self.db, self.lock)

    def one(self, sql: str, *args) -> dict | None:
        with self.lock:
            r = self.db.execute(sql, args).fetchone()
        return dict(r) if r else None

    def all(self, sql: str, *args) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def credited_on_invoice(self, tenant: str, invoice_id: str) -> int:
        r = self.one("SELECT COALESCE(SUM(amount_minor),0) AS s FROM credits WHERE tenant_id=? AND invoice_id=? "
                     "AND status IN ('issued','pending')", tenant, invoice_id)
        return r["s"]


class _Tx:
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


def dumps(o) -> str:
    return json.dumps(o, sort_keys=True, separators=(",", ":"))
