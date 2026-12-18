"""Status handler (docs/05 §10.2): online/offline, LWT rule, DEVICE_OFFLINE alerts, config."""

from __future__ import annotations

import json
from datetime import timedelta

from farmloop_worker.alerts import offline_dedupe_key
from farmloop_worker.constants import DEVICE_ONLINE_RESOLUTION_NOTE
from fixtures import (
    CONFIG_HASH,
    DEVICE_ID,
    FIXED_NOW,
    NEW_CONFIG_HASH,
    OTHER_DEVICE_ID,
    OTHER_SITE_ID,
    SITE_ID,
    config_body,
    status_offline,
    status_online,
    topic,
)


def _deliver(engine, payload, now=FIXED_NOW, **kwargs):
    return engine.handle_message(topic("status", **kwargs), json.dumps(payload), now=now)


def test_status_online_marks_device_online_and_resolves_offline_alert(repo, engine):
    repo.add_alert(
        offline_dedupe_key(DEVICE_ID),
        "DEVICE_OFFLINE",
        source="worker",
        severity="warning",
        context={"last_seen_at": None, "reason": "lwt"},
    )
    result = _deliver(engine, status_online(source="device", fw="h0-0.2.0"))

    assert result.kind == "status"
    assert result.outcome == "processed"
    assert result.detail["online"] is True
    assert result.detail["config_published"] is False

    device = repo.devices[DEVICE_ID]
    assert device.online is True
    assert device.last_seen_at == FIXED_NOW
    assert device.firmware_version == "h0-0.2.0"
    assert device.source == "device"

    alert = repo.alert_history(offline_dedupe_key(DEVICE_ID))[0]
    assert alert.status == "resolved"
    assert alert.resolution_note == DEVICE_ONLINE_RESOLUTION_NOTE
    assert alert.resolved_at == FIXED_NOW
    assert engine.transport.published == []


def test_status_online_publishes_retained_config_when_out_of_sync(repo, engine):
    desired = repo.set_desired(
        DEVICE_ID,
        SITE_ID,
        config_version=4,
        config_hash=NEW_CONFIG_HASH,
        config={
            **config_body(),
            "schema": 99,
            "config_version": 1,
            "config_hash": "deadbeef",
        },
    )
    result = _deliver(engine, status_online())
    assert result.detail["config_published"] is True

    published = engine.transport.for_device(DEVICE_ID, "config")
    assert len(published) == 1
    message = published[0]
    assert message.topic == topic("config")
    assert message.qos == 1
    assert message.retain is True
    payload = message.json
    assert payload["schema"] == 1
    assert payload["config_version"] == 4
    assert payload["config_hash"] == NEW_CONFIG_HASH
    assert payload["site"] == config_body()["site"]
    assert payload["irrigation"] == config_body()["irrigation"]
    assert desired.config_hash == NEW_CONFIG_HASH


def test_status_online_config_publish_failure_is_scheduled_and_retried(repo, transport, clock, engine):
    repo.set_desired(DEVICE_ID, SITE_ID, config_version=2, config_hash=NEW_CONFIG_HASH)
    transport.fail_next = 1
    result = _deliver(engine, status_online())
    assert result.outcome == "processed"
    assert result.detail["config_published"] is False
    # The device is still online even though the publish failed.
    assert repo.devices[DEVICE_ID].online is True

    # Not yet due.
    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=1))
    assert transport.for_device(DEVICE_ID, "config") == []

    # Due after the 2 s republish delay.
    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=2))
    published = transport.for_device(DEVICE_ID, "config")
    assert len(published) == 1
    assert published[0].retain is True
    assert published[0].json["config_version"] == 2


def test_status_online_respects_in_sync_applied_version(repo, engine):
    # Fixture device already applied version 1 / CONFIG_HASH matching desired.
    repo.set_desired(DEVICE_ID, SITE_ID, config_version=2, config_hash=NEW_CONFIG_HASH)
    repo.devices[DEVICE_ID] = repo.devices[DEVICE_ID].__class__(
        **{**repo.devices[DEVICE_ID].__dict__, "config_applied_version": 2, "config_applied_hash": NEW_CONFIG_HASH}
    )
    result = _deliver(engine, status_online())
    assert result.detail["config_published"] is False
    assert engine.transport.published == []


def test_lwt_within_five_seconds_of_state_is_ignored(repo, engine):
    engine.handle_message(topic("state"), json.dumps({"schema": 1}), now=FIXED_NOW)  # rejected, no state
    repo.devices[DEVICE_ID] = repo.devices[DEVICE_ID].__class__(
        **{
            **repo.devices[DEVICE_ID].__dict__,
            "online": True,
            "last_seen_at": FIXED_NOW,
        }
    )
    result = _deliver(engine, status_offline("lwt"), now=FIXED_NOW + timedelta(seconds=4))
    assert result.outcome == "ignored"
    assert result.detail["reason"] == "stale_lwt_fresh_state"
    assert repo.devices[DEVICE_ID].online is True
    assert repo.alerts == []


