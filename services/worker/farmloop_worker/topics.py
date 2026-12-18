"""MQTT topic construction and parsing (docs/05 §3.1, schema 1).

Base: ``farmloop/v1/sites/{site_id}/devices/{device_id}/{channel}``

The worker only subscribes to device-originated channels
(``state``, ``status``, ``events``, ``ack``, ``config_ack``) and publishes to
``cmd`` (non-retained) and ``config`` (retained).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from .constants import TOPIC_ROOT

INGEST_CHANNELS: tuple[str, ...] = ("state", "status", "events", "ack", "config_ack")
PUBLISH_CHANNELS: tuple[str, ...] = ("cmd", "config")
ALL_CHANNELS: tuple[str, ...] = INGEST_CHANNELS + PUBLISH_CHANNELS

_DEVICE_ID_RE = re.compile(r"^[a-z0-9-]{3,32}$")


@dataclass(frozen=True)
class TopicRef:
    site_id: str
    device_id: str
    channel: str

    def topic(self) -> str:
        return build_device_topic(self.site_id, self.device_id, self.channel)


def is_valid_device_id(device_id: str) -> bool:
    return isinstance(device_id, str) and bool(_DEVICE_ID_RE.match(device_id))


def canonical_site_id(value: str) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        return str(UUID(value))
    except (ValueError, AttributeError, TypeError):
        return None


def build_device_topic(site_id: str, device_id: str, channel: str) -> str:
    site = canonical_site_id(site_id)
    if site is None:
        raise ValueError("site_id must be a UUID")
    if not is_valid_device_id(device_id):
        raise ValueError("device_id must match [a-z0-9-]{3,32}")
    if channel not in ALL_CHANNELS:
        raise ValueError(f"unknown MQTT channel: {channel!r}")
    return f"{TOPIC_ROOT}/sites/{site}/devices/{device_id}/{channel}"


def parse_topic(topic: str) -> TopicRef | None:
    """Parse a concrete device topic. Wildcards and malformed topics return None."""
    if not isinstance(topic, str):
        return None
    parts = topic.split("/")
    if len(parts) != 7:
        return None
    if parts[0] != "farmloop" or parts[1] != "v1" or parts[2] != "sites" or parts[4] != "devices":
        return None
    site = canonical_site_id(parts[3])
    if site is None or site != parts[3]:
        return None
    device_id = parts[5]
    channel = parts[6]
    if channel not in ALL_CHANNELS or not is_valid_device_id(device_id):
        return None
    return TopicRef(site_id=site, device_id=device_id, channel=channel)


def ingest_subscription_topics(site_id: str | None = None) -> list[str]:
    """Wildcard QoS 1 subscriptions for the five device-originated channels."""
    if site_id is None:
        site_part = "+"
    else:
        site_part = canonical_site_id(site_id)
        if site_part is None:
            raise ValueError("site_id must be a UUID")
    return [
        f"{TOPIC_ROOT}/sites/{site_part}/devices/+/{channel}" for channel in INGEST_CHANNELS
    ]
