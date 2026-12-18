"""Safety evaluator: hard blocks, priority, pause rules, relay mapping.

This module is pure.  It never touches GPIOs; the HAL consumes the logical
relay map it produces.
"""

from .constants import (
    AERATOR_TARGET,
    ALL_ACTUATOR_TARGETS,
    BLOCK_COOLDOWN,
    BLOCK_DAILY_LIMIT,
    BLOCK_DHT_INVALID,
    BLOCK_E_STOP_ENGAGED,
    BLOCK_IO_EXPANDER_FAULT,
    BLOCK_LOW_RAIN_WATER,
    BLOCK_PRIORITY,
    BLOCK_SENSOR_INVALID,
    BLOCK_SUMP_LOW,
    IRRIGATION_TARGETS,
    MIST_TARGET,
    MODE_MAINTENANCE,
    PAUSE_MAX_S,
    PAUSE_MIN_S,
    RELAY_CHANNELS,
    RETURN_PUMP_TARGET,
    SPARE_TARGET,
)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def block_priority(code):
    """Return the numeric priority of a block code (0 is highest)."""
    if code is None:
        return len(BLOCK_PRIORITY)
    try:
        return BLOCK_PRIORITY.index(code)
    except ValueError:
        return len(BLOCK_PRIORITY)


def highest_priority(codes):
    """Return the highest-priority non-null block code from an iterable."""
    best = None
    for code in codes:
        if code is None:
            continue
        if best is None or block_priority(code) < block_priority(best):
            best = code
    return best


def evaluate_blocks(
    expander_ok=True,
    estop_engaged=False,
    estop_valid=True,
    rain_low=False,
    rain_valid=True,
    sump_low=False,
    sump_valid=True,
    dht_valid=True,
    soil_valid=None,
):
    """Compute hard blocks per actuator.

    Returns ``{target: block_code}``.  A blocked target is always stopped by
    the control loop.  ``SENSOR_INVALID`` blocks automatic irrigation only;
    the command validator deliberately permits a manual run for that code
    (SAFE-09).
    """
    if soil_valid is None:
        soil_valid = (True, True, True, True)
    blocks = {}

    if not expander_ok:
        for target in IRRIGATION_TARGETS + (MIST_TARGET, RETURN_PUMP_TARGET, SPARE_TARGET):
            blocks[target] = BLOCK_IO_EXPANDER_FAULT

    if estop_engaged or not estop_valid:
        for target in IRRIGATION_TARGETS + (MIST_TARGET, RETURN_PUMP_TARGET, SPARE_TARGET):
            if target not in blocks:
                blocks[target] = BLOCK_E_STOP_ENGAGED

    # An unreadable rain float is treated as low (fail-safe open wire).
    if rain_low or not rain_valid:
        for target in IRRIGATION_TARGETS:
            if target not in blocks:
                blocks[target] = BLOCK_LOW_RAIN_WATER

    if sump_low or not sump_valid:
        if RETURN_PUMP_TARGET not in blocks:
            blocks[RETURN_PUMP_TARGET] = BLOCK_SUMP_LOW

    if not dht_valid:
        if MIST_TARGET not in blocks:
            blocks[MIST_TARGET] = BLOCK_DHT_INVALID

    for index, target in enumerate(IRRIGATION_TARGETS):
        valid = bool(soil_valid[index]) if index < len(soil_valid) else False
        if not valid and target not in blocks:
            blocks[target] = BLOCK_SENSOR_INVALID

    # The aerator is intentionally never blocked: it is fail-safe ON.
    return blocks


def command_block(blocks, target):
    """Return the block code that must reject a manual command for ``target``.

    ``SENSOR_INVALID`` only blocks automatic watering, so a manual run is still
    allowed when that is the sole block.
    """
    code = blocks.get(target)
    if code == BLOCK_SENSOR_INVALID:
        return None
    return code


def aerator_pause_reason(mode, livestock_mode, duration_s, already_paused=False):
    """Return a rejection reason or ``None`` if an aerator pause is allowed."""
    if mode != MODE_MAINTENANCE:
        return "MAINTENANCE_REQUIRED"
    if livestock_mode != "model":
        return "LIVESTOCK_PROTECTED"
    if not _is_int(duration_s):
        return "INVALID_DURATION"
    if duration_s < PAUSE_MIN_S:
        return "INVALID_DURATION"
    if duration_s > PAUSE_MAX_S:
        return "DURATION_EXCEEDS_LIMIT"
    if already_paused:
        return "ALREADY_RUNNING"
    return None


def return_pump_pause_reason(mode, livestock_mode, duration_s, already_paused=False, sump_low=False):
    """Return a rejection reason or ``None`` if a return-pump pause is allowed."""
    if mode != MODE_MAINTENANCE:
        return "MAINTENANCE_REQUIRED"
    if livestock_mode != "model":
        return "LIVESTOCK_PROTECTED"
    if sump_low:
        return BLOCK_SUMP_LOW
    if not _is_int(duration_s):
        return "INVALID_DURATION"
    if duration_s < PAUSE_MIN_S:
        return "INVALID_DURATION"
    if duration_s > PAUSE_MAX_S:
        return "DURATION_EXCEEDS_LIMIT"
    if already_paused:
        return "ALREADY_RUNNING"
    return None


