"""Alert / debounce engine for the device alarm catalog (docs/05 section 11).

The engine owns no I/O.  The control loop feeds it raw signals; it returns
alarm transitions exactly once, which the event service turns into
``alarm.raised`` / ``alarm.cleared`` messages.
"""

from .constants import (
    ALARM_SEVERITY,
    CLOCK_UNSYNCED_MS,
    DHT_FAIL_COUNT,
    DHT_VALID_COUNT,
    ESTOP_CLEAR_MS,
    ESTOP_OPEN_MS,
    EXPANDER_RECOVERY_OK_COUNT,
    RAIN_CLEAR_MS,
    RAIN_OPEN_MS,
    SOIL_FAULT_CLEAR_MS,
    SOIL_FAULT_OPEN_MS,
    SUMP_CLEAR_MS,
    SUMP_OPEN_MS,
    TANK_SENSOR_FAIL_COUNT,
    TANK_SENSOR_INVALID_MS,
    TANK_SENSOR_VALID_COUNT,
    TANK_TEMP_CLEAR_MS,
    TANK_TEMP_OPEN_MS,
)


class AlarmEngine:
    def __init__(self):
        self.active = set()
        self._edge_state = {}

    # ------------------------------------------------------------------
    def severity(self, code):
        return ALARM_SEVERITY.get(code, "warning")

    def is_active(self, code):
        return code in self.active

    def snapshot(self):
        return sorted(self.active)

    # ------------------------------------------------------------------
    def _activate(self, code, transitions):
        if code not in self.active:
            self.active.add(code)
            transitions.append((code, True))

    def _deactivate(self, code, transitions):
        if code in self.active:
            self.active.discard(code)
            transitions.append((code, False))

    def _edge(self, code, now_ms, condition, ok_condition, open_ms, clear_ms, transitions):
        entry = self._edge_state.get(code)
        if entry is None:
            entry = {"cond_since": None, "ok_since": None}
            self._edge_state[code] = entry
        if code not in self.active:
            if condition:
                if entry["cond_since"] is None:
                    entry["cond_since"] = now_ms
                if now_ms - entry["cond_since"] >= open_ms:
                    self._activate(code, transitions)
                    entry["cond_since"] = None
            else:
                entry["cond_since"] = None
        else:
            if ok_condition:
                if entry["ok_since"] is None:
                    entry["ok_since"] = now_ms
                if now_ms - entry["ok_since"] >= clear_ms:
                    self._deactivate(code, transitions)
                    entry["ok_since"] = None
            else:
                entry["ok_since"] = None

    def _count(self, code, condition, clear_condition, transitions):
        if condition:
            self._activate(code, transitions)
        elif clear_condition:
            self._deactivate(code, transitions)

    # ------------------------------------------------------------------
    def update(self, now_ms, signals):
        """Apply one control-cycle worth of signals; return transitions."""
        transitions = []

        self._edge(
            "LOW_RAIN_WATER", now_ms,
            bool(signals.get("rain_low")), bool(signals.get("rain_ok", not signals.get("rain_low"))),
            RAIN_OPEN_MS, RAIN_CLEAR_MS, transitions,
        )
        self._edge(
            "SUMP_LOW", now_ms,
            bool(signals.get("sump_low")), bool(signals.get("sump_ok", not signals.get("sump_low"))),
            SUMP_OPEN_MS, SUMP_CLEAR_MS, transitions,
        )
        self._edge(
            "E_STOP_ENGAGED", now_ms,
            bool(signals.get("estop_engaged")),
            bool(signals.get("estop_ok", not signals.get("estop_engaged"))),
            ESTOP_OPEN_MS, ESTOP_CLEAR_MS, transitions,
        )

        # DHT: 3 consecutive failures raise; 3 consecutive valid reads clear.
        self._count(
            "DHT_FAULT",
            int(signals.get("dht_fail_streak", 0)) >= DHT_FAIL_COUNT,
            int(signals.get("dht_valid_streak", 0)) >= DHT_VALID_COUNT,
            transitions,
        )

        # Soil: any zone invalid for 30 s raises; all zones valid for 10 s clears.
        self._count(
            "SOIL_SENSOR_FAULT",
            int(signals.get("soil_any_invalid_ms", 0)) >= SOIL_FAULT_OPEN_MS,
            int(signals.get("soil_all_valid_ms", 0)) >= SOIL_FAULT_CLEAR_MS,
            transitions,
        )

        # Tank temperature warning band with 0.5 C hysteresis.
        tank_valid = bool(signals.get("tank_valid"))
        if tank_valid:
            self._edge(
                "TANK_TEMP_HIGH", now_ms,
                bool(signals.get("tank_high")), bool(signals.get("tank_high_ok")),
                TANK_TEMP_OPEN_MS, TANK_TEMP_CLEAR_MS, transitions,
            )
            self._edge(
                "TANK_TEMP_LOW", now_ms,
                bool(signals.get("tank_low")), bool(signals.get("tank_low_ok")),
                TANK_TEMP_OPEN_MS, TANK_TEMP_CLEAR_MS, transitions,
            )
        else:
            # Freeze existing warnings while the probe is invalid.
            self._edge("TANK_TEMP_HIGH", now_ms, False, False,
                       TANK_TEMP_OPEN_MS, TANK_TEMP_CLEAR_MS, transitions)
            self._edge("TANK_TEMP_LOW", now_ms, False, False,
                       TANK_TEMP_OPEN_MS, TANK_TEMP_CLEAR_MS, transitions)

        self._count(
            "TANK_TEMP_SENSOR_FAULT",
            int(signals.get("tank_fail_streak", 0)) >= TANK_SENSOR_FAIL_COUNT
            or int(signals.get("tank_invalid_ms", 0)) >= TANK_SENSOR_INVALID_MS,
            int(signals.get("tank_valid_streak", 0)) >= TANK_SENSOR_VALID_COUNT,
            transitions,
        )

        self._count(
            "CLOCK_UNSYNCED",
            (not signals.get("clock_synced", False))
            and int(signals.get("uptime_ms", 0)) > CLOCK_UNSYNCED_MS,
            bool(signals.get("clock_synced", False)),
            transitions,
        )

        self._count(
            "IO_EXPANDER_FAULT",
            not bool(signals.get("expander_ok", True)),
            int(signals.get("expander_ok_count", 0)) >= EXPANDER_RECOVERY_OK_COUNT,
            transitions,
        )

        return transitions
