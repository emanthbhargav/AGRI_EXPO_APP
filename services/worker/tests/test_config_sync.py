"""Config payload builder unit tests (docs/05 §6, §10.4)."""

from __future__ import annotations

from dataclasses import replace

from farmloop_worker.config_sync import ConfigPublisher, build_config_payload
from farmloop_worker.repository import DesiredConfigRow, DeviceRow
from fixtures import (
    CONFIG_HASH,
    DEVICE_ID,
    FIXED_NOW,
    NEW_CONFIG_HASH,
    SITE_ID,
    config_body,
)


def test_build_config_payload_uses_row_metadata_and_strips_embedded_metadata():
    body = {
        **config_body(),
        "schema": 99,
        "config_version": 1,
        "config_hash": "deadbeef",
    }
    payload = build_config_payload(4, NEW_CONFIG_HASH, body)
    assert payload["schema"] == 1
    assert payload["config_version"] == 4
    assert payload["config_hash"] == NEW_CONFIG_HASH
    assert "site" in payload and "irrigation" in payload
    assert payload["tank_temp"] == config_body()["tank_temp"]


def test_build_config_payload_does_not_mutate_input():
    body = config_body()
    snapshot = {k: v for k, v in body.items()}
    build_config_payload(2, NEW_CONFIG_HASH, body)
    assert body == snapshot
    assert "schema" not in body


def test_is_in_sync_requires_version_and_hash_match():
    desired = DesiredConfigRow(
        device_id=DEVICE_ID,
        site_id=SITE_ID,
        config_version=2,
        config_hash=NEW_CONFIG_HASH,
        config=config_body(),
    )
    assert ConfigPublisher.is_in_sync(
        DeviceRow(id=DEVICE_ID, site_id=SITE_ID, config_applied_version=2, config_applied_hash=NEW_CONFIG_HASH),
        desired,
    )
    assert not ConfigPublisher.is_in_sync(
        DeviceRow(id=DEVICE_ID, site_id=SITE_ID, config_applied_version=2, config_applied_hash=CONFIG_HASH),
        desired,
    )
    assert not ConfigPublisher.is_in_sync(
        DeviceRow(id=DEVICE_ID, site_id=SITE_ID, config_applied_version=1, config_applied_hash=NEW_CONFIG_HASH),
        desired,
    )
    assert not ConfigPublisher.is_in_sync(
        DeviceRow(id=DEVICE_ID, site_id=SITE_ID), desired
    )
    assert ConfigPublisher.is_in_sync(
        DeviceRow(id=DEVICE_ID, site_id=SITE_ID), None
    )


def test_publish_swallows_transport_error_and_schedules_due(repo, transport, clock):
    repo.devices[DEVICE_ID] = replace(
        repo.devices[DEVICE_ID], online=True, last_seen_at=FIXED_NOW
    )
    desired = repo.set_desired(
        DEVICE_ID, SITE_ID, config_version=3, config_hash=NEW_CONFIG_HASH
    )
    publisher = ConfigPublisher(repo, transport, republish_delay_s=2.0, clock=clock)
    transport.fail_next = 1
    assert publisher.publish(desired, now=FIXED_NOW) is False
    # Retry while still failing is not due before the delay.
    assert publisher.flush_due(now=FIXED_NOW) == []
    assert transport.published == []
    # After the delay the payload goes out retained.
    assert publisher.flush_due(now=FIXED_NOW.replace(second=14)) == [DEVICE_ID]
    message = transport.for_device(DEVICE_ID, "config")[0]
    assert message.retain is True
    assert message.qos == 1
    assert message.json["config_version"] == 3
    assert message.json["config_hash"] == NEW_CONFIG_HASH
