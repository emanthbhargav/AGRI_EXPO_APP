"""State snapshot structure + doc 05 §4.2 invariant validation.

``assert_state_invariants`` is pure: it only looks at the snapshot. The engine calls it
for every state it emits, so an invalid snapshot can never reach the outbox.
"""
from __future__ import annotations

from typing import Any

SCHEMA_VERSION = 1

ALARM_SEVERITY: dict[str, str] = {
    "LOW_RAIN_WATER": "critical",
    "SUMP_LOW": "critical",
    "E_STOP_ENGAGED": "critical",
    "IO_EXPANDER_FAULT": "critical",
    "DHT_FAULT": "warning",
    "SOIL_SENSOR_FAULT": "warning",
    "TANK_TEMP_HIGH": "warning",
    "TANK_TEMP_LOW": "warning",
    "TANK_TEMP_SENSOR_FAULT": "warning",
    "CLOCK_UNSYNCED": "warning",
}

# Lower number = higher priority (doc 05 §4.3).
BLOCK_PRIORITY = {
    "IO_EXPANDER_FAULT": 1,
    "E_STOP_ENGAGED": 2,
    "LOW_RAIN_WATER": 3,
    "SUMP_LOW": 3,
    "DHT_INVALID": 4,
    "SENSOR_INVALID": 4,
    "DAILY_LIMIT": 5,
    "COOLDOWN": 6,
}

TOP_LEVEL_KEYS = (
    "schema",
    "source",
    "device_id",
    "hardware_rev",
    "fw",
    "boot_id",
    "seq",
    "ts_utc",
    "uptime_ms",
    "clock_synced",
    "day",
    "mode",
    "livestock_mode",
    "config_version",
    "config_hash",
    "wifi",
    "sensors",
    "actuators",
    "alarms",
)

IRR_SOURCES = ("off", "auto", "manual")
RETURN_SOURCES = ("off", "auto", "maintenance")


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fail(msg: str) -> None:
    raise AssertionError(f"state contract violation: {msg}")


