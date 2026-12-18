"""Shared test helpers (pure CPython, fake sensors only)."""

from farmloop.domain.config import config_hash, default_config
from farmloop.domain.constants import (
    AERATOR_TARGET,
    IRRIGATION_TARGETS,
    MIST_TARGET,
    RETURN_PUMP_TARGET,
)
from farmloop.domain.engine import FarmEngine
from farmloop.domain.timeutil import format_iso_utc, parse_iso_utc

BASE_EPOCH = parse_iso_utc("2026-12-17T08:30:00Z")


def make_sensors(
    soil_pct=(50, 50, 50, 50),
    soil_valid=(True, True, True, True),
    soil_raw=None,
    air_rh=60.0,
    air_temp=28.0,
    air_valid=True,
    tank_temp=25.0,
    tank_valid=True,
    rain_low=False,
    rain_valid=True,
    sump_low=False,
    sump_valid=True,
    estop=False,
    estop_valid=True,
    ir_detected=(False, False, False, False),
    ir_valid=(True, True, True, True),
):
    soil = []
    for index in range(4):
        valid = bool(soil_valid[index])
        pct = soil_pct[index] if valid else 0
        if soil_raw is not None:
            raw = soil_raw[index]
        else:
            raw = int(round(3000 - (3000 - 1400) * (pct / 100.0))) if valid else 0
        soil.append({
            "zone": index + 1,
            "raw": int(raw),
            "pct": pct if valid else 0,
            "valid": valid,
        })
    return {
        "soil": soil,
        "air": {
            "temp_c": air_temp if air_valid else None,
            "rh_pct": air_rh if air_valid else None,
            "valid": bool(air_valid),
        },
        "tank_water": {
            "temp_c": tank_temp if tank_valid else None,
            "valid": bool(tank_valid),
        },
        "rain_tank": {"low": bool(rain_low), "valid": bool(rain_valid)},
        "sump": {"low": bool(sump_low), "valid": bool(sump_valid)},
        "estop": {"engaged": bool(estop), "valid": bool(estop_valid)},
        "ir": [
            {
                "zone": index + 1,
                "detected": bool(ir_detected[index]),
                "valid": bool(ir_valid[index]),
            }
            for index in range(4)
        ],
    }


def make_engine(
    mode="MANUAL",
    clock_synced=True,
    epoch=BASE_EPOCH,
    sensors=None,
    config=None,
    config_version=0,
    stored_counters=None,
    device_id="fl-esp32-001",
    boot_id="a3f91c2e",
):
    engine = FarmEngine(
        device_id=device_id,
        boot_id=boot_id,
        stored_mode=mode,
        config=config,
        config_version=config_version,
        stored_counters=stored_counters,
    )
    engine.set_expander(True, 0)
    engine.set_clock(clock_synced, epoch if clock_synced else None)
    if sensors is None:
        sensors = make_sensors()
    engine.set_sensors(sensors, 0)
    return engine


def make_cmd(
    engine,
    command_type,
    target=None,
    params=None,
    cmd_id="cmd-0001",
    issued=BASE_EPOCH,
    expires=BASE_EPOCH + 30,
    device_id=None,
    schema=1,
    include_optional=True,
):
    cmd = {
        "schema": schema,
        "cmd_id": cmd_id,
        "device_id": device_id if device_id is not None else engine.device_id,
        "type": command_type,
        "target": target,
        "params": {} if params is None else params,
    }
    if include_optional:
        cmd["site_id"] = "7a3e0e0c-4a2c-4a8e-9db6-2f5a1e8c9d01"
        cmd["issued_at"] = format_iso_utc(issued)
        cmd["expires_at"] = format_iso_utc(expires)
        cmd["actor_id"] = "5b1c7a0e-9e3b-4f3c-9a6e-2f4b8d7c1a22"
    else:
        cmd["expires_at"] = format_iso_utc(expires)
    return cmd


def send(engine, command_type, now_ms=0, now_utc=BASE_EPOCH, target=None,
         params=None, cmd_id="cmd-0001", expires=BASE_EPOCH + 30, **kwargs):
    cmd = make_cmd(
        engine, command_type, target=target, params=params, cmd_id=cmd_id,
        issued=now_utc if now_utc is not None else BASE_EPOCH,
        expires=expires, **kwargs
    )
    return engine.handle_command(cmd, now_ms, now_utc)


def config_payload(base=None, version=None, **mutator):
    """Return a deep-copied valid config with a freshly computed hash.

    ``mutator`` is a callable taking the config dict, or simple keyword
    helpers are not used; tests pass a callable for clarity.
    """
    config = default_config() if base is None else _deepcopy(base)
    if version is not None:
        config["config_version"] = version
    if mutator:
        for key, value in mutator.items():
            # Simple dotted path assignment helper: site__livestock_mode="live"
            path = key.split("__")
            target = config
            for part in path[:-1]:
                target = target[part]
            target[path[-1]] = value
    config["config_hash"] = config_hash(config)
    return config


def _deepcopy(value):
    if isinstance(value, dict):
        return {k: _deepcopy(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_deepcopy(v) for v in value]
    return value


def snapshot_events(engine):
    return engine.drain_events()


def event_types(events):
    return [event["type"] for event in events]


def acks_by_status(acks):
    return [ack["status"] for ack in acks]


def meta():
    return {
        "irrigation": IRRIGATION_TARGETS,
        "mist": MIST_TARGET,
        "return_pump": RETURN_PUMP_TARGET,
        "aerator": AERATOR_TARGET,
    }
