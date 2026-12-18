"""Command dispatcher (docs/05 §7.1, §10.3).

Every tick (<= 1 s) pending, unexpired commands are published oldest-first to
``.../cmd`` with QoS 1 and marked ``sent`` only after the transport confirms the
publish. Publication errors leave the command ``pending`` for the next tick.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

from .constants import AUTO_DISPATCH_BATCH_LIMIT, SCHEMA_VERSION
from .logging_setup import log_event
from .repository import CommandRow, Repository
from .serialize import json_bytes
from .timeutil import iso_z, utcnow
from .topics import build_device_topic
from .transport import Transport


@dataclass
class DispatchReport:
    dispatched: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


def build_command_payload(command: CommandRow) -> dict[str, Any]:
    """Exact docs/05 §7.1 envelope."""
    return {
        "schema": SCHEMA_VERSION,
        "cmd_id": command.id,
        "site_id": command.site_id,
        "device_id": command.device_id,
        "type": command.type,
        "target": command.target,
        "params": command.params,
        "issued_at": iso_z(command.issued_at),
        "expires_at": iso_z(command.expires_at),
        "actor_id": command.issued_by,
    }


class CommandDispatcher:
    def __init__(
        self,
        repo: Repository,
        transport: Transport,
        *,
        site_id: str | None = None,
        clock: Callable[[], datetime] = utcnow,
        logger: logging.Logger | None = None,
        batch_limit: int = AUTO_DISPATCH_BATCH_LIMIT,
    ) -> None:
        self._repo = repo
        self._transport = transport
        self._site_id = site_id
        self._clock = clock
        self._logger = logger or logging.getLogger("farmloop_worker.commands")
        self._batch_limit = batch_limit

    def build_payload(self, command: CommandRow) -> dict[str, Any]:
        return build_command_payload(command)

    def dispatch_once(self, *, now: datetime | None = None) -> DispatchReport:
        moment = now or self._clock()
        report = DispatchReport()
        commands = self._repo.fetch_dispatchable_commands(
            moment, site_id=self._site_id, limit=self._batch_limit
        )
        for command in commands:
            payload = self.build_payload(command)
            topic = build_device_topic(command.site_id, command.device_id, "cmd")
            try:
                self._transport.publish(topic, json_bytes(payload), qos=1, retain=False)
            except Exception as exc:
                report.failed.append(command.id)
                log_event(
                    self._logger,
                    logging.WARNING,
                    "command_publish_failed",
                    cmd_id=command.id,
                    device_id=command.device_id,
                    site_id=command.site_id,
                    error=type(exc).__name__,
                )
                # Transport layer unavailable: retry all on the next tick.
                break
            marked = self._repo.mark_command_sent(command.id, moment)
            if not marked:
                # Sweeper or another writer changed the row between fetch and
                # mark; never regress command status.
                log_event(
                    self._logger,
                    logging.INFO,
                    "command_mark_sent_skipped",
                    cmd_id=command.id,
                    device_id=command.device_id,
                )
                continue
            report.dispatched.append(command.id)
            log_event(
                self._logger,
                logging.INFO,
                "command_dispatched",
                cmd_id=command.id,
                device_id=command.device_id,
                site_id=command.site_id,
                command_type=command.type,
                target=command.target,
            )
        return report