def test_lwt_after_stale_window_marks_offline_with_worker_alert(repo, engine):
    repo.devices[DEVICE_ID] = repo.devices[DEVICE_ID].__class__(
        **{**repo.devices[DEVICE_ID].__dict__, "online": True, "last_seen_at": FIXED_NOW}
    )
    engine.transport.clear()
    result = _deliver(engine, status_offline("lwt"), now=FIXED_NOW + timedelta(seconds=6))
    assert result.outcome == "processed"
    assert result.detail["online"] is False
    assert result.detail["severity"] == "warning"
    device = repo.devices[DEVICE_ID]
    assert device.online is False
    assert device.last_seen_at == FIXED_NOW  # last_seen_at tracks last contact, not LWT
    alert = repo.active_alerts(DEVICE_ID)[0]
    assert alert.code == "DEVICE_OFFLINE"
    assert alert.source == "worker"
    assert alert.severity == "warning"
    assert alert.dedupe_key == offline_dedupe_key(DEVICE_ID)
    assert alert.context == {
        "last_seen_at": "2026-12-17T08:30:12Z",
        "reason": "lwt",
    }


def test_lwt_exactly_at_five_seconds_is_processed(repo, engine):
    repo.devices[DEVICE_ID] = repo.devices[DEVICE_ID].__class__(
        **{**repo.devices[DEVICE_ID].__dict__, "online": True, "last_seen_at": FIXED_NOW}
    )
    result = _deliver(engine, status_offline("lwt"), now=FIXED_NOW + timedelta(seconds=5))
    assert result.outcome == "processed"
    assert repo.devices[DEVICE_ID].online is False


def test_shutdown_offline_always_processed_even_when_fresh(repo, engine):
    repo.devices[DEVICE_ID] = repo.devices[DEVICE_ID].__class__(
        **{**repo.devices[DEVICE_ID].__dict__, "online": True, "last_seen_at": FIXED_NOW}
    )
    result = _deliver(engine, status_offline("shutdown"), now=FIXED_NOW + timedelta(seconds=1))
    assert result.outcome == "processed"
    assert repo.devices[DEVICE_ID].online is False
    alert = repo.active_alerts(DEVICE_ID)[0]
    assert alert.source == "worker"
    assert alert.context == {"last_seen_at": "2026-12-17T08:30:12Z", "reason": "shutdown"}


def test_offline_on_live_site_is_critical(repo, engine):
    repo.sites[SITE_ID] = repo.sites[SITE_ID].__class__(id=SITE_ID, livestock_mode="live")
    _deliver(engine, status_offline("shutdown"))
    alert = repo.active_alerts(DEVICE_ID)[0]
    assert alert.severity == "critical"


def test_repeated_offline_keeps_single_open_alert(repo, engine):
    _deliver(engine, status_offline("shutdown"), now=FIXED_NOW)
    second_time = FIXED_NOW + timedelta(seconds=10)
    _deliver(engine, status_offline("shutdown"), now=second_time)
    alerts = repo.alert_history(offline_dedupe_key(DEVICE_ID))
    assert len(alerts) == 1
    assert alerts[0].status == "open"
    assert alerts[0].opened_at == FIXED_NOW
    assert alerts[0].last_seen_at == second_time
    assert alerts[0].source == "worker"


def test_status_validation_and_device_checks(repo, engine):
    bad = [
        status_online(schema=2),
        {k: v for k, v in status_online().items() if k != "online"},
        status_online(device_id="NOT-VALID"),
        status_online(online="true"),
    ]
    for payload in bad:
        assert _deliver(engine, payload).outcome == "rejected"
    assert _deliver(engine, status_online(device_id="fl-esp32-999")).outcome == "rejected"
    unknown = _deliver(
        engine,
        status_online(device_id="fl-esp32-unknown"),
        device_id="fl-esp32-unknown",
    )
    assert unknown.outcome == "ignored" and unknown.detail["reason"] == "unknown_device"
    mismatch = _deliver(engine, status_online(), site_id=OTHER_SITE_ID)
    assert mismatch.outcome == "ignored" and mismatch.detail["reason"] == "device_site_mismatch"
    assert repo.write_counts.get("establish_device_offline", 0) == 0
    assert repo.write_counts.get("establish_device_online", 0) == 0
    assert repo.alerts == []


def test_status_missing_site_is_ignored(repo, engine):
    other = "fl-esp32-003"
    repo.devices[other] = repo.devices[DEVICE_ID].__class__(
        id=other,
        site_id=OTHER_SITE_ID,
        online=True,
        last_seen_at=FIXED_NOW,
        config_applied_version=1,
        config_applied_hash=CONFIG_HASH,
    )
    result = _deliver(
        engine,
        status_offline("shutdown", device_id=other),
        device_id=other,
        site_id=OTHER_SITE_ID,
    )
    assert result.outcome == "ignored"
    assert result.detail["reason"] == "site_missing"
    assert repo.devices[other].online is True
    assert repo.alerts == []
