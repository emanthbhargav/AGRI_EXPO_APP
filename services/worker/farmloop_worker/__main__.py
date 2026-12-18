"""CLI entrypoint: ``python -m farmloop_worker``."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading
from typing import Sequence

from .app import WorkerRuntime
from .config import ConfigError, WorkerConfig
from .logging_setup import configure_logging, log_event


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="farmloop-worker",
        description="Farm Loop H0 MQTT bridge worker (outbound MQTT + Postgres only).",
    )
    parser.add_argument(
        "--check-config",
        action="store_true",
        help="Validate environment configuration, print a safe summary and exit.",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Connect best-effort, run one expiry/dispatch/offline tick and exit.",
    )
    parser.add_argument(
        "--connect-timeout",
        type=float,
        default=5.0,
        help="Seconds to wait for the MQTT connection in --once mode (default 5).",
    )
    return parser


def install_signal_handlers(stop_event: threading.Event) -> None:
    def _handle(signum, frame) -> None:  # noqa: ANN001 - signal handler signature
        stop_event.set()

    for name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        try:
            signal.signal(sig, _handle)
        except (ValueError, OSError):  # pragma: no cover - non-main thread/platform
            pass


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = WorkerConfig.from_env()
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2

    configure_logging(config.log_level)
    logger = logging.getLogger("farmloop_worker")
    log_event(logger, logging.INFO, "worker_config", **config.safe_summary())
    if args.check_config:
        return 0

    runtime = WorkerRuntime(config)
    if args.once:
        runtime.run_once(connect_timeout_s=args.connect_timeout)
        return 0

    stop_event = threading.Event()
    install_signal_handlers(stop_event)
    try:
        runtime.run(stop_event)
    except KeyboardInterrupt:  # pragma: no cover - signal handler normally wins
        stop_event.set()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
