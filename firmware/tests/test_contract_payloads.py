"""Frozen schema-1 payload contract checks (docs/05 sections 4, 5, 6, 7).

These tests pin the exact field names, enums, invariants and sequence
behaviour the app/worker/simulator expect from the device.
"""

import re

from farmloop.domain import constants as c
from farmloop.domain.safety import invariant_violations
from farmloop.domain.telemetry import (
    build_ack,
    build_config_ack,
    build_event,
    build_lwt,
    build_state,
    build_status,
    new_event_id,
)
from helpers import (
    BASE_EPOCH,
    config_payload,
    make_cmd,
    make_engine,
    make_sensors,
    send,
)

STATE_FIELDS = {
    "schema", "source", "device_id", "hardware_rev", "fw", "boot_id",
    "seq", "ts_utc", "uptime_ms", "clock_synced", "day", "mode",
    "livestock_mode", "config_version", "config_hash", "wifi", "sensors",
    "actuators", "alarms",
}
EVENT_FIELDS = {
    "schema", "event_id", "source", "device_id", "boot_id", "seq",
    "ts_utc", "type", "severity", "code", "target", "cmd_id",
    "reason_code", "data",
}
ACK_FIELDS = {
    "schema", "device_id", "cmd_id", "status", "reason_code", "ts_utc",
}
CONFIG_ACK_FIELDS = {
    "schema", "device_id", "attempted_version", "status", "reason_code",
    "applied_version", "applied_hash", "ts_utc",
}
STATUS_FIELDS = {
    "schema", "device_id", "online", "source", "fw", "ts_utc",
}


def test_state_snapshot_has_exact_contract_fields_and_enums():
    engine = make_engine(mode="AUTO", sensors=make_sensors())
    snap = engine.tick(0)
    assert set(snap.keys()) == STATE_FIELDS
    assert snap["schema"] == 1
    assert snap["source"] == "device"
    assert snap["device_id"] == "fl-esp32-001"
    assert snap["hardware_rev"] == "B"
    assert snap["fw"] == c.FW_VERSION == "h0-0.1.0"
    assert re.fullmatch(r"[0-9a-f]{8}", snap["boot_id"])
    assert snap["seq"] == 1
    assert snap["ts_utc"] == "2026-12-17T08:30:00Z"
    assert snap["uptime_ms"] == 0
    assert snap["clock_synced"] is True
    assert snap["day"] == "2026-12-17"
    assert snap["mode"] == "AUTO"
    assert snap["livestock_mode"] == "model"
    assert snap["config_version"] == 0
    assert re.fullmatch(r"[0-9a-f]{8}", snap["config_hash"])
    assert set(snap["wifi"].keys()) == {"rssi_dbm"}

    sensors = snap["sensors"]
    assert set(sensors.keys()) == {
        "soil", "air", "tank_water", "rain_tank", "sump", "estop", "ir",
    }
    assert [z["zone"] for z in sensors["soil"]] == [1, 2, 3, 4]
    for z in sensors["soil"]:
        assert set(z.keys()) == {"zone", "raw", "pct", "valid"}
        assert isinstance(z["raw"], int) and 0 <= z["raw"] <= 4095
        assert 0 <= z["pct"] <= 100
    assert set(sensors["air"].keys()) == {"temp_c", "rh_pct", "valid"}
    assert set(sensors["tank_water"].keys()) == {"temp_c", "valid"}
    assert set(sensors["rain_tank"].keys()) == {"low", "valid"}
    assert set(sensors["sump"].keys()) == {"low", "valid"}
    assert set(sensors["estop"].keys()) == {"engaged", "valid"}
    assert [z["zone"] for z in sensors["ir"]] == [1, 2, 3, 4]
    for item in sensors["ir"]:
        assert set(item.keys()) == {"zone", "detected", "valid"}

    actuators = snap["actuators"]
    assert set(actuators.keys()) == {
        "irrigation", "mist", "return_pump", "aerator",
    }
    assert [z["zone"] for z in actuators["irrigation"]] == [1, 2, 3, 4]
    for zone in actuators["irrigation"]:
        assert set(zone.keys()) == {
            "zone", "on", "source", "remaining_s", "today_runtime_s",
            "blocked_by",
        }
        assert zone["source"] in ("off", "auto", "manual")
        assert zone["remaining_s"] >= 0
        assert zone["today_runtime_s"] >= 0
    assert set(actuators["mist"].keys()) == {
        "on", "source", "remaining_s", "today_runtime_s", "blocked_by",
    }
    assert actuators["mist"]["source"] in ("off", "auto", "manual")
    assert set(actuators["return_pump"].keys()) == {
        "on", "source", "remaining_s", "blocked_by",
    }
    assert actuators["return_pump"]["source"] in ("auto", "maintenance", "off")
    assert set(actuators["aerator"].keys()) == {
        "on", "paused", "remaining_s",
    }
    assert set(snap["alarms"]) <= set(c.ALARM_CODES)
    assert invariant_violations(snap) == []


