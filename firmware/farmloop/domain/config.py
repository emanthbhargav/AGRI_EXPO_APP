"""Configuration schema validation and atomic apply (docs/05 section 6).

The same code runs on CPython (tests) and MicroPython.  It imports only the
standard-library JSON/hash primitives, with MicroPython fallbacks.
"""

try:  # MicroPython
    import ujson as json
except ImportError:  # CPython
    import json

try:  # MicroPython
    import uhashlib as hashlib
except ImportError:  # CPython
    import hashlib

from .constants import DEFAULT_TIMEZONE

CONFIG_INVALID = "CONFIG_INVALID"
CONFIG_OUT_OF_RANGE = "CONFIG_OUT_OF_RANGE"
CONFIG_VERSION_CONFLICT = "CONFIG_VERSION_CONFLICT"
STALE_CONFIG = "STALE_CONFIG"
STORAGE_ERROR = "STORAGE_ERROR"


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _deepcopy(value):
    if isinstance(value, dict):
        return {key: _deepcopy(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_deepcopy(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_deepcopy(item) for item in value)
    return value


def _escape_string(text):
    out = ['"']
    for char in text:
        code = ord(char)
        if char == '"':
            out.append('\\"')
        elif char == "\\":
            out.append("\\\\")
        elif char == "\n":
            out.append("\\n")
        elif char == "\r":
            out.append("\\r")
        elif char == "\t":
            out.append("\\t")
        elif code < 0x20:
            out.append("\\u%04x" % code)
        else:
            out.append(char)
    out.append('"')
    return "".join(out)


def canonical_json(value):
    """Deterministic JSON: sorted keys, no spaces, UTF-8, JSON scalars."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return _escape_string(value)
    if _is_int(value):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonical_json(item) for item in value) + "]"
    if isinstance(value, dict):
        parts = []
        for key in sorted(value.keys()):
            if not isinstance(key, str):
                raise ValueError("JSON object keys must be strings")
            parts.append(_escape_string(key) + ":" + canonical_json(value[key]))
        return "{" + ",".join(parts) + "}"
    raise ValueError("not JSON serialisable: %r" % (value,))


def config_hash(config):
    """First 8 lowercase hex chars of SHA-256 over canonical config JSON.

    ``config_hash`` itself is excluded.
    """
    body = {}
    for key, value in config.items():
        if key != "config_hash":
            body[key] = value
    digest = hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()
    return digest[:8]


DEFAULT_CONFIG = {
    "schema": 1,
    "config_version": 1,
    "config_hash": "",
    "site": {"timezone": "Asia/Kolkata", "livestock_mode": "model"},
    "irrigation": {
        "manual_max_s": 60,
        "zones": [
            {
                "zone": 1, "enabled": True, "on_below_pct": 35,
                "off_above_pct": 55, "max_run_s": 8, "cooldown_s": 300,
                "max_runtime_per_day_s": 360,
                "calibration": {"dry_raw": 3000, "wet_raw": 1400},
            },
            {
                "zone": 2, "enabled": True, "on_below_pct": 35,
                "off_above_pct": 55, "max_run_s": 8, "cooldown_s": 300,
                "max_runtime_per_day_s": 360,
                "calibration": {"dry_raw": 3000, "wet_raw": 1400},
            },
            {
                "zone": 3, "enabled": True, "on_below_pct": 35,
                "off_above_pct": 55, "max_run_s": 8, "cooldown_s": 300,
                "max_runtime_per_day_s": 360,
                "calibration": {"dry_raw": 3000, "wet_raw": 1400},
            },
            {
                "zone": 4, "enabled": True, "on_below_pct": 35,
                "off_above_pct": 55, "max_run_s": 8, "cooldown_s": 300,
                "max_runtime_per_day_s": 360,
                "calibration": {"dry_raw": 3000, "wet_raw": 1400},
            },
        ],
    },
    "mist": {
        "enabled": True, "on_below_rh": 55, "off_above_rh": 65,
        "max_run_s": 30, "cooldown_s": 60,
        "max_runtime_per_day_s": 1200, "manual_max_s": 30,
    },
    "aquaponics": {
        "return_pump_mode": "on",
        "aerator_pause_max_s": 600,
        "return_pump_pause_max_s": 600,
    },
    "tank_temp": {"min_c": 22, "max_c": 30, "offset_c": 0.0},
    "sampling": {
        "sensor_ms": 2000, "temp_ms": 5000,
        "state_publish_s": 5, "state_retain_s": 30,
    },
    "safety": {
        "command_ttl_s": 30, "float_debounce_ms": 3000,
        "estop_debounce_ms": 200,
    },
    "driver": {"active_high": True},
}


def default_config():
    config = _deepcopy(DEFAULT_CONFIG)
    config["config_hash"] = config_hash(config)
    return config


def _reject(reason):
    return False, reason


def validate_config(config):
    """Validate the full schema.  Returns ``(ok, reason_or_none)``.

    ``CONFIG_INVALID`` is used for missing fields and structural/type errors;
    ``CONFIG_OUT_OF_RANGE`` for numeric/contract bounds.
    """
    if not isinstance(config, dict):
        return _reject(CONFIG_INVALID)
    if not _is_int(config.get("schema")) or config.get("schema") != 1:
        return _reject(CONFIG_INVALID)
    if not _is_int(config.get("config_version")) or config.get("config_version") < 1:
        return _reject(CONFIG_INVALID)

    site = config.get("site")
    if not isinstance(site, dict):
        return _reject(CONFIG_INVALID)
    timezone = site.get("timezone")
    if not isinstance(timezone, str) or not timezone:
        return _reject(CONFIG_INVALID)
    if timezone != DEFAULT_TIMEZONE:
        return _reject(CONFIG_OUT_OF_RANGE)
    if site.get("livestock_mode") not in ("model", "live"):
        return _reject(CONFIG_INVALID)

    irrigation = config.get("irrigation")
    if not isinstance(irrigation, dict):
        return _reject(CONFIG_INVALID)
    manual_max = irrigation.get("manual_max_s")
    if not _is_int(manual_max):
        return _reject(CONFIG_INVALID)
    if manual_max != 60:
        return _reject(CONFIG_OUT_OF_RANGE)
    zones = irrigation.get("zones")
    if not isinstance(zones, list) or len(zones) != 4:
        return _reject(CONFIG_INVALID)
    seen = set()
    for zone in zones:
        if not isinstance(zone, dict):
            return _reject(CONFIG_INVALID)
        zid = zone.get("zone")
        if not _is_int(zid) or zid < 1 or zid > 4 or zid in seen:
            return _reject(CONFIG_INVALID)
        seen.add(zid)
        if not isinstance(zone.get("enabled"), bool):
            return _reject(CONFIG_INVALID)
        on_below = zone.get("on_below_pct")
        off_above = zone.get("off_above_pct")
        if not _is_int(on_below) or not _is_int(off_above):
            return _reject(CONFIG_INVALID)
        if on_below < 20 or on_below > 50:
            return _reject(CONFIG_OUT_OF_RANGE)
        if off_above < 40 or off_above > 80 or off_above - on_below < 10:
            return _reject(CONFIG_OUT_OF_RANGE)
        max_run = zone.get("max_run_s")
        if not _is_int(max_run):
            return _reject(CONFIG_INVALID)
        if not 3 <= max_run <= 30:
            return _reject(CONFIG_OUT_OF_RANGE)
        cooldown = zone.get("cooldown_s")
        if not _is_int(cooldown):
            return _reject(CONFIG_INVALID)
        if not 30 <= cooldown <= 3600:
            return _reject(CONFIG_OUT_OF_RANGE)
        daily = zone.get("max_runtime_per_day_s")
        if not _is_int(daily):
            return _reject(CONFIG_INVALID)
        if not 60 <= daily <= 1800:
            return _reject(CONFIG_OUT_OF_RANGE)
        calibration = zone.get("calibration")
        if not isinstance(calibration, dict):
            return _reject(CONFIG_INVALID)
        dry = calibration.get("dry_raw")
        wet = calibration.get("wet_raw")
        if not _is_int(dry) or not _is_int(wet):
            return _reject(CONFIG_INVALID)
        if dry < 0 or dry > 4095 or wet < 0 or wet > 4095:
            return _reject(CONFIG_OUT_OF_RANGE)
        if abs(dry - wet) < 300:
            return _reject(CONFIG_OUT_OF_RANGE)
    if seen != {1, 2, 3, 4}:
        return _reject(CONFIG_INVALID)

    mist = config.get("mist")
    if not isinstance(mist, dict):
        return _reject(CONFIG_INVALID)
    if not isinstance(mist.get("enabled"), bool):
        return _reject(CONFIG_INVALID)
    on_rh = mist.get("on_below_rh")
    off_rh = mist.get("off_above_rh")
    if not _is_int(on_rh) or not _is_int(off_rh):
        return _reject(CONFIG_INVALID)
    if on_rh < 30 or on_rh > 70:
        return _reject(CONFIG_OUT_OF_RANGE)
    if off_rh < 50 or off_rh > 90 or off_rh - on_rh < 5:
        return _reject(CONFIG_OUT_OF_RANGE)
    mist_run = mist.get("max_run_s")
    if not _is_int(mist_run):
        return _reject(CONFIG_INVALID)
    if not 5 <= mist_run <= 60:
        return _reject(CONFIG_OUT_OF_RANGE)
    mist_cool = mist.get("cooldown_s")
    if not _is_int(mist_cool):
        return _reject(CONFIG_INVALID)
    if not 30 <= mist_cool <= 600:
        return _reject(CONFIG_OUT_OF_RANGE)
    mist_daily = mist.get("max_runtime_per_day_s")
    if not _is_int(mist_daily):
        return _reject(CONFIG_INVALID)
    if not 60 <= mist_daily <= 3600:
        return _reject(CONFIG_OUT_OF_RANGE)
    mist_manual = mist.get("manual_max_s")
    if not _is_int(mist_manual):
        return _reject(CONFIG_INVALID)
    if not 5 <= mist_manual <= 30:
        return _reject(CONFIG_OUT_OF_RANGE)

    aquaponics = config.get("aquaponics")
    if not isinstance(aquaponics, dict):
        return _reject(CONFIG_INVALID)
    return_mode = aquaponics.get("return_pump_mode")
    if not isinstance(return_mode, str):
        return _reject(CONFIG_INVALID)
    if return_mode != "on":
        return _reject(CONFIG_OUT_OF_RANGE)
    for key in ("aerator_pause_max_s", "return_pump_pause_max_s"):
        value = aquaponics.get(key)
        if not _is_int(value):
            return _reject(CONFIG_INVALID)
        if not 60 <= value <= 600:
            return _reject(CONFIG_OUT_OF_RANGE)

    tank = config.get("tank_temp")
    if not isinstance(tank, dict):
        return _reject(CONFIG_INVALID)
    minimum = tank.get("min_c")
    maximum = tank.get("max_c")
    offset = tank.get("offset_c")
    if not _is_number(minimum) or not _is_number(maximum) or not _is_number(offset):
        return _reject(CONFIG_INVALID)
    if minimum < 5 or minimum > 40:
        return _reject(CONFIG_OUT_OF_RANGE)
    if maximum < 10 or maximum > 45 or maximum - minimum < 2:
        return _reject(CONFIG_OUT_OF_RANGE)
    if offset < -3.0 or offset > 3.0:
        return _reject(CONFIG_OUT_OF_RANGE)

    sampling = config.get("sampling")
    if not isinstance(sampling, dict):
        return _reject(CONFIG_INVALID)
    sensor_ms = sampling.get("sensor_ms")
    temp_ms = sampling.get("temp_ms")
    publish_s = sampling.get("state_publish_s")
    retain_s = sampling.get("state_retain_s")
    if not all(_is_int(v) for v in (sensor_ms, temp_ms, publish_s, retain_s)):
        return _reject(CONFIG_INVALID)
    if not 1000 <= sensor_ms <= 5000:
        return _reject(CONFIG_OUT_OF_RANGE)
    if not 2000 <= temp_ms <= 30000:
        return _reject(CONFIG_OUT_OF_RANGE)
    if not 2 <= publish_s <= 60:
        return _reject(CONFIG_OUT_OF_RANGE)
    if not 10 <= retain_s <= 300 or retain_s < publish_s:
        return _reject(CONFIG_OUT_OF_RANGE)

    safety = config.get("safety")
    if not isinstance(safety, dict):
        return _reject(CONFIG_INVALID)
    for key, required in (
        ("command_ttl_s", 30),
        ("float_debounce_ms", 3000),
        ("estop_debounce_ms", 200),
    ):
        value = safety.get(key)
        if not _is_int(value):
            return _reject(CONFIG_INVALID)
        if value != required:
            return _reject(CONFIG_OUT_OF_RANGE)

    driver = config.get("driver")
    if not isinstance(driver, dict) or not isinstance(driver.get("active_high"), bool):
        return _reject(CONFIG_INVALID)
    return True, None


class ConfigStore:
    """Holds the active config and applies versioned updates atomically."""

    def __init__(self, config=None, version=0, config_hash_value=None):
        if config is None:
            config = default_config()
        self.config = _deepcopy(config)
        self.version = int(version)
        self.hash = config_hash_value or config_hash(self.config)

    def apply(self, payload, persist=None):
        """Validate + apply a config payload.

        ``persist(config, version, hash_value)`` is called before the in-memory
        swap so a storage failure cannot leave a half-applied config.  Returns
        the contract ``config_ack`` fields (without schema/device_id/ts).
        """
        attempted = payload.get("config_version") if isinstance(payload, dict) else None
        ack = {
            "attempted_version": attempted,
            "status": "rejected",
            "reason_code": CONFIG_INVALID,
            "applied_version": self.version,
            "applied_hash": self.hash,
        }
        if not isinstance(payload, dict):
            return ack
        if payload.get("schema") != 1:
            return ack
        if not _is_int(attempted) or attempted < 1:
            return ack
        claimed = payload.get("config_hash")
        if not isinstance(claimed, str) or len(claimed) != 8:
            return ack
        computed = config_hash(payload)
        if claimed.lower() != computed:
            return ack

        ok, reason = validate_config(payload)
        if not ok:
            ack["reason_code"] = reason
            return ack

        if attempted < self.version:
            ack["reason_code"] = STALE_CONFIG
            return ack
        if attempted == self.version:
            if computed == self.hash:
                ack["status"] = "applied"
                ack["reason_code"] = None
                return ack
            ack["reason_code"] = CONFIG_VERSION_CONFLICT
            return ack

        new_config = _deepcopy(payload)
        new_config["config_hash"] = computed
        if persist is not None:
            try:
                persist(new_config, attempted, computed)
            except Exception:
                ack["reason_code"] = STORAGE_ERROR
                return ack
        self.config = new_config
        self.version = attempted
        self.hash = computed
        ack["status"] = "applied"
        ack["reason_code"] = None
        ack["applied_version"] = attempted
        ack["applied_hash"] = computed
        return ack

    def zone_config(self, zone):
        for item in self.config["irrigation"]["zones"]:
            if item["zone"] == zone:
                return item
        raise KeyError("zone %r not in config" % (zone,))
