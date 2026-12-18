"""Unit tests for the ESP32 serial <-> MQTT bridge (no hardware or MQTT needed)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from farmloop_esp32_bridge.bridge import (
    CommandProcessor,
    build_offline_status,
    build_online_status,
    device_topic,
    parse_state_line,
)

NOW = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)
DEVICE = "fl-esp32-001"


def make_state(*, clock_synced=True, zone1_on=False, mode="MANUAL", blocked_by=None):
    return {
        "schema": 1,
        "source": "device",
        "device_id": DEVICE,
        "hardware_rev": "B",
        "fw": "h0-0.1.0",
        "boot_id": "abc12345",
        "seq": 1,
        "ts_utc": "2026-12-18T10:00:00Z" if clock_synced else None,
        "uptime_ms": 1000,
        "clock_synced": clock_synced,
        "day": "2026-12-18" if clock_synced else None,
        "mode": mode,
        "livestock_mode": "model",
        "config_version": 1,
        "config_hash": "a1b2c3d4",
        "wifi": {"rssi_dbm": None},
        "sensors": {
            "soil": [
                {"zone": z, "raw": 2000, "pct": 40.0, "valid": True}
                for z in (1, 2, 3, 4)
            ],
            "air": {"temp_c": 28.0, "rh_pct": 50.0, "valid": True},
            "tank_water": {"temp_c": 25.0, "valid": True},
            "rain_tank": {"low": False, "valid": True},
            "sump": {"low": False, "valid": True},
            "estop": {"engaged": False, "valid": True},
            "ir": [
                {"zone": z, "detected": False, "valid": True}
                for z in (1, 2, 3, 4)
            ],
        },
        "actuators": {
            "irrigation": [
                {
                    "zone": z,
                    "on": zone1_on if z == 1 else False,
                    "source": "manual" if (z == 1 and zone1_on) else "off",
                    "remaining_s": 5 if (z == 1 and zone1_on) else 0,
                    "today_runtime_s": 0,
                    "blocked_by": blocked_by,
                }
                for z in (1, 2, 3, 4)
            ],
            "mist": {
                "on": False,
                "source": "off",
                "remaining_s": 0,
                "today_runtime_s": 0,
                "blocked_by": blocked_by,
            },
            "return_pump": {
                "on": blocked_by is None,
                "source": "auto" if blocked_by is None else "off",
                "remaining_s": 0,
                "blocked_by": blocked_by,
            },
            "aerator": {"on": True, "paused": False, "remaining_s": 0},
        },
        "alarms": [blocked_by] if blocked_by else [],
    }


def make_cmd(cmd_id="cmd-0001", ctype="run_actuator", target="irrigation.zone.1",
             params=None, expires_in=30, **overrides):
    cmd = {
        "schema": 1,
        "cmd_id": cmd_id,
        "site_id": "07361862-2d36-505b-b596-282f17a24f27",
        "device_id": DEVICE,
        "type": ctype,
        "target": target,
        "params": params if params is not None else {"duration_s": 10},
        "issued_at": "2026-12-18T10:00:00Z",
        "expires_at": (NOW + timedelta(seconds=expires_in)).isoformat().replace("+00:00", "Z"),
        "actor_id": "user-1",
    }
    cmd.update(overrides)
    return cmd


@pytest.fixture
def harness():
    serial_calls = []
    serial_response = {"value": "OK started z1 for 10s"}

    def send_serial(line):
        serial_calls.append(line)
        return serial_response["value"]

    acks = []

    def publish_ack(ack):
        acks.append(ack)

    proc = CommandProcessor(DEVICE, send_serial, publish_ack, clock=lambda: NOW)
    return proc, serial_calls, acks, serial_response


# -- pure helpers -----------------------------------------------------------

def test_parse_state_line_accepts_firmware_json_and_ignores_telemetry():
    state = make_state()
    line = "\ufeff" + json.dumps(state) + "\r"
    parsed = parse_state_line(line)
    assert parsed is not None and parsed["device_id"] == DEVICE
    assert parse_state_line("[ 5.5s] AGRI_SYNC mode=MANUAL") is None
    assert parse_state_line("{not json") is None
    assert parse_state_line(json.dumps({"foo": "bar"})) is None


def test_status_payloads_and_topics():
    online = build_online_status(DEVICE, fw="h0-0.1.0", moment=NOW)
    assert online == {
        "schema": 1,
        "device_id": DEVICE,
        "online": True,
        "source": "device",
        "fw": "h0-0.1.0",
        "ts_utc": "2026-12-18T10:00:00Z",
    }
    assert build_offline_status(DEVICE, reason="lwt") == {
        "schema": 1,
        "device_id": DEVICE,
        "online": False,
        "reason": "lwt",
    }
    assert (
        device_topic("s", "d", "state")
        == "farmloop/v1/sites/s/devices/d/state"
    )


# -- command validation / translation --------------------------------------

def test_clock_unsynced_rejects_all_commands_without_serial(harness):
    proc, serial_calls, acks, _ = harness
    proc.on_state(make_state(clock_synced=False, blocked_by="IO_EXPANDER_FAULT"))
    proc.handle_command(make_cmd())
    assert serial_calls == []
    assert len(acks) == 1
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "CLOCK_UNSYNCED"


def test_unknown_device_or_schema_rejected(harness):
    proc, serial_calls, acks, _ = harness
    proc.on_state(make_state())
    proc.handle_command(make_cmd(cmd_id="c1", device_id="other-device"))
    proc.handle_command(make_cmd(cmd_id="c2", schema=2))
    assert serial_calls == []
    assert [a["reason_code"] for a in acks] == ["INVALID_COMMAND", "INVALID_COMMAND"]


def test_expired_command_rejected(harness):
    proc, serial_calls, acks, _ = harness
    proc.on_state(make_state())
    proc.handle_command(make_cmd(expires_in=-5))
    assert serial_calls == []
    assert acks[-1]["reason_code"] == "COMMAND_EXPIRED"


def test_run_actuator_accepted_then_completed_on_authoritative_state(harness):
    proc, serial_calls, acks, _ = harness
    proc.on_state(make_state())
    proc.handle_command(make_cmd(cmd_id="run-1", params={"duration_s": 10}))
    assert serial_calls == ["run z1 10"]
    assert [a["status"] for a in acks] == ["accepted"]
    # Not running yet in state: no completion.
    proc.on_state(make_state(zone1_on=False))
    assert [a["status"] for a in acks] == ["accepted"]
    # Authoritative state on, then off -> completed.
    proc.on_state(make_state(zone1_on=True))
    assert [a["status"] for a in acks] == ["accepted"]
    proc.on_state(make_state(zone1_on=False))
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    assert acks[-1]["cmd_id"] == "run-1"
    assert acks[-1]["reason_code"] is None


def test_duplicate_cmd_id_replays_acks_without_reexecuting(harness):
    proc, serial_calls, acks, _ = harness
    proc.on_state(make_state())
    proc.handle_command(make_cmd(cmd_id="run-1"))
    proc.handle_command(make_cmd(cmd_id="run-1"))
    assert serial_calls == ["run z1 10"]
    assert [a["status"] for a in acks] == ["accepted", "accepted"]


def test_run_actuator_device_rejection_passthrough(harness):
    proc, serial_calls, acks, serial_response = harness
    serial_response["value"] = "REJECTED IO_EXPANDER_FAULT"
    proc.on_state(make_state(blocked_by="IO_EXPANDER_FAULT"))
    proc.handle_command(make_cmd(cmd_id="run-x"))
    assert serial_calls == ["run z1 10"]
    assert acks[-1]["status"] == "rejected"
    assert acks[-1]["reason_code"] == "IO_EXPANDER_FAULT"


def test_run_actuator_target_and_duration_validation(harness):
    proc, serial_calls, acks, _ = harness
    proc.on_state(make_state())
    proc.handle_command(make_cmd(cmd_id="a", params={"duration_s": 61}))
    proc.handle_command(make_cmd(cmd_id="b", params={"duration_s": 4}))
    proc.handle_command(make_cmd(cmd_id="c", target="irrigation.zone.9"))
    proc.handle_command(make_cmd(cmd_id="d", target="mist", params={"duration_s": 31}))
    proc.handle_command(make_cmd(cmd_id="e", target="mist", params={"duration_s": 10}))
    assert [a["reason_code"] for a in acks] == [
        "DURATION_EXCEEDS_LIMIT",
        "INVALID_DURATION",
        "UNKNOWN_TARGET",
        "DURATION_EXCEEDS_LIMIT",
        None,
    ]
    assert serial_calls == ["run mist 10"]


def test_stop_and_mode_commands_emit_accepted_and_completed(harness):
    proc, serial_calls, acks, serial_response = harness
    proc.on_state(make_state())
    serial_response["value"] = "OK stopped all irrigation + mist"
    proc.handle_command(make_cmd(cmd_id="s1", ctype="stop_irrigation", target=None, params={}))
    serial_response["value"] = "OK stopped z2"
    proc.handle_command(make_cmd(cmd_id="s2", ctype="stop_actuator", target="irrigation.zone.2", params={}))
    serial_response["value"] = "OK mode=MANUAL"
    proc.handle_command(make_cmd(cmd_id="m1", ctype="set_mode", target=None, params={"mode": "MANUAL"}))
    assert serial_calls == ["stop all", "stop z2", "mode manual"]
    assert [a["status"] for a in acks] == [
        "accepted", "completed",
        "accepted", "completed",
        "accepted", "completed",
    ]


def test_already_running_and_maintenance_mode_checks(harness):
    proc, serial_calls, acks, _ = harness
    proc.on_state(make_state(zone1_on=True))
    proc.handle_command(make_cmd(cmd_id="r1"))
    assert acks[-1]["reason_code"] == "ALREADY_RUNNING"
    proc.on_state(make_state(mode="MAINTENANCE"))
    proc.handle_command(make_cmd(cmd_id="r2"))
    assert acks[-1]["reason_code"] == "MODE_NOT_ALLOWED"
    assert serial_calls == []


def test_unknown_command_and_pause_bounds(harness):
    proc, serial_calls, acks, serial_response = harness
    proc.on_state(make_state(mode="MAINTENANCE"))
    proc.handle_command(make_cmd(cmd_id="u1", ctype="fly_to_moon", target=None, params={}))
    proc.handle_command(make_cmd(cmd_id="p1", ctype="pause_aerator", target="aerator", params={"duration_s": 30}))
    serial_response["value"] = "OK paused aerator for 60s"
    proc.handle_command(make_cmd(cmd_id="p2", ctype="pause_aerator", target="aerator", params={"duration_s": 60}))
    assert [a["reason_code"] for a in acks] == [
        "UNKNOWN_COMMAND",
        "INVALID_DURATION",
        None,
        None,
    ]
    assert serial_calls == ["pause aerator 60"]
