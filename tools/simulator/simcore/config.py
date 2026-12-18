"""Configuration contract for the Farm Loop device simulator (doc 05 §6).

Pure Python, no network or MQTT imports. Shared by the engine, fixtures and tests.
"""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

# Default H0 config from docs/05 §6.1 (config_hash is filled in below).
_BASE_CONFIG: dict[str, Any] = {
    "schema": 1,
    "config_version": 1,
    "site": {"timezone": "Asia/Kolkata", "livestock_mode": "model"},
    "irrigation": {
        "manual_max_s": 60,
        "zones": [
            {
                "zone": z,
                "enabled": True,
                "on_below_pct": 35,
                "off_above_pct": 55,
                "max_run_s": 8,
                "cooldown_s": 300,
                "max_runtime_per_day_s": 360,
                "calibration": {"dry_raw": 3000, "wet_raw": 1400},
            }
            for z in (1, 2, 3, 4)
        ],
    },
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
    "safety": {
        "command_ttl_s": 30,
        "float_debounce_ms": 3000,
        "estop_debounce_ms": 200,
    },
    "driver": {"active_high": True},
}

H0_TIMEZONE = "Asia/Kolkata"
FIXED_IRRIGATION_MANUAL_MAX_S = 60
FIXED_COMMAND_TTL_S = 30
FIXED_FLOAT_DEBOUNCE_MS = 3000
FIXED_ESTOP_DEBOUNCE_MS = 200


def canonical_config_hash(config: dict[str, Any]) -> str:
    """SHA-256 (first 8 lowercase hex) of canonical JSON excluding ``config_hash``.

    Keys sorted recursively, separators ``(",", ":")``, UTF-8, ``ensure_ascii=False``.
    """
    body = {k: v for k, v in config.items() if k != "config_hash"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:8]


def with_hash(config: dict[str, Any]) -> dict[str, Any]:
    """Return a deep copy of ``config`` with ``config_hash`` set to the canonical hash."""
    out = copy.deepcopy(config)
    out["config_hash"] = canonical_config_hash(out)
    return out


# Public H0 default config, including the real canonical config_hash.
DEFAULT_CONFIG: dict[str, Any] = with_hash(_BASE_CONFIG)
DEFAULT_CONFIG_VERSION = 1
DEFAULT_CONFIG_HASH = DEFAULT_CONFIG["config_hash"]


def default_config() -> dict[str, Any]:
    return copy.deepcopy(DEFAULT_CONFIG)


# ---------------------------------------------------------------------------
# Validation (doc 05 §6.2)
# ---------------------------------------------------------------------------

def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _get(obj: Any, key: str, where: str) -> tuple[Any, str | None]:
    if not isinstance(obj, dict):
        return None, f"{where} must be an object"
    if key not in obj:
        return None, f"{where}.{key} is missing"
    return obj[key], None


