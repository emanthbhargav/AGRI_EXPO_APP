"""Deterministic Farm Loop Rev B control engine (pure Python).

The engine is the single source of truth for safety blocks, auto rules,
manual timed actions, maintenance pauses, counters, alarms and telemetry
payloads.  Hardware and networking live behind HAL/services adapters.
"""

from .alarms import AlarmEngine
from .commands import CommandHandler
from .config import ConfigStore
from .constants import (
    AERATOR_TARGET,
    ALL_ACTUATOR_TARGETS,
    BLOCK_SENSOR_INVALID,
    DHT_FAIL_COUNT,
    DHT_VALID_COUNT,
    EXPANDER_RECOVERY_OK_COUNT,
    FW_VERSION,
    HARDWARE_REV,
    IRRIGATION_TARGETS,
    LIVESTOCK_MODEL,
    MIST_TARGET,
    MODE_AUTO,
    MODE_MAINTENANCE,
    MODE_MANUAL,
    RETURN_PUMP_TARGET,
    SCHEMA_VERSION,
    SOIL_FAULT_CLEAR_MS,
    SOIL_FAULT_OPEN_MS,
    TANK_SENSOR_FAIL_COUNT,
    TANK_SENSOR_VALID_COUNT,
    TANK_TEMP_HYSTERESIS_C,
)
from .modes import MaintenancePause, boot_mode, leaving_auto, mode_after_exit
from .rules import (
    auto_irrigation_decision,
    auto_mist_decision,
    blocked_by_for_state,
)
from .safety import evaluate_blocks
from .telemetry import (
    build_ack,
    build_config_ack,
    build_event,
    build_state,
    new_event_id,
)
from .timeutil import ceil_seconds, format_iso_utc


def default_sensors():
    """Boot-safe sensor state: nothing is trusted until sampled."""
    return {
        "soil": [
            {"zone": zone, "raw": 0, "pct": 0, "valid": False}
            for zone in (1, 2, 3, 4)
        ],
        "air": {"temp_c": None, "rh_pct": None, "valid": False},
        "tank_water": {"temp_c": None, "valid": False},
        "rain_tank": {"low": True, "valid": False},
        "sump": {"low": True, "valid": False},
        "estop": {"engaged": True, "valid": False},
        "ir": [
            {"zone": zone, "detected": False, "valid": False}
            for zone in (1, 2, 3, 4)
        ],
    }


def _normalize_sensors(raw):
    base = default_sensors()
    if not isinstance(raw, dict):
        return base
    soil_raw = raw.get("soil")
    if isinstance(soil_raw, list):
        by_zone = {}
        for item in soil_raw:
            if isinstance(item, dict) and item.get("zone") in (1, 2, 3, 4):
                by_zone[item["zone"]] = item
        normalized = []
        for zone in (1, 2, 3, 4):
            item = by_zone.get(zone, {})
            normalized.append({
                "zone": zone,
                "raw": int(item.get("raw", 0)),
                "pct": item.get("pct", 0),
                "valid": bool(item.get("valid", False)),
            })
        base["soil"] = normalized
    air = raw.get("air")
    if isinstance(air, dict):
        base["air"] = {
            "temp_c": air.get("temp_c"),
            "rh_pct": air.get("rh_pct"),
            "valid": bool(air.get("valid", False)),
        }
    tank = raw.get("tank_water")
    if isinstance(tank, dict):
        base["tank_water"] = {
            "temp_c": tank.get("temp_c"),
            "valid": bool(tank.get("valid", False)),
        }
    for key in ("rain_tank", "sump", "estop"):
        value = raw.get(key)
        if isinstance(value, dict):
            if key == "estop":
                base[key] = {
                    "engaged": bool(value.get("engaged", True)),
                    "valid": bool(value.get("valid", False)),
                }
            else:
                base[key] = {
                    "low": bool(value.get("low", True)),
                    "valid": bool(value.get("valid", False)),
                }
    ir = raw.get("ir")
    if isinstance(ir, list):
        by_zone = {}
        for item in ir:
            if isinstance(item, dict) and item.get("zone") in (1, 2, 3, 4):
                by_zone[item["zone"]] = item
        base["ir"] = [
            {
                "zone": zone,
                "detected": bool(by_zone.get(zone, {}).get("detected", False)),
                "valid": bool(by_zone.get(zone, {}).get("valid", False)),
            }
            for zone in (1, 2, 3, 4)
        ]
    return base


