"""Database connections and the ``authenticated`` role transaction wrapper.

All app-facing data requests run inside a transaction that switches to the
``authenticated`` role and sets the JWT ``sub``/``role`` claims, mirroring
``supabase/tests/conftest.py`` and therefore subject to the real RLS policies
and RPC grants from the production migrations. The owner/superuser connection
is only used by the auth service (``auth.users`` lookups) and health checks.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row

DEFAULT_STATEMENT_TIMEOUT_MS = 15000


class Database:
    """Creates short-lived psycopg connections for the local backend."""

    def __init__(
        self,
        dsn: str,
        *,
        statement_timeout_ms: int = DEFAULT_STATEMENT_TIMEOUT_MS,
    ) -> None:
        if not dsn:
            raise ValueError("database DSN is required")
        self.dsn = dsn
        self.statement_timeout_ms = int(statement_timeout_ms)

    def _connect(self, *, autocommit: bool = False, row_factory: Any = None):
        kwargs: dict[str, Any] = {
            "autocommit": autocommit,
            "connect_timeout": 10,
            # Avoid server-side prepared statements interacting with role
            # switching across pooled/session reuse; every request uses a
            # fresh connection anyway.
            "prepare_threshold": None,
        }
        if row_factory is not None:
            kwargs["row_factory"] = row_factory
        return psycopg.connect(self.dsn, **kwargs)

    def ping(self) -> bool:
        """Return True when the configured database answers ``select 1``."""
        with psycopg.connect(
            self.dsn, connect_timeout=3, autocommit=True
        ) as conn:
            conn.execute("select 1").fetchone()
        return True

    @contextmanager
    def authenticated(self, user_id: str) -> Iterator[psycopg.Connection]:
        """Yield a connection in a transaction acting as ``authenticated``.

        Exactly mirrors the local Supabase test harness:

            set local role authenticated;
            select set_config('request.jwt.claim.sub', <uuid>, true);
            select set_config('request.jwt.claim.role', 'authenticated', true);

        Commits on normal exit, rolls back on any exception, and always closes
        the connection.
        """
        conn = self._connect(row_factory=dict_row)
        try:
            conn.execute(
                f"set local statement_timeout = {int(self.statement_timeout_ms)}"
            )
            conn.execute("set local role authenticated")
            conn.execute(
                "select set_config('request.jwt.claim.sub', %s, true)",
                (str(user_id),),
            )
            conn.execute(
                "select set_config('request.jwt.claim.role', 'authenticated', true)"
            )
            yield conn
            conn.commit()
        except BaseException:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            conn.close()

    @contextmanager
    def admin(self, *, row_factory: Any = dict_row) -> Iterator[psycopg.Connection]:
        """Owner connection for auth-service queries (never app table reads)."""
        conn = self._connect(row_factory=row_factory)
        try:
            conn.execute(
                f"set statement_timeout = {int(self.statement_timeout_ms)}"
            )
            yield conn
            conn.commit()
        except BaseException:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            conn.close()