def test_state_clock_unsynced_and_boot_id_format():
    engine = make_engine(mode="MANUAL", clock_synced=False)
    snap = engine.tick(1234)
    assert snap["clock_synced"] is False
    assert snap["ts_utc"] is None
    assert snap["day"] is None
    assert snap["uptime_ms"] == 1234
    # 8-hex boot id is passed through unchanged.
    assert re.fullmatch(r"[0-9a-f]{8}", snap["boot_id"])
    assert snap["boot_id"] == "a3f91c2e"


def test_event_ack_config_ack_and_status_builders_exact_fields():
    event_id = new_event_id()
    assert re.fullmatch(
        r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}",
        event_id,
    )
    assert new_event_id() != event_id

    event = build_event(
        event_id, "fl-esp32-001", "a3f91c2e", 5, "2026-12-17T08:30:00Z",
        "alarm.raised", severity="critical", code="LOW_RAIN_WATER",
        data={"rain_tank_low": True},
    )
    assert set(event.keys()) == EVENT_FIELDS
    assert event["schema"] == 1
    assert event["source"] == "device"
    assert event["seq"] == 5
    assert event["severity"] == "critical"
    assert event["data"] == {"rain_tank_low": True}
    # Default data is an empty object, never null.
    bare = build_event(
        event_id, "fl-esp32-001", "a3f91c2e", 6, None, "boot"
    )
    assert bare["data"] == {}
    assert bare["target"] is None and bare["cmd_id"] is None
    assert bare["reason_code"] is None and bare["severity"] is None
    assert bare["ts_utc"] is None

    ack = build_ack(
        "fl-esp32-001", "cmd-1", "rejected", "LOW_RAIN_WATER",
        "2026-12-17T08:30:00Z",
    )
    assert set(ack.keys()) == ACK_FIELDS
    assert ack["status"] in ("accepted", "completed", "rejected", "failed")

    cfg_ack = build_config_ack(
        "fl-esp32-001", 4, "applied", None, 4, "5f2c9a01",
        "2026-12-17T08:40:00Z",
    )
    assert set(cfg_ack.keys()) == CONFIG_ACK_FIELDS
    assert cfg_ack["status"] in ("applied", "rejected")

    status = build_status(
        "fl-esp32-001", True, "device", "h0-0.1.0",
        "2026-12-17T08:30:00Z",
    )
    assert set(status.keys()) == STATUS_FIELDS
    assert status["online"] is True
    assert build_lwt("fl-esp32-001") == {
        "schema": 1,
        "device_id": "fl-esp32-001",
        "online": False,
        "reason": "lwt",
    }

    state = build_state(
        "fl-esp32-001", "a3f91c2e", 1, None, 0, False, None, "MANUAL",
        "model", 0, "8a8224ba", None, {}, {}, [],
    )
    assert set(state.keys()) == STATE_FIELDS
    assert state["wifi"] == {"rssi_dbm": None}
    assert state["alarms"] == []


