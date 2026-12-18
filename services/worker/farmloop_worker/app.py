"""Worker runtime: MQTT transport + scheduler loop with graceful shutdown.

Threading model:
* paho's network thread calls ``on_message`` -> engine handlers (one message
  at a time, in arrival order) using that thread's Postgres connection.
* The scheduler thread runs the dispatcher every <= 1 s and the sweepers on
  their cadences using its own Postgres connection.

All DB access goes through ``PostgresRepository``, which keeps one connection
per thread and wraps each operation in a transaction.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from .config import WorkerConfig
from .engine import TickReport, WorkerEngine
from .logging_setup import log_event
from .postgres_repository import PostgresRepository
from .repository import Repository
from .timeutil import utcnow
from .transport import PahoTransport, Transport


@dataclass
class RuntimeDeps:
    repo: Repository
    transport: Transport
    engine: WorkerEngine


class WorkerRuntime:
    def __init__(
        self,
        config: WorkerConfig,
        *,
        repo: Repository | None = None,
        transport: Transport | None = None,
        engine: WorkerEngine | None = None,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self.config = config
        self.logger = logging.getLogger("farmloop_worker.runtime")
        self._clock = clock
        self.repo: Repository | None = repo
        self.transport: Transport | None = transport
        if engine is not None:
            self.engine = engine
            if self.repo is None:
                self.repo = engine.repo
            if self.transport is None:
                self.transport = engine.transport
        else:
            if self.repo is None:
                self.repo = PostgresRepository(config.database_url)
            if self.transport is None:
                self.transport = PahoTransport(config)
            self.engine = WorkerEngine(
                self.repo,
                self.transport,
                site_id=config.site_id,
                clock=clock,
                republish_delay_s=config.config_republish_delay_s,
            )

    # -- callbacks ---------------------------------------------------------
    def _on_transport_message(self, topic: str, payload: bytes) -> None:
        try:
            self.engine.handle_message(topic, payload)
        except Exception as exc:
            log_event(
                self.logger,
                logging.ERROR,
                "message_handler_failed",
                topic=topic,
                error=type(exc).__name__,
            )

    def _run_guarded(self, task_name: str, func: Callable[[], object]) -> None:
        try:
            func()
        except Exception as exc:
            log_event(
                self.logger,
                logging.ERROR,
                "scheduler_task_failed",
                task=task_name,
                error=type(exc).__name__,
            )

    # -- lifecycle ---------------------------------------------------------
    def run(self, stop_event: threading.Event | None = None) -> None:
        stop = stop_event or threading.Event()
        transport = self.transport
        if transport is None:  # pragma: no cover - defensive
            raise RuntimeError("transport is not configured")
        transport.start(self._on_transport_message)
        log_event(
            self.logger,
            logging.INFO,
            "worker_started",
            **self.config.safe_summary(),
            dispatch_interval_s=self.config.dispatch_interval_s,
            expiry_interval_s=self.config.expiry_interval_s,
            offline_interval_s=self.config.offline_interval_s,
        )
        next_dispatch = time.monotonic()
        next_expiry = time.monotonic()
        next_offline = time.monotonic()
        try:
            while not stop.is_set():
                now_mono = time.monotonic()
                if now_mono >= next_expiry:
                    self._run_guarded("expiry", lambda: self.engine.expiry_tick())
                    while next_expiry <= now_mono:
                        next_expiry += self.config.expiry_interval_s
                if now_mono >= next_dispatch:
                    self._run_guarded("dispatch", lambda: self.engine.dispatch_tick())
                    while next_dispatch <= now_mono:
                        next_dispatch += self.config.dispatch_interval_s
                if now_mono >= next_offline:
                    self._run_guarded("offline", lambda: self.engine.offline_tick())
                    while next_offline <= now_mono:
                        next_offline += self.config.offline_interval_s
                next_due = min(next_dispatch, next_expiry, next_offline)
                wait_s = max(0.01, min(0.5, next_due - time.monotonic()))
                stop.wait(timeout=wait_s)
        finally:
            try:
                transport.stop()
            finally:
                if self.repo is not None:
                    self.repo.close()
            log_event(self.logger, logging.INFO, "worker_stopped")

    def run_once(
        self, *, now: datetime | None = None, connect_timeout_s: float = 5.0
    ) -> TickReport:
        """Connect (best effort), execute one tick, disconnect. For smoke tests."""
        transport = self.transport
        if transport is None:  # pragma: no cover - defensive
            raise RuntimeError("transport is not configured")
        transport.start(self._on_transport_message)
        try:
            is_connected = getattr(transport, "is_connected", None)
            if callable(is_connected):
                deadline = time.monotonic() + connect_timeout_s
                while time.monotonic() < deadline and not is_connected():
                    time.sleep(0.05)
            report = self.engine.tick(now=now)
            log_event(
                self.logger,
                logging.INFO,
                "worker_tick_complete",
                expired=len(report.expiry.expired),
                timed_out=len(report.expiry.timed_out),
                dispatched=len(report.dispatch.dispatched),
                offline=len(report.offline.offline),
                config_published=len(report.offline.config_published),
            )
            return report
        finally:
            try:
                transport.stop()
            finally:
                if self.repo is not None:
                    self.repo.close()