def validate_state_structure(state: Any) -> None:
    """Validate required fields, types and enums of a state snapshot."""
    if not isinstance(state, dict):
        _fail("state must be an object")
    for key in TOP_LEVEL_KEYS:
        if key not in state:
            _fail(f"missing top-level field {key!r}")
    if state["schema"] != SCHEMA_VERSION:
        _fail("schema must be 1")
    if state["source"] not in ("device", "simulator"):
        _fail("source must be device|simulator")
    if not isinstance(state["device_id"], str) or not state["device_id"]:
        _fail("device_id must be a non-empty string")
    if not isinstance(state["hardware_rev"], str):
        _fail("hardware_rev must be a string")
    if not isinstance(state["fw"], str):
        _fail("fw must be a string")
    boot_id = state["boot_id"]
    if not isinstance(boot_id, str) or len(boot_id) != 8:
        _fail("boot_id must be 8 hex characters")
    int(boot_id, 16)  # raises ValueError if not hex
    if not _is_int(state["seq"]) or state["seq"] < 1:
        _fail("seq must be a positive int")
    if state["ts_utc"] is not None and not isinstance(state["ts_utc"], str):
        _fail("ts_utc must be ISO string or null")
    if (state["ts_utc"] is None) == bool(state["clock_synced"]):
        # ts_utc null <=> clock_synced false for this simulator/contract.
        _fail("ts_utc must be null when clock_synced is false and set when true")
    if not _is_int(state["uptime_ms"]) or state["uptime_ms"] < 0:
        _fail("uptime_ms must be a non-negative int")
    if not isinstance(state["clock_synced"], bool):
        _fail("clock_synced must be bool")
    if state["day"] is not None and not isinstance(state["day"], str):
        _fail("day must be YYYY-MM-DD or null")
    if state["mode"] not in ("AUTO", "MANUAL", "MAINTENANCE"):
        _fail("bad mode")
    if state["livestock_mode"] not in ("model", "live"):
        _fail("bad livestock_mode")
    if not _is_int(state["config_version"]) or state["config_version"] < 0:
        _fail("config_version must be int >= 0")
    ch = state["config_hash"]
    if not isinstance(ch, str) or len(ch) != 8:
        _fail("config_hash must be 8 hex chars")
    int(ch, 16)
    if not isinstance(state["wifi"], dict) or "rssi_dbm" not in state["wifi"]:
        _fail("wifi.rssi_dbm missing")
    if state["wifi"]["rssi_dbm"] is not None and not _is_int(state["wifi"]["rssi_dbm"]):
        _fail("wifi.rssi_dbm must be int or null")

    sensors = state["sensors"]
    if not isinstance(sensors, dict):
        _fail("sensors must be object")
    for key in ("soil", "air", "tank_water", "rain_tank", "sump", "estop", "ir"):
        if key not in sensors:
            _fail(f"sensors.{key} missing")
    for name in ("soil", "ir"):
        arr = sensors[name]
        if not isinstance(arr, list) or len(arr) != 4:
            _fail(f"sensors.{name} must have 4 entries")
        for idx, item in enumerate(arr, start=1):
            if not isinstance(item, dict) or item.get("zone") != idx:
                _fail(f"sensors.{name}[{idx}] zone order")
            if not isinstance(item.get("valid"), bool):
                _fail(f"sensors.{name}[{idx}].valid must be bool")
    for item in sensors["soil"]:
        if not _is_int(item.get("raw")) or not (0 <= item["raw"] <= 4095):
            _fail("soil.raw out of range")
        if not _is_num(item.get("pct")) or not (0 <= item["pct"] <= 100):
            _fail("soil.pct out of range")
        if not item["valid"] and (item["pct"] != 0 or item["raw"] != 0):
            _fail("invalid soil must report raw=0 pct=0")
    for item in sensors["ir"]:
        if not isinstance(item.get("detected"), bool):
            _fail("ir.detected must be bool")

    air = sensors["air"]
    if not isinstance(air.get("valid"), bool):
        _fail("air.valid must be bool")
    for key in ("temp_c", "rh_pct"):
        if air.get(key) is not None and not _is_num(air[key]):
            _fail(f"air.{key} must be number or null")
    if not air["valid"] and (air.get("temp_c") is not None or air.get("rh_pct") is not None):
        _fail("invalid air must have null values")
    tank = sensors["tank_water"]
    if not isinstance(tank.get("valid"), bool):
        _fail("tank_water.valid must be bool")
    if tank.get("temp_c") is not None and not _is_num(tank["temp_c"]):
        _fail("tank_water.temp_c must be number or null")
    for name in ("rain_tank", "sump"):
        if not isinstance(sensors[name].get("low"), bool) or not isinstance(sensors[name].get("valid"), bool):
            _fail(f"sensors.{name} low/valid must be bool")
    estop = sensors["estop"]
    if not isinstance(estop.get("engaged"), bool) or not isinstance(estop.get("valid"), bool):
        _fail("sensors.estop engaged/valid must be bool")

    acts = state["actuators"]
    if not isinstance(acts, dict):
        _fail("actuators must be object")
    for key in ("irrigation", "mist", "return_pump", "aerator"):
        if key not in acts:
            _fail(f"actuators.{key} missing")
    irr = acts["irrigation"]
    if not isinstance(irr, list) or len(irr) != 4:
        _fail("actuators.irrigation must have 4 entries")
    for idx, item in enumerate(irr, start=1):
        if item.get("zone") != idx:
            _fail("irrigation order must be zones 1..4")
        if not isinstance(item.get("on"), bool):
            _fail("irrigation.on must be bool")
        if item.get("source") not in IRR_SOURCES:
            _fail("bad irrigation.source")
        for key in ("remaining_s", "today_runtime_s"):
            if not _is_int(item.get(key)) or item[key] < 0:
                _fail(f"irrigation.{key} must be int >= 0")
        if item.get("blocked_by") is not None and not isinstance(item["blocked_by"], str):
            _fail("irrigation.blocked_by must be null or string")
    mist = acts["mist"]
    if not isinstance(mist.get("on"), bool):
        _fail("mist.on must be bool")
    if mist.get("source") not in IRR_SOURCES:
        _fail("bad mist.source")
    for key in ("remaining_s", "today_runtime_s"):
        if not _is_int(mist.get(key)) or mist[key] < 0:
            _fail(f"mist.{key} must be int >= 0")
    if mist.get("blocked_by") is not None and not isinstance(mist["blocked_by"], str):
        _fail("mist.blocked_by must be null or string")
    ret = acts["return_pump"]
    if not isinstance(ret.get("on"), bool):
        _fail("return_pump.on must be bool")
    if ret.get("source") not in RETURN_SOURCES:
        _fail("bad return_pump.source")
    if not _is_int(ret.get("remaining_s")) or ret["remaining_s"] < 0:
        _fail("return_pump.remaining_s must be int >= 0")
    if ret.get("blocked_by") is not None and not isinstance(ret["blocked_by"], str):
        _fail("return_pump.blocked_by must be null or string")
    aer = acts["aerator"]
    if not isinstance(aer.get("on"), bool) or not isinstance(aer.get("paused"), bool):
        _fail("aerator on/paused must be bool")
    if not _is_int(aer.get("remaining_s")) or aer["remaining_s"] < 0:
        _fail("aerator.remaining_s must be int >= 0")

    alarms = state["alarms"]
    if not isinstance(alarms, list) or not all(isinstance(a, str) for a in alarms):
        _fail("alarms must be list of strings")
    if len(set(alarms)) != len(alarms):
        _fail("alarms must be deduplicated")
    for code in alarms:
        if code not in ALARM_SEVERITY:
            _fail(f"unknown alarm code {code!r}")