def test_seq_counter_is_shared_monotonic_and_wraps_at_2_31_minus_1():
    engine = make_engine(mode="MANUAL")
    first = engine.snapshot(0)
    event = engine.emit_event("boot", data={"reset_cause": "PWRON_RESET"})
    second = engine.snapshot(100)
    assert first["seq"] == 1
    assert event["seq"] == 2
    assert second["seq"] == 3
    # Every event and state sharing the engine increments by exactly one.
    another = engine.emit_event("mode.changed", data={
        "from": "MANUAL", "to": "MANUAL", "source": "app",
    })
    assert another["seq"] == 4
    assert engine.snapshot(200)["seq"] == 5

    engine.seq = 2147483646
    assert engine.next_seq() == 2147483647
    assert engine.next_seq() == 1
    assert engine.next_seq() == 2


def test_command_ack_and_config_ack_payloads_match_engine_contract():
    engine = make_engine(mode="MANUAL")
    acks = send(
        engine, "set_mode", now_ms=0, params={"mode": "AUTO"},
        cmd_id="contract-mode",
    )
    assert [set(a.keys()) for a in acks] == [ACK_FIELDS, ACK_FIELDS]
    assert [a["schema"] for a in acks] == [1, 1]
    assert [a["device_id"] for a in acks] == ["fl-esp32-001", "fl-esp32-001"]
    assert [a["cmd_id"] for a in acks] == ["contract-mode", "contract-mode"]
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    assert [a["reason_code"] for a in acks] == [None, None]
    assert all(a["ts_utc"] == "2026-12-17T08:30:00Z" for a in acks)

    payload = config_payload(version=1)
    ack = engine.apply_config(payload)
    assert set(ack.keys()) == CONFIG_ACK_FIELDS
    assert ack["schema"] == 1
    assert ack["device_id"] == "fl-esp32-001"
    assert ack["attempted_version"] == 1
    assert ack["status"] == "applied"
    assert ack["reason_code"] is None
    assert ack["applied_version"] == 1
    assert ack["applied_hash"] == payload["config_hash"]
    assert ack["ts_utc"] == "2026-12-17T08:30:00Z"


