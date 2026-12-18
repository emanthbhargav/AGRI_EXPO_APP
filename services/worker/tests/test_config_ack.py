"""config_ack handler and desired-config republish flow (docs/05 §5.4, §10.2)."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta

from fixtures import (
    CONFIG_HASH,
    DEVICE_ID,
    FIXED_NOW,
    NEW_CONFIG_HASH,
    OTHER_DEVICE_ID,
    config_ack,
    config_body,
    make_uuid,
    topic,
)


def _deliver(engine, payload, now=FIXED_NOW):
    return engine.handle_message(topic("config_ack"), json.dumps(payload), now=now)


def test_config_ack_applied_in_sync_updates_device_and_cancels_republish(repo, engine):
    repo.set_desired(DEVICE_ID, "7a3e0e0c-4a2c-4a8e-9db6-2f5a1e8c9d01", config_version=4, config_hash=NEW_CONFIG_HASH)
    payload = config_ack("applied", attempted_version=4, applied_version=4, applied_hash=NEW_CONFIG_HASH)
    result = _deliver(engine, payload)
    assert result.kind == "config_ack"
    assert result.outcome == "processed"
    assert result.detail["status"] == "applied"
    assert result.detail["in_sync"] is True
    assert result.detail["republish_scheduled"] is False

    device = repo.devices[DEVICE_ID]
    assert device.config_applied_version == 4
    assert device.config_applied_hash == NEW_CONFIG_HASH
    assert engine.transport.published == []

    # Nothing due later either.
    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=10))
    assert engine.transport.published == []


def test_config_ack_applied_still_out_of_sync_schedules_republish(repo, engine):
    # Desired is v4, device reports it applied an older (stale) version.
    repo.devices[DEVICE_ID] = replace(
        repo.devices[DEVICE_ID], online=True, last_seen_at=FIXED_NOW
    )
    repo.set_desired(DEVICE_ID, "7a3e0e0c-4a2c-4a8e-9db6-2f5a1e8c9d01", config_version=4, config_hash=NEW_CONFIG_HASH)
    payload = config_ack(
        "applied", attempted_version=4, applied_version=3, applied_hash=CONFIG_HASH
    )
    result = _deliver(engine, payload)
    assert result.outcome == "processed"
    assert result.detail["in_sync"] is False
    assert result.detail["republish_scheduled"] is True

    device = repo.devices[DEVICE_ID]
    assert device.config_applied_version == 3
    assert device.config_applied_hash == CONFIG_HASH

    # Not published synchronously, and not before the 2 s delay.
    assert engine.transport.published == []
    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=1))
    assert engine.transport.published == []

    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=2))
    published = engine.transport.for_device(DEVICE_ID, "config")
    assert len(published) == 1
    assert published[0].retain is True
    assert published[0].qos == 1
    payload_obj = published[0].json
    assert payload_obj["schema"] == 1
    assert payload_obj["config_version"] == 4
    assert payload_obj["config_hash"] == NEW_CONFIG_HASH
    assert payload_obj["site"] == config_body()["site"]

    # Only published once; no longer due afterwards.
    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=3))
    assert len(engine.transport.for_device(DEVICE_ID, "config")) == 1


def test_config_ack_applied_matches_stale_hash_only_does_not_cancel_later_sync(repo, engine):
    # Device reports in-sync with old desired v1; then desired changes to v2.
    engine.handle_message(
        topic("config_ack"),
        json.dumps(config_ack("applied", attempted_version=1, applied_version=1, applied_hash=CONFIG_HASH)),
        now=FIXED_NOW,
    )
    assert engine.transport.published == []

    repo.set_desired(DEVICE_ID, "7a3e0e0c-4a2c-4a8e-9db6-2f5a1e8c9d01", config_version=2, config_hash=NEW_CONFIG_HASH)
    timestamp = FIXED_NOW + timedelta(seconds=15)
    report = engine.offline_tick(now=timestamp)
    # Device was not online in this test fixture; mark online and re-run.
    assert report.config_published == []

    repo.devices[DEVICE_ID] = repo.devices[DEVICE_ID].__class__(
        **{**repo.devices[DEVICE_ID].__dict__, "online": True, "last_seen_at": timestamp}
    )
    report = engine.offline_tick(now=timestamp)
    assert report.config_published == [DEVICE_ID]
    published = engine.transport.for_device(DEVICE_ID, "config")
    assert len(published) == 1
    assert published[0].json["config_version"] == 2
    assert published[0].json["config_hash"] == NEW_CONFIG_HASH
    assert published[0].retain is True


def test_config_ack_rejected_does_not_change_applied_fields_or_publish(repo, engine):
    repo.set_desired(DEVICE_ID, "7a3e0e0c-4a2c-4a8e-9db6-2f5a1e8c9d01", config_version=4, config_hash=NEW_CONFIG_HASH)
    payload = config_ack(
        "rejected",
        attempted_version=4,
        applied_version=1,
        applied_hash=CONFIG_HASH,
        reason_code="CONFIG_OUT_OF_RANGE",
    )
    result = _deliver(engine, payload)
    assert result.outcome == "processed"
    assert result.detail["status"] == "rejected"
    assert result.detail["reason_code"] == "CONFIG_OUT_OF_RANGE"

    device = repo.devices[DEVICE_ID]
    assert device.config_applied_version == 1
    assert device.config_applied_hash == CONFIG_HASH
    assert engine.transport.published == []
    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=5))
    assert engine.transport.published == []


def test_config_ack_republish_failure_reschedules_for_next_tick(repo, transport, clock, engine):
    repo.devices[DEVICE_ID] = replace(
        repo.devices[DEVICE_ID], online=True, last_seen_at=FIXED_NOW
    )
    repo.set_desired(DEVICE_ID, "7a3e0e0c-4a2c-4a8e-9db6-2f5a1e8c9d01", config_version=4, config_hash=NEW_CONFIG_HASH)
    _deliver(
        engine,
        config_ack("applied", attempted_version=4, applied_version=3, applied_hash=CONFIG_HASH),
    )
    transport.fail_next = 1
    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=2))
    assert transport.for_device(DEVICE_ID, "config") == []
    # Failed publish reschedules 2 s later.
    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=3))
    assert transport.for_device(DEVICE_ID, "config") == []
    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=4))
    assert len(transport.for_device(DEVICE_ID, "config")) == 1


def test_scheduled_republish_dropped_if_device_goes_offline(repo, engine):
    repo.set_desired(DEVICE_ID, "7a3e0e0c-4a2c-4a8e-9db6-2f5a1e8c9d01", config_version=4, config_hash=NEW_CONFIG_HASH)
    _deliver(
        engine,
        config_ack("applied", attempted_version=4, applied_version=3, applied_hash=CONFIG_HASH),
    )
    repo.devices[DEVICE_ID] = repo.devices[DEVICE_ID].__class__(
        **{**repo.devices[DEVICE_ID].__dict__, "online": False}
    )
    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=5))
    assert engine.transport.published == []


def test_config_ack_validation_and_routing(repo, engine):
    repo.set_desired(DEVICE_ID, "7a3e0e0c-4a2c-4a8e-9db6-2f5a1e8c9d01", config_version=4, config_hash=NEW_CONFIG_HASH)
    bad = [
        config_ack("rejected", reason_code=None, applied_version=1, applied_hash=CONFIG_HASH),
        config_ack("applied", applied_hash="NOTHEX"),
        {k: v for k, v in config_ack("applied").items() if k != "applied_version"},
    ]
    for payload in bad:
        assert _deliver(engine, payload).outcome == "rejected"
    assert _deliver(engine, config_ack("applied", device_id="fl-esp32-999")).outcome == "rejected"
    # Nothing got through to the device row.
    assert repo.devices[DEVICE_ID].config_applied_version == 1
    assert repo.devices[DEVICE_ID].config_applied_hash == CONFIG_HASH

    unknown = engine.handle_message(
        topic("config_ack", device_id="fl-esp32-unknown"),
        json.dumps({**config_ack("applied"), "device_id": "fl-esp32-unknown"}),
        now=FIXED_NOW,
    )
    assert unknown.outcome == "ignored"
    assert unknown.detail["reason"] == "unknown_device"

    # Valid ack for this device applies normally.
    applied = _deliver(engine, config_ack("applied"))
    assert applied.outcome == "processed"
    assert repo.devices[DEVICE_ID].config_applied_version == 4
    assert repo.devices[DEVICE_ID].config_applied_hash == NEW_CONFIG_HASH
