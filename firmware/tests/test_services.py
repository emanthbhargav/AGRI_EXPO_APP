"""Service-layer tests with fakes (no network, no hardware)."""

import types

import farmloop.services.telemetry_service as telemetry_module
from farmloop.domain.config import config_hash
from farmloop.services.config_service import ConfigService
from farmloop.services.command_service import CommandService
from farmloop.services.telemetry_service import TelemetryService
from helpers import BASE_EPOCH, config_payload, make_engine, make_sensors


class FakeMqtt:
    def __init__(self, ok=True):
        self.ok = ok
        self.published = []

    def publish_json(self, channel, payload, retain=False, qos=1):
        if not self.ok:
            return False
        self.published.append({
            "channel": channel, "payload": payload,
            "retain": retain, "qos": qos,
        })
        return True


def _patch_ticks_diff(monkeypatch):
    fake_time = types.SimpleNamespace(ticks_diff=lambda a, b: a - b)
    monkeypatch.setattr(telemetry_module, "time", fake_time)


def test_telemetry_status_and_lwt_payloads(monkeypatch):
    _patch_ticks_diff(monkeypatch)
    engine = make_engine(mode="MANUAL")
    mqtt = FakeMqtt()
    service = TelemetryService(engine, mqtt, engine.device_id)
    assert service.publish_status_online() is True
    entry = mqtt.published[-1]
    assert entry["channel"] == "status"
    assert entry["retain"] is True
    assert entry["qos"] == 1
    payload = entry["payload"]
    assert payload == {
        "schema": 1,
        "device_id": "fl-esp32-001",
        "online": True,
        "source": "device",
        "fw": "h0-0.1.0",
        "ts_utc": "2026-12-17T08:30:00Z",
    }
    # No secret material in telemetry.
    assert "wifi_pass" not in str(payload).lower()
    assert "mqtt" not in str(payload).lower()

    assert service.publish_status_offline("shutdown") is True
    payload = mqtt.published[-1]["payload"]
    assert payload["online"] is False
    assert payload["reason"] == "shutdown"
    assert mqtt.published[-1]["retain"] is True


def test_telemetry_state_cadence_dirty_retained_and_rssi(monkeypatch):
    _patch_ticks_diff(monkeypatch)
    engine = make_engine(mode="MANUAL")
    mqtt = FakeMqtt()
    service = TelemetryService(engine, mqtt, engine.device_id)

    # First snapshot is due and retained even with no dirty flag.
    engine.consume_state_dirty()
    assert service.publish_state_if_due(0, rssi_dbm=-60) is True
    state = mqtt.published[-1]
    assert state["channel"] == "state"
    assert state["retain"] is True
    assert state["qos"] == 1
    assert state["payload"]["wifi"] == {"rssi_dbm": -60}
    assert state["payload"]["seq"] == 1
    assert service.last_publish_ms == 0
    assert service.last_retain_ms == 0

    # Not due and not dirty -> no publish.
    assert service.publish_state_if_due(1000, rssi_dbm=-61) is False
    assert len(mqtt.published) == 1

    # Periodic non-retained state after state_publish_s (5 s default).
    assert service.publish_state_if_due(5000, rssi_dbm=-61) is True
    state = mqtt.published[-1]
    assert state["retain"] is False
    assert state["qos"] == 0
    assert state["payload"]["seq"] == 2
    assert service.last_retain_ms == 0

    # Dirty state publishes immediately and is retained.
    engine.emit_event("mode.changed", data={
        "from": "MANUAL", "to": "MANUAL", "source": "app",
    })
    assert service.publish_state_if_due(5100, rssi_dbm=-62) is True
    state = mqtt.published[-1]
    assert state["retain"] is True
    assert state["qos"] == 1
    assert service.last_retain_ms == 5100
    # Event still queued for events channel with its own seq (3); state now 4.
    assert state["payload"]["seq"] == 4
    assert [e["seq"] for e in engine.event_queue if e["type"] == "mode.changed"] == [3]

    # Retain cadence 30 s after the last retained publish (5100 ms).
    assert service.publish_state_if_due(30000, rssi_dbm=-62) is True
    assert mqtt.published[-1]["retain"] is False
    assert service.last_retain_ms == 5100
    assert service.publish_state_if_due(35100, rssi_dbm=-62) is True
    assert mqtt.published[-1]["retain"] is True
    assert service.last_retain_ms == 35100

    # force_retain publishes immediately and retained.
    assert service.publish_state_if_due(35200, rssi_dbm=-63, force_retain=True) is True
    assert mqtt.published[-1]["retain"] is True
    assert service.last_retain_ms == 35200


