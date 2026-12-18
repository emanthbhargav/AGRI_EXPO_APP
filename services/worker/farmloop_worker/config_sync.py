"""Desired-config payload construction and retained config publishing (docs/05 §6, §10.4)."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta
from typing import Any, Callable

from .constants import CONFIG_REPUBLISH_DELAY_S
from .logging_setup import log_event
from .repository import DesiredConfigRow, DeviceRow, Repository
from .serialize import json_bytes
from .timeutil import utcnow
from .topics import build_device_topic
from .transport import Transport

_METADATA_KEYS = ("schema", "config_version", "config_hash")


def build_config_payload(
    config_version: int, config_hash: str, config: dict[str, Any]
) -> dict[str, Any]:
    """Build the schema-1 config payload from ``device_configs`` metadata + body.

    Row metadata (``config_version``, ``config_hash``) always wins over any
    same-named keys that might be embedded in the stored ``config`` jsonb.
    """
    payload: dict[str, Any] = {
        "schema": 1,
        "config_version": config_version,
        "config_hash": config_hash,
    }
    for key, value in config.items():
        if key in _METADATA_KEYS:
            continue
        payload[key] = value
    return payload


class ConfigPublisher:
    def __init__(
        self,
        repo: Repository,
        transport: Transport,
        *,
        republish_delay_s: float = CONFIG_REPUBLISH_DELAY_S,
        clock: Callable[[], datetime] = utcnow,
        logger: logging.Logger | None = None,
    ) -> None:
        self._repo = repo
        self._transport = transport
        self._republish_delay_s = republish_delay_s
        self._clock = clock
        self._logger = logger or logging.getLogger("farmloop_worker.config")
        self._lock = threading.Lock()
        self._due: dict[str, datetime] = {}

    # -- helpers -----------------------------------------------------------
    def desired_for(self, device_id: str) -> DesiredConfigRow | None:
        return self._repo.get_desired_config(device_id)

    @staticmethod
    def build_payload(desired: DesiredConfigRow) -> dict[str, Any]:
        return build_config_payload(desired.config_version, desired.config_hash, desired.config)

    @staticmethod
    def is_in_sync(device: DeviceRow, desired: DesiredConfigRow | None) -> bool:
        if desired is None:
            return True
        return (
            device.config_applied_version == desired.config_version
            and device.config_applied_hash == desired.config_hash
        )

    def config_topic(self, desired: DesiredConfigRow) -> str:
        return build_device_topic(desired.site_id, desired.device_id, "config")

    # -- publishing --------------------------------------------------------
    def publish(self, desired: DesiredConfigRow, *, now: datetime) -> bool:
        topic = self.config_topic(desired)
        payload = self.build_payload(desired)
        try:
            self._transport.publish(topic, json_bytes(payload), qos=1, retain=True)
        except Exception as exc:  # transport failures must not crash handlers
            log_event(
                self._logger,
                logging.WARNING,
                "config_publish_failed",
                device_id=desired.device_id,
                site_id=desired.site_id,
                config_version=desired.config_version,
                error=type(exc).__name__,
            )
            with self._lock:
                self._due.setdefault(
                    desired.device_id, now + timedelta(seconds=self._republish_delay_s)
                )
            return False
        with self._lock:
            self._due.pop(desired.device_id, None)
        log_event(
            self._logger,
            logging.INFO,
            "config_published",
            device_id=desired.device_id,
            site_id=desired.site_id,
            config_version=desired.config_version,
            config_hash=desired.config_hash,
            retained=True,
        )
        return True

    def ensure_synced(self, device: DeviceRow, *, now: datetime | None = None) -> bool:
        """Publish the desired config retained if the device is out of sync."""
        moment = now or self._clock()
        desired = self._repo.get_desired_config(device.id)
        if desired is None or self.is_in_sync(device, desired):
            self.cancel_republish(device.id)
            return False
        return self.publish(desired, now=moment)

    def schedule_republish(self, device_id: str, *, now: datetime | None = None) -> datetime:
        moment = now or self._clock()
        due = moment + timedelta(seconds=self._republish_delay_s)
        with self._lock:
            self._due[device_id] = due
        log_event(
            self._logger,
            logging.INFO,
            "config_republish_scheduled",
            device_id=device_id,
            delay_s=self._republish_delay_s,
        )
        return due

    def cancel_republish(self, device_id: str) -> None:
        with self._lock:
            self._due.pop(device_id, None)

    def flush_due(self, *, now: datetime | None = None) -> list[str]:
        moment = now or self._clock()
        with self._lock:
            due_ids = [device_id for device_id, due in self._due.items() if due <= moment]
        published: list[str] = []
        for device_id in due_ids:
            device = self._repo.get_device(device_id)
            if device is None or not device.online:
                self.cancel_republish(device_id)
                continue
            desired = self._repo.get_desired_config(device_id)
            if desired is None or self.is_in_sync(device, desired):
                self.cancel_republish(device_id)
                continue
            if self.publish(desired, now=moment):
                published.append(device_id)
            else:
                with self._lock:
                    self._due[device_id] = moment + timedelta(seconds=self._republish_delay_s)
        return published

    def sync_online_devices(
        self, *, site_id: str | None = None, now: datetime | None = None
    ) -> list[str]:
        """Publish retained config to every online device whose applied config diverges."""
        moment = now or self._clock()
        published: list[str] = []
        for candidate in self._repo.list_out_of_sync_online_devices(site_id=site_id):
            if self.publish(candidate.desired, now=moment):
                published.append(candidate.device_id)
        return published
