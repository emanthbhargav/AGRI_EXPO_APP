"""Alert catalog and context helpers (docs/05 §10.6, §11).

Catalog severity wins over device-reported severity. ``DEVICE_OFFLINE`` and the
water-test alert codes are backend/RPC owned and are not part of the device
alarm catalog.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .constants import DEVICE_OFFLINE_CODE

if TYPE_CHECKING:  # pragma: no cover
    from .models import StateMessage

DEVICE_ALARM_CATALOG: dict[str, str] = {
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

WATER_ALERT_CODES: frozenset[str] = frozenset(
    {
        "WATER_PH_OUT_OF_RANGE",
        "WATER_AMMONIA_OUT_OF_RANGE",
        "WATER_NITRITE_OUT_OF_RANGE",
    }
)

# Alerts the state reconciler (docs/05 §10.2 step 7) must never resolve itself.
STATE_RECONCILE_EXCLUDED_CODES: frozenset[str] = frozenset({DEVICE_OFFLINE_CODE})


def catalog_severity(code: str) -> str | None:
    return DEVICE_ALARM_CATALOG.get(code)


def device_dedupe_key(device_id: str, code: str) -> str:
    return f"device:{device_id}:{code}"


def offline_dedupe_key(device_id: str) -> str:
    return device_dedupe_key(device_id, DEVICE_OFFLINE_CODE)


def offline_alert_severity(livestock_mode: str) -> str:
    return "critical" if livestock_mode == "live" else "warning"


def default_alarm_context(
    code: str,
    state: "StateMessage | None" = None,
    desired_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Best-effort context per docs/05 §11 when a state reconcile opens an alert."""
    context: dict[str, Any] = {}
    if code == "LOW_RAIN_WATER":
        return {"rain_tank_low": True}
    if code == "SUMP_LOW":
        return {"sump_low": True}
    if code == "E_STOP_ENGAGED":
        return {"estop": True}
    if state is None:
        return context

    sensors = state.sensors
    if code == "SOIL_SENSOR_FAULT":
        zones = [entry.zone for entry in sensors.soil if not entry.valid]
        if zones:
            context["zones"] = zones
    elif code in ("TANK_TEMP_HIGH", "TANK_TEMP_LOW"):
        if sensors.tank_water.temp_c is not None:
            context["temp_c"] = sensors.tank_water.temp_c
        tank_cfg = (desired_config or {}).get("tank_temp")
        if isinstance(tank_cfg, dict):
            for key in ("min_c", "max_c"):
                if isinstance(tank_cfg.get(key), (int, float)) and not isinstance(
                    tank_cfg.get(key), bool
                ):
                    context[key] = tank_cfg[key]
    elif code == "IO_EXPANDER_FAULT":
        context["sump_valid"] = sensors.sump.valid
        context["estop_valid"] = sensors.estop.valid
    elif code == "DHT_FAULT":
        context["air_valid"] = sensors.air.valid
    elif code == "TANK_TEMP_SENSOR_FAULT":
        context["temp_valid"] = sensors.tank_water.valid
    elif code == "CLOCK_UNSYNCED":
        context["clock_synced"] = state.clock_synced
    return context