def validate_config(candidate: Any) -> str | None:
    """Validate a config message per doc 05 §6.2.

    Returns ``None`` when valid, else a config_ack reason code:
    ``CONFIG_INVALID`` (structure/type/hash/schema) or ``CONFIG_OUT_OF_RANGE``
    (numeric bounds, fixed H0 values, enabled driver/timezone policy).
    """
    if not isinstance(candidate, dict):
        return "CONFIG_INVALID"

    # -- schema / version / hash -------------------------------------------------
    schema = candidate.get("schema")
    if not _is_int(schema) or schema != 1:
        return "CONFIG_INVALID"
    version = candidate.get("config_version")
    if not _is_int(version) or version < 1:
        return "CONFIG_INVALID"
    supplied_hash = candidate.get("config_hash")
    if not isinstance(supplied_hash, str) or len(supplied_hash) != 8:
        return "CONFIG_INVALID"
    try:
        computed = canonical_config_hash(candidate)
    except (TypeError, ValueError):
        # e.g. non-JSON-serialisable object
        return "CONFIG_INVALID"
    if supplied_hash != computed:
        return "CONFIG_INVALID"

    # -- site ---------------------------------------------------------------------
    site, err = _get(candidate, "site", "config")
    if err:
        return "CONFIG_INVALID"
    if not isinstance(site, dict):
        return "CONFIG_INVALID"
    tz = site.get("timezone")
    if not isinstance(tz, str) or not tz:
        return "CONFIG_INVALID"
    if tz != H0_TIMEZONE:
        # H0 is fixed to Asia/Kolkata (doc 05 §6.2).
        return "CONFIG_INVALID"
    if site.get("livestock_mode") not in ("model", "live"):
        return "CONFIG_INVALID"

    # -- irrigation ---------------------------------------------------------------
    irr, err = _get(candidate, "irrigation", "config")
    if err or not isinstance(irr, dict):
        return "CONFIG_INVALID"
    manual_max_s = irr.get("manual_max_s")
    if not _is_int(manual_max_s):
        return "CONFIG_INVALID"
    if manual_max_s != FIXED_IRRIGATION_MANUAL_MAX_S:
        return "CONFIG_OUT_OF_RANGE"
    zones = irr.get("zones")
    if not isinstance(zones, list) or len(zones) != 4:
        return "CONFIG_INVALID"
    seen_zones: set[int] = set()
    for z in zones:
        if not isinstance(z, dict):
            return "CONFIG_INVALID"
        zid = z.get("zone")
        if not _is_int(zid) or zid not in (1, 2, 3, 4) or zid in seen_zones:
            return "CONFIG_INVALID"
        seen_zones.add(zid)
        if not isinstance(z.get("enabled"), bool):
            return "CONFIG_INVALID"
        on_b, off_a = z.get("on_below_pct"), z.get("off_above_pct")
        if not _is_num(on_b) or not _is_num(off_a):
            return "CONFIG_INVALID"
        if not (20 <= on_b <= 50):
            return "CONFIG_OUT_OF_RANGE"
        if not (40 <= off_a <= 80):
            return "CONFIG_OUT_OF_RANGE"
        if off_a - on_b < 10:
            return "CONFIG_OUT_OF_RANGE"
        for key, lo, hi in (
            ("max_run_s", 3, 30),
            ("cooldown_s", 30, 3600),
            ("max_runtime_per_day_s", 60, 1800),
        ):
            val = z.get(key)
            if not _is_int(val):
                return "CONFIG_INVALID"
            if not (lo <= val <= hi):
                return "CONFIG_OUT_OF_RANGE"
        cal = z.get("calibration")
        if not isinstance(cal, dict):
            return "CONFIG_INVALID"
        dry, wet = cal.get("dry_raw"), cal.get("wet_raw")
        if not _is_int(dry) or not _is_int(wet):
            return "CONFIG_INVALID"
        if not (0 <= dry <= 4095) or not (0 <= wet <= 4095):
            return "CONFIG_OUT_OF_RANGE"
        if abs(dry - wet) < 300:
            return "CONFIG_OUT_OF_RANGE"

    # -- mist ---------------------------------------------------------------------
    mist, err = _get(candidate, "mist", "config")
    if err or not isinstance(mist, dict):
        return "CONFIG_INVALID"
    if not isinstance(mist.get("enabled"), bool):
        return "CONFIG_INVALID"
    on_rh, off_rh = mist.get("on_below_rh"), mist.get("off_above_rh")
    if not _is_num(on_rh) or not _is_num(off_rh):
        return "CONFIG_INVALID"
    if not (30 <= on_rh <= 70):
        return "CONFIG_OUT_OF_RANGE"
    if not (50 <= off_rh <= 90):
        return "CONFIG_OUT_OF_RANGE"
    if off_rh - on_rh < 5:
        return "CONFIG_OUT_OF_RANGE"
    for key, lo, hi in (
        ("max_run_s", 5, 60),
        ("cooldown_s", 30, 600),
        ("max_runtime_per_day_s", 60, 3600),
        ("manual_max_s", 5, 30),
    ):
        val = mist.get(key)
        if not _is_int(val):
            return "CONFIG_INVALID"
        if not (lo <= val <= hi):
            return "CONFIG_OUT_OF_RANGE"

    # -- aquaponics ---------------------------------------------------------------
    aq, err = _get(candidate, "aquaponics", "config")
    if err or not isinstance(aq, dict):
        return "CONFIG_INVALID"
    rpm = aq.get("return_pump_mode")
    if not isinstance(rpm, str):
        return "CONFIG_INVALID"
    if rpm != "on":
        # Only "on" is valid in H0.
        return "CONFIG_OUT_OF_RANGE"
    for key in ("aerator_pause_max_s", "return_pump_pause_max_s"):
        val = aq.get(key)
        if not _is_int(val):
            return "CONFIG_INVALID"
        if not (60 <= val <= 600):
            return "CONFIG_OUT_OF_RANGE"

    # -- tank_temp ----------------------------------------------------------------
    tt, err = _get(candidate, "tank_temp", "config")
    if err or not isinstance(tt, dict):
        return "CONFIG_INVALID"
    min_c, max_c, offset_c = tt.get("min_c"), tt.get("max_c"), tt.get("offset_c")
    if not _is_num(min_c) or not _is_num(max_c) or not _is_num(offset_c):
        return "CONFIG_INVALID"
    if not (5 <= min_c <= 40) or not (10 <= max_c <= 45):
        return "CONFIG_OUT_OF_RANGE"
    if max_c - min_c < 2:
        return "CONFIG_OUT_OF_RANGE"
    if not (-3.0 <= offset_c <= 3.0):
        return "CONFIG_OUT_OF_RANGE"

    # -- sampling -----------------------------------------------------------------
    smp, err = _get(candidate, "sampling", "config")
    if err or not isinstance(smp, dict):
        return "CONFIG_INVALID"
    for key, lo, hi in (
        ("sensor_ms", 1000, 5000),
        ("temp_ms", 2000, 30000),
        ("state_publish_s", 2, 60),
        ("state_retain_s", 10, 300),
    ):
        val = smp.get(key)
        if not _is_int(val):
            return "CONFIG_INVALID"
        if not (lo <= val <= hi):
            return "CONFIG_OUT_OF_RANGE"
    if smp["state_retain_s"] < smp["state_publish_s"]:
        return "CONFIG_OUT_OF_RANGE"

    # -- safety -------------------------------------------------------------------
    safety, err = _get(candidate, "safety", "config")
    if err or not isinstance(safety, dict):
        return "CONFIG_INVALID"
    for key, expected in (
        ("command_ttl_s", FIXED_COMMAND_TTL_S),
        ("float_debounce_ms", FIXED_FLOAT_DEBOUNCE_MS),
        ("estop_debounce_ms", FIXED_ESTOP_DEBOUNCE_MS),
    ):
        val = safety.get(key)
        if not _is_int(val):
            return "CONFIG_INVALID"
        if val != expected:
            return "CONFIG_OUT_OF_RANGE"

    # -- driver -------------------------------------------------------------------
    drv, err = _get(candidate, "driver", "config")
    if err or not isinstance(drv, dict):
        return "CONFIG_INVALID"
    ah = drv.get("active_high")
    if not isinstance(ah, bool):
        return "CONFIG_INVALID"
    if ah is not True:
        # H0 baseline hardware is active-high; a mismatch must not be applied.
        return "CONFIG_OUT_OF_RANGE"

    return None


def zone_cfg(config: dict[str, Any], zone: int) -> dict[str, Any]:
    for z in config["irrigation"]["zones"]:
        if z["zone"] == zone:
            return z
    raise KeyError(zone)
