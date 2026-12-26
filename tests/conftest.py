"""Shared fixtures: decision stores.

`make_store` is parametrised over SQLite and PostgreSQL. The PostgreSQL variant needs a running server
(`source scripts/test_postgres.sh start` exports BDA_TEST_PG_DSN) and is skipped otherwise. Each call creates a
fresh database, applies the schema as the owner, registers the three tenants, and connects as the application
role `bda_app`, so every test runs under row-level security exactly as the service would.
"""
from __future__ import annotations

import os
import uuid

import pytest

from bda.decisions.store import PgStore, SQLiteStore

PG_DSN = os.environ.get("BDA_TEST_PG_DSN")
TENANTS = [("tenant-a", "Seatwise"), ("tenant-b", "Callgrid"), ("tenant-c", "Annualis")]
LIMITS = {t: p["approval_limit_minor"] for t, p in __import__("bda.engine", fromlist=["load_policies"]).load_policies(
    __import__("pathlib").Path(__file__).resolve().parents[1] / "data" / "synthetic").items()}


def _dsn(base: str, **kw) -> str:
    parts = dict(p.split("=", 1) for p in base.split())
    parts.update(kw)
    return " ".join(f"{k}={v}" for k, v in parts.items())


class PgFactory:
    """Creates throwaway databases on the test server; drops them at teardown."""

    def __init__(self):
        import psycopg
        self.psycopg, self.dbs, self.stores = psycopg, [], []

    def database(self) -> tuple[str, str]:
        name = "bda_" + uuid.uuid4().hex[:12]
        with self.psycopg.connect(PG_DSN, autocommit=True) as c:
            c.execute(f'CREATE DATABASE "{name}"')
        self.dbs.append(name)
        owner = _dsn(PG_DSN, dbname=name)
        PgStore.migrate(owner)
        with self.psycopg.connect(owner, autocommit=True) as c:
            for t, n in TENANTS:
                c.execute("INSERT INTO tenants VALUES (%s, %s, 'active', %s)", (t, n, LIMITS[t]))
        return owner, _dsn(PG_DSN, dbname=name, user="bda_app")

    def store(self) -> PgStore:
        _, app = self.database()
        s = PgStore(app)
        self.stores.append(s)
        return s

    def close(self):
        for s in self.stores:
            s.close()
        with self.psycopg.connect(PG_DSN, autocommit=True) as c:
            for name in self.dbs:
                c.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture
def pg():
    if not PG_DSN:
        pytest.skip("PostgreSQL not running (source scripts/test_postgres.sh start)")
    f = PgFactory()
    yield f
    f.close()


@pytest.fixture(params=["sqlite", "postgres"])
def make_store(request, tmp_path):
    """Callable returning a fresh, empty decision store of the parametrised kind."""
    if request.param == "sqlite":
        n = iter(range(1000))
        yield lambda: SQLiteStore(tmp_path / f"store{next(n)}.sqlite")
    else:
        f = request.getfixturevalue("pg")
        yield f.store
