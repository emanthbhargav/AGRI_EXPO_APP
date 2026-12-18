"""Expiry/timeout, offline and config-sync sweepers (docs/05 §10.3, §10.4)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

from farmloop_worker.engine import WorkerEngine
from fixtures import (
    DEVICE_ID,
    FIXED_NOW,
    ISSUED_AT,
    NEW_CONFIG_HASH,
    OTHER_DEVICE_ID,
    OTHER_SITE_ID,
    SITE_ID,
)


def test_expiry_expires_pending_and_sent_but_not_accepted(repo, engine):
    pending = repo.add_command(cmd_id="cmd-pending", expires_at=FIXED_NOW - timedelta(seconds=1))
    sent = repo.add_command(
        cmd_id="cmd-sent", status="sent", sent_at=FIXED_NOW - timedelta(seconds=10), expires_at=FIXED_NOW
    )
    accepted = repo.add_command(
        cmd_id="cmd-accepted",
        status="accepted",
        acked_at=FIXED_NOW - timedelta(seconds=1),
        expires_at=FIXED_NOW - timedelta(seconds=100),
    )
    future = repo.add_command(cmd_id="cmd-future", expires_at=FIXED_NOW + timedelta(seconds=1))

    report = engine.expiry_tick(now=FIXED_NOW)

    assert {item.id for item in report.expired} == {pending.id, sent.id}
    assert report.timed_out == []
    for cmd_id in (pending.id, sent.id):
        command = repo.commands[cmd_id]
        assert command.status == "expired"
        assert command.completed_at == FIXED_NOW
        assert command.reason_code == "COMMAND_EXPIRED"
    assert repo.commands[accepted.id].status == "accepted"
    assert repo.commands[future.id].status == "pending"


def test_completion_timeout_uses_duration_plus_30s_grace(repo, engine):
    acked_at = FIXED_NOW
    run_cmd = repo.add_command(
        cmd_id="cmd-run",
        type="run_actuator",
        params={"duration_s": 45},
        status="accepted",
        acked_at=acked_at,
        expires_at=acked_at + timedelta(seconds=30),
    )
    set_cmd = repo.add_command(
        cmd_id="cmd-mode",
        type="set_mode",
        target=None,
        params={"mode": "AUTO"},
        status="accepted",
        acked_at=acked_at,
        expires_at=acked_at + timedelta(seconds=30),
    )

    # Just before the deadline: nothing times out. run_actuator deadline = 45 + 30 = 75 s.
    before = engine.expiry_tick(now=acked_at + timedelta(seconds=30, milliseconds=999))
    # set_mode deadline is 30 s; at 30.999 s it has passed (strict >), run_cmd has not.
    assert [item.id for item in before.timed_out] == [set_cmd.id]
    assert repo.commands[set_cmd.id].status == "failed"
    assert repo.commands[set_cmd.id].reason_code == "COMPLETION_TIMEOUT"
    assert repo.commands[set_cmd.id].completed_at == acked_at + timedelta(seconds=30, milliseconds=999)
    assert repo.commands[run_cmd.id].status == "accepted"

    # At exactly deadline it is still not timed out (strict >).
    at_deadline = engine.expiry_tick(now=acked_at + timedelta(seconds=75))
    assert at_deadline.timed_out == []
    assert repo.commands[run_cmd.id].status == "accepted"

    after = engine.expiry_tick(now=acked_at + timedelta(seconds=75, milliseconds=1))
    assert [item.id for item in after.timed_out] == [run_cmd.id]
    command = repo.commands[run_cmd.id]
    assert command.status == "failed"
    assert command.reason_code == "COMPLETION_TIMEOUT"
    assert command.completed_at == acked_at + timedelta(seconds=75, milliseconds=1)


def test_completion_timeout_ignores_unacked_and_completed(repo, engine):
    repo.add_command(cmd_id="c-sent", status="sent", acked_at=None, expires_at=FIXED_NOW + timedelta(seconds=1))
    repo.add_command(
        cmd_id="c-done",
        status="completed",
        acked_at=FIXED_NOW - timedelta(seconds=500),
        completed_at=FIXED_NOW - timedelta(seconds=400),
        expires_at=FIXED_NOW - timedelta(seconds=600),
    )
    report = engine.expiry_tick(now=FIXED_NOW)
    assert report.timed_out == []
    assert repo.commands["c-sent"].status == "sent"
    assert repo.commands["c-done"].status == "completed"


def test_engine_tick_expires_before_dispatch_so_expired_never_published(repo, engine):
    expired = repo.add_command(cmd_id="old", expires_at=FIXED_NOW - timedelta(seconds=1))
    fresh = repo.add_command(cmd_id="new", issued_at=ISSUED_AT, expires_at=FIXED_NOW + timedelta(seconds=30))

    report = engine.tick(now=FIXED_NOW)

    assert [item.id for item in report.expiry.expired] == [expired.id]
    assert report.dispatch.dispatched == [fresh.id]
    published_ids = [msg.json["cmd_id"] for msg in engine.transport.for_device(DEVICE_ID, "cmd")]
    assert published_ids == [fresh.id]


def test_offline_sweeper_marks_stale_devices_offline_with_alert(repo, engine):
    repo.devices[DEVICE_ID] = replace(
        repo.devices[DEVICE_ID], online=True, last_seen_at=FIXED_NOW - timedelta(seconds=91)
    )
    report = engine.offline_tick(now=FIXED_NOW)
    assert [item.device_id for item in report.offline] == [DEVICE_ID]
    assert repo.devices[DEVICE_ID].online is False
    alert = repo.active_alerts(DEVICE_ID)[0]
    assert alert.code == "DEVICE_OFFLINE"
    assert alert.severity == "warning"
    assert alert.source == "worker"
    assert alert.dedupe_key == f"device:{DEVICE_ID}:DEVICE_OFFLINE"
    assert alert.context == {"last_seen_at": "2026-12-17T08:28:41Z"}
    assert alert.opened_at == FIXED_NOW
    # last_seen_at is not modified by the sweeper.
    assert repo.devices[DEVICE_ID].last_seen_at == FIXED_NOW - timedelta(seconds=91)

    # Already offline: no repeat transition, still one open alert.
    again = engine.offline_tick(now=FIXED_NOW + timedelta(seconds=15))
    assert again.offline == []
    assert len(repo.alert_history(f"device:{DEVICE_ID}:DEVICE_OFFLINE")) == 1


def test_offline_sweeper_boundary_and_fresh_devices(repo, engine):
    repo.devices[DEVICE_ID] = replace(
        repo.devices[DEVICE_ID], online=True, last_seen_at=FIXED_NOW - timedelta(seconds=90)
    )
    # Exactly 90 s old is not yet stale (strictly older than 90 s required).
    assert engine.offline_tick(now=FIXED_NOW).offline == []
    assert repo.devices[DEVICE_ID].online is True

    # Online device that never reported last_seen_at is stale immediately; the
    # first device is now 91 s past its last state and goes offline too.
    repo.add_device(OTHER_DEVICE_ID, SITE_ID, online=True, last_seen_at=None)
    report = engine.offline_tick(now=FIXED_NOW + timedelta(seconds=1))
    assert [item.device_id for item in report.offline] == [DEVICE_ID, OTHER_DEVICE_ID]
    alert = repo.active_alerts(OTHER_DEVICE_ID)[0]
    assert alert.context == {"last_seen_at": None}


def test_offline_severity_depends_on_site_livestock_mode(repo, engine):
    repo.add_site(OTHER_SITE_ID, "live")
    repo.add_device(
        "fl-esp32-live",
        OTHER_SITE_ID,
        online=True,
        last_seen_at=FIXED_NOW - timedelta(seconds=200),
    )
    report = engine.offline_tick(now=FIXED_NOW)
    assert [item.device_id for item in report.offline] == ["fl-esp32-live"]
    alert = repo.active_alerts("fl-esp32-live")[0]
    assert alert.severity == "critical"
    assert report.offline[0].severity == "critical"


def test_offline_sweeper_publishes_config_for_out_of_sync_online_devices(repo, engine):
    repo.devices[DEVICE_ID] = replace(
        repo.devices[DEVICE_ID],
        online=True,
        last_seen_at=FIXED_NOW,
        config_applied_version=1,
        config_applied_hash="a1b2c3d4",
    )
    repo.set_desired(DEVICE_ID, SITE_ID, config_version=5, config_hash=NEW_CONFIG_HASH)

    report = engine.offline_tick(now=FIXED_NOW)
    assert report.offline == []
    assert report.config_published == [DEVICE_ID]
    published = engine.transport.for_device(DEVICE_ID, "config")
    assert len(published) == 1
    assert published[0].retain is True
    assert published[0].qos == 1
    assert published[0].json["config_version"] == 5
    assert published[0].json["config_hash"] == NEW_CONFIG_HASH


def test_offline_sweeper_skips_offline_and_in_sync_devices(repo, engine):
    repo.set_desired(DEVICE_ID, SITE_ID, config_version=9, config_hash=NEW_CONFIG_HASH)
    # Device is offline (fixture default) → no config publication.
    report = engine.offline_tick(now=FIXED_NOW)
    assert report.config_published == []
    assert engine.transport.published == []

    # Device online and in sync → nothing.
    repo.set_desired(DEVICE_ID, SITE_ID, config_version=1, config_hash="a1b2c3d4")
    repo.devices[DEVICE_ID] = replace(
        repo.devices[DEVICE_ID], online=True, last_seen_at=FIXED_NOW
    )
    report = engine.offline_tick(now=FIXED_NOW)
    assert report.config_published == []
    assert engine.transport.published == []


def test_offline_sweeper_config_publish_failure_is_retried(repo, transport, clock, engine):
    repo.devices[DEVICE_ID] = replace(
        repo.devices[DEVICE_ID], online=True, last_seen_at=FIXED_NOW
    )
    repo.set_desired(DEVICE_ID, SITE_ID, config_version=2, config_hash=NEW_CONFIG_HASH)
    transport.fail_next = 1

    report = engine.offline_tick(now=FIXED_NOW)
    assert report.config_published == []
    assert transport.for_device(DEVICE_ID, "config") == []

    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=1))
    assert transport.for_device(DEVICE_ID, "config") == []
    engine.dispatch_tick(now=FIXED_NOW + timedelta(seconds=2))
    assert len(transport.for_device(DEVICE_ID, "config")) == 1


def test_offline_sweeper_respects_site_filter(repo, transport, clock):
    repo.add_site(OTHER_SITE_ID, "model")
    repo.add_device(
        "fl-esp32-other",
        OTHER_SITE_ID,
        online=True,
        last_seen_at=FIXED_NOW - timedelta(seconds=500),
        config_applied_version=1,
        config_applied_hash="a1b2c3d4",
    )
    repo.set_desired(
        "fl-esp32-other", OTHER_SITE_ID, config_version=2, config_hash=NEW_CONFIG_HASH
    )
    scoped = WorkerEngine(repo, transport, site_id=SITE_ID, clock=clock)
    report = scoped.offline_tick(now=FIXED_NOW)
    assert report.offline == []
    assert report.config_published == []
    assert transport.published == []