def assert_state_invariants(state: dict[str, Any]) -> None:
    """Validate structure plus every §4.2 invariant and §4.3 block priority."""
    validate_state_structure(state)
    mode = state["mode"]
    livestock = state["livestock_mode"]
    alarms = set(state["alarms"])
    sensors = state["sensors"]

    irr = state["actuators"]["irrigation"]
    mist = state["actuators"]["mist"]
    ret = state["actuators"]["return_pump"]
    aer = state["actuators"]["aerator"]

    # -- base actuator invariants -------------------------------------------------
    for item in irr:
        tag = f"irrigation zone {item['zone']}"
        if item["on"] and item["source"] == "off":
            _fail(f"{tag}: on=true with source=off")
        if not item["on"] and item["source"] != "off":
            _fail(f"{tag}: off must report source=off")
        if not item["on"] and item["remaining_s"] != 0:
            _fail(f"{tag}: off must report remaining_s=0")
        if item["on"] and item["remaining_s"] <= 0:
            _fail(f"{tag}: on requires remaining_s > 0")
        if item["blocked_by"] is not None and item["on"]:
            _fail(f"{tag}: blocked_by={item['blocked_by']} with on=true")
        if item["blocked_by"] is not None and item["blocked_by"] not in (
            "LOW_RAIN_WATER",
            "E_STOP_ENGAGED",
            "IO_EXPANDER_FAULT",
            "SENSOR_INVALID",
            "DAILY_LIMIT",
        ):
            _fail(f"{tag}: bad blocked_by {item['blocked_by']!r}")

    if mist["on"] and mist["source"] == "off":
        _fail("mist: on=true with source=off")
    if not mist["on"] and mist["source"] != "off":
        _fail("mist: off must report source=off")
    if not mist["on"] and mist["remaining_s"] != 0:
        _fail("mist: off must report remaining_s=0")
    if mist["on"] and mist["remaining_s"] <= 0:
        _fail("mist: on requires remaining_s > 0")
    if mist["blocked_by"] is not None and mist["on"]:
        _fail(f"mist: blocked_by={mist['blocked_by']} with on=true")

    if ret["on"] and ret["source"] == "off":
        _fail("return_pump: on=true with source=off")
    if not ret["on"] and ret["source"] != "off":
        _fail("return_pump: off must report source=off")
    if ret["blocked_by"] is not None and ret["on"]:
        _fail(f"return_pump: blocked_by={ret['blocked_by']} with on=true")
    if not ret["on"] and ret["blocked_by"] is None:
        if not (mode == "MAINTENANCE" and livestock == "model" and ret["remaining_s"] > 0):
            _fail("return_pump off without block requires a valid maintenance pause")
    if ret["on"] and ret["remaining_s"] != 0:
        _fail("return_pump on must report remaining_s=0")

    # -- aerator ------------------------------------------------------------------
    if aer["paused"]:
        if aer["on"]:
            _fail("aerator paused=true requires on=false")
        if not (mode == "MAINTENANCE" and livestock == "model" and aer["remaining_s"] > 0):
            _fail("aerator paused requires MAINTENANCE + livestock_mode=model + remaining_s>0")
    else:
        if not aer["on"]:
            _fail("aerator.on=false requires paused=true")
        if aer["remaining_s"] != 0:
            _fail("aerator not paused must report remaining_s=0")

    # -- high-priority blocks -----------------------------------------------------
    expander = "IO_EXPANDER_FAULT" in alarms
    estop_active = sensors["estop"]["engaged"] or not sensors["estop"]["valid"]
    rain_low = sensors["rain_tank"]["low"]
    sump_low = sensors["sump"]["low"]

    if expander:
        if sensors["sump"]["valid"]:
            _fail("IO_EXPANDER_FAULT requires sump.valid=false")
        if sensors["estop"]["valid"]:
            _fail("IO_EXPANDER_FAULT requires estop.valid=false")
        if aer["paused"] or not aer["on"]:
            _fail("IO_EXPANDER_FAULT requires aerator fail-safe ON")
        if not aer["on"]:
            _fail("IO_EXPANDER_FAULT requires aerator on")
        for item in irr:
            if item["on"] or item["blocked_by"] != "IO_EXPANDER_FAULT":
                _fail("IO_EXPANDER_FAULT must block all irrigation")
        if mist["on"] or mist["blocked_by"] != "IO_EXPANDER_FAULT":
            _fail("IO_EXPANDER_FAULT must block mist")
        if ret["on"] or ret["blocked_by"] != "IO_EXPANDER_FAULT":
            _fail("IO_EXPANDER_FAULT must block return pump")
    elif estop_active:
        for item in irr:
            if item["on"] or item["blocked_by"] != "E_STOP_ENGAGED":
                _fail("E-stop must block all irrigation with E_STOP_ENGAGED")
        if mist["on"] or mist["blocked_by"] != "E_STOP_ENGAGED":
            _fail("E-stop must block mist with E_STOP_ENGAGED")
        if ret["on"] or ret["blocked_by"] != "E_STOP_ENGAGED":
            _fail("E-stop must block return pump with E_STOP_ENGAGED")

    # -- per-actuator expected block (priority order) -----------------------------
    for idx, item in enumerate(irr):
        soil = sensors["soil"][idx]
        if expander:
            expected = "IO_EXPANDER_FAULT"
            allowed = {expected}
        elif estop_active:
            expected = "E_STOP_ENGAGED"
            allowed = {expected}
        elif rain_low:
            expected = "LOW_RAIN_WATER"
            allowed = {expected}
        elif not soil["valid"]:
            if item["on"]:
                # SENSOR_INVALID only blocks automatic watering; a manual run can be active.
                allowed = {None}
            else:
                expected = "SENSOR_INVALID"
                allowed = {expected}
        else:
            allowed = {None, "DAILY_LIMIT"}
        if item["blocked_by"] not in allowed:
            _fail(
                f"irrigation zone {item['zone']}: blocked_by={item['blocked_by']!r} "
                f"violates block priority (allowed {sorted(str(a) for a in allowed)})"
            )

    if expander:
        allowed_mist = {"IO_EXPANDER_FAULT"}
    elif estop_active:
        allowed_mist = {"E_STOP_ENGAGED"}
    elif not sensors["air"]["valid"]:
        allowed_mist = {"DHT_INVALID"}
    else:
        allowed_mist = {None, "DAILY_LIMIT"}
    if mist["blocked_by"] not in allowed_mist:
        _fail(f"mist: blocked_by={mist['blocked_by']!r} violates block priority")

    if expander:
        allowed_ret = {"IO_EXPANDER_FAULT"}
    elif estop_active:
        allowed_ret = {"E_STOP_ENGAGED"}
    elif sump_low:
        allowed_ret = {"SUMP_LOW"}
    else:
        allowed_ret = {None}
    if ret["blocked_by"] not in allowed_ret:
        _fail(f"return_pump: blocked_by={ret['blocked_by']!r} violates block priority")


def is_valid_state(state: dict[str, Any]) -> bool:
    try:
        assert_state_invariants(state)
    except AssertionError:
        return False
    return True
