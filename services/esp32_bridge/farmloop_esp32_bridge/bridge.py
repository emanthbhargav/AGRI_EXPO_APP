"""ESP32 serial <-> Farm Loop MQTT contract bridge (H0, schema 1)."""

from __future__ import annotations

import json
import logging
import queue
import ssl
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion

log = logging.getLogger("farmloop.esp32_bridge")

TOPIC_ROOT = "farmloop/v1"
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
RUN_DURATION_GRACE_S = 5.0


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_z(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def device_topic(site_id: str, device_id: str, channel: str) -> str:
    return f"{TOPIC_ROOT}/sites/{site_id}/devices/{device_id}/{channel}"


def parse_iso_utc(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def parse_state_line(line: str) -> dict[str, Any] | None:
    """Return a schema-1 state snapshot from a serial line, else None."""
    text = line.strip().lstrip("\ufeff")
    if not text.startswith("{") or not text.endswith("}"):
        return None
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    if data.get("schema") != 1 or not isinstance(data.get("device_id"), str):
        return None
    if not isinstance(data.get("sensors"), dict) or not isinstance(
        data.get("actuators"), dict
    ):
        return None
    return data


def build_online_status(
    device_id: str, *, fw: str | None, moment: datetime | None = None
) -> dict[str, Any]:
    return {
        "schema": 1,
        "device_id": device_id,
        "online": True,
        "source": "device",
        "fw": fw or "h0-0.1.0",
        "ts_utc": iso_z(moment or utc_now()),
    }


def build_offline_status(device_id: str, *, reason: str) -> dict[str, Any]:
    return {
        "schema": 1,
        "device_id": device_id,
        "online": False,
        "reason": reason,
    }


def _actuator_on(state: dict[str, Any], target: str) -> bool:
    actuators = state.get("actuators") or {}
    if target.startswith("irrigation.zone."):
        try:
            zone = int(target.rsplit(".", 1)[1])
            for entry in actuators.get("irrigation") or []:
                if entry.get("zone") == zone:
                    return bool(entry.get("on"))
        except (ValueError, AttributeError):
            return False
        return False
    if target == "mist":
        return bool((actuators.get("mist") or {}).get("on"))
    if target == "return_pump":
        return bool((actuators.get("return_pump") or {}).get("on"))
    if target == "aerator":
        return bool((actuators.get("aerator") or {}).get("on"))
    return False


def _serial_target(target: Any) -> str | None:
    if not isinstance(target, str):
        return None
    if target.startswith("irrigation.zone."):
        suffix = target.rsplit(".", 1)[1]
        if suffix in ("1", "2", "3", "4"):
            return "z" + suffix
        return None
    if target in ("mist", "aerator", "return_pump"):
        return target
    return None


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


class CommandProcessor:
    """Validates worker commands and translates supported ones to serial CLI.

    This mirrors the firmware's remote command semantics (clock-synced check,
    expiry, device id, dedupe) because the serial service CLI intentionally
    skips those remote checks for bench bring-up. Safety blocks and duration
    rules are still enforced by the firmware domain on the device.
    """

    def __init__(
        self,
        device_id: str,
        send_serial: Callable[[str], str | None],
        publish_ack: Callable[[dict[str, Any]], None],
        *,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.device_id = device_id
        self._send_serial = send_serial
        self._publish_ack = publish_ack
        self._clock = clock
        self._latest_state: dict[str, Any] | None = None
        self._acks: dict[str, list[dict[str, Any]]] = {}
        self._order: list[str] = []
        self._pending_runs: dict[str, dict[str, Any]] = {}

    # -- state updates -----------------------------------------------------
    def set_state(self, state: dict[str, Any]) -> None:
        self._latest_state = state

    def on_state(self, state: dict[str, Any]) -> None:
        """Check accepted manual runs for completion against authoritative state."""
        self.set_state(state)
        for cmd_id, pending in list(self._pending_runs.items()):
            target = pending["target"]
            if _actuator_on(state, target):
                pending["seen_on"] = True
                continue
            now_s = time.monotonic()
            if pending["seen_on"] or now_s >= pending["deadline"]:
                status = "completed" if pending["seen_on"] else "failed"
                reason = None if pending["seen_on"] else "COMPLETION_TIMEOUT"
                ack = self._ack(cmd_id, status, reason)
                self._pending_runs.pop(cmd_id, None)
                # Keep the accepted ack first for duplicate-command replays.
                self._acks.setdefault(cmd_id, []).append(ack)
                self._publish_ack(ack)

    # -- acks --------------------------------------------------------------
    def _ack(
        self, cmd_id: str | None, status: str, reason: str | None = None
    ) -> dict[str, Any]:
        return {
            "schema": 1,
            "device_id": self.device_id,
            "cmd_id": cmd_id,
            "status": status,
            "reason_code": reason,
            "ts_utc": iso_z(self._clock()),
        }

    def _emit(self, acks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        for ack in acks:
            self._publish_ack(ack)
        return acks

    def _remember_and_emit(
        self, cmd_id: str, acks: list[dict[str, Any]], *, remember: bool = True
    ) -> list[dict[str, Any]]:
        if remember:
            if cmd_id not in self._acks:
                self._order.append(cmd_id)
                if len(self._order) > 32:
                    old = self._order.pop(0)
                    self._acks.pop(old, None)
                    self._pending_runs.pop(old, None)
            self._acks[cmd_id] = acks
        return self._emit(acks)

    def _reject(
        self, cmd_id: str, reason: str, *, remember: bool = True
    ) -> list[dict[str, Any]]:
        return self._remember_and_emit(
            cmd_id,
            [self._ack(cmd_id, "rejected", reason)],
            remember=remember,
        )

    def _done(self, cmd_id: str) -> list[dict[str, Any]]:
        return self._remember_and_emit(
            cmd_id,
            [self._ack(cmd_id, "accepted"), self._ack(cmd_id, "completed")],
        )

    # -- serial response handling -------------------------------------------
    @staticmethod
    def _response_status(response: str | None) -> tuple[str, str | None]:
        if response is None:
            return "rejected", "INVALID_PARAMS"
        text = response.strip()
        if text.startswith("OK"):
            return "ok", None
        if text.startswith("REJECTED"):
            parts = text.split()
            code = parts[1] if len(parts) > 1 else "INVALID_PARAMS"
            return "rejected", code
        if text.startswith("ERR"):
            return "rejected", "INVALID_PARAMS"
        return "rejected", "INTERNAL"

    # -- command entry point ------------------------------------------------
    def handle_command(self, cmd: Any) -> list[dict[str, Any]]:
        if not isinstance(cmd, dict):
            return []
        cmd_id = cmd.get("cmd_id")
        if not isinstance(cmd_id, str) or not cmd_id:
            return []
        # Duplicate delivery re-sends the stored acks without re-executing.
        if cmd_id in self._acks:
            stored = self._acks[cmd_id]
            return self._emit(stored)
        if cmd.get("schema") != 1:
            return self._reject(cmd_id, "INVALID_COMMAND", remember=False)
        if cmd.get("device_id") != self.device_id:
            return self._reject(cmd_id, "INVALID_COMMAND", remember=False)
        ctype = cmd.get("type")
        if not isinstance(ctype, str):
            return self._reject(cmd_id, "INVALID_COMMAND", remember=False)

        state = self._latest_state
        if state is None or not state.get("clock_synced"):
            # Firmware remote contract rejects all commands until clock sync.
            return self._reject(cmd_id, "CLOCK_UNSYNCED", remember=False)
        expires = parse_iso_utc(cmd.get("expires_at"))
        if expires is None:
            return self._reject(cmd_id, "INVALID_COMMAND", remember=False)
        if self._clock() > expires:
            return self._reject(cmd_id, "COMMAND_EXPIRED", remember=False)

        params = cmd.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return self._reject(cmd_id, "INVALID_PARAMS")
        target = cmd.get("target")

        if ctype == "set_mode":
            mode = params.get("mode")
            if mode not in ("AUTO", "MANUAL", "MAINTENANCE"):
                return self._reject(cmd_id, "INVALID_PARAMS")
            line = "maint" if mode == "MAINTENANCE" else f"mode {mode.lower()}"
            kind, reason = self._response_status(self._send_serial(line))
            if kind != "ok":
                return self._reject(cmd_id, reason or "INVALID_PARAMS")
            return self._done(cmd_id)

        if ctype == "run_actuator":
            serial_t = _serial_target(target)
            if serial_t not in ("z1", "z2", "z3", "z4", "mist"):
                return self._reject(cmd_id, "UNKNOWN_TARGET")
            duration = params.get("duration_s")
            if not _is_int(duration):
                return self._reject(cmd_id, "INVALID_DURATION")
            limit = 60 if serial_t.startswith("z") else 30
            if duration > limit:
                return self._reject(cmd_id, "DURATION_EXCEEDS_LIMIT")
            if duration < 5:
                return self._reject(cmd_id, "INVALID_DURATION")
            if state.get("mode") == "MAINTENANCE":
                return self._reject(cmd_id, "MODE_NOT_ALLOWED")
            if _actuator_on(state, target):
                return self._reject(cmd_id, "ALREADY_RUNNING")
            kind, reason = self._response_status(
                self._send_serial(f"run {serial_t} {duration}")
            )
            if kind != "ok":
                return self._reject(cmd_id, reason or "INVALID_PARAMS")
            ack = self._ack(cmd_id, "accepted")
            self._pending_runs[cmd_id] = {
                "target": target,
                "seen_on": False,
                "deadline": time.monotonic() + duration + RUN_DURATION_GRACE_S,
            }
            return self._remember_and_emit(cmd_id, [ack])

        if ctype == "stop_actuator":
            serial_t = _serial_target(target)
            if serial_t not in ("z1", "z2", "z3", "z4", "mist"):
                return self._reject(cmd_id, "UNKNOWN_TARGET")
            kind, reason = self._response_status(self._send_serial(f"stop {serial_t}"))
            if kind != "ok":
                return self._reject(cmd_id, reason or "INVALID_PARAMS")
            return self._done(cmd_id)

        if ctype == "stop_irrigation":
            kind, reason = self._response_status(self._send_serial("stop all"))
            if kind != "ok":
                return self._reject(cmd_id, reason or "INVALID_PARAMS")
            return self._done(cmd_id)

        if ctype == "enter_maintenance":
            kind, reason = self._response_status(self._send_serial("maint"))
            if kind != "ok":
                return self._reject(cmd_id, reason or "INVALID_PARAMS")
            return self._done(cmd_id)

        if ctype == "exit_maintenance":
            kind, reason = self._response_status(self._send_serial("exit-maint"))
            if kind != "ok":
                return self._reject(cmd_id, reason or "INVALID_PARAMS")
            return self._done(cmd_id)

        if ctype in ("pause_aerator", "pause_return_pump"):
            expected_target = "aerator" if ctype == "pause_aerator" else "return_pump"
            if target != expected_target:
                return self._reject(cmd_id, "UNKNOWN_TARGET")
            duration = params.get("duration_s")
            if not _is_int(duration):
                return self._reject(cmd_id, "INVALID_DURATION")
            if duration < 60:
                return self._reject(cmd_id, "INVALID_DURATION")
            if duration > 600:
                return self._reject(cmd_id, "DURATION_EXCEEDS_LIMIT")
            serial_name = "aerator" if ctype == "pause_aerator" else "return"
            kind, reason = self._response_status(
                self._send_serial(f"pause {serial_name} {duration}")
            )
            if kind != "ok":
                return self._reject(cmd_id, reason or "INVALID_PARAMS")
            return self._done(cmd_id)

        return self._reject(cmd_id, "UNKNOWN_COMMAND")


class DeviceBridge:
    """Bridges an ESP32 AGRI_SYNC serial CLI to the H0 MQTT contract."""

    def __init__(
        self,
        *,
        serial_factory: Callable[[], Any],
        site_id: str,
        device_id: str,
        mqtt_host: str,
        mqtt_port: int,
        plaintext_localhost: bool,
        username: str | None = None,
        password: str | None = None,
        poll_interval: float = 2.0,
        serial_timeout: float = 1.5,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.site_id = site_id
        self.device_id = device_id
        self._mqtt_host = mqtt_host
        self._mqtt_port = mqtt_port
        self._serial_factory = serial_factory
        self._serial: Any = None
        self._poll_interval = poll_interval
        self._serial_timeout = serial_timeout
        self._clock = clock
        self._stop = threading.Event()
        self._commands: "queue.Queue[bytes]" = queue.Queue()
        self._latest_state: dict[str, Any] | None = None
        self._line_buf = b""
        self._last_retained = 0.0
        self._online = False
        self._mqtt_connected = False

        if plaintext_localhost and mqtt_host not in LOOPBACK_HOSTS:
            raise ValueError(
                "plaintext MQTT is only allowed on a loopback host (127.0.0.1)"
            )
        self._use_tls = not plaintext_localhost

        self._topic_status = device_topic(site_id, device_id, "status")
        self._topic_state = device_topic(site_id, device_id, "state")
        self._topic_ack = device_topic(site_id, device_id, "ack")
        self._topic_cmd = device_topic(site_id, device_id, "cmd")
        self._topic_config = device_topic(site_id, device_id, "config")

        self._processor = CommandProcessor(
            device_id,
            self._send_serial,
            self._publish_ack,
            clock=clock,
        )

        client = mqtt.Client(
            callback_api_version=CallbackAPIVersion.VERSION2,
            client_id="esp32-serial-bridge",
            clean_session=True,
            protocol=mqtt.MQTTv311,
        )
        if username:
            client.username_pw_set(username, password or "")
        if self._use_tls:
            client.tls_set(cert_reqs=ssl.CERT_REQUIRED, tls_version=ssl.PROTOCOL_TLS_CLIENT)
            client.tls_insecure_set(False)
        client.will_set(
            self._topic_status,
            payload=json.dumps(build_offline_status(device_id, reason="lwt")),
            qos=1,
            retain=True,
        )
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        self._client = client

    # -- MQTT callbacks ----------------------------------------------------
    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        failed = getattr(reason_code, "is_failure", None)
        if failed is None:
            failed = reason_code != 0
        if failed:
            log.error("mqtt connect failed: %s", reason_code)
            return
        self._mqtt_connected = True
        client.subscribe([(self._topic_cmd, 1), (self._topic_config, 1)])
        log.info("mqtt connected to %s", self._mqtt_target())
        if self._online:
            self._publish_online_status()

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties) -> None:
        self._mqtt_connected = False
        if not self._stop.is_set():
            log.warning("mqtt disconnected: %s", reason_code)

    def _on_message(self, client, userdata, message) -> None:
        topic = getattr(message, "topic", "")
        if topic == self._topic_cmd:
            self._commands.put(bytes(message.payload))
        elif topic == self._topic_config:
            # The AGRI_SYNC firmware does not expose a serial config-apply
            # command; ignore config pushes (documented limitation).
            log.debug("ignored config message (serial firmware has no apply command)")

    def _mqtt_target(self) -> str:
        return f"{'mqtts' if self._use_tls else 'mqtt'}://{self._mqtt_host}:{self._mqtt_port}"

    def _publish_online_status(self) -> None:
        payload = build_online_status(
            self.device_id,
            fw=(self._latest_state or {}).get("fw"),
            moment=self._clock(),
        )
        self._client.publish(
            self._topic_status,
            json.dumps(payload),
            qos=1,
            retain=True,
        )

    def _publish_offline_status(self, reason: str) -> None:
        try:
            self._client.publish(
                self._topic_status,
                json.dumps(build_offline_status(self.device_id, reason=reason)),
                qos=1,
                retain=True,
            )
            time.sleep(0.15)
        except Exception:
            pass

    def _publish_ack(self, ack: dict[str, Any]) -> None:
        try:
            self._client.publish(
                self._topic_ack, json.dumps(ack), qos=1, retain=False
            )
        except Exception as exc:
            log.warning("ack publish failed: %s", type(exc).__name__)

    # -- serial I/O --------------------------------------------------------
    def _open_serial(self) -> None:
        ser = self._serial_factory()
        self._serial = ser
        self._line_buf = b""
        log.info("serial port opened")

    def _close_serial(self) -> None:
        ser = self._serial
        self._serial = None
        if ser is not None:
            try:
                ser.close()
            except Exception:
                pass

    def _write_line(self, text: str) -> None:
        ser = self._serial
        if ser is None:
            raise OSError("serial port is not open")
        ser.write((text + "\r\n").encode("ascii"))
        ser.flush()

    def _read_available_lines(self, timeout: float = 0.1) -> list[str]:
        ser = self._serial
        if ser is None:
            return []
        lines: list[str] = []
        deadline = time.monotonic() + timeout
        while True:
            try:
                waiting = getattr(ser, "in_waiting", 0) or 0
            except Exception:
                waiting = 0
            if waiting:
                chunk = ser.read(waiting)
            else:
                chunk = b""
            if chunk:
                self._line_buf += chunk
                while b"\n" in self._line_buf:
                    raw, self._line_buf = self._line_buf.split(b"\n", 1)
                    lines.append(raw.decode("utf-8", errors="replace").strip())
                continue
            if lines or time.monotonic() >= deadline:
                break
            time.sleep(0.01)
        return lines

    def _handle_line(self, line: str) -> None:
        if not line:
            return
        state = parse_state_line(line)
        if state is not None:
            if state.get("device_id") != self.device_id:
                log.warning("ignored state for unexpected device id")
                return
            self._latest_state = state
            self._processor.on_state(state)
            self._publish_state(state)
            return
        if line.startswith("EVENT "):
            log.info("device %s", line[:160])
        elif "AGRI_SYNC" in line or line.startswith("boot:") or line.startswith("FATAL"):
            log.info("device: %s", line[:160])

    def _publish_state(self, state: dict[str, Any]) -> None:
        now = time.monotonic()
        retain = (now - self._last_retained) >= 30.0
        if retain:
            self._last_retained = now
        try:
            self._client.publish(
                self._topic_state,
                json.dumps(state, separators=(",", ":")),
                qos=1,
                retain=retain,
            )
        except Exception as exc:
            log.warning("state publish failed: %s", type(exc).__name__)

    def _drain(self) -> None:
        for line in self._read_available_lines(0.05):
            self._handle_line(line)

    def _send_serial(self, command: str) -> str | None:
        """Send one serial CLI command and wait for its OK/REJECTED/ERR reply."""
        try:
            self._write_line(command)
        except Exception as exc:
            log.warning("serial write failed: %s", type(exc).__name__)
            return None
        deadline = time.monotonic() + self._serial_timeout
        while time.monotonic() < deadline:
            for line in self._read_available_lines(0.1):
                stripped = line.strip()
                if (
                    stripped.startswith("OK")
                    or stripped.startswith("REJECTED")
                    or stripped.startswith("ERR")
                ):
                    return stripped
                self._handle_line(stripped)
        return None

    # -- main loop ---------------------------------------------------------
    def run(self, stop_event: threading.Event | None = None) -> int:
        stop = stop_event or self._stop
        self._client.connect_async(self._mqtt_host, self._mqtt_port, keepalive=30)
        self._client.loop_start()
        backoff = 0.0
        last_poll = 0.0
        try:
            while not stop.is_set():
                try:
                    if self._serial is None:
                        self._open_serial()
                        # Opening the CP210x port resets the ESP32 into its safe
                        # boot; give the firmware a moment before polling.
                        time.sleep(0.8)
                        self._drain()
                        self._online = True
                        backoff = 0.0
                        if self._mqtt_connected:
                            self._publish_online_status()
                        last_poll = 0.0
                    # Poll the schema-1 snapshot at a fixed cadence.
                    now = time.monotonic()
                    if now - last_poll >= self._poll_interval:
                        self._write_line("json")
                        last_poll = now
                    self._drain()
                    # Handle queued MQTT commands on this (serial-owning) thread.
                    while True:
                        try:
                            payload = self._commands.get_nowait()
                        except queue.Empty:
                            break
                        try:
                            cmd = json.loads(payload.decode("utf-8"))
                        except Exception:
                            log.warning("ignored malformed command payload")
                            continue
                        acks = self._processor.handle_command(cmd)
                        log.info(
                            "command %s -> %s",
                            cmd.get("type") if isinstance(cmd, dict) else "?",
                            ",".join(a.get("status", "?") for a in acks) or "ignored",
                        )
                    time.sleep(0.05)
                except KeyboardInterrupt:
                    break
                except Exception as exc:
                    log.warning(
                        "serial error: %s: %s; retrying in %.1fs",
                        type(exc).__name__,
                        str(exc)[:120],
                        max(backoff, 1.0),
                    )
                    self._online = False
                    if self._mqtt_connected:
                        self._publish_offline_status("lwt")
                    self._close_serial()
                    backoff = min(5.0, max(1.0, backoff * 2 if backoff else 1.0))
                    time.sleep(backoff)
        finally:
            self._online = False
            try:
                if self._client.is_connected():
                    self._publish_offline_status("shutdown")
            finally:
                self._close_serial()
                try:
                    self._client.disconnect()
                except Exception:
                    pass
                try:
                    self._client.loop_stop()
                except Exception:
                    pass
        return 0
