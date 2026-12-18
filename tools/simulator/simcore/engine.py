"""Pure Farm Loop device simulator engine (no MQTT / network / OS dependencies).

Time comes from an injectable UTC clock. Every outgoing payload is appended to an
in-memory outbox as ``{"channel", "payload", "retain", "qos"}`` where channel is one of
``state``, ``events``, ``ack``, ``config_ack`` (``status`` is built by the MQTT adapter).

Public entry points (each returns the slice of outbox messages it produced):

* ``build_state()`` / ``on_tick(now=None)``
* ``handle_command(raw_dict_or_json)`` / ``handle_config(raw_dict_or_json)``
* scenario toggles: ``toggle_rain_low``, ``toggle_sump_low``, ``toggle_estop``,
  ``toggle_dht_fault``, ``toggle_soil_fault``, ``toggle_expander_fault``,
  ``toggle_clock_synced``, ``set_tank_temp`` / ``adjust_tank_temp`` /
  ``toggle_tank_temp_high`` / ``toggle_tank_temp_low`` / ``reset_scenarios``
* ``drain_outbox()``

Decisions (also documented in docs/handoffs/AGENT-A3.md):
* boot mode defaults to MANUAL (doc 03 safe default, legacy AUTO_MODE_AT_START=False),
  so the initial snapshot has every pump off. ``initial_mode="AUTO"`` is supported.
* initial applied config is doc 05 §6.1 version 1 with the real canonical hash.
* cooldown is enforced for automatic starts only and is not reported in
  ``blocked_by`` (contract: COOLDOWN optional; null when only cooldown is waiting),
  so a manual ``run_actuator`` is allowed during cooldown.
"""
from __future__ import annotations

import copy
import json
import math
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from typing import Any, Callable

from .config import (
    DEFAULT_CONFIG_HASH,
    DEFAULT_CONFIG_VERSION,
    default_config,
    validate_config,
    zone_cfg,
)
from .state import ALARM_SEVERITY, SCHEMA_VERSION, assert_state_invariants

IST = timezone(timedelta(hours=5, minutes=30), name="IST")

DEFAULT_DEVICE_ID = "fl-esp32-001"
DEFAULT_SITE_ID = "7a3e0e0c-4a2c-4a8e-9db6-2f5a1e8c9d01"
HARDWARE_REV = "B"
FIRMWARE = "h0-0.1.0"
SOURCE = "simulator"

AIR_TEMP_C = 28.4
AIR_RH_PCT = 61.0
BASE_TANK_TEMP_C = 25.1

# (zone, raw, pct) initial sensor values from the brief. Zone 3 is below the 35% threshold.
BASE_SOIL: tuple[tuple[int, int, float], ...] = (
    (1, 1840, 42.5),
    (2, 1700, 50.0),
    (3, 2050, 29.4),
    (4, 1600, 46.0),
)

FLOAT_CLEAR_MS = 5000
FLOAT_DEFAULT_RAISE_MS = 3000
ESTOP_DEFAULT_MS = 200
SOIL_ALARM_RAISE_S = 30
SOIL_ALARM_CLEAR_S = 10
TANK_ALARM_S = 10
TANK_HYSTERESIS_C = 0.5
CLOCK_ALARM_AFTER_S = 30
DHT_SAMPLE_COUNT = 3

