"""Contract payload builders for state/status/events/ack/config_ack.

Field names, order and enum values mirror docs/05 sections 4-6.  Builders
return plain dicts; the transport serialises them with ``json``/``ujson``.
"""

try:
    import uos as os
except ImportError:
    import os

from .constants import HARDWARE_REV, SCHEMA_VERSION


def new_event_id():
    """Return a random UUID-v4 identifier (version/variant bits set)."""
    raw = bytearray(os.urandom(16))
    raw[6] = (raw[6] & 0x0F) | 0x40
    raw[8] = (raw[8] & 0x3F) | 0x80
    hex_chars = "0123456789abcdef"
    text = "".join(hex_chars[(byte >> 4) & 0x0F] + hex_chars[byte & 0x0F] for byte in raw)
    return "%s-%s-%s-%s-%s" % (
        text[0:8], text[8:12], text[12:16], text[16:20], text[20:32]
    )


def build_state(
    device_id,
    boot_id,
    seq,
    ts_utc,
    uptime_ms,
    clock_synced,
    day,
    mode,
    livestock_mode,
    config_version,
    config_hash,
    wifi_rssi_dbm,
    sensors,
    actuators,
    alarms,
    source="device",
    hardware_rev=HARDWARE_REV,
    fw="h0-0.1.0",
    schema=SCHEMA_VERSION,
):
    return {
        "schema": schema,
        "source": source,
        "device_id": device_id,
        "hardware_rev": hardware_rev,
        "fw": fw,
        "boot_id": boot_id,
        "seq": int(seq),
        "ts_utc": ts_utc,
        "uptime_ms": int(uptime_ms),
        "clock_synced": bool(clock_synced),
        "day": day,
        "mode": mode,
        "livestock_mode": livestock_mode,
        "config_version": int(config_version),
        "config_hash": config_hash,
        "wifi": {"rssi_dbm": wifi_rssi_dbm},
        "sensors": sensors,
        "actuators": actuators,
        "alarms": list(alarms),
    }


def build_status(device_id, online, source, fw, ts_utc, schema=SCHEMA_VERSION):
    return {
        "schema": schema,
        "device_id": device_id,
        "online": bool(online),
        "source": source,
        "fw": fw,
        "ts_utc": ts_utc,
    }


def build_lwt(device_id, schema=SCHEMA_VERSION):
    return {
        "schema": schema,
        "device_id": device_id,
        "online": False,
        "reason": "lwt",
    }


def build_event(
    event_id,
    device_id,
    boot_id,
    seq,
    ts_utc,
    event_type,
    severity=None,
    code=None,
    target=None,
    cmd_id=None,
    reason_code=None,
    data=None,
    source="device",
    schema=SCHEMA_VERSION,
):
    return {
        "schema": schema,
        "event_id": event_id,
        "source": source,
        "device_id": device_id,
        "boot_id": boot_id,
        "seq": int(seq),
        "ts_utc": ts_utc,
        "type": event_type,
        "severity": severity,
        "code": code,
        "target": target,
        "cmd_id": cmd_id,
        "reason_code": reason_code,
        "data": {} if data is None else data,
    }


def build_ack(device_id, cmd_id, status, reason_code, ts_utc, schema=SCHEMA_VERSION):
    return {
        "schema": schema,
        "device_id": device_id,
        "cmd_id": cmd_id,
        "status": status,
        "reason_code": reason_code,
        "ts_utc": ts_utc,
    }


def build_config_ack(
    device_id,
    attempted_version,
    status,
    reason_code,
    applied_version,
    applied_hash,
    ts_utc,
    schema=SCHEMA_VERSION,
):
    return {
        "schema": schema,
        "device_id": device_id,
        "attempted_version": attempted_version,
        "status": status,
        "reason_code": reason_code,
        "applied_version": applied_version,
        "applied_hash": applied_hash,
        "ts_utc": ts_utc,
    }
