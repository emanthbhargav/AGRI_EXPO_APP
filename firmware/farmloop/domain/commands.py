"""Edge command validation, dedupe cache and command state machine."""

from .constants import (
    AERATOR_TARGET,
    COMMAND_TYPES,
    DEDUPE_CACHE_SIZE,
    DEDUPE_TTL_MS,
    MODE_AUTO,
    MODE_MAINTENANCE,
    MODE_MANUAL,
    MODES,
    RETURN_PUMP_TARGET,
    RUN_TARGETS,
    SCHEMA_VERSION,
)
from .modes import set_mode_reason
from .rules import manual_duration_limits
from .safety import (
    aerator_pause_reason,
    command_block,
    return_pump_pause_reason,
)
from .timeutil import parse_iso_utc


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


class CommandValidator:
    """Stateless validator mirroring docs/05 section 7."""

    @staticmethod
    def validate(cmd, ctx):
        """Return ``(ok, reason_code, meta)``.

        ``ctx`` fields: device_id, now_utc, clock_synced, mode, livestock_mode,
        config, blocks, active, aerator_paused, return_paused, sump_low.
        """
        meta = {}
        if not isinstance(cmd, dict):
            return False, "INVALID_COMMAND", meta
        if cmd.get("schema") != SCHEMA_VERSION:
            return False, "INVALID_COMMAND", meta
        if cmd.get("device_id") != ctx.get("device_id"):
            return False, "INVALID_COMMAND", meta
        cmd_id = cmd.get("cmd_id")
        if not isinstance(cmd_id, str) or not cmd_id:
            return False, "INVALID_COMMAND", meta
        meta["cmd_id"] = cmd_id
        command_type = cmd.get("type")
        if command_type not in COMMAND_TYPES:
            return False, "UNKNOWN_COMMAND", meta
        meta["type"] = command_type

        expires_raw = cmd.get("expires_at")
        if not isinstance(expires_raw, str):
            return False, "INVALID_COMMAND", meta
        try:
            expires_at = parse_iso_utc(expires_raw)
        except Exception:
            return False, "INVALID_COMMAND", meta
        meta["expires_at"] = expires_at

        if not ctx.get("clock_synced"):
            return False, "CLOCK_UNSYNCED", meta
        now_utc = ctx.get("now_utc")
        if now_utc is None:
            return False, "CLOCK_UNSYNCED", meta
        if now_utc > expires_at:
            return False, "COMMAND_EXPIRED", meta

        params = cmd.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return False, "INVALID_PARAMS", meta
        target = cmd.get("target")
        mode = ctx.get("mode")
        livestock_mode = ctx.get("livestock_mode", "model")
        blocks = ctx.get("blocks", {})
        active = ctx.get("active", {})

        if command_type == "set_mode":
            if target is not None:
                return False, "INVALID_PARAMS", meta
            target_mode = params.get("mode")
            if target_mode not in MODES:
                return False, "MODE_NOT_ALLOWED", meta
            reason = set_mode_reason(mode, target_mode)
            if reason:
                return False, reason, meta
            meta["mode"] = target_mode
            return True, None, meta

        if command_type == "run_actuator":
            if target not in RUN_TARGETS:
                return False, "UNKNOWN_TARGET", meta
            meta["target"] = target
            if mode not in (MODE_AUTO, MODE_MANUAL):
                return False, "MODE_NOT_ALLOWED", meta
            duration = params.get("duration_s")
            if not _is_int(duration):
                return False, "INVALID_DURATION", meta
            low, high = manual_duration_limits(target)
            if duration < low:
                return False, "INVALID_DURATION", meta
            if duration > high:
                return False, "DURATION_EXCEEDS_LIMIT", meta
            if active.get(target):
                return False, "ALREADY_RUNNING", meta
            block = command_block(blocks, target)
            if block:
                return False, block, meta
            meta["duration_s"] = duration
            return True, None, meta

        if command_type == "stop_actuator":
            if target not in RUN_TARGETS:
                return False, "UNKNOWN_TARGET", meta
            meta["target"] = target
            return True, None, meta

        if command_type == "stop_irrigation":
            if target is not None:
                return False, "INVALID_PARAMS", meta
            return True, None, meta

        if command_type == "enter_maintenance":
            if target is not None:
                return False, "INVALID_PARAMS", meta
            if mode == MODE_MAINTENANCE:
                return False, "MODE_NOT_ALLOWED", meta
            return True, None, meta

        if command_type == "exit_maintenance":
            if target is not None:
                return False, "INVALID_PARAMS", meta
            if mode != MODE_MAINTENANCE:
                return False, "MODE_NOT_ALLOWED", meta
            return True, None, meta

        if command_type == "pause_aerator":
            if target != AERATOR_TARGET:
                return False, "UNKNOWN_TARGET", meta
            if not ctx.get("expander_ok", True):
                return False, "IO_EXPANDER_FAULT", meta
            if ctx.get("estop_engaged", False):
                return False, "E_STOP_ENGAGED", meta
            duration = params.get("duration_s")
            config = ctx.get("config")
            max_s = config["aquaponics"]["aerator_pause_max_s"] if config else 600
            reason = aerator_pause_reason(
                mode, livestock_mode, duration, bool(ctx.get("aerator_paused"))
            )
            if reason is None and duration > max_s:
                reason = "DURATION_EXCEEDS_LIMIT"
            if reason:
                return False, reason, meta
            meta["target"] = target
            meta["duration_s"] = duration
            return True, None, meta

        if command_type == "pause_return_pump":
            if target != RETURN_PUMP_TARGET:
                return False, "UNKNOWN_TARGET", meta
            if not ctx.get("expander_ok", True):
                return False, "IO_EXPANDER_FAULT", meta
            if ctx.get("estop_engaged", False):
                return False, "E_STOP_ENGAGED", meta
            duration = params.get("duration_s")
            config = ctx.get("config")
            max_s = config["aquaponics"]["return_pump_pause_max_s"] if config else 600
            reason = return_pump_pause_reason(
                mode, livestock_mode, duration,
                bool(ctx.get("return_paused")),
                bool(ctx.get("sump_low")) or blocks.get(RETURN_PUMP_TARGET) == "SUMP_LOW",
            )
            if reason is None and duration > max_s:
                reason = "DURATION_EXCEEDS_LIMIT"
            if reason:
                return False, reason, meta
            meta["target"] = target
            meta["duration_s"] = duration
            return True, None, meta

        return False, "UNKNOWN_COMMAND", meta


