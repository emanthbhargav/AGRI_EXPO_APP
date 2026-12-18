"""Deterministic agronomy / aquaponics rules.

The control engine calls these pure functions; tests exercise them directly.
"""

from .constants import (
    BLOCK_DAILY_LIMIT,
    BLOCK_SENSOR_INVALID,
    MIST_RUN_MAX_S,
    MIST_RUN_MIN_S,
    IRRIGATION_RUN_MAX_S,
    IRRIGATION_RUN_MIN_S,
)


def _clamp(value, low, high):
    if value < low:
        return low
    if value > high:
        return high
    return value


def soil_percent(raw, dry_raw, wet_raw):
    """Convert a raw ADC count to a 0-100 relative moisture index.

    Returns ``None`` when the calibration pair is unusable (difference < 300).
    Works for either polarity as long as ``dry_raw != wet_raw``.
    """
    if abs(int(dry_raw) - int(wet_raw)) < 300:
        return None
    percent = 100.0 * (int(raw) - int(dry_raw)) / float(int(wet_raw) - int(dry_raw))
    return _clamp(percent, 0.0, 100.0)


def soil_reading(raw, dry_raw, wet_raw):
    """Return the state-contract soil object for one zone (UT-01)."""
    raw = int(raw)
    pct = soil_percent(raw, dry_raw, wet_raw)
    valid = pct is not None and 500 <= raw <= 4000
    return {
        "raw": raw,
        "pct": round(pct, 1) if (valid and pct is not None) else 0,
        "valid": bool(valid),
    }


def auto_irrigation_decision(
    running,
    now_ms,
    started_ms,
    moisture_pct,
    zone_cfg,
    cooldown_started_ms=None,
    runtime_today_s=0,
    blocked=None,
):
    """Return ``(action, reason)`` for one zone in AUTO mode.

    ``action`` is ``"start"``, ``"stop"`` or ``None``.  ``reason`` is the
    block/reason code for state reporting.
    """
    if blocked:
        return ("stop" if running else None), blocked

    if running:
        elapsed_ms = now_ms - started_ms
        if moisture_pct is not None and moisture_pct >= zone_cfg["off_above_pct"]:
            return "stop", "MOISTURE_OK"
        if elapsed_ms >= zone_cfg["max_run_s"] * 1000:
            return "stop", "MAX_RUN"
        return None, None

    if moisture_pct is None:
        return None, BLOCK_SENSOR_INVALID
    if runtime_today_s >= zone_cfg["max_runtime_per_day_s"]:
        return None, BLOCK_DAILY_LIMIT
    if moisture_pct > zone_cfg["on_below_pct"]:
        return None, None
    if cooldown_started_ms is not None:
        if now_ms - cooldown_started_ms < zone_cfg["cooldown_s"] * 1000:
            return None, "COOLDOWN"
    return "start", "AUTO"


def auto_mist_decision(
    running,
    now_ms,
    started_ms,
    rh_pct,
    mist_cfg,
    dht_valid=True,
    cooldown_started_ms=None,
    runtime_today_s=0,
    blocked=None,
):
    """Return ``(action, reason)`` for the mist maker in AUTO mode."""
    if not dht_valid:
        return ("stop" if running else None), "DHT_INVALID"
    if blocked:
        return ("stop" if running else None), blocked

    if running:
        elapsed_ms = now_ms - started_ms
        if rh_pct is not None and rh_pct >= mist_cfg["off_above_rh"]:
            return "stop", "HUMIDITY_OK"
        if elapsed_ms >= mist_cfg["max_run_s"] * 1000:
            return "stop", "MAX_RUN"
        return None, None

    if not mist_cfg.get("enabled", True):
        return None, None
    if runtime_today_s >= mist_cfg["max_runtime_per_day_s"]:
        return None, BLOCK_DAILY_LIMIT
    if rh_pct is None or rh_pct > mist_cfg["on_below_rh"]:
        return None, None
    if cooldown_started_ms is not None:
        if now_ms - cooldown_started_ms < mist_cfg["cooldown_s"] * 1000:
            return None, "COOLDOWN"
    return "start", "AUTO"


def return_pump_should_run(blocked, paused):
    return (not blocked) and (not paused)


def aerator_should_run(paused):
    return not paused


def manual_duration_limits(target):
    """Return ``(minimum_s, maximum_s)`` for a manual run target."""
    if target == "mist":
        return MIST_RUN_MIN_S, MIST_RUN_MAX_S
    return IRRIGATION_RUN_MIN_S, IRRIGATION_RUN_MAX_S


def tank_temp_state(temp_c, valid, min_c, max_c):
    """Classify tank temperature; hysteresis is applied by the alarm engine."""
    if not valid or temp_c is None:
        return "invalid"
    if temp_c > max_c:
        return "high"
    if temp_c < min_c:
        return "low"
    return "ok"


def blocked_by_for_state(block, auto_mode, waiting_cooldown=False, daily_limit=False):
    """Pick the state ``blocked_by`` value after hard blocks are considered."""
    if block:
        return block
    if auto_mode and daily_limit:
        return BLOCK_DAILY_LIMIT
    if auto_mode and waiting_cooldown:
        return "COOLDOWN"
    return None
