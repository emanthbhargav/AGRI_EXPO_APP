"""Expiry/timeout and offline/config sweepers (docs/05 §10.3, §10.4)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from .config_sync import ConfigPublisher
from .constants import OFFLINE_STALE_AFTER_S
from .logging_setup import log_event
from .repository import (
    ExpiredCommand,
    OfflineTransition,
    Repository,
    TimedOutCommand,
)
from .timeutil import utcnow


@dataclass
class ExpiryReport:
    expired: list[ExpiredCommand] = field(default_factory=list)
    timed_out: list[TimedOutCommand] = field(default_factory=list)


@dataclass
class OfflineSweepReport:
    offline: list[OfflineTransition] = field(default_factory=list)
    config_published: list[str] = field(default_factory=list)


class Sweeper:
    def __init__(
        self,
        repo: Repository,
        config_publisher: ConfigPublisher,
        *,
        site_id: str | None = None,
        clock: Callable[[], datetime] = utcnow,
        logger: logging.Logger | None = None,
    ) -> None:
        self._repo = repo
        self._config = config_publisher
        self._site_id = site_id
        self._clock = clock
        self._logger = logger or logging.getLogger("farmloop_worker.sweepers")

    def expire_and_timeout(self, *, now: datetime | None = None) -> ExpiryReport:
        moment = now or self._clock()
        expired = self._repo.expire_commands(moment)
        timed_out = self._repo.fail_timed_out_commands(moment)
        for command in expired:
            log_event(
                self._logger,
                logging.INFO,
                "command_expired",
                cmd_id=command.id,
                device_id=command.device_id,
                site_id=command.site_id,
            )
        for command in timed_out:
            log_event(
                self._logger,
                logging.INFO,
                "command_completion_timeout",
                cmd_id=command.id,
                device_id=command.device_id,
                site_id=command.site_id,
            )
        return ExpiryReport(expired=list(expired), timed_out=list(timed_out))

    def offline_and_config_sync(self, *, now: datetime | None = None) -> OfflineSweepReport:
        moment = now or self._clock()
        transitions = self._repo.sweep_offline_devices(
            moment, site_id=self._site_id, stale_after_s=OFFLINE_STALE_AFTER_S
        )
        for transition in transitions:
            log_event(
                self._logger,
                logging.INFO,
                "device_marked_offline",
                device_id=transition.device_id,
                site_id=transition.site_id,
                severity=transition.severity,
            )
        published = self._config.sync_online_devices(site_id=self._site_id, now=moment)
        return OfflineSweepReport(offline=list(transitions), config_published=published)
