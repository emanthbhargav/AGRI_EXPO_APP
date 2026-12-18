"""JSON serialisation helpers for Postgres values returned by psycopg.

The Flutter models expect JSON numbers for numeric columns (pH, flow, litres,
runtime seconds, counters), ISO-8601 strings for timestamps/dates, strings for
UUIDs, and plain booleans. ``Decimal`` values are therefore rendered as JSON
numbers (float), never as strings.
"""

from __future__ import annotations

import base64
import math
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any
from uuid import UUID


def to_jsonable(value: Any) -> Any:
    """Recursively convert a psycopg value into JSON-serialisable Python data."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, Decimal):
        if not value.is_finite():
            return None
        return float(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return base64.b64encode(bytes(value)).decode("ascii")
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [to_jsonable(item) for item in value]
    return str(value)


def json_default(value: Any) -> Any:
    """Fallback for ``json.dumps(default=...)``."""
    return to_jsonable(value)