class CommandHandler:
    """Stateful dedupe + execution glue.  The control engine owns the state."""

    def __init__(self, engine):
        self.engine = engine
        self.seen = {}
        self._order = []

    def _prune(self, now_ms):
        stale = [
            cmd_id for cmd_id, entry in self.seen.items()
            if now_ms - entry["at"] > DEDUPE_TTL_MS
        ]
        for cmd_id in stale:
            self.seen.pop(cmd_id, None)
            try:
                self._order.remove(cmd_id)
            except ValueError:
                pass
        while len(self._order) > DEDUPE_CACHE_SIZE:
            old = self._order.pop(0)
            self.seen.pop(old, None)

    def remember_ack(self, cmd_id, ack, now_ms):
        if cmd_id is None:
            return
        if cmd_id not in self.seen:
            self._order.append(cmd_id)
        self.seen[cmd_id] = {"at": now_ms, "ack": dict(ack)}
        self._prune(now_ms)

    def handle(self, cmd, now_ms, now_utc):
        """Validate and execute one command; returns the acks to publish."""
        self._prune(now_ms)
        cmd_id = cmd.get("cmd_id") if isinstance(cmd, dict) else None
        if isinstance(cmd_id, str) and cmd_id in self.seen:
            stored = self.seen[cmd_id]["ack"]
            ack = self.engine.queue_ack(
                cmd_id, stored["status"], stored["reason_code"]
            )
            return [ack]

        ctx = self.engine.command_context(now_utc)
        ok, reason, meta = CommandValidator.validate(cmd, ctx)
        if not ok:
            ack = self.engine.queue_ack(cmd_id, "rejected", reason)
            self.remember_ack(cmd_id, ack, now_ms)
            self.engine.emit_event("command.rejected", cmd_id=cmd_id, reason_code=reason)
            return [ack]

        command_type = meta["type"]
        acks = [self.engine.queue_ack(cmd_id, "accepted", None)]

        if command_type == "set_mode":
            self.engine.apply_set_mode(meta["mode"], "app")
        elif command_type == "run_actuator":
            self.engine.start_manual(meta["target"], meta["duration_s"], cmd_id, now_ms)
        elif command_type == "stop_actuator":
            self.engine.stop_target_from_command(meta["target"])
        elif command_type == "stop_irrigation":
            self.engine.stop_all_irrigation_and_mist()
        elif command_type == "enter_maintenance":
            self.engine.enter_maintenance(now_ms)
        elif command_type == "exit_maintenance":
            self.engine.exit_maintenance(now_ms)
        elif command_type == "pause_aerator":
            self.engine.pause_aerator(meta["duration_s"], now_ms)
        elif command_type == "pause_return_pump":
            self.engine.pause_return_pump(meta["duration_s"], now_ms)

        # Short commands complete immediately; run_actuator completes in tick().
        if command_type != "run_actuator":
            final = self.engine.queue_ack(cmd_id, "completed", None)
            acks.append(final)
            self.remember_ack(cmd_id, final, now_ms)
        else:
            self.remember_ack(cmd_id, acks[0], now_ms)
        return acks
