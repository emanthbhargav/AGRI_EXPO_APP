"""Interactive CLI for the Farm Loop H0 device simulator.

Run with ``python tools/simulator/farmloop_sim.py``. Without MQTT settings the
CLI runs local-only (state is still printed, scenarios still work). When
``MQTT_HOST``/``SITE_ID`` (or CLI overrides) are present it connects to the
broker using TLS by default; plaintext requires ``--plaintext-localhost`` and
is limited to 127.0.0.1.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import sys
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable, TextIO

from .config import DEFAULT_CONFIG_VERSION
from .control_api import SCENARIOS, ControlServer
from .engine import (
    DEFAULT_DEVICE_ID,
    DEFAULT_SITE_ID,
    SimulatorEngine,
    iso_z,
)
from .mqtt_adapter import MqttSettings, SimMqttAdapter

HOTKEY_HELP = """Hotkeys:
  w  rain tank low (debounced 3 s up, 5 s stable clear)
  s  sump low        (debounced 3 s up, 5 s stable clear)
  e  E-stop          (debounced 200 ms both ways)
  f  DHT fault       (air invalid now; DHT_FAULT after 3 samples ~6 s)
  p  soil zone 3 fault (invalid now; SOIL_SENSOR_FAULT after 30 s)
  o  IO expander fault (invalid now; expander alarm/fail-safe)
  t  tank temp +1.0 C      T  tank temp -1.0 C
  c  toggle clock synced
  status  print full state JSON + scenario status
  q  quit
