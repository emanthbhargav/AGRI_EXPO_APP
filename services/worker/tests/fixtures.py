"""Test fixtures: golden schema-1 payloads and constants shared by unit tests."""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from typing import Any

from farmloop_worker.topics import build_device_topic

SITE_ID = "7a3e0e0c-4a2c-4a8e-9db6-2f5a1e8c9d01"
OTHER_SITE_ID = "11111111-2222-4333-8444-555555555555"
DEVICE_ID = "fl-esp32-001"
OTHER_DEVICE_ID = "fl-esp32-002"
USER_ID = "5b1c7a0e-9e3b-4f3c-9a6e-2f4b8d7c1a22"
CONFIG_HASH = "a1b2c3d4"
NEW_CONFIG_HASH = "5f2c9a01"
FIXED_NOW = datetime(2026, 12, 17, 8, 30, 12, tzinfo=timezone.utc)
ISSUED_AT = datetime(2026, 12, 17, 8, 31, 0, tzinfo=timezone.utc)
EXPIRES_AT = datetime(2026, 12, 17, 8, 31, 30, tzinfo=timezone.utc)


def make_uuid(n: int) -> str:
    """Deterministic UUID-shaped string for tests."""
    return f"00000000-0000-4000-8000-{n:012d}"


def topic(channel: str, *, site_id: str = SITE_ID, device_id: str = DEVICE_ID) -> str:
    return build_device_topic(site_id, device_id, channel)


def config_body() -> dict[str, Any]:
    zone = {
        "enabled": True,
        "on_below_pct": 35,
        "off_above_pct": 55,
        "max_run_s": 8,
        "cooldown_s": 300,
        "max_runtime_per_day_s": 360,
        "calibration": {"dry_raw": 3000, "wet_raw": 1400},
    }
    zones = [{"zone": zone_no, **copy.deepcopy(zone)} for zone_no in (1, 2, 3, 4)]
    return {
        "site": {"timezone": "Asia/Kolkata", "livestock_mode": "model"},
        "irrigation": {"manual_max_s": 60, "zones": zones},
        "mist": {
            "enabled": True,
            "on_below_rh": 55,
            "off_above_rh": 65,
            "max_run_s": 30,
            "cooldown_s": 60,
            "max_runtime_per_day_s": 1200,
            "manual_max_s": 30,
        },
        "aquaponics": {
            "return_pump_mode": "on",
            "aerator_pause_max_s": 600,
            "return_pump_pause_max_s": 600,
        },
        "tank_temp": {"min_c": 22, "max_c": 30, "offset_c": 0.0},
        "sampling": {
            "sensor_ms": 2000,
            "temp_ms": 5000,
            "state_publish_s": 5,
            "state_retain_s": 30,
        },
        "safety": {"command_ttl_s": 30, "float_debounce_ms": 3000, "estop_debounce_ms": 200},
        "driver": {"active_high": True},
    }


def golden_state() -> dict[str, Any]:
    """docs/05 §4.1 golden example (all values copied verbatim)."""
    return {
        "schema": 1,
        "source": "device",
        "device_id": DEVICE_ID,
        "hardware_rev": "B",
        "fw": "h0-0.1.0",
        "boot_id": "a3f91c2e",
        "seq": 1024,
        "ts_utc": "2026-12-17T08:30:12Z",
        "uptime_ms": 1234567,
        "clock_synced": True,
        "day": "2026-12-17",
        "mode": "AUTO",
        "livestock_mode": "model",
        "config_version": 3,
        "config_hash": CONFIG_HASH,
        "wifi": {"rssi_dbm": -66},
        "sensors": {
            "soil": [
                {"zone": 1, "raw": 1840, "pct": 42.5, "valid": True},
                {"zone": 2, "raw": 1700, "pct": 50.0, "valid": True},
                {"zone": 3, "raw": 2050, "pct": 29.4, "valid": True},
                {"zone": 4, "raw": 0, "pct": 0, "valid": False},
            ],
            "air": {"temp_c": 28.4, "rh_pct": 61.0, "valid": True},
            "tank_water": {"temp_c": 25.1, "valid": True},
            "rain_tank": {"low": False, "valid": True},
            "sump": {"low": False, "valid": True},
            "estop": {"engaged": False, "valid": True},
            "ir": [
                {"zone": 1, "detected": False, "valid": True},
                {"zone": 2, "detected": False, "valid": True},
                {"zone": 3, "detected": False, "valid": True},
                {"zone": 4, "detected": False, "valid": True},
            ],
        },
        "actuators": {
            "irrigation": [
                {
                    "zone": 1,
                    "on": False,
                    "source": "off",
                    "remaining_s": 0,
                    "today_runtime_s": 140,
                    "blocked_by": None,
                },
                {
                    "zone": 2,
                    "on": False,
                    "source": "off",
                    "remaining_s": 0,
                    "today_runtime_s": 165,
                    "blocked_by": None,
                },
                {
                    "zone": 3,
                    "on": False,
                    "source": "off",
                    "remaining_s": 0,
                    "today_runtime_s": 0,
                    "blocked_by": "SENSOR_INVALID",
                },
                {
                    "zone": 4,
                    "on": False,
                    "source": "off",
                    "remaining_s": 0,
                    "today_runtime_s": 0,
                    "blocked_by": "SENSOR_INVALID",
                },
            ],
            "mist": {
                "on": False,
                "source": "off",
                "remaining_s": 0,
                "today_runtime_s": 0,
                "blocked_by": None,
            },
            "return_pump": {
                "on": True,
                "source": "auto",
                "remaining_s": 0,
                "blocked_by": None,
            },
            "aerator": {"on": True, "paused": False, "remaining_s": 0},
        },
        "alarms": ["SOIL_SENSOR_FAULT"],
    }


