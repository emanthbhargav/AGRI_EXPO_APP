"""Topic construction, parsing and subscription patterns (docs/05 §3.1)."""

from __future__ import annotations

import pytest

from farmloop_worker.topics import (
    ALL_CHANNELS,
    INGEST_CHANNELS,
    build_device_topic,
    ingest_subscription_topics,
    parse_topic,
)
from fixtures import DEVICE_ID, OTHER_SITE_ID, SITE_ID


@pytest.mark.parametrize("channel", ALL_CHANNELS)
def test_build_and_parse_round_trip(channel):
    built = build_device_topic(SITE_ID, DEVICE_ID, channel)
    assert built == f"farmloop/v1/sites/{SITE_ID}/devices/{DEVICE_ID}/{channel}"
    parsed = parse_topic(built)
    assert parsed is not None
    assert parsed.site_id == SITE_ID
    assert parsed.device_id == DEVICE_ID
    assert parsed.channel == channel
    assert parsed.topic() == built


@pytest.mark.parametrize(
    "bad_topic",
    [
        "",
        "farmloop/v1/sites/+/devices/+/state",
        f"farmloop/v2/sites/{SITE_ID}/devices/{DEVICE_ID}/state",
        f"other/v1/sites/{SITE_ID}/devices/{DEVICE_ID}/state",
        f"farmloop/v1/sites/{SITE_ID}/devices/{DEVICE_ID}/unknown",
        f"farmloop/v1/sites/{SITE_ID}/devices/{DEVICE_ID}",
        f"farmloop/v1/sites/{SITE_ID}/devices/FL-ESP32-001/state",
        f"farmloop/v1/sites/{SITE_ID}/devices/ab/state",
        f"farmloop/v1/sites/not-a-uuid/devices/{DEVICE_ID}/state",
        f"farmloop/v1/sites/{SITE_ID.upper()}/devices/{DEVICE_ID}/state",
        f"farmloop/v1/sites/{SITE_ID}/devices/{DEVICE_ID}/state/extra",
        f"farmloop/v1/sites/{SITE_ID}/things/{DEVICE_ID}/state",
        None,
    ],
)
def test_parse_rejects_invalid_topics(bad_topic):
    assert parse_topic(bad_topic) is None  # type: ignore[arg-type]


def test_build_rejects_invalid_parts():
    with pytest.raises(ValueError):
        build_device_topic("not-a-uuid", DEVICE_ID, "cmd")
    with pytest.raises(ValueError):
        build_device_topic(SITE_ID, "Bad_ID", "cmd")
    with pytest.raises(ValueError):
        build_device_topic(SITE_ID, DEVICE_ID, "nope")


def test_ingest_subscription_topics_wildcard_all_sites():
    topics = ingest_subscription_topics()
    assert topics == [
        "farmloop/v1/sites/+/devices/+/state",
        "farmloop/v1/sites/+/devices/+/status",
        "farmloop/v1/sites/+/devices/+/events",
        "farmloop/v1/sites/+/devices/+/ack",
        "farmloop/v1/sites/+/devices/+/config_ack",
    ]
    assert len(topics) == len(INGEST_CHANNELS) == 5


def test_ingest_subscription_topics_site_scoped():
    topics = ingest_subscription_topics(SITE_ID)
    assert all(t.startswith(f"farmloop/v1/sites/{SITE_ID}/devices/+/") for t in topics)
    assert topics[0].endswith("/state")
    with pytest.raises(ValueError):
        ingest_subscription_topics("not-a-uuid")


def test_parse_other_site():
    parsed = parse_topic(build_device_topic(OTHER_SITE_ID, DEVICE_ID, "ack"))
    assert parsed is not None and parsed.site_id == OTHER_SITE_ID