"""

_QUIT_TOKENS = {"q", "quit", "exit"}
_HOTKEYS = {"w", "s", "e", "f", "p", "o", "t", "T", "c"}


def summarize_messages(messages: list[dict[str, Any]]) -> list[str]:
    """Render engine outbox messages as compact one-line summaries."""
    lines: list[str] = []
    for msg in messages:
        channel = msg.get("channel")
        payload = msg.get("payload") or {}
        ts = payload.get("ts_utc") or "clock_unsynced"
        if channel == "events":
            bits = [str(payload.get("type"))]
            if payload.get("code"):
                bits.append(str(payload["code"]))
            if payload.get("target"):
                bits.append(str(payload["target"]))
            if payload.get("cmd_id"):
                bits.append(f"cmd={payload['cmd_id']}")
            if payload.get("reason_code"):
                bits.append(f"reason={payload['reason_code']}")
            if payload.get("data"):
                bits.append(json.dumps(payload["data"], separators=(",", ":")))
            lines.append(
                f"[{ts}] event seq={payload.get('seq')} " + " ".join(bits)
            )
        elif channel == "ack":
            reason = payload.get("reason_code")
            suffix = f" reason={reason}" if reason else ""
            lines.append(
                f"[{ts}] ack {payload.get('status')} cmd={payload.get('cmd_id')}{suffix}"
            )
        elif channel == "config_ack":
            suffix = (
                f" reason={payload.get('reason_code')}"
                if payload.get("reason_code")
                else ""
            )
            lines.append(
                f"[{ts}] config_ack {payload.get('status')} "
                f"attempted=v{payload.get('attempted_version')} "
                f"applied=v{payload.get('applied_version')}/{payload.get('applied_hash')}"
                f"{suffix}"
            )
        elif channel == "state":
            acts = payload.get("actuators", {})
            active: list[str] = []
            for zone in acts.get("irrigation", []):
                if zone.get("on"):
                    active.append(
                        f"z{zone['zone']}={zone.get('source')}({zone.get('remaining_s')}s)"
                    )
                elif zone.get("blocked_by"):
                    active.append(f"z{zone['zone']}x{zone['blocked_by']}")
            mist = acts.get("mist", {})
            if mist.get("on"):
                active.append(f"mist={mist.get('source')}({mist.get('remaining_s')}s)")
            elif mist.get("blocked_by"):
                active.append(f"mist x{mist['blocked_by']}")
            ret = acts.get("return_pump", {})
            if ret.get("on"):
                active.append(f"return=on({ret.get('source')})")
            else:
                active.append(
                    f"return=off({ret.get('blocked_by') or 'paused'}, {ret.get('remaining_s')}s)"
                )
            aer = acts.get("aerator", {})
            active.append(
                "aerator=paused"
                if aer.get("paused")
                else "aerator=on"
            )
            alarms = ",".join(payload.get("alarms") or []) or "none"
            kind = "retained" if msg.get("retain") else "periodic"
            lines.append(
                f"[{ts}] state seq={payload.get('seq')} {kind} "
                f"mode={payload.get('mode')} alarms={alarms} "
                f"config=v{payload.get('config_version')}/{payload.get('config_hash')} "
                + " ".join(active)
            )
    return lines


# ---------------------------------------------------------------------------
# Input handling (TTY hotkeys on Windows / line input when piped)
# ---------------------------------------------------------------------------
class KeyReader:
    """Non-blocking key/token source for the CLI loop."""

    def __init__(self, stream: TextIO) -> None:
        self._stream = stream
        self._queue: "queue.Queue[str]" = queue.Queue()
        self._is_tty = bool(getattr(stream, "isatty", lambda: False)())
        self._win = os.name == "nt" and self._is_tty
        self._buffer = ""
        self._thread: threading.Thread | None = None
        if not self._win:
            self._thread = threading.Thread(
                target=self._read_lines, name="farmloop-sim-stdin", daemon=True
            )
            self._thread.start()

    def _read_lines(self) -> None:
        try:
            for line in iter(self._stream.readline, ""):
                self._queue.put(line.rstrip("\r\n"))
            self._queue.put("__eof__")
        except Exception:  # pragma: no cover
            self._queue.put("__eof__")

    def _poll_tty(self) -> list[str]:
        tokens: list[str] = []
        try:
            import msvcrt  # type: ignore
        except Exception:  # pragma: no cover
            return tokens
        while msvcrt.kbhit():
            ch = msvcrt.getwch()
            if ch in ("\x00", "\xe0"):
                # Consume the second code of special keys (arrows, F-keys).
                if msvcrt.kbhit():
                    msvcrt.getwch()
                continue
            if ch in ("\r", "\n"):
                text = self._buffer.strip()
                self._buffer = ""
                if text:
                    tokens.append(text)
                continue
            if ch == "\x03":  # Ctrl+C
                tokens.append("q")
                continue
            if ch in ("\x08", "\x7f"):
                self._buffer = self._buffer[:-1]
                continue
            if ch in _HOTKEYS and not self._buffer:
                tokens.append(ch)
                continue
            if ch.isprintable():
                self._buffer += ch
        return tokens

    def poll(self) -> list[str]:
        if self._win:
            return self._poll_tty()
        tokens: list[str] = []
        while True:
            try:
                item = self._queue.get_nowait()
            except queue.Empty:
                break
            tokens.append(item)
        return tokens


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------
class SimulatorApp:
    def __init__(
        self,
        engine: SimulatorEngine,
        *,
        adapter: SimMqttAdapter | None = None,
        lock: threading.RLock | None = None,
        out: TextIO | None = None,
    ) -> None:
        self.engine = engine
        self.adapter = adapter
        self.lock = lock or threading.RLock()
        self.out = out or sys.stdout
        self._print_lock = threading.Lock()

    # -- output ---------------------------------------------------------
    def print_lines(self, lines: list[str]) -> None:
        if not lines:
            return
        with self._print_lock:
            for line in lines:
                print(line, file=self.out)
            self.out.flush()

    def print_messages(self, messages: list[dict[str, Any]]) -> None:
        self.print_lines(summarize_messages(messages))

    def print_status(self) -> None:
        with self.lock:
            state = self.engine.build_state()
            scenarios = self.engine.scenario_status()
        text = json.dumps({"state": state, "scenarios": scenarios}, indent=2)
        with self._print_lock:
            print(text, file=self.out)
            self.out.flush()

    # -- message plumbing ------------------------------------------------
    def publish_and_print(self, messages: list[dict[str, Any]]) -> None:
        if self.adapter is not None:
            self.adapter.publish_messages(messages)
        self.print_messages(messages)

    def _on_mqtt_messages(self, messages: list[dict[str, Any]]) -> None:
        # Adapter already published them; only print.
        self.print_messages(messages)

    def emit_boot(self) -> None:
        with self.lock:
            pending = self.engine.drain_outbox()
        if self.adapter is not None:
            self.adapter.publish_messages(pending)
        self.print_messages(pending)

    def tick(self) -> None:
        with self.lock:
            self.engine.on_tick()
            pending = self.engine.drain_outbox()
        if pending:
            self.publish_and_print(pending)

    def act(self, fn: Callable[[], Any]) -> None:
        with self.lock:
            fn()
            pending = self.engine.drain_outbox()
        self.publish_and_print(pending)

    # -- hotkeys ---------------------------------------------------------
    def handle_token(self, token: str) -> bool:
        """Handle one hotkey/line command. Returns False when the app should quit."""
        tok = token.strip()
        if not tok:
            return True
        if tok in _QUIT_TOKENS or tok == "__eof__":
            return False
        if tok == "w":
            self.act(self.engine.toggle_rain_low)
        elif tok == "s":
            self.act(self.engine.toggle_sump_low)
        elif tok == "e":
            self.act(self.engine.toggle_estop)
        elif tok == "f":
            self.act(self.engine.toggle_dht_fault)
        elif tok == "p":
            self.act(self.engine.toggle_soil_fault)
        elif tok == "o":
            self.act(self.engine.toggle_expander_fault)
        elif tok == "t":
            self.act(lambda: self.engine.adjust_tank_temp(+1.0))
        elif tok == "T":
            self.act(lambda: self.engine.adjust_tank_temp(-1.0))
        elif tok == "c":
            self.act(self.engine.toggle_clock_synced)
        elif tok.lower() == "status":
            self.print_status()
        elif tok.lower() in ("h", "help", "?"):
            with self._print_lock:
                print(HOTKEY_HELP, file=self.out, end="")
                self.out.flush()
        else:
            # Accept HTTP-style scenario names as line commands too.
            if tok in SCENARIOS:
                self.act(getattr(self.engine, SCENARIOS[tok]))
            else:
                self.print_lines([f"unknown input {tok!r}; type help"] )
        return True


# ---------------------------------------------------------------------------
# CLI setup
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="farmloop_sim",
        description="Farm Loop H0 device simulator (docs/05 schema 1).",
    )
    parser.add_argument("--site-id", default=None, help="site id (default: env SITE_ID)")
    parser.add_argument("--device-id", default=None, help="device id (default: env DEVICE_ID or fl-esp32-001)")
    parser.add_argument("--host", default=None, help="MQTT broker host (default: env MQTT_HOST)")
    parser.add_argument("--port", type=int, default=None, help="MQTT broker port (default: env MQTT_PORT, TLS 8883 / plaintext 1883)")
    parser.add_argument("--ca-path", default=None, help="broker CA bundle path (default: env MQTT_CA_PATH)")
    parser.add_argument(
        "--plaintext-localhost",
        action="store_true",
        help="explicit opt-in to plaintext MQTT on 127.0.0.1 only (local test broker)",
    )
    parser.add_argument(
        "--offline",
        "--no-mqtt",
        dest="offline",
        action="store_true",
        help="do not connect to MQTT; run local-only",
    )
    parser.add_argument(
        "--control-port",
        type=int,
        default=None,
        help="optional 127.0.0.1 HTTP control port (default: env SIM_CONTROL_PORT)",
    )
    parser.add_argument(
        "--mode",
        choices=("MANUAL", "AUTO"),
        default="MANUAL",
        help="boot mode (default MANUAL, safe boot; AUTO runs local rules)",
    )
    parser.add_argument(
        "--tick-ms",
        type=int,
        default=100,
        help="engine tick interval in ms (default 100)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="emit one tick, print status, and exit (non-interactive smoke check)",
    )
    return parser


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in ("1", "true", "yes", "on")


def run(
    argv: list[str] | None = None,
    *,
    env: dict[str, str] | None = None,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    clock: Callable[[], datetime] | None = None,
) -> int:
    args = build_parser().parse_args(argv)
    env = dict(os.environ if env is None else env)
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout

    if args.tick_ms <= 0:
        print("--tick-ms must be > 0", file=sys.stderr)
        return 2

    device_id = (
        args.device_id
        or (env.get("DEVICE_ID") or "").strip()
        or DEFAULT_DEVICE_ID
    )
    site_id = (
        args.site_id
        or (env.get("SITE_ID") or "").strip()
        or DEFAULT_SITE_ID
    )

    allow_plaintext = args.plaintext_localhost or _truthy(
        env.get("MQTT_ALLOW_PLAINTEXT_LOCALHOST")
    )
    env_for_mqtt = dict(env)
    if args.site_id is not None:
        env_for_mqtt["SITE_ID"] = args.site_id
    env_for_mqtt["DEVICE_ID"] = device_id
    if args.host is not None:
        env_for_mqtt["MQTT_HOST"] = args.host
    if args.port is not None:
        env_for_mqtt["MQTT_PORT"] = str(args.port)
    if args.ca_path is not None:
        env_for_mqtt["MQTT_CA_PATH"] = args.ca_path

    mqtt_requested = any(
        [
            args.site_id is not None,
            args.host is not None,
            args.port is not None,
            args.plaintext_localhost,
            bool((env.get("MQTT_HOST") or "").strip()),
            bool((env.get("SITE_ID") or "").strip()),
        ]
    )

    settings: MqttSettings | None = None
    if not args.offline and not args.once:
        if mqtt_requested:
            try:
                settings = MqttSettings.from_env(
                    env_for_mqtt, allow_plaintext_localhost=allow_plaintext
                )
            except ValueError as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 2
            site_id = settings.site_id
            device_id = settings.device_id
        else:
            print(
                "MQTT not configured (MQTT_HOST / SITE_ID); running local-only. "
                "Use --help for broker options.",
                file=stdout,
            )

    engine_clock = clock or (lambda: datetime.now(timezone.utc))
    engine = SimulatorEngine(
        device_id=device_id,
        site_id=site_id,
        clock=engine_clock,
        initial_mode=args.mode,
    )
    lock = threading.RLock()

    adapter: SimMqttAdapter | None = None
    if settings is not None:
        adapter = SimMqttAdapter(engine, settings, lock=lock, on_messages=None)
    app = SimulatorApp(engine, adapter=adapter, lock=lock, out=stdout)
    if adapter is not None:
        adapter.on_messages = app._on_mqtt_messages

    control: ControlServer | None = None
    control_port_raw = args.control_port
    if control_port_raw is None:
        env_port = (env.get("SIM_CONTROL_PORT") or "").strip()
        if env_port:
            try:
                control_port_raw = int(env_port)
            except ValueError:
                print("error: SIM_CONTROL_PORT must be an integer", file=sys.stderr)
                return 2
    try:
        if adapter is not None:
            adapter.start()
        if control_port_raw is not None:
            if not (0 <= control_port_raw <= 65535):
                print("error: --control-port must be 0..65535", file=sys.stderr)
                return 2
            control = ControlServer(
                engine,
                port=control_port_raw,
                lock=lock,
                publisher=app.publish_and_print,
            )
            control.start()
            print(
                f"Control API: {control.base_url} (GET /status, POST /scenario/<name>)",
                file=stdout,
            )

        app.emit_boot()
        if adapter is not None:
            print(
                f"MQTT: {settings.host}:{settings.port} "
                f"({'TLS' if settings.use_tls else 'plaintext localhost'}), "
                f"site={settings.site_id}, device={settings.device_id}",
                file=stdout,
            )
        print(
            f"Simulator ready: device={engine.device_id} mode={engine.mode} "
            f"config=v{DEFAULT_CONFIG_VERSION}/{engine.build_state()['config_hash']}",
            file=stdout,
        )
        print(HOTKEY_HELP, file=stdout, end="")

        if args.once:
            with lock:
                engine.on_tick()
                pending = engine.drain_outbox()
            app.print_messages(pending)
            app.print_status()
            return 0

        key_reader = KeyReader(stdin)
        interval = args.tick_ms / 1000.0
        next_tick = time.monotonic()
        running = True
        while running:
            now_mono = time.monotonic()
            if now_mono >= next_tick:
                app.tick()
                next_tick = now_mono + interval
            for token in key_reader.poll():
                if not app.handle_token(token):
                    running = False
                    break
            if running:
                remaining = next_tick - time.monotonic()
                time.sleep(max(0.005, min(0.05, remaining)))
        return 0
    except KeyboardInterrupt:  # pragma: no cover - interactive Ctrl+C
        return 0
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        if control is not None:
            try:
                control.stop()
            except Exception:  # pragma: no cover
                pass
        if adapter is not None:
            try:
                adapter.close()
            except Exception:  # pragma: no cover
                pass


def main(argv: list[str] | None = None) -> int:
    return run(argv)


__all__ = [
    "HOTKEY_HELP",
    "KeyReader",
    "SimulatorApp",
    "build_parser",
    "main",
    "run",
    "summarize_messages",
]
