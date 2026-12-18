"""CLI entrypoint: ``python -m farmloop_esp32_bridge`` or ``run.py``."""

from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
import threading
from typing import Sequence
from uuid import UUID

from .bridge import DeviceBridge

log = logging.getLogger("farmloop.esp32_bridge")


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="farmloop-esp32-bridge",
        description=(
            "Bridge an ESP32 running AGRI_SYNC Rev B firmware (USB serial CLI) "
            "to the Farm Loop H0 MQTT contract."
        ),
    )
    parser.add_argument(
        "--port",
        default=os.environ.get("ESP32_PORT", "COM3"),
        help="serial port of the ESP32 (default: ESP32_PORT or COM3)",
    )
    parser.add_argument(
        "--baud",
        type=int,
        default=int(os.environ.get("ESP32_BAUD", "115200")),
        help="serial baud rate (default 115200)",
    )
    parser.add_argument(
        "--site-id",
        default=os.environ.get("SITE_ID"),
        help="site UUID (default: env SITE_ID)",
    )
    parser.add_argument(
        "--device-id",
        default=os.environ.get("DEVICE_ID", "fl-esp32-001"),
        help="device id (default: env DEVICE_ID or fl-esp32-001)",
    )
    parser.add_argument(
        "--mqtt-host",
        default=os.environ.get("MQTT_HOST", "127.0.0.1"),
        help="MQTT broker host (default 127.0.0.1)",
    )
    parser.add_argument(
        "--mqtt-port",
        type=int,
        default=int(os.environ.get("MQTT_PORT", "18883")),
        help="MQTT broker port (default 18883)",
    )
    parser.add_argument(
        "--mqtt-username",
        default=os.environ.get("MQTT_DEVICE_USERNAME") or os.environ.get("MQTT_USERNAME"),
        help="optional MQTT username",
    )
    parser.add_argument(
        "--mqtt-password",
        default=os.environ.get("MQTT_DEVICE_PASSWORD") or os.environ.get("MQTT_PASSWORD"),
        help="optional MQTT password (never logged)",
    )
    parser.add_argument(
        "--plaintext-localhost",
        action="store_true",
        help="allow plaintext MQTT on 127.0.0.1 only (local demo broker)",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=2.0,
        help="seconds between serial JSON snapshot requests (default 2.0)",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        stream=sys.stdout,
    )
    if not args.site_id:
        print("error: --site-id or SITE_ID is required", file=sys.stderr)
        return 2
    try:
        UUID(str(args.site_id))
    except ValueError:
        print("error: SITE_ID must be a UUID", file=sys.stderr)
        return 2
    if not (0.2 <= args.poll_interval <= 30.0):
        print("error: --poll-interval must be 0.2..30 seconds", file=sys.stderr)
        return 2

    def serial_factory():
        import serial  # imported lazily so unit tests need no serial device

        return serial.Serial(
            args.port,
            args.baud,
            timeout=0.05,
            write_timeout=1.5,
        )

    try:
        bridge = DeviceBridge(
            serial_factory=serial_factory,
            site_id=str(args.site_id),
            device_id=args.device_id,
            mqtt_host=args.mqtt_host,
            mqtt_port=args.mqtt_port,
            plaintext_localhost=args.plaintext_localhost,
            username=args.mqtt_username,
            password=args.mqtt_password,
            poll_interval=args.poll_interval,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    stop = threading.Event()

    def _handle(_signum, _frame) -> None:
        stop.set()

    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        sig = getattr(signal, name, None)
        if sig is not None:
            try:
                signal.signal(sig, _handle)
            except (ValueError, OSError):
                pass

    log.info(
        "starting ESP32 serial bridge: port=%s baud=%s device=%s site=%s mqtt=%s:%s plaintext=%s",
        args.port,
        args.baud,
        args.device_id,
        args.site_id,
        args.mqtt_host,
        args.mqtt_port,
        args.plaintext_localhost,
    )
    return bridge.run(stop)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
