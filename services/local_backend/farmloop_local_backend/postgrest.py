"""PostgREST-compatible read + RPC layer for the four H0 RPCs.

Supported surface (the only endpoints the Flutter app uses):

* ``GET /rest/v1/{table}`` for the 16 H0 public tables
  (``select``, ``eq/neq/gt/gte/lt/lte/in/is/like/ilike`` filters, ``or`` /
  ``and`` logic trees, ``order``, ``limit``, ``offset``).
* ``POST /rest/v1/rpc/{fn}`` for ``request_command``, ``ack_alert``,
  ``log_water_test`` and ``get_trial_summary``.
* Direct table writes are rejected with HTTP 405 (all writes go through RPCs).

Every query runs inside :meth:`Database.authenticated` (``set local role
authenticated`` + JWT ``sub`` claim), so RLS and RPC privileges are enforced by
PostgreSQL itself. All filter values are passed as psycopg parameters;
identifiers are validated against ``^[a-z_][a-z0-9_]*$`` and quoted.
"""

from __future__ import annotations

import json
import re
import uuid
from decimal import Decimal, InvalidOperation
from typing import Any, Callable

import psycopg

from .db import Database
from .serialize import to_jsonable

# Exactly the H0 tables from supabase/migrations/0001_schema.sql.
ALLOWED_TABLES = frozenset(
    {
        "orgs",
        "profiles",
        "org_members",
        "sites",
        "site_members",
        "devices",
        "device_configs",
        "device_state_latest",
        "commands",
        "alerts",
        "water_tests",
        "flow_calibrations",
        "trials",
        "trial_arms",
        "actuator_daily",
        "actuator_events",
    }
)

# Exactly the H0 RPCs from supabase/migrations/0003_rpcs.sql.
ALLOWED_RPCS = frozenset(
    {"request_command", "ack_alert", "log_water_test", "get_trial_summary"}
)

_IDENT_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
_SAFE_LABEL_RE = re.compile(r"[^A-Za-z0-9_]+")
# A timestamp like "2026-11-18T00:00:00.123 00:00" where an unescaped '+' in a
# query string was decoded as a space by urllib.parse.parse_qsl.
_TS_SPACE_PLUS_RE = re.compile(
    r"^(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?) (\d{2}:?\d{2})$"
)

_RESERVED_QUERY_KEYS = frozenset(
    {
        "select",
        "order",
        "limit",
        "offset",
        "on_conflict",
        "columns",
        "apikey",
        "accept-profile",
        "content-profile",
    }
)


class PostgrestError(Exception):
    """An error rendered as PostgREST-style JSON ``{code,message,details,hint}``."""

    def __init__(
        self,
        status: int,
        message: str,
        *,
        code: str | None = None,
        details: Any = None,
        hint: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code
        self.details = details
        self.hint = hint

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
            "hint": self.hint,
        }


def _safe_label(name: str) -> str:
    return _SAFE_LABEL_RE.sub("", str(name))[:48] or "?"


def _ident(name: str) -> str:
    """Validate a SQL identifier and return it double-quoted."""
    if not isinstance(name, str) or not _IDENT_RE.match(name):
        raise PostgrestError(
            400, "Invalid identifier in query", code="PGRST100"
        )
    return f'"{name}"'


# ---------------------------------------------------------------------------
# Query-string parsing helpers
# ---------------------------------------------------------------------------


def _matching_paren(text: str, start: int) -> int:
    """Index of the ``)`` matching ``text[start] == '('`` (quotes aware)."""
    if start < 0 or start >= len(text) or text[start] != "(":
        return -1
    depth = 0
    in_quotes = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if escaped:
            escaped = False
            continue
        if in_quotes:
            if char == "\\":
                escaped = True
            elif char == '"':
                in_quotes = False
            continue
        if char == '"':
            in_quotes = True
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return index
    return -1