def test_event_catalog_types_data_and_sources():
    engine = make_engine(mode="MANUAL")
    engine.record_boot("WDT_RESET", "MANUAL")
    events = engine.drain_events()
    assert [e["type"] for e in events] == ["boot"]
    assert events[0]["data"] == {"reset_cause": "WDT_RESET"}
    assert set(events[0].keys()) == EVENT_FIELDS
    assert events[0]["event_id"] != ""

    # mode.changed source is restricted to app/boot/maintenance_timeout.
    acks = send(
        engine, "enter_maintenance", now_ms=0, cmd_id="contract-enter",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    changed = [
        e for e in engine.event_queue if e["type"] == "mode.changed"
    ]
    assert changed[-1]["data"] == {
        "from": "MANUAL", "to": "MAINTENANCE", "source": "app",
    }
    assert changed[-1]["data"]["source"] in (
        "app", "boot", "maintenance_timeout",
    )
    assert engine.mode == "MAINTENANCE"

    # actuator.started/stopped/completed fields.
    engine2 = make_engine(mode="MANUAL")
    send(
        engine2, "run_actuator", now_ms=0, target="irrigation.zone.1",
        params={"duration_s": 10}, cmd_id="contract-run",
    )
    engine2.tick(0)
    engine2.tick(10000)
    by_type = {}
    for event in engine2.event_queue:
        by_type.setdefault(event["type"], []).append(event)
    started = by_type["actuator.started"][0]
    assert started["target"] == "irrigation.zone.1"
    assert started["data"]["source"] == "manual"
    assert started["data"]["reason"] == "command"
    stopped = by_type["actuator.stopped"][0]
    assert stopped["target"] == "irrigation.zone.1"
    assert stopped["data"]["source"] == "manual"
    assert stopped["data"]["reason"] == "DURATION_ELAPSED"
    assert stopped["data"]["runtime_s"] == 10
    completed = by_type["actuator.completed"][0]
    assert completed["target"] == "irrigation.zone.1"
    assert completed["cmd_id"] == "contract-run"
    assert completed["data"] == {"runtime_s": 10}


def test_ir_detected_is_rate_limited_10s_and_never_actuates():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(50, 50, 50, 50))
    )
    before = engine.tick(0)
    base_irrigation = [z["on"] for z in before["actuators"]["irrigation"]]

    engine.update_ir([
        {"zone": 1, "detected": True, "valid": True},
        {"zone": 2, "detected": False, "valid": True},
        {"zone": 3, "detected": False, "valid": True},
        {"zone": 4, "detected": False, "valid": True},
    ])
    snap = engine.tick(0)
    events = [
        e for e in engine.event_queue if e["type"] == "ir.detected"
    ]
    assert len(events) == 1
    assert events[0]["data"] == {"zone": 1, "rate_limited": False}
    assert "ir.detected" in engine.event_queue[0]["type"]
    # IR is informational only and never changes actuation.
    assert [z["on"] for z in snap["actuators"]["irrigation"]] == base_irrigation
    assert snap["actuators"]["mist"]["on"] is False
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["sensors"]["ir"][0] == {
        "zone": 1, "detected": True, "valid": True,
    }

    # Held high: edge-triggered, so no new event.
    engine.tick(1000)
    assert len([
        e for e in engine.event_queue if e["type"] == "ir.detected"
    ]) == 1

    # New rising edge inside 10 s is rate-limited away.
    engine.update_ir([
        {"zone": 1, "detected": False, "valid": True},
        {"zone": 2, "detected": False, "valid": True},
        {"zone": 3, "detected": False, "valid": True},
        {"zone": 4, "detected": False, "valid": True},
    ])
    engine.tick(2000)
    engine.update_ir([
        {"zone": 1, "detected": True, "valid": True},
        {"zone": 2, "detected": False, "valid": True},
        {"zone": 3, "detected": False, "valid": True},
        {"zone": 4, "detected": False, "valid": True},
    ])
    engine.tick(3000)
    assert len([
        e for e in engine.event_queue if e["type"] == "ir.detected"
    ]) == 1

    # After 10 s from the first event, another rising edge reports again.
    engine.update_ir([
        {"zone": 1, "detected": False, "valid": True},
        {"zone": 2, "detected": False, "valid": True},
        {"zone": 3, "detected": False, "valid": True},
        {"zone": 4, "detected": False, "valid": True},
    ])
    engine.tick(4000)
    engine.update_ir([
        {"zone": 1, "detected": True, "valid": True},
        {"zone": 2, "detected": False, "valid": True},
        {"zone": 3, "detected": False, "valid": True},
        {"zone": 4, "detected": False, "valid": True},
    ])
    engine.tick(10000)
    events = [
        e for e in engine.event_queue if e["type"] == "ir.detected"
    ]
    assert len(events) == 2
    assert events[-1]["data"] == {"zone": 1, "rate_limited": False}


def test_state_invariants_hold_across_all_actuator_block_states():
    scenarios = [
        make_sensors(),
        make_sensors(soil_pct=(30, 50, 50, 50)),
        make_sensors(air_rh=50),
        make_sensors(rain_low=True, sump_low=True),
        make_sensors(estop=True),
        make_sensors(soil_valid=(False, False, False, False)),
        make_sensors(air_valid=False),
    ]
    for sensors in scenarios:
        engine = make_engine(mode="AUTO", sensors=sensors)
        snap = engine.tick(0)
        assert invariant_violations(snap) == []
        # Never on with source off, never on with blocked_by set.
        for zone in snap["actuators"]["irrigation"]:
            assert not (zone["on"] and zone["source"] == "off")
            assert not (zone["on"] and zone["blocked_by"] is not None)
        for name in ("mist", "return_pump"):
            item = snap["actuators"][name]
            assert not (item["on"] and item["source"] == "off")
            assert not (item["on"] and item["blocked_by"] is not None)
        aerator = snap["actuators"]["aerator"]
        if aerator["on"] is False:
            assert aerator["paused"] is True
            assert snap["mode"] == "MAINTENANCE"
            assert snap["livestock_mode"] == "model"
            assert aerator["remaining_s"] > 0
        assert engine.expander_ok is True