def test_telemetry_events_are_qos1_non_retained_and_keep_order_on_failure(monkeypatch):
    _patch_ticks_diff(monkeypatch)
    engine = make_engine(mode="MANUAL")
    mqtt = FakeMqtt()
    service = TelemetryService(engine, mqtt, engine.device_id)
    engine.emit_event("boot", data={"reset_cause": "PWRON_RESET"})
    engine.emit_event("mode.changed", data={
        "from": "MANUAL", "to": "MANUAL", "source": "app",
    })
    assert service.publish_events() == 2
    assert [p["channel"] for p in mqtt.published] == ["events", "events"]
    assert all(p["retain"] is False and p["qos"] == 1 for p in mqtt.published)
    assert [p["payload"]["type"] for p in mqtt.published] == [
        "boot", "mode.changed",
    ]

    # Publish failure: sent events are removed; failed + remaining stay queued
    # in order for the next cycle.
    engine.emit_event("boot", data={"reset_cause": "SOFT_RESET"})
    engine.emit_event("mode.changed", data={
        "from": "MANUAL", "to": "AUTO", "source": "app",
    })
    calls = {"n": 0}

    def flaky_publish(channel, payload, retain=False, qos=1):
        calls["n"] += 1
        if calls["n"] == 1:
            return True
        return False

    mqtt.publish_json = flaky_publish
    assert service.publish_events() == 1
    assert [e["type"] for e in engine.event_queue] == ["mode.changed"]
    # While failed, no events are published.
    assert service.publish_events() == 0


def test_config_service_malformed_json_reports_config_invalid_and_valid_apply_acks(monkeypatch):
    _patch_ticks_diff(monkeypatch)
    engine = make_engine(mode="MANUAL")
    mqtt = FakeMqtt()
    telemetry = TelemetryService(engine, mqtt, engine.device_id)
    service = ConfigService(engine, mqtt, telemetry)

    ack = service.on_message(b"{not json")
    assert ack["status"] == "rejected"
    assert ack["reason_code"] == "CONFIG_INVALID"
    assert ack["attempted_version"] is None
    assert ack["applied_version"] == 0
    assert ack["applied_hash"] == engine.config_hash
    config_acks = [
        p for p in mqtt.published if p["channel"] == "config_ack"
    ]
    assert len(config_acks) == 1
    assert config_acks[0]["retain"] is False
    assert config_acks[0]["qos"] == 1
    assert config_acks[0]["payload"] == ack
    rejected_events = [
        p["payload"] for p in mqtt.published
        if p["channel"] == "events" and p["payload"]["type"] == "config.rejected"
    ]
    assert rejected_events[-1]["reason_code"] == "CONFIG_INVALID"
    assert rejected_events[-1]["data"] == {"attempted_version": None}
    assert engine.config_version == 0

    # Valid config applied over bytes JSON, emits config.applied, config_ack
    # and an immediate retained state carrying the new version/hash.
    import json

    payload = config_payload(version=1)
    payload["irrigation"]["zones"][0]["max_run_s"] = 9
    payload["config_hash"] = config_hash(payload)
    mqtt.published.clear()
    ack = service.on_message(json.dumps(payload).encode("utf-8"))
    assert ack["status"] == "applied"
    assert ack["reason_code"] is None
    assert ack["applied_version"] == 1
    assert ack["applied_hash"] == payload["config_hash"]
    assert engine.config_version == 1
    channels = [p["channel"] for p in mqtt.published]
    assert "config_ack" in channels
    assert "events" in channels
    state_entries = [p for p in mqtt.published if p["channel"] == "state"]
    assert state_entries
    assert state_entries[-1]["retain"] is True
    assert state_entries[-1]["payload"]["config_version"] == 1
    assert state_entries[-1]["payload"]["config_hash"] == payload["config_hash"]
    applied_events = [
        p["payload"] for p in mqtt.published
        if p["channel"] == "events" and p["payload"]["type"] == "config.applied"
    ]
    assert applied_events[-1]["data"] == {
        "config_version": 1, "config_hash": payload["config_hash"],
    }


def test_command_service_parses_json_and_drops_malformed(monkeypatch):
    _patch_ticks_diff(monkeypatch)
    import farmloop.services.command_service as command_module

    monkeypatch.setattr(
        command_module, "time",
        types.SimpleNamespace(ticks_ms=lambda: 1000),
    )
    engine = make_engine(mode="MANUAL")
    mqtt = FakeMqtt()
    telemetry = TelemetryService(engine, mqtt, engine.device_id)
    service = CommandService(engine, mqtt, telemetry)
    assert service.on_message(b"{broken") is False
    assert mqtt.published == []
    assert engine.mode == "MANUAL"

    from helpers import make_cmd

    cmd = make_cmd(
        engine, "set_mode", params={"mode": "AUTO"}, cmd_id="svc-mode",
        issued=BASE_EPOCH, expires=BASE_EPOCH + 30,
    )
    import json

    assert service.on_message(json.dumps(cmd).encode("utf-8")) is True
    channels = [p["channel"] for p in mqtt.published]
    assert "ack" in channels
    assert "events" in channels
    acks = [p["payload"] for p in mqtt.published if p["channel"] == "ack"]
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    assert engine.mode == "AUTO"
    mode_events = [
        p["payload"] for p in mqtt.published
        if p["channel"] == "events" and p["payload"]["type"] == "mode.changed"
    ]
    assert mode_events[-1]["data"] == {
        "from": "MANUAL", "to": "AUTO", "source": "app",
    }