class FarmEngine:
    def __init__(
        self,
        device_id="fl-esp32-001",
        source="device",
        fw=FW_VERSION,
        hardware_rev=HARDWARE_REV,
        boot_id="00000000",
        stored_mode=None,
        config=None,
        config_version=0,
        persist_config=None,
        stored_counters=None,
    ):
        self.device_id = device_id
        self.source = source
        self.fw = fw
        self.hardware_rev = hardware_rev
        self.boot_id = boot_id
        self.config_store = ConfigStore(config=config, version=config_version)
        self._persist_config = persist_config
        self.stored_mode = stored_mode
        self.mode = boot_mode(stored_mode) if stored_mode is not None else MODE_MANUAL
        self.previous_mode = self.mode
        self.clock_synced = False
        self.now_ms = 0
        self.now_utc = None
        self.seq = 0
        self.sensors = default_sensors()
        self.blocks = {}
        self.actions = {
            target: {
                "on": False,
                "source": "off",
                "started_ms": None,
                "deadline_ms": None,
                "duration_s": 0,
                "cmd_id": None,
            }
            for target in IRRIGATION_TARGETS + (MIST_TARGET,)
        }
        self.cooldown_started_ms = {}
        self.aerator_pause = MaintenancePause("aerator")
        self.return_pause = MaintenancePause("return_pump")
        self.alarms = AlarmEngine()
        from .counters import RuntimeCounters
        self.counters = RuntimeCounters.from_dict(stored_counters)
        self.commands = CommandHandler(self)
        self.ack_queue = []
        self.event_queue = []
        self.state_dirty = True
        self.ir_last_event_ms = {}
        self.ir_previous = {zone: False for zone in (1, 2, 3, 4)}
        self.expander_fault = False
        self.expander_ok_streak = 0
        self.dht_fail_streak = 0
        self.dht_valid_streak = 0
        self.tank_fail_streak = 0
        self.tank_valid_streak = 0
        self.soil_invalid_since = [None, None, None, None]
        self.soil_all_valid_since = None
        self.tank_invalid_since = None
        self._recompute_blocks()

    # ------------------------------------------------------------------
    # Properties / simple setters
    # ------------------------------------------------------------------
    @property
    def config(self):
        return self.config_store.config

    @property
    def livestock_mode(self):
        return self.config["site"]["livestock_mode"]

    @property
    def config_version(self):
        return self.config_store.version

    @property
    def config_hash(self):
        return self.config_store.hash

    @property
    def expander_ok(self):
        return not self.expander_fault

    def set_clock(self, synced, utc_epoch_s=None):
        self.clock_synced = bool(synced)
        if utc_epoch_s is not None:
            self.now_utc = int(utc_epoch_s)

    def set_expander(self, ok, now_ms=None):
        if now_ms is not None:
            self.now_ms = now_ms
        if not ok:
            self.expander_fault = True
            self.expander_ok_streak = 0
            self._cancel_invalid_pauses(now_ms if now_ms is not None else self.now_ms)
            self.state_dirty = True
            return
        self.expander_ok_streak += 1
        if self.expander_ok_streak > EXPANDER_RECOVERY_OK_COUNT:
            self.expander_ok_streak = EXPANDER_RECOVERY_OK_COUNT
        if self.expander_fault and self.expander_ok_streak >= EXPANDER_RECOVERY_OK_COUNT:
            self.expander_fault = False
            self.state_dirty = True

    def update_soil(self, soil_list, now_ms=None):
        if now_ms is not None:
            self.now_ms = now_ms
        now = now_ms if now_ms is not None else self.now_ms
        by_zone = {}
        for item in soil_list or []:
            if isinstance(item, dict) and item.get("zone") in (1, 2, 3, 4):
                by_zone[item["zone"]] = item
        normalized = []
        for zone in (1, 2, 3, 4):
            item = by_zone.get(zone, {})
            normalized.append({
                "zone": zone,
                "raw": int(item.get("raw", 0)),
                "pct": item.get("pct", 0),
                "valid": bool(item.get("valid", False)),
            })
        self.sensors["soil"] = normalized
        for index, soil in enumerate(self.sensors["soil"]):
            if soil["valid"]:
                self.soil_invalid_since[index] = None
            elif self.soil_invalid_since[index] is None:
                self.soil_invalid_since[index] = now
        self._recompute_blocks()

    def update_air(self, air, now_ms=None):
        if now_ms is not None:
            self.now_ms = now_ms
        value = {
            "temp_c": air.get("temp_c") if isinstance(air, dict) else None,
            "rh_pct": air.get("rh_pct") if isinstance(air, dict) else None,
            "valid": bool(air.get("valid", False)) if isinstance(air, dict) else False,
        }
        self.sensors["air"] = value
        if value["valid"]:
            self.dht_valid_streak += 1
            self.dht_fail_streak = 0
        else:
            self.dht_fail_streak += 1
            self.dht_valid_streak = 0
        self._recompute_blocks()

    def update_tank(self, tank, now_ms=None):
        if now_ms is not None:
            self.now_ms = now_ms
        now = now_ms if now_ms is not None else self.now_ms
        value = {
            "temp_c": tank.get("temp_c") if isinstance(tank, dict) else None,
            "valid": bool(tank.get("valid", False)) if isinstance(tank, dict) else False,
        }
        self.sensors["tank_water"] = value
        if value["valid"]:
            self.tank_valid_streak += 1
            self.tank_fail_streak = 0
            self.tank_invalid_since = None
        else:
            self.tank_fail_streak += 1
            self.tank_valid_streak = 0
            if self.tank_invalid_since is None:
                self.tank_invalid_since = now
        self._recompute_blocks()

    def update_ir(self, ir_list):
        by_zone = {}
        for item in ir_list or []:
            if isinstance(item, dict) and item.get("zone") in (1, 2, 3, 4):
                by_zone[item["zone"]] = item
        self.sensors["ir"] = [
            {
                "zone": zone,
                "detected": bool(by_zone.get(zone, {}).get("detected", False)),
                "valid": bool(by_zone.get(zone, {}).get("valid", False)),
            }
            for zone in (1, 2, 3, 4)
        ]

    def update_fast_inputs(self, rain_tank=None, sump=None, estop=None, now_ms=None, expander=None):
        if now_ms is not None:
            self.now_ms = now_ms
        changed = False
        if rain_tank is not None:
            value = {
                "low": bool(rain_tank.get("low", True)),
                "valid": bool(rain_tank.get("valid", False)),
            }
            if value != self.sensors["rain_tank"]:
                changed = True
            self.sensors["rain_tank"] = value
        if sump is not None:
            value = {
                "low": bool(sump.get("low", True)),
                "valid": bool(sump.get("valid", False)),
            }
            if value != self.sensors["sump"]:
                changed = True
            self.sensors["sump"] = value
        if estop is not None:
            value = {
                "engaged": bool(estop.get("engaged", True)),
                "valid": bool(estop.get("valid", False)),
            }
            if value != self.sensors["estop"]:
                changed = True
            self.sensors["estop"] = value
        if changed:
            self.state_dirty = True
        if expander is not None:
            self.set_expander(bool(expander), now_ms if now_ms is not None else self.now_ms)
        self._recompute_blocks()

    def set_sensors(self, raw, now_ms):
        """Convenience for tests: one complete sensor sample."""
        self.now_ms = now_ms
        normalized = _normalize_sensors(raw)
        self.update_soil(normalized["soil"], now_ms)
        self.update_air(normalized["air"], now_ms)
        self.update_tank(normalized["tank_water"], now_ms)
        self.update_ir(normalized["ir"])
        self.update_fast_inputs(
            rain_tank=normalized["rain_tank"],
            sump=normalized["sump"],
            estop=normalized["estop"],
            now_ms=now_ms,
        )

    # ------------------------------------------------------------------
    # Events / payload queues
    # ------------------------------------------------------------------
    def next_seq(self):
        self.seq += 1
        if self.seq > 2147483647:
            self.seq = 1
        return self.seq

    def _ts(self):
        if self.clock_synced and self.now_utc is not None:
            return format_iso_utc(self.now_utc)
        return None

    def record_boot(self, reset_cause="UNKNOWN", stored_mode=None):
        """Emit the H0 boot events (docs/05 sections 5.2 and boot rules)."""
        if stored_mode is None:
            stored_mode = self.stored_mode
        self.emit_event("boot", data={"reset_cause": reset_cause})
        if stored_mode == MODE_MAINTENANCE:
            self.emit_event("maintenance.aborted_on_boot", data={})
            self.emit_event(
                "mode.changed",
                data={"from": stored_mode, "to": self.mode, "source": "boot"},
            )
        elif stored_mode in (MODE_AUTO, MODE_MANUAL) and stored_mode != self.mode:
            self.emit_event(
                "mode.changed",
                data={"from": stored_mode, "to": self.mode, "source": "boot"},
            )

    def emit_event(self, event_type, code=None, severity=None, target=None,
                   cmd_id=None, reason_code=None, data=None):
        event = build_event(
            new_event_id(), self.device_id, self.boot_id, self.next_seq(),
            self._ts(), event_type, severity=severity, code=code,
            target=target, cmd_id=cmd_id, reason_code=reason_code,
            data=data, source=self.source,
        )
        self.event_queue.append(event)
        if event_type.startswith(("alarm.", "actuator.", "mode.", "config.", "boot")):
            self.state_dirty = True
        return event

    def queue_ack(self, cmd_id, status, reason_code):
        ack = build_ack(self.device_id, cmd_id, status, reason_code, self._ts())
        self.ack_queue.append(ack)
        return ack

    def drain_events(self):
        items = self.event_queue
        self.event_queue = []
        return items

    def drain_acks(self):
        items = self.ack_queue
        self.ack_queue = []
        return items

    def consume_state_dirty(self):
        dirty = self.state_dirty
        self.state_dirty = False
        return dirty

    # ------------------------------------------------------------------
    # Blocks / safety
    # ------------------------------------------------------------------
    def _recompute_blocks(self):
        sensors = self.sensors
        self.blocks = evaluate_blocks(
            expander_ok=self.expander_ok,
            estop_engaged=sensors["estop"]["engaged"],
            estop_valid=sensors["estop"]["valid"],
            rain_low=sensors["rain_tank"]["low"],
            rain_valid=sensors["rain_tank"]["valid"],
            sump_low=sensors["sump"]["low"],
            sump_valid=sensors["sump"]["valid"],
            dht_valid=sensors["air"]["valid"],
            soil_valid=[item["valid"] for item in sensors["soil"]],
        )
        return self.blocks

    def command_context(self, now_utc=None):
        self._recompute_blocks()
        sump_low = (
            self.sensors["sump"]["low"]
            or not self.sensors["sump"]["valid"]
            or not self.expander_ok
        )
        estop_engaged = (
            self.sensors["estop"]["engaged"]
            or not self.sensors["estop"]["valid"]
        )
        return {
            "device_id": self.device_id,
            "now_utc": now_utc if now_utc is not None else self.now_utc,
            "clock_synced": self.clock_synced,
            "mode": self.mode,
            "livestock_mode": self.livestock_mode,
            "config": self.config,
            "blocks": self.blocks,
            "active": {target: self.actions[target]["on"] for target in self.actions},
            "aerator_paused": self.aerator_pause.paused,
            "return_paused": self.return_pause.paused,
            "sump_low": sump_low,
            "expander_ok": self.expander_ok,
            "estop_engaged": estop_engaged,
        }

    # ------------------------------------------------------------------
    # Mode / pause transitions
    # ------------------------------------------------------------------
    def _cancel_invalid_pauses(self, now_ms):
        if self.aerator_pause.paused:
            bad_mode = self.mode != MODE_MAINTENANCE
            bad_livestock = self.livestock_mode != LIVESTOCK_MODEL
            bad_safety = (
                not self.expander_ok
                or self.sensors["estop"]["engaged"]
                or not self.sensors["estop"]["valid"]
            )
            if bad_mode or bad_livestock or bad_safety:
                self._resume_aerator(now_ms, "SAFETY_OR_MODE")
        if self.return_pause.paused:
            bad_mode = self.mode != MODE_MAINTENANCE
            bad_livestock = self.livestock_mode != LIVESTOCK_MODEL
            bad_safety = (
                not self.expander_ok
                or self.sensors["estop"]["engaged"]
                or not self.sensors["estop"]["valid"]
            )
            if bad_mode or bad_livestock or bad_safety:
                self._resume_return_pump(now_ms, "SAFETY_OR_MODE")

    def _resume_aerator(self, now_ms, reason):
        if not self.aerator_pause.paused:
            return
        self.aerator_pause.cancel()
        self.emit_event(
            "actuator.started", target=AERATOR_TARGET,
            data={"source": "maintenance", "reason": reason},
        )

    def _resume_return_pump(self, now_ms, reason):
        if not self.return_pause.paused:
            return
        self.return_pause.cancel()
        self.emit_event(
            "actuator.started", target=RETURN_PUMP_TARGET,
            data={"source": "maintenance", "reason": reason},
        )

    def apply_set_mode(self, target_mode, source="app", stop_all_run_targets=False):
        current = self.mode
        if current == target_mode:
            return
        if target_mode == MODE_MAINTENANCE:
            self.previous_mode = current
            stop_all = True
            stop_auto_only = False
        elif leaving_auto(current, target_mode):
            stop_all = False
            stop_auto_only = True
        else:
            stop_all = False
            stop_auto_only = False

        if stop_all or stop_all_run_targets:
            for target in IRRIGATION_TARGETS + (MIST_TARGET,):
                if self.actions[target]["on"]:
                    self._stop_action(
                        target, self.now_ms, "MODE_CHANGE",
                        failed=bool(self.actions[target]["cmd_id"]),
                    )
        elif stop_auto_only:
            for target in IRRIGATION_TARGETS + (MIST_TARGET,):
                action = self.actions[target]
                if action["on"] and action["source"] == "auto":
                    self._stop_action(target, self.now_ms, "MODE_CHANGE")
        self.mode = target_mode
        self.emit_event(
            "mode.changed", data={"from": current, "to": target_mode, "source": source}
        )
        if target_mode != MODE_MAINTENANCE:
            # Leaving maintenance must never leave a pause latched.
            self._cancel_invalid_pauses(self.now_ms)
        self._recompute_blocks()

    def enter_maintenance(self, now_ms):
        self.now_ms = now_ms
        self.apply_set_mode(MODE_MAINTENANCE, "app", stop_all_run_targets=True)

    def exit_maintenance(self, now_ms):
        self.now_ms = now_ms
        if self.mode != MODE_MAINTENANCE:
            return
        self._resume_aerator(now_ms, "MAINTENANCE_EXIT")
        self._resume_return_pump(now_ms, "MAINTENANCE_EXIT")
        target = mode_after_exit(self.previous_mode)
        self.mode = target
        self.emit_event(
            "mode.changed",
            data={"from": MODE_MAINTENANCE, "to": target, "source": "app"},
        )
        self._recompute_blocks()

    def pause_aerator(self, duration_s, now_ms):
        self.aerator_pause.start(now_ms, duration_s)
        self.emit_event(
            "actuator.stopped", target=AERATOR_TARGET,
            data={"source": "maintenance", "reason": "MAINTENANCE_PAUSE", "runtime_s": 0},
        )

    def pause_return_pump(self, duration_s, now_ms):
        self.return_pause.start(now_ms, duration_s)
        self.emit_event(
            "actuator.stopped", target=RETURN_PUMP_TARGET,
            data={"source": "maintenance", "reason": "MAINTENANCE_PAUSE", "runtime_s": 0},
        )

    # ------------------------------------------------------------------
    # Actuator actions
    # ------------------------------------------------------------------
    def start_manual(self, target, duration_s, cmd_id, now_ms):
        action = self.actions[target]
        action["on"] = True
        action["source"] = "manual"
        action["started_ms"] = now_ms
        action["deadline_ms"] = now_ms + int(duration_s) * 1000
        action["duration_s"] = int(duration_s)
        action["cmd_id"] = cmd_id
        self.emit_event(
            "actuator.started", target=target,
            data={"source": "manual", "reason": "command", "cmd_id": cmd_id},
        )

    def start_auto(self, target, duration_s, now_ms, reason="AUTO"):
        action = self.actions[target]
        action["on"] = True
        action["source"] = "auto"
        action["started_ms"] = now_ms
        action["deadline_ms"] = now_ms + int(duration_s) * 1000
        action["duration_s"] = int(duration_s)
        action["cmd_id"] = None
        self.emit_event(
            "actuator.started", target=target,
            data={"source": "auto", "reason": reason},
        )

    def _stop_action(self, target, now_ms, reason, failed=False, completed_cmd=False):
        action = self.actions[target]
        if not action["on"]:
            return
        source = action["source"]
        started = action["started_ms"]
        cmd_id = action["cmd_id"]
        runtime_s = int(max(0, now_ms - started) // 1000) if started is not None else 0
        action["on"] = False
        action["source"] = "off"
        action["started_ms"] = None
        action["deadline_ms"] = None
        action["duration_s"] = 0
        action["cmd_id"] = None
        self.cooldown_started_ms[target] = now_ms
        self.emit_event(
            "actuator.stopped", target=target,
            data={"source": source, "reason": reason, "runtime_s": runtime_s},
        )
        if cmd_id:
            if failed:
                ack = self.queue_ack(cmd_id, "failed", reason)
            elif completed_cmd:
                self.emit_event(
                    "actuator.completed", target=target, cmd_id=cmd_id,
                    data={"runtime_s": runtime_s},
                )
                ack = self.queue_ack(cmd_id, "completed", None)
            else:
                ack = None
            if ack:
                self.commands.remember_ack(cmd_id, ack, now_ms)

    def stop_target_from_command(self, target):
        if self.actions[target]["on"]:
            self._stop_action(target, self.now_ms, "STOPPED", completed_cmd=True)

    def stop_all_irrigation_and_mist(self):
        for target in IRRIGATION_TARGETS + (MIST_TARGET,):
            if self.actions[target]["on"]:
                self._stop_action(target, self.now_ms, "STOP_IRRIGATION", completed_cmd=True)

    def _enforce_blocks(self, now_ms):
        for target in IRRIGATION_TARGETS + (MIST_TARGET,):
            action = self.actions[target]
            if not action["on"]:
                continue
            block = self.blocks.get(target)
            if block is None:
                continue
            # SAFE-09: SENSOR_INVALID only stops automatic watering; a manual
            # run remains allowed if no other safety block applies.
            if block == BLOCK_SENSOR_INVALID and action["source"] == "manual":
                continue
            self._stop_action(
                target, now_ms, block,
                failed=bool(action["cmd_id"]),
            )

    def _run_auto(self, now_ms):
        irrigation_cfg = self.config["irrigation"]
        mist_cfg = self.config["mist"]
        for index, target in enumerate(IRRIGATION_TARGETS):
            zone_cfg = irrigation_cfg["zones"][index]
            action = self.actions[target]
            if action["on"] and action["source"] == "manual":
                continue
            soil = self.sensors["soil"][index]
            moisture = soil["pct"] if soil["valid"] else None
            if not zone_cfg["enabled"]:
                if action["on"] and action["source"] == "auto":
                    self._stop_action(target, now_ms, "DISABLED")
                continue
            best_action, reason = auto_irrigation_decision(
                running=action["on"] and action["source"] == "auto",
                now_ms=now_ms,
                started_ms=action["started_ms"],
                moisture_pct=moisture,
                zone_cfg=zone_cfg,
                cooldown_started_ms=self.cooldown_started_ms.get(target),
                runtime_today_s=self.counters.today_runtime_s(target),
                blocked=self.blocks.get(target),
            )
            if best_action == "start":
                self.start_auto(target, zone_cfg["max_run_s"], now_ms, "AUTO")
            elif best_action == "stop":
                self._stop_action(target, now_ms, reason or "AUTO_STOP")

        # Mist.
        mist_target = MIST_TARGET
        mist_action = self.actions[mist_target]
        if not (mist_action["on"] and mist_action["source"] == "manual"):
            dht_valid = bool(self.sensors["air"]["valid"])
            rh = self.sensors["air"]["rh_pct"] if dht_valid else None
            if not mist_cfg.get("enabled", True):
                if mist_action["on"] and mist_action["source"] == "auto":
                    self._stop_action(mist_target, now_ms, "DISABLED")
            else:
                decision, reason = auto_mist_decision(
                    running=mist_action["on"] and mist_action["source"] == "auto",
                    now_ms=now_ms,
                    started_ms=mist_action["started_ms"],
                    rh_pct=rh,
                    mist_cfg=mist_cfg,
                    dht_valid=dht_valid,
                    cooldown_started_ms=self.cooldown_started_ms.get(mist_target),
                    runtime_today_s=self.counters.today_runtime_s(mist_target),
                    blocked=self.blocks.get(mist_target),
                )
                if decision == "start":
                    self.start_auto(mist_target, mist_cfg["max_run_s"], now_ms, "AUTO")
                elif decision == "stop":
                    self._stop_action(mist_target, now_ms, reason or "AUTO_STOP")

    def _expire_timed_actions(self, now_ms):
        for target in IRRIGATION_TARGETS + (MIST_TARGET,):
            action = self.actions[target]
            if not action["on"]:
                continue
            deadline = action["deadline_ms"]
            if deadline is not None and now_ms >= deadline:
                if action["source"] == "manual":
                    self._stop_action(target, now_ms, "DURATION_ELAPSED", completed_cmd=True)
                else:
                    self._stop_action(target, now_ms, "MAX_RUN")

    def _expire_pauses(self, now_ms):
        if self.aerator_pause.paused and self.aerator_pause.expired(now_ms):
            self._resume_aerator(now_ms, "PAUSE_EXPIRED")
        if self.return_pause.paused and self.return_pause.expired(now_ms):
            self._resume_return_pump(now_ms, "PAUSE_EXPIRED")

    # ------------------------------------------------------------------
    # Outputs / counters
    # ------------------------------------------------------------------
    def _return_pump_on(self):
        if self.blocks.get(RETURN_PUMP_TARGET):
            return False
        if self.return_pause.paused:
            return False
        return True

    def _aerator_paused(self):
        return self.aerator_pause.paused

    def _aerator_on(self):
        return not self._aerator_paused()

    def _active_map(self):
        active = {target: self.actions[target]["on"] for target in self.actions}
        active[RETURN_PUMP_TARGET] = self._return_pump_on()
        active[AERATOR_TARGET] = self._aerator_on()
        return active

    def relay_energised(self):
        return {
            "irrigation": [self.actions[t]["on"] for t in IRRIGATION_TARGETS],
            "mist": self.actions[MIST_TARGET]["on"],
            "return_pump": self._return_pump_on(),
            "aerator_paused": self._aerator_paused(),
            "spare": False,
        }

    # ------------------------------------------------------------------
    # Alarms
    # ------------------------------------------------------------------
    def _tank_temp(self):
        tank = self.sensors["tank_water"]
        if not tank["valid"] or tank["temp_c"] is None:
            return None
        return float(tank["temp_c"]) + float(self.config["tank_temp"]["offset_c"])

    def _alarm_context(self, code, raised):
        if code == "LOW_RAIN_WATER":
            return {"rain_tank_low": True if raised else False}
        if code == "E_STOP_ENGAGED":
            return {"estop": True if raised else False}
        if code == "SUMP_LOW":
            return {"sump_low": True if raised else False}
        if code == "SOIL_SENSOR_FAULT":
            zones = [
                index + 1 for index, soil in enumerate(self.sensors["soil"])
                if not soil["valid"]
            ]
            return {"zones": zones}
        if code in ("TANK_TEMP_HIGH", "TANK_TEMP_LOW"):
            tank_cfg = self.config["tank_temp"]
            return {
                "temp_c": self._tank_temp(),
                "min_c": tank_cfg["min_c"],
                "max_c": tank_cfg["max_c"],
            }
        if code in ("DHT_FAULT", "IO_EXPANDER_FAULT", "CLOCK_UNSYNCED", "TANK_TEMP_SENSOR_FAULT"):
            return {}
        return {}

    def _update_alarms(self, now_ms):
        sensors = self.sensors
        if self.expander_ok:
            rain_low = sensors["rain_tank"]["low"] or not sensors["rain_tank"]["valid"]
            sump_low = sensors["sump"]["low"] or not sensors["sump"]["valid"]
            estop_engaged = sensors["estop"]["engaged"] or not sensors["estop"]["valid"]
        else:
            # While the expander is unreadable, freeze float/E-stop edges so
            # IO_EXPANDER_FAULT is the active critical alarm.
            rain_low = sensors["rain_tank"]["low"] or not sensors["rain_tank"]["valid"]
            sump_low = False
            estop_engaged = False

        any_invalid_ms = 0
        for index, since in enumerate(self.soil_invalid_since):
            if since is not None:
                elapsed = now_ms - since
                if elapsed > any_invalid_ms:
                    any_invalid_ms = elapsed
        all_valid = all(item["valid"] for item in sensors["soil"])
        if all_valid:
            if self.soil_all_valid_since is None:
                self.soil_all_valid_since = now_ms
            all_valid_ms = now_ms - self.soil_all_valid_since
        else:
            self.soil_all_valid_since = None
            all_valid_ms = 0

        tank_cfg = self.config["tank_temp"]
        tank_valid = sensors["tank_water"]["valid"]
        tank_temp = self._tank_temp()
        tank_high = bool(tank_valid and tank_temp is not None and tank_temp > tank_cfg["max_c"])
        tank_low = bool(tank_valid and tank_temp is not None and tank_temp < tank_cfg["min_c"])
        tank_high_ok = bool(
            tank_valid and tank_temp is not None
            and tank_temp < tank_cfg["max_c"] - TANK_TEMP_HYSTERESIS_C
        )
        tank_low_ok = bool(
            tank_valid and tank_temp is not None
            and tank_temp > tank_cfg["min_c"] + TANK_TEMP_HYSTERESIS_C
        )
        tank_invalid_ms = (
            now_ms - self.tank_invalid_since
            if self.tank_invalid_since is not None else 0
        )

        signals = {
            "rain_low": rain_low,
            "rain_ok": not rain_low,
            "sump_low": sump_low,
            "sump_ok": not sump_low,
            "estop_engaged": estop_engaged,
            "estop_ok": not estop_engaged,
            "dht_fail_streak": self.dht_fail_streak,
            "dht_valid_streak": self.dht_valid_streak,
            "soil_any_invalid_ms": any_invalid_ms,
            "soil_all_valid_ms": all_valid_ms,
            "tank_valid": tank_valid,
            "tank_high": tank_high,
            "tank_low": tank_low,
            "tank_high_ok": tank_high_ok,
            "tank_low_ok": tank_low_ok,
            "tank_fail_streak": self.tank_fail_streak,
            "tank_valid_streak": self.tank_valid_streak,
            "tank_invalid_ms": tank_invalid_ms,
            "clock_synced": self.clock_synced,
            "uptime_ms": now_ms,
            "expander_ok": self.expander_ok,
            "expander_ok_count": self.expander_ok_streak if self.expander_ok else 0,
        }
        transitions = self.alarms.update(now_ms, signals)
        for code, raised in transitions:
            self.emit_event(
                "alarm.raised" if raised else "alarm.cleared",
                code=code,
                severity=self.alarms.severity(code),
                data=self._alarm_context(code, raised),
            )

    # ------------------------------------------------------------------
    # Config apply
    # ------------------------------------------------------------------
    def apply_config(self, payload):
        ack_fields = self.config_store.apply(payload, persist=self._persist_config)
        ack = build_config_ack(
            self.device_id,
            ack_fields["attempted_version"],
            ack_fields["status"],
            ack_fields["reason_code"],
            ack_fields["applied_version"],
            ack_fields["applied_hash"],
            self._ts(),
        )
        if ack_fields["status"] == "applied":
            self.emit_event(
                "config.applied",
                data={
                    "config_version": ack_fields["applied_version"],
                    "config_hash": ack_fields["applied_hash"],
                },
            )
            if self.livestock_mode != LIVESTOCK_MODEL:
                self._cancel_invalid_pauses(self.now_ms)
        else:
            self.emit_event(
                "config.rejected",
                reason_code=ack_fields["reason_code"],
                data={"attempted_version": ack_fields["attempted_version"]},
            )
        self._recompute_blocks()
        return ack

    # ------------------------------------------------------------------
    # Command entry / tick / snapshot
    # ------------------------------------------------------------------
    def handle_command(self, cmd, now_ms, now_utc=None):
        self.now_ms = now_ms
        if now_utc is not None:
            self.now_utc = now_utc
        acks = self.commands.handle(cmd, now_ms, now_utc if now_utc is not None else self.now_utc)
        return acks

    def _update_ir_events(self, now_ms):
        for item in self.sensors["ir"]:
            zone = item["zone"]
            detected = bool(item["detected"])
            previous = self.ir_previous.get(zone, False)
            self.ir_previous[zone] = detected
            if detected and not previous:
                last = self.ir_last_event_ms.get(zone)
                if last is None or now_ms - last >= 10000:
                    self.ir_last_event_ms[zone] = now_ms
                    self.emit_event(
                        "ir.detected",
                        data={"zone": zone, "rate_limited": False},
                    )

    def tick(self, now_ms, utc_epoch_s=None):
        self.now_ms = now_ms
        if utc_epoch_s is not None:
            self.now_utc = utc_epoch_s
        # Snapshot the actuators that were active during the interval ending
        # at this tick *before* stops/starts at this tick.  Otherwise a run
        # that ends exactly on its deadline would accrue zero runtime.
        active = self._active_map()
        self._recompute_blocks()
        self._cancel_invalid_pauses(now_ms)
        self._enforce_blocks(now_ms)
        if self.mode == MODE_AUTO:
            self._run_auto(now_ms)
        self._expire_timed_actions(now_ms)
        self._expire_pauses(now_ms)
        self.counters.tick(now_ms, self.now_utc if self.clock_synced else None, active)
        self._update_alarms(now_ms)
        self._update_ir_events(now_ms)
        return self.snapshot(now_ms)

    # ------------------------------------------------------------------
    # Snapshot builder (docs/05 section 4)
    # ------------------------------------------------------------------
    def _zone_blocked_by(self, index, zone_cfg, now_ms):
        target = IRRIGATION_TARGETS[index]
        block = self.blocks.get(target)
        if block:
            return block
        if self.mode != MODE_AUTO:
            return None
        runtime = self.counters.today_runtime_s(target)
        if runtime >= zone_cfg["max_runtime_per_day_s"]:
            return "DAILY_LIMIT"
        soil = self.sensors["soil"][index]
        if soil["valid"] and soil["pct"] <= zone_cfg["on_below_pct"]:
            started = self.cooldown_started_ms.get(target)
            if started is not None and now_ms - started < zone_cfg["cooldown_s"] * 1000:
                return "COOLDOWN"
        return None

    def _mist_blocked_by(self, now_ms):
        block = self.blocks.get(MIST_TARGET)
        if block:
            return block
        if self.mode != MODE_AUTO:
            return None
        mist_cfg = self.config["mist"]
        if self.counters.today_runtime_s(MIST_TARGET) >= mist_cfg["max_runtime_per_day_s"]:
            return "DAILY_LIMIT"
        air = self.sensors["air"]
        if air["valid"] and air["rh_pct"] <= mist_cfg["on_below_rh"]:
            started = self.cooldown_started_ms.get(MIST_TARGET)
            if started is not None and now_ms - started < mist_cfg["cooldown_s"] * 1000:
                return "COOLDOWN"
        return None

    def snapshot(self, now_ms=None, advance_seq=True):
        if now_ms is None:
            now_ms = self.now_ms
        self._recompute_blocks()
        sensors = self.sensors
        soil = [
            {
                "zone": index + 1,
                "raw": int(item["raw"]),
                "pct": item["pct"] if item["valid"] else 0,
                "valid": bool(item["valid"]),
            }
            for index, item in enumerate(sensors["soil"])
        ]
        air = sensors["air"]
        air_valid = bool(air["valid"])
        air_out = {
            "temp_c": air["temp_c"] if air_valid else None,
            "rh_pct": air["rh_pct"] if air_valid else None,
            "valid": air_valid,
        }
        tank_temp = self._tank_temp()
        tank_valid = bool(sensors["tank_water"]["valid"])
        tank_out = {
            "temp_c": tank_temp if tank_valid else None,
            "valid": tank_valid,
        }
        rain = sensors["rain_tank"]
        rain_out = {"low": bool(rain["low"]), "valid": bool(rain["valid"])}
        sump = sensors["sump"]
        estop = sensors["estop"]
        expander_ok = self.expander_ok
        sump_out = {
            "low": bool(sump["low"]),
            "valid": bool(sump["valid"]) and expander_ok,
        }
        estop_out = {
            "engaged": bool(estop["engaged"]),
            "valid": bool(estop["valid"]) and expander_ok,
        }
        ir_out = [
            {
                "zone": index + 1,
                "detected": bool(item["detected"]),
                "valid": bool(item["valid"]),
            }
            for index, item in enumerate(sensors["ir"])
        ]

        irrigation_out = []
        for index, target in enumerate(IRRIGATION_TARGETS):
            zone_cfg = self.config["irrigation"]["zones"][index]
            action = self.actions[target]
            on = bool(action["on"])
            source = action["source"] if on else "off"
            remaining = 0
            if on and action["deadline_ms"] is not None:
                remaining = ceil_seconds(action["deadline_ms"] - now_ms)
            blocked_by = None if on else self._zone_blocked_by(index, zone_cfg, now_ms)
            irrigation_out.append({
                "zone": index + 1,
                "on": on,
                "source": source,
                "remaining_s": remaining,
                "today_runtime_s": self.counters.today_runtime_s(target),
                "blocked_by": blocked_by,
            })

        mist_action = self.actions[MIST_TARGET]
        mist_on = bool(mist_action["on"])
        mist_remaining = 0
        if mist_on and mist_action["deadline_ms"] is not None:
            mist_remaining = ceil_seconds(mist_action["deadline_ms"] - now_ms)
        mist_out = {
            "on": mist_on,
            "source": mist_action["source"] if mist_on else "off",
            "remaining_s": mist_remaining,
            "today_runtime_s": self.counters.today_runtime_s(MIST_TARGET),
            "blocked_by": None if mist_on else self._mist_blocked_by(now_ms),
        }

        return_block = self.blocks.get(RETURN_PUMP_TARGET)
        return_on = self._return_pump_on()
        if return_on:
            return_source = "auto"
            return_remaining = 0
        elif return_block:
            return_source = "off"
            return_remaining = 0
        elif self.return_pause.paused:
            return_source = "maintenance"
            return_remaining = self.return_pause.remaining_s(now_ms)
        else:
            return_source = "off"
            return_remaining = 0
        return_out = {
            "on": return_on,
            "source": return_source,
            "remaining_s": return_remaining,
            "blocked_by": return_block,
        }

        aerator_paused = self._aerator_paused()
        aerator_out = {
            "on": not aerator_paused,
            "paused": aerator_paused,
            "remaining_s": self.aerator_pause.remaining_s(now_ms) if aerator_paused else 0,
        }

        ts_utc = self._ts()
        day = self.counters.day
        return build_state(
            device_id=self.device_id,
            boot_id=self.boot_id,
            seq=self.next_seq() if advance_seq else self.seq,
            ts_utc=ts_utc,
            uptime_ms=now_ms,
            clock_synced=self.clock_synced,
            day=day,
            mode=self.mode,
            livestock_mode=self.livestock_mode,
            config_version=self.config_version,
            config_hash=self.config_hash,
            wifi_rssi_dbm=None,
            sensors={
                "soil": soil,
                "air": air_out,
                "tank_water": tank_out,
                "rain_tank": rain_out,
                "sump": sump_out,
                "estop": estop_out,
                "ir": ir_out,
            },
            actuators={
                "irrigation": irrigation_out,
                "mist": mist_out,
                "return_pump": return_out,
                "aerator": aerator_out,
            },
            alarms=self.alarms.snapshot(),
            source=self.source,
            hardware_rev=self.hardware_rev,
            fw=self.fw,
            schema=SCHEMA_VERSION,
        )
