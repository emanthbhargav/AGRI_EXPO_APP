"""Events handler (docs/05 §10.2): alarms, actuator events, command.rejected, boot, log-only."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from farmloop_worker.alerts import device_dedupe_key, offline_dedupe_key
from farmloop_worker.constants import CONDITION_CLEARED_NOTE, DEVICE_ONLINE_RESOLUTION_NOTE
from farmloop_worker.models import EventMessage
from fixtures import (
    DEVICE_ID,
    FIXED_NOW,
    OTHER_DEVICE_ID,
    OTHER_SITE_ID,
    event,
    make_uuid,
    topic,
)


def _deliver(engine, payload, now=FIXED_NOW, **kwargs):
    return engine.handle_message(topic("events", **kwargs), json.dumps(payload), now=now)


def test_alarm_raised_uses_catalog_severity_and_event_data_context(repo, engine):
    # Device claims "info", but catalog says LOW_RAIN_WATER is critical.
    payload = event(
        "alarm.raised",
        code="LOW_RAIN_WATER",
        severity="info",
        data={"rain_tank_low": True, "pct": 12.5},
    )
    result = _deliver(engine, payload)
    assert result.kind == "events"
    assert result.outcome == "processed"
    assert result.detail["code"] == "LOW_RAIN_WATER"
    assert result.detail["severity"] == "critical"

    alert = repo.active_alerts(DEVICE_ID)[0]
    assert alert.code == "LOW_RAIN_WATER"
    assert alert.severity == "critical"
    assert alert.source == "device"
    assert alert.dedupe_key == device_dedupe_key(DEVICE_ID, "LOW_RAIN_WATER")
    assert alert.context == {"rain_tank_low": True, "pct": 12.5}
    assert alert.status == "open"
    assert alert.opened_at == FIXED_NOW


def test_alarm_raised_again_updates_open_alert_without_duplicating(repo, engine):
    first = event("alarm.raised", code="DHT_FAULT", severity="warning", data={"air_valid": False})
    _deliver(engine, first, now=FIXED_NOW)
    later = FIXED_NOW + timedelta(seconds=5)
    second = event(
        "alarm.raised",
        event_id=make_uuid(101),
        code="DHT_FAULT",
        severity="critical",
        data={"air_valid": False, "rh_valid": False},
    )
    _deliver(engine, second, now=later)

    alerts = repo.alert_history(device_dedupe_key(DEVICE_ID, "DHT_FAULT"))
    assert len(alerts) == 1
    assert alerts[0].status == "open"
    assert alerts[0].opened_at == FIXED_NOW
    assert alerts[0].last_seen_at == later
    assert alerts[0].severity == "warning"  # catalog wins over the later "critical"
    assert alerts[0].source == "device"
    assert alerts[0].context == {"air_valid": False, "rh_valid": False}


def test_unknown_alarm_code_uses_reported_severity_or_warning(repo, engine):
    _deliver(engine, event("alarm.raised", code="MYSTERY_A", severity="info", data={"x": 1}))
    _deliver(engine, event("alarm.raised", event_id=make_uuid(102), code="MYSTERY_B"))
    a = repo.alert_history(device_dedupe_key(DEVICE_ID, "MYSTERY_A"))[0]
    b = repo.alert_history(device_dedupe_key(DEVICE_ID, "MYSTERY_B"))[0]
    assert a.severity == "info"
    assert b.severity == "warning"
    assert a.context == {"x": 1}


def test_alarm_cleared_resolves_open_alert_and_merges_context(repo, engine):
    _deliver(engine, event("alarm.raised", code="LOW_RAIN_WATER", data={"rain_tank_low": True}))
    later = FIXED_NOW + timedelta(seconds=20)
    result = _deliver(
        engine,
        event(
            "alarm.cleared",
            event_id=make_uuid(103),
            code="LOW_RAIN_WATER",
            severity="critical",
            data={"rain_tank_low": False},
        ),
        now=later,
    )
    assert result.outcome == "processed"
    assert result.detail["resolved"] is True
    alert = repo.alert_history(device_dedupe_key(DEVICE_ID, "LOW_RAIN_WATER"))[0]
    assert alert.status == "resolved"
    assert alert.resolved_at == later
    assert alert.resolution_note == CONDITION_CLEARED_NOTE
    assert alert.context == {"rain_tank_low": False}

    # Clearing again is a harmless no-op.
    again = _deliver(engine, event("alarm.cleared", event_id=make_uuid(104), code="LOW_RAIN_WATER"))
    assert again.outcome == "processed"
    assert again.detail["resolved"] is False


def test_actuator_events_are_inserted_idempotently(repo, engine):
    cmd_id = make_uuid(200)
    started = event(
        "actuator.started",
        event_id="evt-started-1",
        target="irrigation.zone.2",
        cmd_id=cmd_id,
        data={"source": "manual", "runtime_s": 0},
    )
    stopped = event(
        "actuator.stopped",
        event_id="evt-stopped-1",
        target="irrigation.zone.2",
        reason_code="MANUAL_STOP",
        cmd_id=cmd_id,
        data={"source": "manual", "runtime_s": 12},
    )
    completed = event(
        "actuator.completed",
        event_id="evt-completed-1",
        target="mist",
        data={"source": "auto", "runtime_s": 30},
    )
    for payload in (started, stopped, completed):
        result = _deliver(engine, payload)
        assert result.outcome == "processed"

    # Replayed event_id is not inserted twice.
    duplicate = _deliver(engine, started)
    assert duplicate.outcome == "duplicate"

    assert len(repo.actuator_events) == 3
    first, second, third = repo.actuator_events
    assert first.event_id == "evt-started-1"
    assert first.actuator == "irrigation.zone.2"
    assert first.action == "started"
    assert first.cmd_id == cmd_id
    assert first.source == "manual"
    assert first.runtime_s == 0
    assert first.site_id == "7a3e0e0c-4a2c-4a8e-9db6-2f5a1e8c9d01"
    assert first.device_id == DEVICE_ID
    # Device event ts_utc is preferred over receive time when present.
    assert first.ts == datetime(2026, 12, 17, 8, 30, 13, tzinfo=timezone.utc)

    assert second.action == "stopped"
    assert second.reason_code == "MANUAL_STOP"
    assert second.runtime_s == 12
    assert third.action == "completed"
    assert third.actuator == "mist"
    assert third.cmd_id is None


def test_actuator_event_without_runtime_defaults_to_none(repo, engine):
    result = _deliver(engine, event("actuator.started", event_id="e-1", target="return_pump", data={}))
    assert result.outcome == "processed"
    assert repo.actuator_events[0].runtime_s is None
    assert repo.actuator_events[0].source is None


def test_command_rejected_event_updates_non_terminal_command(repo, engine):
    cmd = repo.add_command(status="sent")
    result = _deliver(
        engine,
        event(
            "command.rejected",
            cmd_id=cmd.id,
            reason_code="LOW_RAIN_WATER",
            target="irrigation.zone.1",
        ),
    )
    assert result.outcome == "processed"
    assert result.detail["updated"] is True
    updated = repo.commands[cmd.id]
    assert updated.status == "rejected"
    assert updated.reason_code == "LOW_RAIN_WATER"
    assert updated.completed_at == FIXED_NOW
    assert updated.acked_at is None
    assert updated.sent_at is None


def test_command_rejected_ignores_terminal_and_other_device(repo, engine):
    completed = repo.add_command(status="completed")
    result = _deliver(
        engine,
        event("command.rejected", event_id=make_uuid(301), cmd_id=completed.id, reason_code="X"),
    )
    assert result.detail["updated"] is False
    assert repo.commands[completed.id].status == "completed"
    assert repo.commands[completed.id].reason_code is None

    other_cmd = repo.add_command(device_id=OTHER_DEVICE_ID)
    result = _deliver(
        engine,
        event("command.rejected", event_id=make_uuid(302), cmd_id=other_cmd.id, reason_code="X"),
    )
    assert result.detail["updated"] is False
    assert repo.commands[other_cmd.id].status == "pending"

    missing = _deliver(
        engine,
        event("command.rejected", event_id=make_uuid(303), cmd_id=make_uuid(9999), reason_code="X"),
    )
    assert missing.detail["updated"] is False


def test_boot_event_marks_device_online_and_resolves_offline(repo, engine):
    repo.add_alert(
        offline_dedupe_key(DEVICE_ID),
        "DEVICE_OFFLINE",
        source="worker",
        severity="warning",
    )
    result = _deliver(
        engine,
        event("boot", data={"reset_cause": "power_on", "fw": "h0-0.1.0"}),
    )
    assert result.outcome == "processed"
    assert result.detail["online"] is True
    device = repo.devices[DEVICE_ID]
    assert device.online is True
    assert device.last_seen_at == FIXED_NOW
    alert = repo.alert_history(offline_dedupe_key(DEVICE_ID))[0]
    assert alert.status == "resolved"
    assert alert.resolution_note == DEVICE_ONLINE_RESOLUTION_NOTE


def test_log_only_event_types_write_nothing(repo, engine):
    before = repo.devices[DEVICE_ID]
    log_only = [
        event("mode.changed", data={"from": "AUTO", "to": "MAINTENANCE"}),
        event("config.applied", data={"config_version": 3, "config_hash": "a1b2c3d4"}),
        event("config.rejected", reason_code="CONFIG_OUT_OF_RANGE"),
        event("maintenance.aborted_on_boot"),
        event("ir.detected", target="irrigation.zone.1"),
        event("some.future.type", data={"anything": [1, 2, 3]}),
    ]
    for index, payload in enumerate(log_only):
        payload["event_id"] = make_uuid(400 + index)
        result = _deliver(engine, payload)
        assert result.outcome == "logged", payload["type"]
        assert result.detail["event_type"] == payload["type"]

    assert repo.devices[DEVICE_ID] == before
    assert repo.alerts == []
    assert repo.actuator_events == []
    assert repo.states == {}
    assert repo.write_counts == {}


def test_event_validation_device_checks_and_idempotence(repo, engine):
    bad_payloads = [
        {"schema": 1, "device_id": DEVICE_ID, "type": "boot"},
        event("alarm.raised"),  # missing code
        event("actuator.started", target="pump"),
        event("command.rejected", cmd_id=make_uuid(1), reason_code=""),
        event("boot", schema=2),
    ]
    for payload in bad_payloads:
        assert _deliver(engine, payload).outcome == "rejected"

    mismatch = _deliver(engine, event("boot", device_id="fl-esp32-999"))
    assert mismatch.outcome == "rejected"
    assert mismatch.detail["reason"] == "payload_device_mismatch"

    unknown = _deliver(engine, event("boot", device_id="fl-esp32-unknown"), device_id="fl-esp32-unknown")
    assert unknown.outcome == "ignored" and unknown.detail["reason"] == "unknown_device"

    wrong_site = _deliver(engine, event("boot"), site_id=OTHER_SITE_ID)
    assert wrong_site.outcome == "ignored"
    assert wrong_site.detail["reason"] == "device_site_mismatch"

    assert repo.alerts == []
    assert repo.actuator_events == []
    assert repo.devices[DEVICE_ID].online is False


def test_event_model_accepts_missing_optional_fields_and_minimal_event():
    minimal = {
        "schema": 1,
        "event_id": "evt-min",
        "source": "simulator",
        "device_id": DEVICE_ID,
        "boot_id": "abc12345",
        "seq": 1,
        "type": "boot",
    }
    model = EventMessage.model_validate(minimal)
    assert model.data == {}
    assert model.ts_utc is None