_COMMAND_TYPES = {
    "set_mode",
    "run_actuator",
    "stop_actuator",
    "stop_irrigation",
    "enter_maintenance",
    "exit_maintenance",
    "pause_aerator",
    "pause_return_pump",
}


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _normalize(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_ts(value: Any) -> datetime | None:
    """Parse an ISO-8601 / RFC3339 timestamp into an aware UTC datetime."""
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return _normalize(dt)


def iso_z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_day(dt: datetime) -> str:
    """Local site date (Asia/Kolkata = fixed UTC+05:30) as YYYY-MM-DD."""
    return dt.astimezone(IST).date().isoformat()


def _day_start_utc(day: str) -> datetime:
    y, m, d = (int(part) for part in day.split("-"))
    return datetime(y, m, d, 0, 0, 0, tzinfo=IST).astimezone(timezone.utc)


@dataclass
class _Run:
    source: str
    cmd_id: str | None
    started_at: datetime
    end_at: datetime
    duration_s: int


@dataclass
class _Debounce:
    """Fail-safe raw->applied debounce for a float/E-stop input."""

    raise_ms: int
    clear_ms: int
    raw: bool = False
    applied: bool = False
    pending_since: datetime | None = None

    def set_raw(self, raw: bool, now: datetime) -> None:
        if raw != self.raw:
            self.raw = raw
            self.pending_since = now

    def evaluate(self, now: datetime) -> bool:
        """Advance the debouncer; return True when the applied state changed."""
        if self.raw == self.applied:
            self.pending_since = None
            return False
        if self.pending_since is None:
            self.pending_since = now
        elapsed_ms = (now - self.pending_since).total_seconds() * 1000.0
        threshold = self.raise_ms if self.raw else self.clear_ms
        if elapsed_ms + 1e-6 >= threshold:
            self.applied = self.raw
            self.pending_since = None
            return True
        return False


class SimulatorEngine:
    """Reference device state machine implementing docs/05 schema 1 for H0."""

    def __init__(
        self,
        *,
        device_id: str = DEFAULT_DEVICE_ID,
        site_id: str = DEFAULT_SITE_ID,
        clock: Callable[[], datetime] | None = None,
        initial_mode: str = "MANUAL",
        clock_synced: bool = True,
        boot_id: str | None = None,
        rssi_dbm: int = -66,
        event_id_factory: Callable[[], str] | None = None,
    ) -> None:
        if initial_mode not in ("AUTO", "MANUAL"):
            raise ValueError("initial_mode must be AUTO or MANUAL")
        if boot_id is None:
            boot_id = secrets.token_hex(4)
        if len(boot_id) != 8:
            raise ValueError("boot_id must be 8 hex chars")
        int(boot_id, 16)

        self.device_id = device_id
        self.site_id = site_id
        self._clock: Callable[[], datetime] = clock or (lambda: datetime.now(timezone.utc))
        self._event_id_factory = event_id_factory or (lambda: str(uuid.uuid4()))

        now = self._norm(self._clock())
        self._boot_wall = now
        self._now = now
        self._last_accrual = now
        self.boot_id = boot_id
        self._seq = 0
        self._last_seq = 0
        self._last_uptime_ms = 0
        self._rssi_dbm = rssi_dbm

        # -- config / mode ---------------------------------------------------------
        self._config: dict[str, Any] = default_config()
        self._config_version = DEFAULT_CONFIG_VERSION
        self._config_hash = DEFAULT_CONFIG_HASH
        self.mode = initial_mode
        self._prev_mode = initial_mode

        # -- scenarios / raw inputs -------------------------------------------------
        cfg_safety = self._config["safety"]
        self._rain = _Debounce(
            raise_ms=cfg_safety["float_debounce_ms"],
            clear_ms=FLOAT_CLEAR_MS,
        )
        self._sump = _Debounce(
            raise_ms=cfg_safety["float_debounce_ms"],
            clear_ms=FLOAT_CLEAR_MS,
        )
        self._estop = _Debounce(
            raise_ms=cfg_safety["estop_debounce_ms"],
            clear_ms=cfg_safety["estop_debounce_ms"],
        )
        self._dht_fault_raw = False
        self._soil3_fault_raw = False
        self._expander_fault = False
        self._clock_synced = bool(clock_synced)
        self._tank_temp_base = BASE_TANK_TEMP_C

        # -- alarms / timers --------------------------------------------------------
        self._alarms: set[str] = set()
        self._dht_invalid_since: datetime | None = None
        self._dht_valid_since: datetime | None = None
        self._soil_invalid_since: datetime | None = None
        self._soil_valid_since: datetime | None = None
        self._clock_unsynced_since: datetime | None = None if self._clock_synced else now
        self._temp_high_since: datetime | None = None
        self._temp_high_clear_since: datetime | None = None
        self._temp_low_since: datetime | None = None
        self._temp_low_clear_since: datetime | None = None

        # -- runtime counters / actuators -------------------------------------------
        self._day = local_day(now)
        self._runtime: dict[str, float] = {
            "irrigation.1": 0.0,
            "irrigation.2": 0.0,
            "irrigation.3": 0.0,
            "irrigation.4": 0.0,
            "mist": 0.0,
        }
        self._cooldown_until: dict[str, datetime | None] = {
            "irrigation.1": None,
            "irrigation.2": None,
            "irrigation.3": None,
            "irrigation.4": None,
            "mist": None,
        }
        self._runs: dict[int, _Run | None] = {1: None, 2: None, 3: None, 4: None}
        self._mist_run: _Run | None = None
        self._return_on = True
        self._return_pause_until: datetime | None = None
        self._aerator_pause_until: datetime | None = None

        # -- emission bookkeeping ----------------------------------------------------
        self._outbox: list[dict[str, Any]] = []
        self._last_ack: dict[str, dict[str, Any]] = {}
        self._dirty_important = False
        self._last_publish = now
        self._last_retain = now

        # Boot: event + immediate retained state (both consume seq 1 and 2).
        self._emit_event(
            now,
            "boot",
            data={"reset_cause": "power_on", "mode": self.mode},
        )
        self._dirty_important = True
        self._flush_state(now, allow_periodic=False)

    # -------------------------------------------------------------------------
    # clock / outbox plumbing
    # -------------------------------------------------------------------------
    @staticmethod
    def _norm(dt: datetime) -> datetime:
        return _normalize(dt)

    def _now_clock(self) -> datetime:
        return self._norm(self._clock())

    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def _ts(self, now: datetime) -> str | None:
        return iso_z(now) if self._clock_synced else None

    def drain_outbox(self) -> list[dict[str, Any]]:
        """Return and clear all queued outgoing messages."""
        items = self._outbox
        self._outbox = []
        return items

    def _queue(self, channel: str, payload: dict[str, Any], *, retain: bool, qos: int) -> None:
        self._outbox.append(
            {"channel": channel, "payload": payload, "retain": retain, "qos": qos}
        )

    def _uptime_ms(self, now: datetime) -> int:
        elapsed = max(0, int(round((now - self._boot_wall).total_seconds() * 1000.0)))
        return max(self._last_uptime_ms, elapsed)

    def _emit_event(
        self,
        now: datetime,
        event_type: str,
        *,
        severity: str | None = None,
        code: str | None = None,
        target: str | None = None,
        cmd_id: str | None = None,
        reason_code: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> None:
        payload = {
            "schema": SCHEMA_VERSION,
            "event_id": self._event_id_factory(),
            "source": SOURCE,
            "device_id": self.device_id,
            "boot_id": self.boot_id,
            "seq": self._next_seq(),
            "ts_utc": self._ts(now),
            "type": event_type,
            "severity": severity,
            "code": code,
            "target": target,
            "cmd_id": cmd_id,
            "reason_code": reason_code,
            "data": data or {},
        }
        self._queue("events", payload, retain=False, qos=1)

    def _emit_ack(
        self,
        now: datetime,
        cmd_id: str,
        status: str,
        reason_code: str | None = None,
        *,
        record: bool = True,
    ) -> None:
        payload = {
            "schema": SCHEMA_VERSION,
            "device_id": self.device_id,
            "cmd_id": cmd_id,
            "status": status,
            "reason_code": reason_code,
            "ts_utc": self._ts(now),
        }
        if record:
            self._last_ack[cmd_id] = copy.deepcopy(payload)
            if len(self._last_ack) > 512:
                # Drop the oldest entries (dict preserves insertion order).
                for old in list(self._last_ack.keys())[: len(self._last_ack) - 512]:
                    del self._last_ack[old]
        self._queue("ack", payload, retain=False, qos=1)

    def _emit_config_ack(
        self,
        now: datetime,
        *,
        attempted_version: int,
        status: str,
        reason_code: str | None,
    ) -> None:
        payload = {
            "schema": SCHEMA_VERSION,
            "device_id": self.device_id,
            "attempted_version": attempted_version,
            "status": status,
            "reason_code": reason_code,
            "applied_version": self._config_version,
            "applied_hash": self._config_hash,
            "ts_utc": self._ts(now),
        }
        self._queue("config_ack", payload, retain=False, qos=1)

    def _emit_state(self, now: datetime, *, retain: bool) -> None:
        seq = self._next_seq()
        state = self._make_state(now, seq)
        assert_state_invariants(state)  # never emit an invalid snapshot
        self._last_seq = seq
        self._last_uptime_ms = max(
            self._last_uptime_ms,
            max(0, int(round((now - self._boot_wall).total_seconds() * 1000.0))),
        )
        self._queue("state", state, retain=retain, qos=1 if retain else 0)
        self._last_publish = now
        if retain:
            self._last_retain = now

    def _flush_state(self, now: datetime, *, allow_periodic: bool) -> None:
        if self._dirty_important:
            self._dirty_important = False
            self._emit_state(now, retain=True)
            return
        if not allow_periodic:
            return
        publish_s = self._config["sampling"]["state_publish_s"]
        retain_s = self._config["sampling"]["state_retain_s"]
        if (now - self._last_retain).total_seconds() + 1e-6 >= retain_s:
            self._emit_state(now, retain=True)
        elif (now - self._last_publish).total_seconds() + 1e-6 >= publish_s:
            self._emit_state(now, retain=False)

    # -------------------------------------------------------------------------
    # snapshot building
    # -------------------------------------------------------------------------
    def build_state(self, now: datetime | None = None) -> dict[str, Any]:
        """Return the current full state snapshot without consuming a seq."""
        snap_now = self._now if now is None else self._norm(now)
        return self._make_state(snap_now, self._last_seq)

    def _soil_items(self) -> list[dict[str, Any]]:
        out = []
        for zone, raw, pct in BASE_SOIL:
            if zone == 3 and self._soil3_fault_raw:
                out.append({"zone": 3, "raw": 0, "pct": 0, "valid": False})
            else:
                out.append({"zone": zone, "raw": raw, "pct": pct, "valid": True})
        return out

    def _soil_valid(self, zone: int) -> bool:
        if zone == 3 and self._soil3_fault_raw:
            return False
        return True

    def _soil_pct(self, zone: int) -> float:
        for z, _raw, pct in BASE_SOIL:
            if z == zone:
                return 0.0 if (zone == 3 and self._soil3_fault_raw) else float(pct)
        raise KeyError(zone)

    def _air_valid(self) -> bool:
        return not self._dht_fault_raw

    def _air_rh(self) -> float:
        return AIR_RH_PCT

    def _tank_temp_reading(self) -> float:
        offset = float(self._config["tank_temp"]["offset_c"])
        return round(self._tank_temp_base + offset, 1)

    def _runtime_key(self, zone: int) -> str:
        return f"irrigation.{zone}"

    def _runtime_report(self, key: str) -> int:
        return int(math.floor(self._runtime[key] + 1e-6))

    def _remaining_s(self, end_at: datetime, now: datetime) -> int:
        rem = (end_at - now).total_seconds()
        if rem <= 0:
            return 0
        return int(math.ceil(rem - 1e-9))

    def _livestock_mode(self) -> str:
        return self._config["site"]["livestock_mode"]

    def _make_state(self, now: datetime, seq: int) -> dict[str, Any]:
        sensors = self._build_sensors()
        actuators = self._build_actuators(now)
        return {
            "schema": SCHEMA_VERSION,
            "source": SOURCE,
            "device_id": self.device_id,
            "hardware_rev": HARDWARE_REV,
            "fw": FIRMWARE,
            "boot_id": self.boot_id,
            "seq": seq,
            "ts_utc": self._ts(now),
            "uptime_ms": self._uptime_ms(now),
            "clock_synced": self._clock_synced,
            "day": self._day,
            "mode": self.mode,
            "livestock_mode": self._livestock_mode(),
            "config_version": self._config_version,
            "config_hash": self._config_hash,
            "wifi": {"rssi_dbm": self._rssi_dbm},
            "sensors": sensors,
            "actuators": actuators,
            "alarms": sorted(self._alarms),
        }

    def _build_sensors(self) -> dict[str, Any]:
        if self._air_valid():
            air = {"temp_c": AIR_TEMP_C, "rh_pct": AIR_RH_PCT, "valid": True}
        else:
            air = {"temp_c": None, "rh_pct": None, "valid": False}
        valid_expander = not self._expander_fault
        return {
            "soil": self._soil_items(),
            "air": air,
            "tank_water": {"temp_c": self._tank_temp_reading(), "valid": True},
            "rain_tank": {"low": self._rain.applied, "valid": True},
            "sump": {"low": self._sump.applied, "valid": valid_expander},
            "estop": {"engaged": self._estop.applied, "valid": valid_expander},
            "ir": [
                {"zone": z, "detected": False, "valid": True} for z in (1, 2, 3, 4)
            ],
        }

    def _build_actuators(self, now: datetime) -> dict[str, Any]:
        irr = []
        for z in (1, 2, 3, 4):
            run = self._runs[z]
            runtime = self._runtime_report(self._runtime_key(z))
            if run is not None:
                rem = max(1, self._remaining_s(run.end_at, now))
                irr.append(
                    {
                        "zone": z,
                        "on": True,
                        "source": run.source,
                        "remaining_s": rem,
                        "today_runtime_s": runtime,
                        "blocked_by": None,
                    }
                )
            else:
                irr.append(
                    {
                        "zone": z,
                        "on": False,
                        "source": "off",
                        "remaining_s": 0,
                        "today_runtime_s": runtime,
                        "blocked_by": self._state_block_irrigation(z),
                    }
                )
        mist_run = self._mist_run
        if mist_run is not None:
            mist = {
                "on": True,
                "source": mist_run.source,
                "remaining_s": max(1, self._remaining_s(mist_run.end_at, now)),
                "today_runtime_s": self._runtime_report("mist"),
                "blocked_by": None,
            }
        else:
            mist = {
                "on": False,
                "source": "off",
                "remaining_s": 0,
                "today_runtime_s": self._runtime_report("mist"),
                "blocked_by": self._state_block_mist(),
            }

        ret_block = self._state_block_return()
        if self._return_on:
            ret = {
                "on": True,
                "source": "maintenance" if self.mode == "MAINTENANCE" else "auto",
                "remaining_s": 0,
                "blocked_by": None,
            }
        else:
            if self._return_pause_until is not None:
                rem = max(1, self._remaining_s(self._return_pause_until, now))
            else:
                rem = 0
            ret = {
                "on": False,
                "source": "off",
                "remaining_s": rem,
                "blocked_by": ret_block,
            }

        aer_paused = self._aerator_pause_until is not None
        if aer_paused:
            aer = {
                "on": False,
                "paused": True,
                "remaining_s": max(1, self._remaining_s(self._aerator_pause_until, now)),
            }
        else:
            aer = {"on": True, "paused": False, "remaining_s": 0}

        return {"irrigation": irr, "mist": mist, "return_pump": ret, "aerator": aer}

    # -------------------------------------------------------------------------
    # block computation (doc 05 §4.2/§4.3)
    # -------------------------------------------------------------------------
    def _high_block_irrigation(self) -> str | None:
        if self._expander_fault:
            return "IO_EXPANDER_FAULT"
        if self._estop.applied:
            return "E_STOP_ENGAGED"
        if self._rain.applied:
            return "LOW_RAIN_WATER"
        return None

    def _high_block_mist(self) -> str | None:
        if self._expander_fault:
            return "IO_EXPANDER_FAULT"
        if self._estop.applied:
            return "E_STOP_ENGAGED"
        return None

    def _state_block_irrigation(self, zone: int) -> str | None:
        high = self._high_block_irrigation()
        if high is not None:
            return high
        if not self._soil_valid(zone):
            return "SENSOR_INVALID"
        cap = zone_cfg(self._config, zone)["max_runtime_per_day_s"]
        if self._runtime_report(self._runtime_key(zone)) >= cap:
            return "DAILY_LIMIT"
        return None

    def _manual_block_irrigation(self, zone: int) -> str | None:
        """Manual runs ignore SENSOR_INVALID and cooldown; other blocks apply."""
        high = self._high_block_irrigation()
        if high is not None:
            return high
        cap = zone_cfg(self._config, zone)["max_runtime_per_day_s"]
        if self._runtime_report(self._runtime_key(zone)) >= cap:
            return "DAILY_LIMIT"
        return None

    def _state_block_mist(self) -> str | None:
        high = self._high_block_mist()
        if high is not None:
            return high
        if not self._air_valid():
            return "DHT_INVALID"
        if self._runtime_report("mist") >= self._config["mist"]["max_runtime_per_day_s"]:
            return "DAILY_LIMIT"
        return None

    def _manual_block_mist(self) -> str | None:
        high = self._high_block_mist()
        if high is not None:
            return high
        if not self._air_valid():
            return "DHT_INVALID"
        if self._runtime_report("mist") >= self._config["mist"]["max_runtime_per_day_s"]:
            return "DAILY_LIMIT"
        return None

    def _state_block_return(self) -> str | None:
        if self._expander_fault:
            return "IO_EXPANDER_FAULT"
        if self._estop.applied:
            return "E_STOP_ENGAGED"
        if self._sump.applied:
            return "SUMP_LOW"
        return None

    # -------------------------------------------------------------------------
    # alarms
    # -------------------------------------------------------------------------
    @staticmethod
    def _elapsed_ge(since: datetime | None, now: datetime, seconds: float) -> bool:
        if since is None:
            return False
        return (now - since).total_seconds() + 1e-6 >= seconds

    def _raise_alarm(self, now: datetime, code: str, data: dict[str, Any]) -> None:
        if code in self._alarms:
            return
        self._alarms.add(code)
        self._dirty_important = True
        self._emit_event(
            now,
            "alarm.raised",
            severity=ALARM_SEVERITY[code],
            code=code,
            data=data,
        )

    def _clear_alarm(self, now: datetime, code: str, data: dict[str, Any]) -> None:
        if code not in self._alarms:
            return
        self._alarms.discard(code)
        self._dirty_important = True
        self._emit_event(
            now,
            "alarm.cleared",
            severity=ALARM_SEVERITY[code],
            code=code,
            data=data,
        )

    # -------------------------------------------------------------------------
    # runtime accrual and actuator transitions
    # -------------------------------------------------------------------------
    def _accrue(self, now: datetime) -> None:
        """Add on-time to today's counters up to ``now`` (capped by run end / local midnight)."""
        start_ref = self._last_accrual
        if self._clock_synced:
            midnight = _day_start_utc(self._day)
            if midnight > start_ref:
                start_ref = midnight
        for z in (1, 2, 3, 4):
            run = self._runs[z]
            if run is None:
                continue
            until = min(now, run.end_at)
            dt = (until - start_ref).total_seconds()
            if dt > 0:
                self._runtime[self._runtime_key(z)] += dt
        mrun = self._mist_run
        if mrun is not None:
            until = min(now, mrun.end_at)
            dt = (until - start_ref).total_seconds()
            if dt > 0:
                self._runtime["mist"] += dt
        self._last_accrual = now

    def _start_zone_run(
        self,
        now: datetime,
        zone: int,
        source: str,
        duration_s: int,
        reason: str,
        cmd_id: str | None = None,
    ) -> None:
        self._runs[zone] = _Run(
            source=source,
            cmd_id=cmd_id,
            started_at=now,
            end_at=now + timedelta(seconds=duration_s),
            duration_s=duration_s,
        )
        self._dirty_important = True
        self._emit_event(
            now,
            "actuator.started",
            target=f"irrigation.zone.{zone}",
            cmd_id=cmd_id,
            data={"source": source, "reason": reason},
        )

    def _start_mist_run(
        self,
        now: datetime,
        source: str,
        duration_s: int,
        reason: str,
        cmd_id: str | None = None,
    ) -> None:
        self._mist_run = _Run(
            source=source,
            cmd_id=cmd_id,
            started_at=now,
            end_at=now + timedelta(seconds=duration_s),
            duration_s=duration_s,
        )
        self._dirty_important = True
        self._emit_event(
            now,
            "actuator.started",
            target="mist",
            cmd_id=cmd_id,
            data={"source": source, "reason": reason},
        )

    def _stop_zone_run(
        self,
        now: datetime,
        zone: int,
        reason: str,
        *,
        outcome: str | None = None,
        fail_code: str | None = None,
    ) -> None:
        run = self._runs.get(zone)
        if run is None:
            return
        self._runs[zone] = None
        if outcome is None:
            if reason.startswith("safe_block:"):
                outcome, fail_code = "failed", reason.split(":", 1)[1]
            elif reason == "mode_changed":
                outcome, fail_code = "failed", "MODE_NOT_ALLOWED"
            else:
                outcome = "completed"
        effective = min(now, run.end_at) if reason == "duration_elapsed" else now
        runtime_s = max(0, int(round((effective - run.started_at).total_seconds())))
        cfg = zone_cfg(self._config, zone)
        key = self._runtime_key(zone)
        self._cooldown_until[key] = effective + timedelta(seconds=cfg["cooldown_s"])
        self._dirty_important = True
        target = f"irrigation.zone.{zone}"
        self._emit_event(
            now,
            "actuator.stopped",
            target=target,
            cmd_id=run.cmd_id,
            data={"source": run.source, "reason": reason, "runtime_s": runtime_s},
        )
        if run.cmd_id is not None:
            if outcome == "completed":
                self._emit_event(
                    now,
                    "actuator.completed",
                    target=target,
                    cmd_id=run.cmd_id,
                    data={"runtime_s": runtime_s},
                )
                self._emit_ack(now, run.cmd_id, "completed", None)
            else:
                self._emit_ack(now, run.cmd_id, "failed", fail_code or "INTERNAL")

    def _stop_mist_run(
        self,
        now: datetime,
        reason: str,
        *,
        outcome: str | None = None,
        fail_code: str | None = None,
    ) -> None:
        run = self._mist_run
        if run is None:
            return
        self._mist_run = None
        if outcome is None:
            if reason.startswith("safe_block:"):
                outcome, fail_code = "failed", reason.split(":", 1)[1]
            elif reason == "mode_changed":
                outcome, fail_code = "failed", "MODE_NOT_ALLOWED"
            else:
                outcome = "completed"
        effective = min(now, run.end_at) if reason == "duration_elapsed" else now
        runtime_s = max(0, int(round((effective - run.started_at).total_seconds())))
        cfg = self._config["mist"]
        self._cooldown_until["mist"] = effective + timedelta(seconds=cfg["cooldown_s"])
        self._dirty_important = True
        self._emit_event(
            now,
            "actuator.stopped",
            target="mist",
            cmd_id=run.cmd_id,
            data={"source": run.source, "reason": reason, "runtime_s": runtime_s},
        )
        if run.cmd_id is not None:
            if outcome == "completed":
                self._emit_event(
                    now,
                    "actuator.completed",
                    target="mist",
                    cmd_id=run.cmd_id,
                    data={"runtime_s": runtime_s},
                )
                self._emit_ack(now, run.cmd_id, "completed", None)
            else:
                self._emit_ack(now, run.cmd_id, "failed", fail_code or "INTERNAL")

    def _stop_return_pump(self, now: datetime, reason: str, cmd_id: str | None = None) -> None:
        if not self._return_on:
            return
        prev_source = "maintenance" if self.mode == "MAINTENANCE" else "auto"
        self._return_on = False
        self._dirty_important = True
        self._emit_event(
            now,
            "actuator.stopped",
            target="return_pump",
            cmd_id=cmd_id,
            data={"source": prev_source, "reason": reason, "runtime_s": 0},
        )

    def _start_return_pump(self, now: datetime, reason: str) -> None:
        if self._return_on:
            return
        self._return_on = True
        self._dirty_important = True
        source = "maintenance" if self.mode == "MAINTENANCE" else "auto"
        self._emit_event(
            now,
            "actuator.started",
            target="return_pump",
            data={"source": source, "reason": reason},
        )

    def _reconcile_return_pump(self, now: datetime, *, start_reason: str = "block_cleared") -> None:
        if self._return_pause_until is not None and (
            self.mode != "MAINTENANCE" or self._livestock_mode() != "model"
        ):
            self._return_pause_until = None
            self._dirty_important = True
        blocked = self._state_block_return()
        paused = self._return_pause_until is not None
        if blocked is not None or paused:
            if self._return_on:
                reason = f"safe_block:{blocked}" if blocked is not None else "maintenance_pause"
                self._stop_return_pump(now, reason)
            return
        if not self._return_on:
            self._start_return_pump(now, start_reason)

    def _clear_aerator_pause(
        self, now: datetime, reason: str, cmd_id: str | None = None
    ) -> bool:
        if self._aerator_pause_until is None:
            return False
        self._aerator_pause_until = None
        self._dirty_important = True
        self._emit_event(
            now,
            "actuator.started",
            target="aerator",
            cmd_id=cmd_id,
            data={"source": "maintenance", "reason": reason},
        )
        return True

    def _reconcile_aerator(self, now: datetime) -> None:
        if self._aerator_pause_until is not None and (
            self.mode != "MAINTENANCE" or self._livestock_mode() != "model"
        ):
            self._clear_aerator_pause(now, "resume")

    def _update_pauses(self, now: datetime) -> str:
        """Expire bounded maintenance pauses; return the return-pump resume reason."""
        resume_reason = "block_cleared"
        if self._aerator_pause_until is not None and now >= self._aerator_pause_until:
            self._aerator_pause_until = None
            self._dirty_important = True
            self._emit_event(
                now,
                "actuator.started",
                target="aerator",
                data={"source": "maintenance", "reason": "pause_expired"},
            )
        if self._return_pause_until is not None and now >= self._return_pause_until:
            self._return_pause_until = None
            resume_reason = "pause_expired"
            self._dirty_important = True
        return resume_reason

    def _update_run_deadlines(self, now: datetime) -> None:
        for z in (1, 2, 3, 4):
            run = self._runs[z]
            if run is not None and now >= run.end_at:
                self._stop_zone_run(now, z, "duration_elapsed")
        mrun = self._mist_run
        if mrun is not None and now >= mrun.end_at:
            self._stop_mist_run(now, "duration_elapsed")

    def _enforce_blocks(self, now: datetime) -> None:
        """Safety net: a block must never coexist with an active actuator."""
        for z in (1, 2, 3, 4):
            run = self._runs[z]
            if run is None:
                continue
            blk = self._high_block_irrigation()
            if blk is None and run.source != "manual" and not self._soil_valid(z):
                blk = "SENSOR_INVALID"
            if blk is not None:
                self._stop_zone_run(now, z, f"safe_block:{blk}")
        mrun = self._mist_run
        if mrun is not None:
            blk = self._high_block_mist()
            if blk is None and not self._air_valid():
                blk = "DHT_INVALID"
            if blk is not None:
                self._stop_mist_run(now, f"safe_block:{blk}")

    # -------------------------------------------------------------------------
    # timed alarms (DHT, soil, tank temp, clock)
    # -------------------------------------------------------------------------
    def _update_timed_alarms(self, now: datetime) -> None:
        # DHT_FAULT: 3 consecutive invalid samples at sensor_ms cadence; clear after 3 valid.
        dht_threshold = DHT_SAMPLE_COUNT * self._config["sampling"]["sensor_ms"] / 1000.0
        if self._dht_fault_raw:
            self._dht_valid_since = None
            if self._dht_invalid_since is None:
                self._dht_invalid_since = now
            if "DHT_FAULT" not in self._alarms and self._elapsed_ge(
                self._dht_invalid_since, now, dht_threshold
            ):
                self._raise_alarm(now, "DHT_FAULT", {"consecutive_failures": DHT_SAMPLE_COUNT})
        else:
            self._dht_invalid_since = None
            if "DHT_FAULT" in self._alarms:
                if self._dht_valid_since is None:
                    self._dht_valid_since = now
                if self._elapsed_ge(self._dht_valid_since, now, dht_threshold):
                    self._clear_alarm(now, "DHT_FAULT", {"consecutive_valid": DHT_SAMPLE_COUNT})
            else:
                self._dht_valid_since = None

        # SOIL_SENSOR_FAULT: any zone invalid >= 30 s; clear when all valid for 10 s.
        invalid_zones = [z for z in (1, 2, 3, 4) if not self._soil_valid(z)]
        if invalid_zones:
            self._soil_valid_since = None
            if self._soil_invalid_since is None:
                self._soil_invalid_since = now
            if "SOIL_SENSOR_FAULT" not in self._alarms and self._elapsed_ge(
                self._soil_invalid_since, now, SOIL_ALARM_RAISE_S
            ):
                self._raise_alarm(now, "SOIL_SENSOR_FAULT", {"zones": invalid_zones})
        else:
            self._soil_invalid_since = None
            if "SOIL_SENSOR_FAULT" in self._alarms:
                if self._soil_valid_since is None:
                    self._soil_valid_since = now
                if self._elapsed_ge(self._soil_valid_since, now, SOIL_ALARM_CLEAR_S):
                    self._clear_alarm(now, "SOIL_SENSOR_FAULT", {"zones": []})
            else:
                self._soil_valid_since = None

        # TANK_TEMP_HIGH / LOW: 10 s persistence, 0.5 C hysteresis.
        temp = self._tank_temp_reading()
        tt = self._config["tank_temp"]
        min_c, max_c = float(tt["min_c"]), float(tt["max_c"])
        ctx = {"temp_c": temp, "min_c": tt["min_c"], "max_c": tt["max_c"]}
        if "TANK_TEMP_HIGH" in self._alarms:
            if temp < max_c - TANK_HYSTERESIS_C:
                if self._temp_high_clear_since is None:
                    self._temp_high_clear_since = now
                if self._elapsed_ge(self._temp_high_clear_since, now, TANK_ALARM_S):
                    self._clear_alarm(now, "TANK_TEMP_HIGH", ctx)
                    self._temp_high_clear_since = None
            else:
                self._temp_high_clear_since = None
        else:
            self._temp_high_clear_since = None
            if temp > max_c:
                if self._temp_high_since is None:
                    self._temp_high_since = now
                if self._elapsed_ge(self._temp_high_since, now, TANK_ALARM_S):
                    self._raise_alarm(now, "TANK_TEMP_HIGH", ctx)
                    self._temp_high_since = None
            else:
                self._temp_high_since = None

        if "TANK_TEMP_LOW" in self._alarms:
            if temp > min_c + TANK_HYSTERESIS_C:
                if self._temp_low_clear_since is None:
                    self._temp_low_clear_since = now
                if self._elapsed_ge(self._temp_low_clear_since, now, TANK_ALARM_S):
                    self._clear_alarm(now, "TANK_TEMP_LOW", ctx)
                    self._temp_low_clear_since = None
            else:
                self._temp_low_clear_since = None
        else:
            self._temp_low_clear_since = None
            if temp < min_c:
                if self._temp_low_since is None:
                    self._temp_low_since = now
                if self._elapsed_ge(self._temp_low_since, now, TANK_ALARM_S):
                    self._raise_alarm(now, "TANK_TEMP_LOW", ctx)
                    self._temp_low_since = None
            else:
                self._temp_low_since = None

        # CLOCK_UNSYNCED: warning when not synced > 30 s after boot/unsync; clears on sync.
        if self._clock_synced:
            self._clock_unsynced_since = None
            if "CLOCK_UNSYNCED" in self._alarms:
                self._clear_alarm(now, "CLOCK_UNSYNCED", {"clock_synced": True})
        else:
            if self._clock_unsynced_since is None:
                self._clock_unsynced_since = now
            if "CLOCK_UNSYNCED" not in self._alarms and self._elapsed_ge(
                self._clock_unsynced_since, now, CLOCK_ALARM_AFTER_S
            ):
                self._raise_alarm(now, "CLOCK_UNSYNCED", {"clock_synced": False})

    # -------------------------------------------------------------------------
    # applied-condition handlers
    # -------------------------------------------------------------------------
    def _on_rain_low_changed(self, now: datetime) -> None:
        if self._rain.applied:
            for z in (1, 2, 3, 4):
                if self._runs[z] is not None:
                    self._stop_zone_run(now, z, "safe_block:LOW_RAIN_WATER")
            self._raise_alarm(now, "LOW_RAIN_WATER", {"rain_tank_low": True})
        else:
            self._clear_alarm(now, "LOW_RAIN_WATER", {"rain_tank_low": False})

    def _on_sump_low_changed(self, now: datetime) -> None:
        if self._sump.applied:
            if self._return_on:
                self._stop_return_pump(now, "safe_block:SUMP_LOW")
            self._raise_alarm(now, "SUMP_LOW", {"sump_low": True})
        else:
            self._clear_alarm(now, "SUMP_LOW", {"sump_low": False})

    def _on_estop_changed(self, now: datetime) -> None:
        if self._estop.applied:
            self._stop_return_pump(now, "safe_block:E_STOP_ENGAGED")
            for z in (1, 2, 3, 4):
                if self._runs[z] is not None:
                    self._stop_zone_run(now, z, "safe_block:E_STOP_ENGAGED")
            if self._mist_run is not None:
                self._stop_mist_run(now, "safe_block:E_STOP_ENGAGED")
            # Fail-safe: aerator is forced ON; a maintenance pause is cleared.
            self._clear_aerator_pause(now, "estop_fail_safe")
            self._raise_alarm(now, "E_STOP_ENGAGED", {"estop": True})
        else:
            self._clear_alarm(now, "E_STOP_ENGAGED", {"estop": False})

    def _on_expander_fault_changed(self, now: datetime, active: bool) -> None:
        if active:
            self._stop_return_pump(now, "safe_block:IO_EXPANDER_FAULT")
            for z in (1, 2, 3, 4):
                if self._runs[z] is not None:
                    self._stop_zone_run(now, z, "safe_block:IO_EXPANDER_FAULT")
            if self._mist_run is not None:
                self._stop_mist_run(now, "safe_block:IO_EXPANDER_FAULT")
            self._clear_aerator_pause(now, "expander_fail_safe")
            self._return_pause_until = None
            self._raise_alarm(now, "IO_EXPANDER_FAULT", {"expander_fault": True})
        else:
            self._clear_alarm(now, "IO_EXPANDER_FAULT", {"expander_fault": False})

    # -------------------------------------------------------------------------
    # AUTO rules
    # -------------------------------------------------------------------------
    def _run_auto_rules(self, now: datetime) -> None:
        for z in (1, 2, 3, 4):
            cfg = zone_cfg(self._config, z)
            key = self._runtime_key(z)
            run = self._runs[z]
            if run is not None:
                if (
                    run.source == "auto"
                    and self._soil_valid(z)
                    and self._soil_pct(z) >= cfg["off_above_pct"]
                ):
                    self._stop_zone_run(now, z, "threshold_reached")
                continue
            if not cfg["enabled"] or not self._soil_valid(z):
                continue
            if self._high_block_irrigation() is not None:
                continue
            if self._runtime_report(key) >= cfg["max_runtime_per_day_s"]:
                continue
            cd = self._cooldown_until[key]
            if cd is not None and now < cd:
                continue
            if self._soil_pct(z) < cfg["on_below_pct"]:
                self._start_zone_run(now, z, "auto", cfg["max_run_s"], "soil_dry")

        mcfg = self._config["mist"]
        mrun = self._mist_run
        if mrun is not None:
            if (
                mrun.source == "auto"
                and self._air_valid()
                and self._air_rh() >= mcfg["off_above_rh"]
            ):
                self._stop_mist_run(now, "threshold_reached")
            return
        if not mcfg["enabled"] or not self._air_valid():
            return
        if self._high_block_mist() is not None:
            return
        if self._runtime_report("mist") >= mcfg["max_runtime_per_day_s"]:
            return
        cd = self._cooldown_until["mist"]
        if cd is not None and now < cd:
            return
        if self._air_rh() < mcfg["on_below_rh"]:
            self._start_mist_run(now, "auto", mcfg["max_run_s"], "low_humidity")

    # -------------------------------------------------------------------------
    # time step / tick
    # -------------------------------------------------------------------------
    def _step(self, now: datetime) -> None:
        now = self._norm(now)
        self._now = now

        # 1. local day rollover resets today's runtime counters.
        if self._clock_synced:
            day = local_day(now)
            if day != self._day:
                self._day = day
                for key in self._runtime:
                    self._runtime[key] = 0.0
                self._dirty_important = True

        # 2. accrue run time for currently active actuators.
        self._accrue(now)

        # 3. raw->applied debounce for floats and E-stop.
        if self._rain.evaluate(now):
            self._on_rain_low_changed(now)
        if self._sump.evaluate(now):
            self._on_sump_low_changed(now)
        if self._estop.evaluate(now):
            self._on_estop_changed(now)

        # 4. timed alarms and their clear hysteresis.
        self._update_timed_alarms(now)

        # 5. bounded maintenance pauses.
        resume_reason = self._update_pauses(now)

        # 6. timed run completions.
        self._update_run_deadlines(now)

        # 7. safety net: blocks always win over active outputs.
        self._enforce_blocks(now)

        # 8. aquaponics defaults.
        self._reconcile_return_pump(now, start_reason=resume_reason)
        self._reconcile_aerator(now)

        # 9. automatic rules.
        if self.mode == "AUTO" and self._clock_synced:
            self._run_auto_rules(now)

    def on_tick(self, now: datetime | None = None) -> list[dict[str, Any]]:
        """Advance timers/auto rules to ``now`` and emit due periodic/retained state."""
        ts = self._now_clock() if now is None else self._norm(now)
        start = len(self._outbox)
        self._step(ts)
        self._flush_state(ts, allow_periodic=True)
        return self._outbox[start:]

    def _finish_mutation(self, now: datetime, start: int) -> list[dict[str, Any]]:
        self._flush_state(now, allow_periodic=False)
        return self._outbox[start:]

    # -------------------------------------------------------------------------
    # scenario toggles (hotkeys / control API)
    # -------------------------------------------------------------------------
    def _begin_toggle(self) -> tuple[datetime, int]:
        now = self._now_clock()
        start = len(self._outbox)
        self._step(now)
        return now, start

    def toggle_rain_low(self) -> list[dict[str, Any]]:
        now, start = self._begin_toggle()
        self._rain.set_raw(not self._rain.raw, now)
        self._step(now)
        return self._finish_mutation(now, start)

    def toggle_sump_low(self) -> list[dict[str, Any]]:
        now, start = self._begin_toggle()
        self._sump.set_raw(not self._sump.raw, now)
        self._step(now)
        return self._finish_mutation(now, start)

    def toggle_estop(self) -> list[dict[str, Any]]:
        now, start = self._begin_toggle()
        self._estop.set_raw(not self._estop.raw, now)
        self._step(now)
        return self._finish_mutation(now, start)

    def toggle_dht_fault(self) -> list[dict[str, Any]]:
        now, start = self._begin_toggle()
        fault = not self._dht_fault_raw
        self._dht_fault_raw = fault
        if fault:
            if self._mist_run is not None:
                self._stop_mist_run(now, "safe_block:DHT_INVALID")
            self._dht_invalid_since = now
            self._dht_valid_since = None
        else:
            self._dht_invalid_since = None
            if "DHT_FAULT" in self._alarms:
                self._dht_valid_since = now
            else:
                self._dht_valid_since = None
        self._dirty_important = True
        self._step(now)
        return self._finish_mutation(now, start)

    def toggle_soil_fault(self) -> list[dict[str, Any]]:
        """Toggle soil sensor 3 invalid (immediate raw/pct/valid change)."""
        now, start = self._begin_toggle()
        fault = not self._soil3_fault_raw
        self._soil3_fault_raw = fault
        if fault:
            if self._soil_invalid_since is None:
                self._soil_invalid_since = now
            self._soil_valid_since = None
            run = self._runs[3]
            if run is not None and run.source == "auto":
                self._stop_zone_run(now, 3, "safe_block:SENSOR_INVALID")
            # A manual run on zone 3 remains allowed (SAFE-09).
        else:
            self._soil_invalid_since = None
            if "SOIL_SENSOR_FAULT" in self._alarms:
                self._soil_valid_since = now
            else:
                self._soil_valid_since = None
        self._dirty_important = True
        self._step(now)
        return self._finish_mutation(now, start)

    def toggle_expander_fault(self) -> list[dict[str, Any]]:
        now, start = self._begin_toggle()
        active = not self._expander_fault
        self._expander_fault = active
        self._on_expander_fault_changed(now, active)
        self._dirty_important = True
        self._step(now)
        return self._finish_mutation(now, start)

    def toggle_clock_synced(self) -> list[dict[str, Any]]:
        now, start = self._begin_toggle()
        synced = not self._clock_synced
        self._clock_synced = synced
        if not synced:
            self._clock_unsynced_since = now
        else:
            self._clock_unsynced_since = None
            if "CLOCK_UNSYNCED" in self._alarms:
                self._clear_alarm(now, "CLOCK_UNSYNCED", {"clock_synced": True})
        self._dirty_important = True
        self._step(now)
        return self._finish_mutation(now, start)

    def _set_tank_temp(self, now: datetime, value: float) -> None:
        self._tank_temp_base = round(min(45.0, max(0.0, float(value))), 1)
        self._dirty_important = True

    def set_tank_temp(self, value: float) -> list[dict[str, Any]]:
        now, start = self._begin_toggle()
        self._set_tank_temp(now, value)
        self._step(now)
        return self._finish_mutation(now, start)

    def adjust_tank_temp(self, delta: float) -> list[dict[str, Any]]:
        now, start = self._begin_toggle()
        self._set_tank_temp(now, self._tank_temp_base + delta)
        self._step(now)
        return self._finish_mutation(now, start)

    def toggle_tank_temp_high(self) -> list[dict[str, Any]]:
        max_c = float(self._config["tank_temp"]["max_c"])
        if self._tank_temp_reading() > max_c:
            return self.set_tank_temp(BASE_TANK_TEMP_C)
        return self.set_tank_temp(max_c + 1.0)

    def toggle_tank_temp_low(self) -> list[dict[str, Any]]:
        min_c = float(self._config["tank_temp"]["min_c"])
        if self._tank_temp_reading() < min_c:
            return self.set_tank_temp(BASE_TANK_TEMP_C)
        return self.set_tank_temp(min_c - 1.0)

    def reset_scenarios(self) -> list[dict[str, Any]]:
        """Return all raw scenario inputs to normal (debounced clears still apply)."""
        now, start = self._begin_toggle()
        self._rain.set_raw(False, now)
        self._sump.set_raw(False, now)
        self._estop.set_raw(False, now)
        if not self._clock_synced:
            self._clock_synced = True
            self._clock_unsynced_since = None
            if "CLOCK_UNSYNCED" in self._alarms:
                self._clear_alarm(now, "CLOCK_UNSYNCED", {"clock_synced": True})
        if self._dht_fault_raw:
            self._dht_fault_raw = False
            self._dht_invalid_since = None
            if "DHT_FAULT" in self._alarms:
                self._dht_valid_since = now
        if self._soil3_fault_raw:
            self._soil3_fault_raw = False
            self._soil_invalid_since = None
            if "SOIL_SENSOR_FAULT" in self._alarms:
                self._soil_valid_since = now
        if self._expander_fault:
            self._expander_fault = False
            self._on_expander_fault_changed(now, False)
        self._tank_temp_base = BASE_TANK_TEMP_C
        self._dirty_important = True
        self._step(now)
        return self._finish_mutation(now, start)

    def scenario_status(self) -> dict[str, Any]:
        return {
            "rain": {"raw_low": self._rain.raw, "low": self._rain.applied},
            "sump": {"raw_low": self._sump.raw, "low": self._sump.applied},
            "estop": {
                "raw_engaged": self._estop.raw,
                "engaged": self._estop.applied,
            },
            "dht_fault_raw": self._dht_fault_raw,
            "soil3_fault_raw": self._soil3_fault_raw,
            "expander_fault": self._expander_fault,
            "clock_synced": self._clock_synced,
            "tank_temp_c": self._tank_temp_reading(),
            "alarms": sorted(self._alarms),
        }

    # -------------------------------------------------------------------------
    # config messages (doc 05 §6)
    # -------------------------------------------------------------------------
    @staticmethod
    def _parse_json(raw: Any) -> Any:
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, (bytes, bytearray)):
            try:
                raw = raw.decode("utf-8")
            except UnicodeDecodeError:
                return None
        if isinstance(raw, str):
            try:
                return json.loads(raw)
            except (ValueError, TypeError):
                return None
        return None

    def handle_config(self, raw: Any) -> list[dict[str, Any]]:
        now = self._now_clock()
        start = len(self._outbox)
        self._step(now)
        payload = self._parse_json(raw)
        if not isinstance(payload, dict):
            self._reject_config(now, 0, "CONFIG_INVALID")
            return self._finish_mutation(now, start)
        raw_version = payload.get("config_version")
        attempted = raw_version if _is_int(raw_version) and raw_version >= 1 else 0
        reason = validate_config(payload)
        if reason is not None:
            self._reject_config(now, attempted, reason)
            return self._finish_mutation(now, start)
        version = payload["config_version"]
        new_hash = payload["config_hash"]
        if version < self._config_version:
            self._reject_config(now, version, "STALE_CONFIG")
        elif version == self._config_version:
            if new_hash == self._config_hash:
                # Idempotent re-delivery (e.g. retained config on reconnect).
                self._emit_config_ack(
                    now, attempted_version=version, status="applied", reason_code=None
                )
            else:
                self._reject_config(now, version, "CONFIG_VERSION_CONFLICT")
        else:
            self._apply_config_payload(now, payload, version, new_hash)
        return self._finish_mutation(now, start)

    def _reject_config(self, now: datetime, attempted_version: int, reason_code: str) -> None:
        self._emit_event(
            now,
            "config.rejected",
            reason_code=reason_code,
            data={"attempted_version": attempted_version},
        )
        self._emit_config_ack(
            now,
            attempted_version=attempted_version,
            status="rejected",
            reason_code=reason_code,
        )

    def _apply_config_payload(
        self, now: datetime, payload: dict[str, Any], version: int, new_hash: str
    ) -> None:
        self._config = copy.deepcopy(payload)
        self._config_version = version
        self._config_hash = new_hash
        safety = self._config["safety"]
        self._rain.raise_ms = safety["float_debounce_ms"]
        self._rain.clear_ms = FLOAT_CLEAR_MS
        self._sump.raise_ms = safety["float_debounce_ms"]
        self._sump.clear_ms = FLOAT_CLEAR_MS
        self._estop.raise_ms = safety["estop_debounce_ms"]
        self._estop.clear_ms = safety["estop_debounce_ms"]
        if self._livestock_mode() != "model":
            # Live stock cannot remain in a maintenance pause.
            self._clear_aerator_pause(now, "config_changed")
            if self._return_pause_until is not None:
                self._return_pause_until = None
                self._dirty_important = True
            self._reconcile_return_pump(now, start_reason="config_changed")
        self._dirty_important = True
        self._emit_event(
            now,
            "config.applied",
            data={"config_version": version, "config_hash": new_hash},
        )
        self._emit_config_ack(
            now, attempted_version=version, status="applied", reason_code=None
        )

    # -------------------------------------------------------------------------
    # commands (doc 05 §7)
    # -------------------------------------------------------------------------
    def handle_command(self, raw: Any) -> list[dict[str, Any]]:
        """Process one cmd payload (dict / JSON string / UTF-8 bytes)."""
        now = self._now_clock()
        start = len(self._outbox)
        self._step(now)
        self._handle_command_inner(raw, now)
        return self._finish_mutation(now, start)

    def _reject_command(
        self, now: datetime, cmd_id: str, reason_code: str, payload: dict[str, Any]
    ) -> None:
        self._emit_ack(now, cmd_id, "rejected", reason_code)
        ctype = payload.get("type") if isinstance(payload, dict) else None
        target = payload.get("target") if isinstance(payload, dict) else None
        self._emit_event(
            now,
            "command.rejected",
            cmd_id=cmd_id,
            reason_code=reason_code,
            data={
                "type": ctype if isinstance(ctype, str) else None,
                "target": target if isinstance(target, str) else None,
            },
        )

    def _handle_command_inner(self, raw: Any, now: datetime) -> None:
        payload = self._parse_json(raw)
        if not isinstance(payload, dict):
            # No cmd_id can be recovered: emit the rejected event only.
            self._emit_event(
                now,
                "command.rejected",
                reason_code="INVALID_COMMAND",
                data={"type": None, "target": None},
            )
            return
        cmd_id = payload.get("cmd_id")
        if not isinstance(cmd_id, str) or not cmd_id.strip():
            ctype = payload.get("type")
            target = payload.get("target")
            self._emit_event(
                now,
                "command.rejected",
                reason_code="INVALID_COMMAND",
                data={
                    "type": ctype if isinstance(ctype, str) else None,
                    "target": target if isinstance(target, str) else None,
                },
            )
            return

        # Dedupe first: re-delivery re-sends the last ack and never re-executes.
        if cmd_id in self._last_ack:
            self._queue(
                "ack", copy.deepcopy(self._last_ack[cmd_id]), retain=False, qos=1
            )
            return

        schema = payload.get("schema")
        if not _is_int(schema) or schema != 1 or payload.get("device_id") != self.device_id:
            self._reject_command(now, cmd_id, "INVALID_COMMAND", payload)
            return
        sid = payload.get("site_id")
        if sid is not None and sid != self.site_id:
            self._reject_command(now, cmd_id, "INVALID_COMMAND", payload)
            return
        expires_at = parse_ts(payload.get("expires_at"))
        if expires_at is None:
            self._reject_command(now, cmd_id, "INVALID_COMMAND", payload)
            return
        if not self._clock_synced:
            self._reject_command(now, cmd_id, "CLOCK_UNSYNCED", payload)
            return
        if now > expires_at:
            self._reject_command(now, cmd_id, "COMMAND_EXPIRED", payload)
            return

        ctype = payload.get("type")
        if not isinstance(ctype, str) or not ctype:
            self._reject_command(now, cmd_id, "INVALID_COMMAND", payload)
            return
        if ctype not in _COMMAND_TYPES:
            self._reject_command(now, cmd_id, "UNKNOWN_COMMAND", payload)
            return
        params = payload.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            self._reject_command(now, cmd_id, "INVALID_PARAMS", payload)
            return
        target = payload.get("target")

        if ctype == "set_mode":
            self._cmd_set_mode(now, cmd_id, payload, params, target)
        elif ctype == "run_actuator":
            self._cmd_run_actuator(now, cmd_id, payload, params, target)
        elif ctype == "stop_actuator":
            self._cmd_stop_actuator(now, cmd_id, payload, target)
        elif ctype == "stop_irrigation":
            self._cmd_stop_irrigation(now, cmd_id, payload, target)
        elif ctype == "enter_maintenance":
            self._cmd_enter_maintenance(now, cmd_id, payload, target)
        elif ctype == "exit_maintenance":
            self._cmd_exit_maintenance(now, cmd_id, payload, target)
        elif ctype == "pause_aerator":
            self._cmd_pause_aerator(now, cmd_id, payload, params, target)
        elif ctype == "pause_return_pump":
            self._cmd_pause_return_pump(now, cmd_id, payload, params, target)

    @staticmethod
    def _parse_run_target(target: Any) -> tuple[str, int | None] | None:
        if not isinstance(target, str):
            return None
        if target == "mist":
            return ("mist", None)
        prefix = "irrigation.zone."
        if target.startswith(prefix):
            suffix = target[len(prefix):]
            if suffix in ("1", "2", "3", "4"):
                return ("irrigation", int(suffix))
        return None

    def _cmd_set_mode(
        self,
        now: datetime,
        cmd_id: str,
        payload: dict[str, Any],
        params: dict[str, Any],
        target: Any,
    ) -> None:
        if target is not None:
            self._reject_command(now, cmd_id, "INVALID_PARAMS", payload)
            return
        mode = params.get("mode")
        if not isinstance(mode, str) or mode not in ("AUTO", "MANUAL", "MAINTENANCE"):
            self._reject_command(now, cmd_id, "INVALID_PARAMS", payload)
            return
        if self.mode == "MAINTENANCE":
            # Leaving or re-entering maintenance goes through enter_/exit_maintenance.
            self._reject_command(now, cmd_id, "MODE_NOT_ALLOWED", payload)
            return
        if mode == self.mode:
            self._emit_ack(now, cmd_id, "accepted")
            self._emit_ack(now, cmd_id, "completed")
            return
        self._emit_ack(now, cmd_id, "accepted")
        if mode == "MAINTENANCE":
            self._enter_maintenance(now, "app", cmd_id)
        else:
            self._change_mode(now, mode, "app", cmd_id)
        self._emit_ack(now, cmd_id, "completed")

    def _cmd_run_actuator(
        self,
        now: datetime,
        cmd_id: str,
        payload: dict[str, Any],
        params: dict[str, Any],
        target: Any,
    ) -> None:
        parsed = self._parse_run_target(target)
        if parsed is None:
            self._reject_command(now, cmd_id, "UNKNOWN_TARGET", payload)
            return
        kind, zone = parsed
        if "duration_s" not in params:
            self._reject_command(now, cmd_id, "INVALID_PARAMS", payload)
            return
        raw_dur = params["duration_s"]
        if self.mode == "MAINTENANCE":
            self._reject_command(now, cmd_id, "MODE_NOT_ALLOWED", payload)
            return
        if kind == "irrigation":
            assert zone is not None
            if self._runs[zone] is not None:
                self._reject_command(now, cmd_id, "ALREADY_RUNNING", payload)
                return
            block = self._manual_block_irrigation(zone)
        else:
            if self._mist_run is not None:
                self._reject_command(now, cmd_id, "ALREADY_RUNNING", payload)
                return
            block = self._manual_block_mist()
        if block is not None:
            self._reject_command(now, cmd_id, block, payload)
            return
        if not _is_int(raw_dur) or raw_dur < 5:
            self._reject_command(now, cmd_id, "INVALID_DURATION", payload)
            return
        if kind == "irrigation":
            max_s = self._config["irrigation"]["manual_max_s"]
        else:
            max_s = self._config["mist"]["manual_max_s"]
        if raw_dur > max_s:
            self._reject_command(now, cmd_id, "DURATION_EXCEEDS_LIMIT", payload)
            return

        # Accepted first, then actuation.
        self._emit_ack(now, cmd_id, "accepted")
        if kind == "irrigation":
            assert zone is not None
            self._start_zone_run(now, zone, "manual", raw_dur, "command", cmd_id=cmd_id)
        else:
            self._start_mist_run(now, "manual", raw_dur, "command", cmd_id=cmd_id)

    def _cmd_stop_actuator(
        self, now: datetime, cmd_id: str, payload: dict[str, Any], target: Any
    ) -> None:
        parsed = self._parse_run_target(target)
        if parsed is None:
            self._reject_command(now, cmd_id, "UNKNOWN_TARGET", payload)
            return
        kind, zone = parsed
        self._emit_ack(now, cmd_id, "accepted")
        if kind == "irrigation":
            assert zone is not None
            if self._runs[zone] is not None:
                self._stop_zone_run(now, zone, "command")
        else:
            if self._mist_run is not None:
                self._stop_mist_run(now, "command")
        self._emit_ack(now, cmd_id, "completed")

    def _cmd_stop_irrigation(
        self, now: datetime, cmd_id: str, payload: dict[str, Any], target: Any
    ) -> None:
        if target is not None:
            self._reject_command(now, cmd_id, "INVALID_PARAMS", payload)
            return
        self._emit_ack(now, cmd_id, "accepted")
        for z in (1, 2, 3, 4):
            if self._runs[z] is not None:
                self._stop_zone_run(now, z, "command")
        if self._mist_run is not None:
            self._stop_mist_run(now, "command")
        self._emit_ack(now, cmd_id, "completed")

    def _cmd_enter_maintenance(
        self, now: datetime, cmd_id: str, payload: dict[str, Any], target: Any
    ) -> None:
        if target is not None:
            self._reject_command(now, cmd_id, "INVALID_PARAMS", payload)
            return
        if self.mode == "MAINTENANCE":
            self._reject_command(now, cmd_id, "MODE_NOT_ALLOWED", payload)
            return
        self._emit_ack(now, cmd_id, "accepted")
        self._enter_maintenance(now, "app", cmd_id)
        self._emit_ack(now, cmd_id, "completed")

    def _cmd_exit_maintenance(
        self, now: datetime, cmd_id: str, payload: dict[str, Any], target: Any
    ) -> None:
        if target is not None:
            self._reject_command(now, cmd_id, "INVALID_PARAMS", payload)
            return
        if self.mode != "MAINTENANCE":
            self._reject_command(now, cmd_id, "MODE_NOT_ALLOWED", payload)
            return
        self._emit_ack(now, cmd_id, "accepted")
        self._exit_maintenance(now, "app", cmd_id)
        self._emit_ack(now, cmd_id, "completed")

    def _cmd_pause_aerator(
        self,
        now: datetime,
        cmd_id: str,
        payload: dict[str, Any],
        params: dict[str, Any],
        target: Any,
    ) -> None:
        if target != "aerator":
            self._reject_command(now, cmd_id, "UNKNOWN_TARGET", payload)
            return
        if self.mode != "MAINTENANCE":
            self._reject_command(now, cmd_id, "MAINTENANCE_REQUIRED", payload)
            return
        if self._livestock_mode() != "model":
            self._reject_command(now, cmd_id, "LIVESTOCK_PROTECTED", payload)
            return
        if "duration_s" not in params:
            self._reject_command(now, cmd_id, "INVALID_PARAMS", payload)
            return
        dur = params["duration_s"]
        if not _is_int(dur) or dur < 60:
            self._reject_command(now, cmd_id, "INVALID_DURATION", payload)
            return
        if dur > self._config["aquaponics"]["aerator_pause_max_s"]:
            self._reject_command(now, cmd_id, "DURATION_EXCEEDS_LIMIT", payload)
            return
        block = self._high_block_mist()  # expander fault / E-stop keep the aerator fail-safe ON
        if block is not None:
            self._reject_command(now, cmd_id, block, payload)
            return
        if self._aerator_pause_until is not None:
            self._reject_command(now, cmd_id, "ALREADY_RUNNING", payload)
            return
        self._emit_ack(now, cmd_id, "accepted")
        self._aerator_pause_until = now + timedelta(seconds=dur)
        self._dirty_important = True
        self._emit_event(
            now,
            "actuator.stopped",
            target="aerator",
            cmd_id=cmd_id,
            data={"source": "maintenance", "reason": "command", "runtime_s": 0},
        )
        self._emit_ack(now, cmd_id, "completed")

    def _cmd_pause_return_pump(
        self,
        now: datetime,
        cmd_id: str,
        payload: dict[str, Any],
        params: dict[str, Any],
        target: Any,
    ) -> None:
        if target != "return_pump":
            self._reject_command(now, cmd_id, "UNKNOWN_TARGET", payload)
            return
        if self.mode != "MAINTENANCE":
            self._reject_command(now, cmd_id, "MAINTENANCE_REQUIRED", payload)
            return
        if self._livestock_mode() != "model":
            self._reject_command(now, cmd_id, "LIVESTOCK_PROTECTED", payload)
            return
        if "duration_s" not in params:
            self._reject_command(now, cmd_id, "INVALID_PARAMS", payload)
            return
        dur = params["duration_s"]
        if not _is_int(dur) or dur < 60:
            self._reject_command(now, cmd_id, "INVALID_DURATION", payload)
            return
        if dur > self._config["aquaponics"]["return_pump_pause_max_s"]:
            self._reject_command(now, cmd_id, "DURATION_EXCEEDS_LIMIT", payload)
            return
        block = self._state_block_return()
        if block is not None:
            self._reject_command(now, cmd_id, block, payload)
            return
        if self._return_pause_until is not None:
            self._reject_command(now, cmd_id, "ALREADY_RUNNING", payload)
            return
        self._emit_ack(now, cmd_id, "accepted")
        self._return_pause_until = now + timedelta(seconds=dur)
        self._stop_return_pump(now, "command", cmd_id=cmd_id)
        self._dirty_important = True
        self._emit_ack(now, cmd_id, "completed")

    # -------------------------------------------------------------------------
    # mode transitions
    # -------------------------------------------------------------------------
    def _change_mode(self, now: datetime, to_mode: str, source: str, cmd_id: str | None) -> None:
        old = self.mode
        if old == to_mode:
            return
        self.mode = to_mode
        self._dirty_important = True
        self._emit_event(
            now,
            "mode.changed",
            cmd_id=cmd_id,
            data={"from": old, "to": to_mode, "source": source},
        )
        if to_mode == "MANUAL":
            # Entering MANUAL stops running AUTO irrigation/mist; manual runs continue.
            for z in (1, 2, 3, 4):
                run = self._runs[z]
                if run is not None and run.source == "auto":
                    self._stop_zone_run(now, z, "mode_changed")
            if self._mist_run is not None and self._mist_run.source == "auto":
                self._stop_mist_run(now, "mode_changed")

    def _enter_maintenance(self, now: datetime, source: str, cmd_id: str | None) -> None:
        prev = self.mode
        self._prev_mode = prev
        self.mode = "MAINTENANCE"
        self._dirty_important = True
        self._emit_event(
            now,
            "mode.changed",
            cmd_id=cmd_id,
            data={"from": prev, "to": "MAINTENANCE", "source": source},
        )
        # Entering maintenance stops every irrigation/mist run (auto and manual).
        # Return pump and aerator keep running until explicitly paused.
        for z in (1, 2, 3, 4):
            if self._runs[z] is not None:
                self._stop_zone_run(now, z, "mode_changed")
        if self._mist_run is not None:
            self._stop_mist_run(now, "mode_changed")

    def _exit_maintenance(self, now: datetime, source: str, cmd_id: str | None) -> None:
        to_mode = self._prev_mode if self._prev_mode in ("AUTO", "MANUAL") else "MANUAL"
        # Clear pauses / resume fail-safe outputs.
        self._clear_aerator_pause(now, "maintenance_exit")
        if self._return_pause_until is not None:
            self._return_pause_until = None
            self._dirty_important = True
        self.mode = to_mode
        self._dirty_important = True
        self._emit_event(
            now,
            "mode.changed",
            cmd_id=cmd_id,
            data={"from": "MAINTENANCE", "to": to_mode, "source": source},
        )
        self._reconcile_return_pump(now, start_reason="maintenance_exit")
