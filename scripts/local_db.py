#!/usr/bin/env python
"""Local PostgreSQL helper for Farm Loop H0 tests and development.

Bootstraps a plain local PostgreSQL server to look enough like Supabase
(roles, auth schema stub, supabase_realtime publication) and applies the
production migrations from supabase/migrations in order.

Requires a running local PostgreSQL reachable at 127.0.0.1:55432 with trust
auth (override with --admin-dsn or LOCAL_PG_ADMIN_DSN). Uses psycopg only;
no psql binary is required.

Examples:
    python scripts/local_db.py init  --db farmloop
    python scripts/local_db.py apply --db farmloop
    python scripts/local_db.py reset --db farmloop

The same functions are imported by supabase/tests/conftest.py.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import psycopg
from psycopg import sql

REPO_ROOT = Path(__file__).resolve().parent.parent
SUPABASE_DIR = REPO_ROOT / "supabase"
MIGRATIONS_DIR = SUPABASE_DIR / "migrations"
BOOTSTRAP_SQL_PATH = SUPABASE_DIR / "tests" / "bootstrap_local.sql"

DEFAULT_ADMIN_DSN = "postgresql://postgres@127.0.0.1:55432/postgres"
DEFAULT_DB = "farmloop"
_DBNAME_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def admin_dsn() -> str:
    return os.environ.get("LOCAL_PG_ADMIN_DSN", DEFAULT_ADMIN_DSN)


def validate_dbname(dbname: str) -> str:
    if not _DBNAME_RE.match(dbname):
        raise ValueError(
            "database name must be lowercase letters/digits/underscore "
            f"(got {dbname!r})"
        )
    return dbname


def dsn_for_db(dbname: str, base_dsn: str | None = None) -> str:
    """Return a connection DSN pointing at ``dbname`` on the same server."""
    validate_dbname(dbname)
    return psycopg.conninfo.make_conninfo(
        base_dsn or admin_dsn(), dbname=dbname
    )


def migration_files() -> list[Path]:
    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not files:
        raise RuntimeError(f"no migration files found in {MIGRATIONS_DIR}")
    return files


def database_exists(dbname: str, base_admin_dsn: str | None = None) -> bool:
    with psycopg.connect(base_admin_dsn or admin_dsn(), connect_timeout=5) as conn:
        row = conn.execute(
            "select 1 from pg_database where datname = %s", (dbname,)
        ).fetchone()
    return row is not None


def create_database(dbname: str, base_admin_dsn: str | None = None) -> None:
    validate_dbname(dbname)
    with psycopg.connect(
        base_admin_dsn or admin_dsn(), autocommit=True, connect_timeout=5
    ) as conn:
        conn.execute(
            sql.SQL("create database {}").format(sql.Identifier(dbname))
        )


def drop_database(dbname: str, base_admin_dsn: str | None = None) -> None:
    validate_dbname(dbname)
    with psycopg.connect(
        base_admin_dsn or admin_dsn(), autocommit=True, connect_timeout=5
    ) as conn:
        conn.execute(
            sql.SQL("drop database if exists {} with (force)").format(
                sql.Identifier(dbname)
            )
        )


def bootstrap_local(dsn: str) -> None:
    """Install local Supabase-like roles/auth stub/publication (idempotent)."""
    bootstrap_sql = BOOTSTRAP_SQL_PATH.read_text(encoding="utf-8")
    with psycopg.connect(dsn, autocommit=True, connect_timeout=5) as conn:
        conn.execute(bootstrap_sql)


def apply_migrations(dsn: str) -> list[str]:
    """Apply every migration in supabase/migrations in filename order."""
    applied: list[str] = []
    with psycopg.connect(dsn, autocommit=True, connect_timeout=5) as conn:
        for path in migration_files():
            conn.execute(path.read_text(encoding="utf-8"))
            applied.append(path.name)
        # Local-only compatibility: like Supabase, service_role gets full
        # access to public tables/sequences (used by the worker and seed).
        conn.execute(
            "grant all on all tables in schema public to service_role; "
            "grant all on all sequences in schema public to service_role;"
        )
    return applied


def init_database(
    dbname: str = DEFAULT_DB,
    base_admin_dsn: str | None = None,
    reset: bool = False,
) -> str:
    """Create (or reset) the database, bootstrap auth stubs, apply migrations.

    Returns the DSN of the ready database.
    """
    base = base_admin_dsn or admin_dsn()
    validate_dbname(dbname)
    if reset:
        drop_database(dbname, base)
    if not database_exists(dbname, base):
        create_database(dbname, base)
    dsn = dsn_for_db(dbname, base)
    bootstrap_local(dsn)
    apply_migrations(dsn)
    return dsn


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Farm Loop local PostgreSQL helper: init (create db if missing + "
            "bootstrap + migrations), apply (bootstrap + migrations on an "
            "existing not-yet-migrated db), or reset (drop + recreate + "
            "bootstrap + migrations)."
        )
    )
    parser.add_argument(
        "command",
        choices=("init", "apply", "reset"),
        help="local database lifecycle action",
    )
    parser.add_argument(
        "--db",
        default=os.environ.get("LOCAL_PG_DB", DEFAULT_DB),
        help="target database name (default: farmloop / LOCAL_PG_DB)",
    )
    parser.add_argument(
        "--admin-dsn",
        default=None,
        help="maintenance DSN (default: LOCAL_PG_ADMIN_DSN or localhost:55432)",
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "reset":
            dsn = init_database(args.db, args.admin_dsn, reset=True)
            print(f"reset + migrated database '{args.db}'")
        elif args.command == "apply":
            base = args.admin_dsn or admin_dsn()
            validate_dbname(args.db)
            if not database_exists(args.db, base):
                raise SystemExit(
                    f"database '{args.db}' does not exist; run 'init' first"
                )
            dsn = dsn_for_db(args.db, base)
            bootstrap_local(dsn)
            applied = apply_migrations(dsn)
            print(f"applied {', '.join(applied)} to database '{args.db}'")
        else:
            dsn = init_database(args.db, args.admin_dsn, reset=False)
            print(f"initialised database '{args.db}'")
        print(f"dsn: {dsn}")
    except Exception as exc:  # pragma: no cover - CLI surface
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