def state_bytes(state: dict[str, Any]) -> bytes:
    return json.dumps(state, separators=(",", ":")).encode("utf-8")


def clean_state(**overrides: Any) -> dict[str, Any]:
    """Golden state with no alarms and all sensors valid (still has zone 4 invalid => fix it)."""
    state = golden_state()
    state["alarms"] = []
    state["sensors"]["soil"][3] = {"zone": 4, "raw": 1800, "pct": 48.0, "valid": True}
    state["actuators"]["irrigation"][2]["blocked_by"] = None
    state["actuators"]["irrigation"][3]["blocked_by"] = None
    state.update(overrides)
    return state


def low_water_state(**overrides: Any) -> dict[str, Any]:
    state = clean_state()
    state["sensors"]["rain_tank"]["low"] = True
    for entry in state["actuators"]["irrigation"]:
        entry.update({"on": False, "source": "off", "blocked_by": "LOW_RAIN_WATER", "remaining_s": 0})
    state["alarms"] = ["LOW_RAIN_WATER"]
    state.update(overrides)
    return state


def soil_fault_state(**overrides: Any) -> dict[str, Any]:
    state = clean_state()
    state["sensors"]["soil"][2] = {"zone": 3, "raw": 0, "pct": 0, "valid": False}
    state["sensors"]["soil"][3] = {"zone": 4, "raw": 0, "pct": 0, "valid": False}
    state["actuators"]["irrigation"][2]["blocked_by"] = "SENSOR_INVALID"
    state["actuators"]["irrigation"][3]["blocked_by"] = "SENSOR_INVALID"
    state["alarms"] = ["SOIL_SENSOR_FAULT"]
    state.update(overrides)
    return state


def multi_alarm_state(**overrides: Any) -> dict[str, Any]:
    state = low_water_state()
    state["sensors"]["soil"][2] = {"zone": 3, "raw": 0, "pct": 0, "valid": False}
    state["sensors"]["soil"][3] = {"zone": 4, "raw": 0, "pct": 0, "valid": False}
    state["sensors"]["tank_water"]["temp_c"] = 31.2
    state["alarms"] = ["LOW_RAIN_WATER", "SOIL_SENSOR_FAULT", "TANK_TEMP_HIGH"]
    state.update(overrides)
    return state


def status_online(**overrides: Any) -> dict[str, Any]:
    payload = {
        "schema": 1,
        "device_id": DEVICE_ID,
        "online": True,
        "source": "simulator",
        "fw": "h0-0.1.0",
        "ts_utc": "2026-12-17T08:30:00Z",
    }
    payload.update(overrides)
    return payload


def status_offline(reason: str = "lwt", **overrides: Any) -> dict[str, Any]:
    payload = {"schema": 1, "device_id": DEVICE_ID, "online": False, "reason": reason}
    payload.update(overrides)
    return payload


def event(event_type: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema": 1,
        "event_id": make_uuid(100),
        "source": "device",
        "device_id": DEVICE_ID,
        "boot_id": "a3f91c2e",
        "seq": 1025,
        "ts_utc": "2026-12-17T08:30:13Z",
        "type": event_type,
        "severity": None,
        "code": None,
        "target": None,
        "cmd_id": None,
        "reason_code": None,
        "data": {},
    }
    payload.update(overrides)
    return payload


def ack(cmd_id: str, status: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema": 1,
        "device_id": DEVICE_ID,
        "cmd_id": cmd_id,
        "status": status,
        "reason_code": None,
        "ts_utc": "2026-12-17T08:31:01Z",
    }
    payload.update(overrides)
    return payload


def config_ack(
    status: str,
    *,
    attempted_version: int = 4,
    applied_version: int = 4,
    applied_hash: str = NEW_CONFIG_HASH,
    reason_code: str | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema": 1,
        "device_id": DEVICE_ID,
        "attempted_version": attempted_version,
        "status": status,
        "reason_code": reason_code,
        "applied_version": applied_version,
        "applied_hash": applied_hash,
        "ts_utc": "2026-12-17T08:40:00Z",
    }
    payload.update(overrides)
    return payload