def _split_top_level(text: str, sep: str = ",") -> list[str]:
    """Split on ``sep`` ignoring separators inside parentheses or quotes."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    in_quotes = False
    escaped = False
    for char in text:
        if escaped:
            buf.append(char)
            escaped = False
            continue
        if in_quotes:
            buf.append(char)
            if char == "\\":
                escaped = True
            elif char == '"':
                in_quotes = False
            continue
        if char == '"':
            in_quotes = True
            buf.append(char)
        elif char == "(":
            depth += 1
            buf.append(char)
        elif char == ")":
            depth -= 1
            buf.append(char)
        elif char == sep and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(char)
    parts.append("".join(buf))
    return parts


def _fix_timestamp_space(value: str) -> str:
    """Restore ``+`` in a timestamp offset that form-decoding turned to space."""
    return _TS_SPACE_PLUS_RE.sub(r"\1+\2", value)


def _parse_in_list(raw: str) -> list[str]:
    """Parse a PostgREST ``in.(a,b,"c,d")`` list into plain strings."""
    text = raw.strip()
    if not (text.startswith("(") and text.endswith(")")):
        raise PostgrestError(
            400, "Invalid 'in' filter value; expected (a,b,...)", code="PGRST100"
        )
    inner = text[1:-1]
    if not inner.strip():
        return []
    values: list[str] = []
    for raw_item in _split_top_level(inner, ","):
        item = raw_item.strip()
        if len(item) >= 2 and item[0] == '"' and item[-1] == '"':
            body = item[1:-1]
            out: list[str] = []
            i = 0
            while i < len(body):
                char = body[i]
                if char == "\\" and i + 1 < len(body):
                    out.append(body[i + 1])
                    i += 2
                else:
                    out.append(char)
                    i += 1
            values.append("".join(out))
        else:
            values.append(item)
    return values


_SQL_OPS = {
    "eq": "=",
    "neq": "<>",
    "gt": ">",
    "gte": ">=",
    "lt": "<",
    "lte": "<=",
    "like": "LIKE",
    "ilike": "ILIKE",
}


def _build_op_condition(
    col_sql: str, op: str, raw_value: str
) -> tuple[str, list[Any]]:
    op_low = op.strip().lower()
    if op_low == "is":
        target = raw_value.strip().lower()
        if target in ("null", "unknown"):
            return f"{col_sql} IS NULL", []
        if target == "true":
            return f"{col_sql} IS TRUE", []
        if target == "false":
            return f"{col_sql} IS FALSE", []
        raise PostgrestError(400, "Invalid 'is' filter value", code="PGRST100")
    if op_low == "in":
        values = _parse_in_list(raw_value)
        if not values:
            return "FALSE", []
        placeholders = ", ".join(["%s"] * len(values))
        return (
            f"{col_sql} IN ({placeholders})",
            [_fix_timestamp_space(value) for value in values],
        )
    if op_low in _SQL_OPS:
        return (
            f"{col_sql} {_SQL_OPS[op_low]} %s",
            [_fix_timestamp_space(raw_value)],
        )
    raise PostgrestError(400, "Unsupported filter operator", code="PGRST100")


def _parse_condition(
    item: str, column_sql: Callable[[str], str]
) -> tuple[str, list[Any]]:
    column, sep, rest = item.partition(".")
    if not sep or not column:
        raise PostgrestError(400, "Invalid filter expression", code="PGRST100")
    op, sep2, raw_value = rest.partition(".")
    if not sep2:
        raise PostgrestError(400, "Invalid filter expression", code="PGRST100")
    col_sql = column_sql(column.strip())
    return _build_op_condition(col_sql, op, raw_value)


def _nested_logic(item: str) -> tuple[str, str] | None:
    low = item.lower()
    for kind in ("and", "or"):
        prefix = kind + "("
        if low.startswith(prefix) and item.endswith(")"):
            if _matching_paren(item, len(kind)) == len(item) - 1:
                return kind.upper(), item[len(prefix) : -1]
    return None


def _parse_logic(
    expr: str,
    column_sql: Callable[[str], str],
    *,
    joiner: str,
    params: list[Any],
) -> str:
    text = expr.strip()
    if text.startswith("(") and _matching_paren(text, 0) == len(text) - 1:
        text = text[1:-1].strip()
    if not text:
        raise PostgrestError(400, "Empty logic filter", code="PGRST100")
    clauses: list[str] = []
    for raw_item in _split_top_level(text, ","):
        item = raw_item.strip()
        if not item:
            continue
        nested = _nested_logic(item)
        if nested is not None:
            kind, inner = nested
            sub_params: list[Any] = []
            sub_sql = _parse_logic(
                inner, column_sql, joiner=kind, params=sub_params
            )
            clauses.append(f"({sub_sql})")
            params.extend(sub_params)
        else:
            frag, values = _parse_condition(item, column_sql)
            clauses.append(frag)
            params.extend(values)
    if not clauses:
        raise PostgrestError(400, "Empty logic filter", code="PGRST100")
    return f" {joiner} ".join(clauses)


def _parse_non_negative_int(raw: str, name: str) -> int:
    try:
        value = int(raw.strip())
    except (ValueError, AttributeError):
        raise PostgrestError(
            400, f"Invalid integer for {name}", code="PGRST100"
        ) from None
    if value < 0:
        raise PostgrestError(
            400, f"{name} must be non-negative", code="PGRST100"
        )
    return value


def build_select_sql(
    table: str, pairs: list[tuple[str, str]]
) -> tuple[str, list[Any]]:
    """Build a parameterised SELECT for ``table`` from query-string pairs."""
    if table not in ALLOWED_TABLES:
        raise PostgrestError(
            404,
            "Table not found",
            code="PGRST205",
            details=(
                f"Could not find the table 'public.{_safe_label(table)}' "
                "in the schema cache"
            ),
        )

    select_expr: str | None = None
    order_expr: str | None = None
    limit_val: int | None = None
    offset_val: int | None = None
    top_filters: list[tuple[str, str]] = []
    logic: list[tuple[str, str]] = []

    for key, value in pairs:
        if key == "select":
            select_expr = value
        elif key == "order":
            order_expr = value
        elif key == "limit":
            limit_val = _parse_non_negative_int(value, "limit")
        elif key == "offset":
            offset_val = _parse_non_negative_int(value, "offset")
        elif key == "or":
            logic.append(("OR", value))
        elif key == "and":
            logic.append(("AND", value))
        elif key in _RESERVED_QUERY_KEYS:
            continue
        elif key.startswith("not."):
            raise PostgrestError(
                400, "Unsupported negated filter", code="PGRST100"
            )
        else:
            top_filters.append((key, value))

    if select_expr is None or not select_expr.strip():
        cols_sql = "*"
    else:
        pieces: list[str] = []
        for raw_col in select_expr.split(","):
            name = raw_col.strip()
            if name == "*":
                pieces.append("*")
            else:
                pieces.append(_ident(name))
        cols_sql = ", ".join(pieces) if pieces else "*"

    where_clauses: list[str] = []
    params: list[Any] = []
    for key, value in top_filters:
        if not _IDENT_RE.match(key):
            raise PostgrestError(400, "Invalid identifier in query", code="PGRST100")
        op, sep, raw_value = value.partition(".")
        if not sep:
            raise PostgrestError(
                400, "Invalid filter expression", code="PGRST100"
            )
        frag, values = _build_op_condition(_ident(key), op, raw_value)
        where_clauses.append(frag)
        params.extend(values)

    for joiner, expr in logic:
        frag = _parse_logic(expr, _ident, joiner=joiner, params=params)
        where_clauses.append(f"({frag})")

    sql = f"SELECT {cols_sql} FROM public.{_ident(table)}"
    if where_clauses:
        sql += " WHERE " + " AND ".join(where_clauses)

    if order_expr and order_expr.strip():
        terms: list[str] = []
        for raw_term in order_expr.split(","):
            term = raw_term.strip()
            if not term:
                continue
            bits = term.split(".")
            if len(bits) > 3:
                raise PostgrestError(400, "Invalid order clause", code="PGRST100")
            col_sql = _ident(bits[0].strip())
            direction = "ASC"
            nulls = ""
            if len(bits) >= 2:
                dir_raw = bits[1].strip().lower()
                if dir_raw == "asc":
                    direction = "ASC"
                elif dir_raw == "desc":
                    direction = "DESC"
                else:
                    raise PostgrestError(
                        400, "Invalid order direction", code="PGRST100"
                    )
            if len(bits) == 3:
                nulls_raw = bits[2].strip().lower()
                if nulls_raw == "nullsfirst":
                    nulls = " NULLS FIRST"
                elif nulls_raw == "nullslast":
                    nulls = " NULLS LAST"
                else:
                    raise PostgrestError(
                        400, "Invalid nulls ordering", code="PGRST100"
                    )
            terms.append(f"{col_sql} {direction}{nulls}")
        if terms:
            sql += " ORDER BY " + ", ".join(terms)

    if limit_val is not None:
        sql += " LIMIT %s"
        params.append(limit_val)
    if offset_val is not None:
        sql += " OFFSET %s"
        params.append(offset_val)
    return sql, params


# ---------------------------------------------------------------------------
# PostgreSQL error translation
# ---------------------------------------------------------------------------


def translate_db_error(exc: BaseException) -> PostgrestError:
    """Convert a psycopg error into a safe PostgREST-shaped error."""
    if not isinstance(exc, psycopg.Error):
        return PostgrestError(500, "Internal server error", code="PGRST000")
    diag = getattr(exc, "diag", None)
    sqlstate = getattr(diag, "sqlstate", None) if diag is not None else None
    primary = (
        getattr(diag, "message_primary", None) if diag is not None else None
    )
    detail = getattr(diag, "message_detail", None) if diag is not None else None
    primary = primary or None
    detail = detail or None

    # RPC contract errors: RAISE EXCEPTION 'FL:<CODE>' USING DETAIL = ...
    if primary and "FL:" in primary:
        return PostgrestError(
            400, primary, code=sqlstate or "P0001", details=detail
        )
    if sqlstate == "42501":
        return PostgrestError(
            403, primary or "permission denied", code="42501", details=detail
        )
    # Data exceptions / constraint violations / undefined objects are client
    # errors; keep the primary message because it never contains secrets.
    if sqlstate and (
        sqlstate.startswith("22")
        or sqlstate.startswith("23")
        or sqlstate in {"42703", "42702", "42883", "42804", "42P01"}
    ):
        return PostgrestError(
            400, primary or "Bad request", code=sqlstate, details=detail
        )
    return PostgrestError(
        500, "Internal server error", code=sqlstate or "PGRST000"
    )


# ---------------------------------------------------------------------------
# Table SELECT
# ---------------------------------------------------------------------------


def select_table(
    db: Database, user_id: str, table: str, pairs: list[tuple[str, str]]
) -> list[dict[str, Any]]:
    sql, params = build_select_sql(table, pairs)
    try:
        with db.authenticated(user_id) as conn:
            rows = conn.execute(sql, params).fetchall()
    except psycopg.Error as exc:
        raise translate_db_error(exc) from exc
    return [to_jsonable(dict(row)) for row in rows]


# ---------------------------------------------------------------------------
# RPCs
# ---------------------------------------------------------------------------


class _RpcParams:
    def __init__(self, payload: Any) -> None:
        if not isinstance(payload, dict):
            raise PostgrestError(
                400, "JSON body must be an object", code="PGRST102"
            )
        self.payload = payload

    def require(self, name: str) -> Any:
        if name not in self.payload or self.payload[name] is None:
            raise PostgrestError(
                400, f"Missing required parameter: {name}", code="PGRST100"
            )
        return self.payload[name]

    def optional(self, name: str, default: Any = None) -> Any:
        value = self.payload.get(name, default)
        return default if value is None else value


def _uuid_param(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise PostgrestError(
            400, f"{name} must be a UUID string", code="22P02"
        )
    try:
        return str(uuid.UUID(value))
    except (ValueError, AttributeError, TypeError):
        raise PostgrestError(
            400, f"invalid input syntax for type uuid: {name}", code="22P02"
        ) from None


def _text_param(value: Any, name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise PostgrestError(400, f"{name} must be a string", code="22P02")
    return value


def _timestamptz_param(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PostgrestError(
            400, f"{name} must be an ISO-8601 timestamp string", code="22007"
        )
    return value.strip()


def _numeric_param(
    value: Any, name: str, *, required: bool = True
) -> Decimal | None:
    if value is None:
        if required:
            raise PostgrestError(
                400, f"Missing required parameter: {name}", code="PGRST100"
            )
        return None
    if isinstance(value, bool) or not isinstance(
        value, (int, float, Decimal, str)
    ):
        raise PostgrestError(400, f"{name} must be a number", code="22P02")
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise PostgrestError(
            400, f"invalid input syntax for type numeric: {name}", code="22P02"
        ) from None
    if not dec.is_finite():
        raise PostgrestError(
            400, f"invalid input syntax for type numeric: {name}", code="22P02"
        )
    return dec


def _jsonb_param(value: Any, name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, (dict, list, str, int, float, bool)):
        raise PostgrestError(
            400, f"{name} must be valid JSON", code="22P02"
        )
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


_RpcPlan = tuple[str, list[Any], str, str]


def _plan_request_command(p: _RpcParams) -> _RpcPlan:
    cmd_id = _uuid_param(p.require("p_cmd_id"), "p_cmd_id")
    device_id = _text_param(p.require("p_device_id"), "p_device_id")
    cmd_type = _text_param(p.require("p_type"), "p_type")
    target = _text_param(p.optional("p_target"), "p_target")
    params_json = _jsonb_param(p.optional("p_params", {}), "p_params")
    sql = (
        "select * from public.request_command("
        "%s::uuid, %s::text, %s::text, %s::text, %s::jsonb)"
    )
    return sql, [cmd_id, device_id, cmd_type, target, params_json], "composite", ""


def _plan_ack_alert(p: _RpcParams) -> _RpcPlan:
    alert_id = _uuid_param(p.require("p_alert_id"), "p_alert_id")
    sql = "select * from public.ack_alert(%s::uuid)"
    return sql, [alert_id], "composite", ""


def _plan_log_water_test(p: _RpcParams) -> _RpcPlan:
    site_id = _uuid_param(p.require("p_site_id"), "p_site_id")
    tested_at = _timestamptz_param(p.require("p_tested_at"), "p_tested_at")
    ph = _numeric_param(p.require("p_ph"), "p_ph")
    ammonia = _numeric_param(p.require("p_ammonia_ppm"), "p_ammonia_ppm")
    nitrite = _numeric_param(p.require("p_nitrite_ppm"), "p_nitrite_ppm")
    temp_c = _numeric_param(p.optional("p_temp_c"), "p_temp_c", required=False)
    notes = _text_param(p.optional("p_notes"), "p_notes")
    sql = (
        "select public.log_water_test("
        "%s::uuid, %s::timestamptz, %s::numeric, %s::numeric, %s::numeric, "
        "%s::numeric, %s::text)"
    )
    return (
        sql,
        [site_id, tested_at, ph, ammonia, nitrite, temp_c, notes],
        "jsonb_scalar",
        "log_water_test",
    )


def _plan_get_trial_summary(p: _RpcParams) -> _RpcPlan:
    trial_id = _uuid_param(p.require("p_trial_id"), "p_trial_id")
    sql = "select public.get_trial_summary(%s::uuid)"
    return sql, [trial_id], "jsonb_scalar", "get_trial_summary"


_RPC_BUILDERS: dict[str, Callable[[_RpcParams], _RpcPlan]] = {
    "request_command": _plan_request_command,
    "ack_alert": _plan_ack_alert,
    "log_water_test": _plan_log_water_test,
    "get_trial_summary": _plan_get_trial_summary,
}


def call_rpc(
    db: Database, user_id: str, fn: str, payload: Any
) -> Any:
    if fn not in ALLOWED_RPCS:
        raise PostgrestError(
            404,
            f"Could not find the function public.{_safe_label(fn)}",
            code="PGRST202",
            details=(
                "Searched for the function in the schema 'public', but no "
                "matches were found in the schema cache"
            ),
        )
    sql, params, kind, column = _RPC_BUILDERS[fn](_RpcParams(payload))
    try:
        with db.authenticated(user_id) as conn:
            row = conn.execute(sql, params).fetchone()
    except psycopg.Error as exc:
        raise translate_db_error(exc) from exc
    if row is None:
        return None
    if kind == "composite":
        return to_jsonable(dict(row))
    if isinstance(row, dict):
        value = row[column] if column in row else next(iter(row.values()))
    else:
        value = row[0]
    return to_jsonable(value)