def relay_energised_map(irrigation_on=None, mist_on=False, return_on=False,
                        aerator_paused=False, spare_on=False):
    """Map logical actuator state to K1-K8 relay *energised* booleans.

    K7 uses an NC contact: ``aerator_paused=True`` is the only state that
    energises it.  At reset/power loss/expander fault every channel is
    de-energised, so K1-K6/K8 loads are off and the aerator runs.
    """
    if irrigation_on is None:
        irrigation_on = (False, False, False, False)
    return {
        "K1": bool(irrigation_on[0]),
        "K2": bool(irrigation_on[1]),
        "K3": bool(irrigation_on[2]),
        "K4": bool(irrigation_on[3]),
        "K5": bool(mist_on),
        "K6": bool(return_on),
        "K7": bool(aerator_paused),
        "K8": bool(spare_on),
    }


def relay_logic_levels(energised, active_high=True):
    """Convert energised booleans to driver-input levels (active-high/low)."""
    levels = {}
    for channel in sorted(energised.keys()):
        value = bool(energised[channel])
        levels[channel] = value if active_high else (not value)
    return levels


def safe_boot_levels(active_high=True):
    """All driver inputs inactive: K1-K6/K8 off, K7 de-energised (aerator ON)."""
    energised = {channel: False for channel in RELAY_CHANNELS.keys()}
    return relay_logic_levels(energised, active_high=active_high)


def aerator_is_on(paused, mode, livestock_mode, remaining_s):
    """Fail-safe aerator truth: off only for a valid bounded maintenance pause."""
    if not paused:
        return True
    if mode != MODE_MAINTENANCE or livestock_mode != "model" or remaining_s <= 0:
        return True
    return False


def actuator_has_valid_source(on, source):
    """Contract invariant: ``on=true`` with ``source=off`` is invalid."""
    return not (on and source == "off")


def invariant_violations(snapshot):
    """Return a list of human-readable contract invariant violations.

    Used by telemetry tests and (optionally) device self-checks.  It does not
    repair state; it only reports so a bug is loud instead of silent.
    """
    problems = []
    sensors = snapshot.get("sensors", {})
    actuators = snapshot.get("actuators", {})
    rain_low = sensors.get("rain_tank", {}).get("low", False)
    estop = sensors.get("estop", {})
    expander = "IO_EXPANDER_FAULT" in snapshot.get("alarms", [])

    for zone in actuators.get("irrigation", []):
        if zone.get("on") and zone.get("source") == "off":
            problems.append("irrigation zone %s on with source off" % zone.get("zone"))
        if zone.get("on") and zone.get("blocked_by"):
            problems.append("irrigation zone %s on while blocked" % zone.get("zone"))
        if rain_low and zone.get("on"):
            problems.append("irrigation zone %s on while rain low" % zone.get("zone"))
        if rain_low and zone.get("blocked_by") != BLOCK_LOW_RAIN_WATER and not expander and not estop.get("engaged"):
            # A higher priority block may legitimately win; only flag a clean
            # rain-low state with no block at all.
            if zone.get("blocked_by") is None:
                problems.append("rain low but irrigation zone %s has no block" % zone.get("zone"))

    for name in ("mist", "return_pump"):
        item = actuators.get(name, {})
        if item.get("on") and item.get("blocked_by"):
            problems.append("%s on while blocked" % name)
        if item.get("on") and item.get("source") == "off":
            problems.append("%s on with source off" % name)

    aerator = actuators.get("aerator", {})
    if aerator.get("on") is False:
        if not aerator.get("paused"):
            problems.append("aerator off without paused")
        if snapshot.get("mode") != MODE_MAINTENANCE:
            problems.append("aerator paused outside maintenance")
        if snapshot.get("livestock_mode") != "model":
            problems.append("aerator paused with live livestock mode")
        if aerator.get("remaining_s", 0) <= 0:
            problems.append("aerator paused without remaining time")

    if estop.get("engaged") or estop.get("valid") is False:
        for zone in actuators.get("irrigation", []):
            if zone.get("on"):
                problems.append("irrigation on during E-stop")
        if actuators.get("mist", {}).get("on"):
            problems.append("mist on during E-stop")
        if actuators.get("return_pump", {}).get("on"):
            problems.append("return pump on during E-stop")
        if aerator.get("on") is False:
            problems.append("aerator off during E-stop")

    if expander:
        for zone in actuators.get("irrigation", []):
            if zone.get("on"):
                problems.append("irrigation on during expander fault")
        if actuators.get("mist", {}).get("on"):
            problems.append("mist on during expander fault")
        if actuators.get("return_pump", {}).get("on"):
            problems.append("return pump on during expander fault")
        if aerator.get("on") is False:
            problems.append("aerator off during expander fault")
    return problems
