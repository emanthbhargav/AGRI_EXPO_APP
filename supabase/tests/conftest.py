"""Shared pytest fixtures for the Farm Loop H0 database tests.

Runs against a real local PostgreSQL server (127.0.0.1:55432, trust auth, user
postgres by default) using psycopg only. Each session creates a fresh
temporary database, installs the local Supabase-like bootstrap
(supabase/tests/bootstrap_local.sql: roles, auth schema/users stub, auth.uid(),
supabase_realtime publication), then applies the four production migrations in
order. Tests exercise RLS/RPCs by switching role to `authenticated`/`anon`
with a JWT `sub` claim in `request.jwt.claim.sub`.

Override the server with LOCAL_PG_ADMIN_DSN if needed.
"""

from __future__ import annotations

import os
import sys
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

import psycopg
import pytest

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import local_db  # noqa: E402  (scripts/local_db.py)


# ---------------------------------------------------------------------------
# Database fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def admin_dsn() -> str:
    return local_db.admin_dsn()


@pytest.fixture(scope="session")
def migrated_dsn(admin_dsn: str) -> Iterator[str]:
    """One fresh database for the whole test session (bootstrap + migrations)."""
    dbname = f"farmloop_t_{uuid.uuid4().hex[:12]}"
    local_db.create_database(dbname, admin_dsn)
    dsn = local_db.dsn_for_db(dbname, admin_dsn)
    try:
        local_db.bootstrap_local(dsn)
        local_db.apply_migrations(dsn)
    except Exception:
        local_db.drop_database(dbname, admin_dsn)
        raise
    try:
        yield dsn
    finally:
        local_db.drop_database(dbname, admin_dsn)


@pytest.fixture
def conn(migrated_dsn: str) -> Iterator[psycopg.Connection]:
    """Autocommit connection to the migrated test database (as postgres)."""
    with psycopg.connect(migrated_dsn, autocommit=True, connect_timeout=10) as c:
        yield c


@pytest.fixture
def make_fresh_db(admin_dsn: str):
    """Factory creating isolated fresh databases (bootstrap + migrations)."""
    created: list[str] = []

    def _make() -> str:
        dbname = f"farmloop_t_{uuid.uuid4().hex[:12]}"
        local_db.create_database(dbname, admin_dsn)
        dsn = local_db.dsn_for_db(dbname, admin_dsn)
        try:
            local_db.bootstrap_local(dsn)
            local_db.apply_migrations(dsn)
        except Exception:
            local_db.drop_database(dbname, admin_dsn)
            raise
        created.append(dbname)
        return dsn

    yield _make
    for dbname in created:
        local_db.drop_database(dbname, admin_dsn)


# ---------------------------------------------------------------------------
# Acting as a Supabase role / JWT subject
# ---------------------------------------------------------------------------


@contextmanager
def act_as(conn: psycopg.Connection, user_id: str | None = None,
           role: str | None = "authenticated") -> Iterator[psycopg.Connection]:
    """Run a transaction as a given DB role and JWT `sub` claim."""
    if role not in (None, "authenticated", "anon", "service_role", "postgres"):
        raise ValueError(f"unexpected role: {role}")
    with conn.transaction():
        if role is not None:
            conn.execute(f"set local role {role}")
        conn.execute(
            "select set_config('request.jwt.claim.sub', %s, true)",
            ((str(user_id) if user_id is not None else ""),),
        )
        yield conn


def call_expect_fl(conn: psycopg.Connection, user_id: str | None, code: str,
                   sql_text: str, params: tuple = (),
                   role: str | None = "authenticated") -> psycopg.errors.RaiseException:
    """Execute SQL that must raise `FL:<CODE>`; return the DB exception."""
    with pytest.raises(psycopg.errors.RaiseException) as excinfo:
        with act_as(conn, user_id, role=role):
            conn.execute(sql_text, params)
    primary = excinfo.value.diag.message_primary
    assert primary == f"FL:{code}", (
        f"expected FL:{code}, got {primary!r} "
        f"(detail={excinfo.value.diag.message_detail!r})"
    )
    assert excinfo.value.diag.message_detail, "FL errors must carry a DETAIL"
    return excinfo.value


# ---------------------------------------------------------------------------
# Small row builders (run as postgres / service role)
# ---------------------------------------------------------------------------


def new_user(conn: psycopg.Connection, label: str = "user") -> str:
    uid = str(uuid.uuid4())
    conn.execute(
        "insert into auth.users (id, email, encrypted_password, email_confirmed_at) "
        "values (%s, %s, 'x', now())",
        (uid, f"{label}-{uid[:8]}@test.local"),
    )
    return uid


def new_org(conn: psycopg.Connection, name: str = "Test Org") -> str:
    row = conn.execute(
        "insert into public.orgs (name) values (%s) returning id", (name,)
    ).fetchone()
    return str(row[0])


def new_site(conn: psycopg.Connection, org_id: str, name: str = "Test Site",
             *, timezone: str = "Asia/Kolkata", locale_default: str = "en",
             livestock_mode: str = "model", is_demo: bool = True) -> str:
    row = conn.execute(
        "insert into public.sites "
        "(org_id, name, timezone, locale_default, livestock_mode, is_demo) "
        "values (%s, %s, %s, %s, %s, %s) returning id",
        (org_id, name, timezone, locale_default, livestock_mode, is_demo),
    ).fetchone()
    return str(row[0])


def add_org_member(conn: psycopg.Connection, org_id: str, user_id: str,
                   role: str = "org_owner") -> None:
    conn.execute(
        "insert into public.org_members (org_id, user_id, role) values (%s, %s, %s)",
        (org_id, user_id, role),
    )


def add_site_member(conn: psycopg.Connection, site_id: str, user_id: str,
                    role: str) -> None:
    conn.execute(
        "insert into public.site_members (site_id, user_id, role) values (%s, %s, %s)",
        (site_id, user_id, role),
    )


def new_device(conn: psycopg.Connection, site_id: str, *,
               device_id: str | None = None, name: str = "Test Controller",
               online: bool = True,
               last_seen_at: datetime | None = None,
               source: str = "simulator") -> str:
    if device_id is None:
        device_id = f"t-{uuid.uuid4().hex[:12]}"
    if last_seen_at is None and online:
        last_seen_at = datetime.now(timezone.utc)
    conn.execute(
        "insert into public.devices "
        "(id, site_id, name, hardware_rev, source, online, last_seen_at) "
        "values (%s, %s, %s, 'B', %s, %s, %s)",
        (device_id, site_id, name, source, online, last_seen_at),
    )
    return device_id


def new_alert(conn: psycopg.Connection, site_id: str, *, code: str = "LOW_RAIN_WATER",
              dedupe_key: str | None = None, status: str = "open",
              severity: str = "critical", source: str = "simulator",
              device_id: str | None = None, context: dict | None = None) -> dict[str, Any]:
    from psycopg.types.json import Jsonb

    if dedupe_key is None:
        dedupe_key = f"device:x:{code}:{uuid.uuid4().hex[:8]}"
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "insert into public.alerts "
            "(site_id, device_id, code, severity, status, source, dedupe_key, context) "
            "values (%s, %s, %s, %s, %s, %s, %s, %s) returning *",
            (site_id, device_id, code, severity, status, source, dedupe_key,
             Jsonb(context or {})),
        )
        return cur.fetchone()


def rows_as_dicts(conn: psycopg.Connection, query: str,
                  params: tuple = ()) -> list[dict[str, Any]]:
    """Run a query with psycopg dict_row and return a list of dicts."""
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(query, params)
        return cur.fetchall()
