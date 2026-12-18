"""Engine wiring ingest handlers, dispatcher, config sync and sweepers.

The engine is transport-agnostic and synchronous. Production code calls
``handle_message`` from the paho network thread and the tick methods from the
scheduler thread; unit tests call them directly with a fake repository and
fake transport.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from .commands import CommandDispatcher, DispatchReport
from .config_sync import ConfigPublisher
from .constants import AUTO_DISPATCH_BATCH_LIMIT, CONFIG_REPUBLISH_DELAY_S
from .ingest import IngestHandlers, IngestResult
from .logging_setup import log_event
from .repository import Repository
from .sweepers import ExpiryReport, OfflineSweepReport, Sweeper
from .timeutil import utcnow
from .topics import ALL_CHANNELS, INGEST_CHANNELS, TopicRef, parse_topic
from .transport import Transport


@dataclass
class TickReport:
    expiry: ExpiryReport
    dispatch: DispatchReport
    offline: OfflineSweepReport


class WorkerEngine:
    def __init__(
        self,
        repo: Repository,
        transport: Transport,
        *,
        site_id: str | None = None,
        clock: Callable[[], datetime] = utcnow,
        logger: logging.Logger | None = None,
        republish_delay_s: float = CONFIG_REPUBLISH_DELAY_S,
        batch_limit: int = AUTO_DISPATCH_BATCH_LIMIT,
    ) -> None:
        self.repo = repo
        self.transport = transport
        self.site_id = site_id
        self.clock = clock
        self.logger = logger or logging.getLogger("farmloop_worker.engine")
        self.config_publisher = ConfigPublisher(
            repo,
            transport,
            republish_delay_s=republish_delay_s,
            clock=clock,
            logger=logging.getLogger("farmloop_worker.config"),
        )
        self.handlers = IngestHandlers(
            repo,
            self.config_publisher,
            site_id=site_id,
            clock=clock,
            logger=logging.getLogger("farmloop_worker.ingest"),
        )
        self.dispatcher = CommandDispatcher(
            repo,
            transport,
            site_id=site_id,
            clock=clock,
            logger=logging.getLogger("farmloop_worker.commands"),
            batch_limit=batch_limit,
        )
        self.sweeper = Sweeper(
            repo,
            self.config_publisher,
            site_id=site_id,
            clock=clock,
            logger=logging.getLogger("farmloop_worker.sweepers"),
        )
        self._handler_by_channel = {
            "state": self.handlers.handle_state,
            "status": self.handlers.handle_status,
            "events": self.handlers.handle_events,
            "ack": self.handlers.handle_ack,
            "config_ack": self.handlers.handle_config_ack,
        }

    def handle_message(
        self, topic: str, payload: bytes | str, *, now: datetime | None = None
    ) -> IngestResult:
        ref = parse_topic(topic)
        if ref is None:
            log_event(
                self.logger,
                logging.WARNING,
                "mqtt_topic_invalid",
                channel="unknown",
            )
            return IngestResult("unknown", "ignored", {"reason": "invalid_topic"})
        if ref.channel not in INGEST_CHANNELS:
            log_event(
                self.logger,
                logging.WARNING,
                "mqtt_channel_not_ingested",
                device_id=ref.device_id,
                site_id=ref.site_id,
                channel=ref.channel,
            )
            return IngestResult("unknown", "ignored", {"reason": "not_an_ingest_channel"})
        if self.site_id is not None and ref.site_id != self.site_id:
            return IngestResult(ref.channel, "ignored", {"reason": "site_filtered"})
        handler = self._handler_by_channel[ref.channel]
        return handler(ref, payload, now=now)

    def dispatch_tick(self, *, now: datetime | None = None) -> DispatchReport:
        moment = now or self.clock()
        report = self.dispatcher.dispatch_once(now=moment)
        self.config_publisher.flush_due(now=moment)
        return report

    def expiry_tick(self, *, now: datetime | None = None) -> ExpiryReport:
        return self.sweeper.expire_and_timeout(now=now)

    def offline_tick(self, *, now: datetime | None = None) -> OfflineSweepReport:
        return self.sweeper.offline_and_config_sync(now=now)

    def tick(self, *, now: datetime | None = None) -> TickReport:
        moment = now or self.clock()
        expiry = self.expiry_tick(now=moment)
        dispatch = self.dispatch_tick(now=moment)
        offline = self.offline_tick(now=moment)
        return TickReport(expiry=expiry, dispatch=dispatch, offline=offline)
