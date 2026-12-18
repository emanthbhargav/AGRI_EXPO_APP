"""Structured JSON logging that only carries IDs, codes, counts and error classes.

Payload bodies, MQTT passwords and database URLs must never be passed as log
fields. Callers use :func:`log_event` with keyword fields.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%S.%fZ"
            ),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            for key, value in fields.items():
                if key not in payload:
                    payload[key] = value
        if record.exc_info:
            exc_type = record.exc_info[0]
            payload["error"] = exc_type.__name__ if exc_type is not None else "Exception"
        return json.dumps(payload, default=str, separators=(",", ":"), ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    logger = logging.getLogger("farmloop_worker")
    logger.setLevel(level.upper())
    logger.propagate = False
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.handlers.clear()
    logger.addHandler(handler)


def log_event(logger: logging.Logger, level: int, event: str, **fields: Any) -> None:
    logger.log(level, event, extra={"fields": fields})
