"""Compact UTF-8 JSON helpers shared by transports and the repository."""

from __future__ import annotations

import json
from typing import Any


def json_text(payload: Any) -> str:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False)


def json_bytes(payload: Any) -> bytes:
    return json_text(payload).encode("utf-8")
