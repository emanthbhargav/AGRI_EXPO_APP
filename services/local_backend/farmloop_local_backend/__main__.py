"""CLI entry point: ``python -m farmloop_local_backend``.

Flags (with environment fallbacks):

* ``--host``        default ``0.0.0.0`` (env ``LOCAL_BACKEND_HOST``)
* ``--port``        default ``54321`` (env ``LOCAL_BACKEND_PORT``)
* ``--dsn``         default env ``LOCAL_DB_DSN`` or
                    ``postgresql://postgres@127.0.0.1:55432/farmloop_demo``
* ``--static-dir``  optional (env ``LOCAL_STATIC_DIR``), e.g. ``app/build/web``
* ``--jwt-secret``  optional (env ``LOCAL_JWT_SECRET``); when absent a random
                    per-process secret is generated (tokens reset on restart)

The JWT secret is never printed or logged. SIGINT/SIGTERM shut the server down
gracefully.
"""

from __future__ import annotations

import argparse
import os
import secrets
import signal
import sys
import threading
from pathlib import Path

import psycopg

from .server import ServerConfig, create_server

DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 54321
DEFAULT_DSN = "postgresql://postgres@127.0.0.1:55432/farmloop_demo"


def _describe_dsn(dsn: str) -> str:
    """Host/port/db only; never prints user or password."""
    try:
        parts = psycopg.conninfo.conninfo_to_dict(dsn)
        host = parts.get("host") or "localhost"
        port = parts.get("port") or "5432"
        dbname = parts.get("dbname") or "?"
        return f"{host}:{port}/{dbname}"
    except Exception:
        return "(configured database)"


def _default_port() -> int:
    raw = os.environ.get("LOCAL_BACKEND_PORT")
    if raw:
        try:
            return int(raw)
        except ValueError:
            pass
    return DEFAULT_PORT


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="farmloop_local_backend",
        description=(
            "Farm Loop H0 local Supabase-compatible backend "
            "(GoTrue subset + PostgREST read/RPC + static web hosting)."
        ),
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("LOCAL_BACKEND_HOST") or DEFAULT_HOST,
        help="bind address (default: 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=_default_port(),
        help="listen port (default: 54321)",
    )
    parser.add_argument(
        "--dsn",
        default=os.environ.get("LOCAL_DB_DSN") or DEFAULT_DSN,
        help="PostgreSQL DSN (default: LOCAL_DB_DSN or local farmloop_demo)",
    )
    parser.add_argument(
        "--static-dir",
        default=os.environ.get("LOCAL_STATIC_DIR") or None,
        help="optional directory of built web assets (SPA fallback)",
    )
    parser.add_argument(
        "--jwt-secret",
        default=os.environ.get("LOCAL_JWT_SECRET") or None,
        help=(
            "optional HS256 signing secret; when absent a random per-process "
            "secret is used (tokens expire on restart)"
        ),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    jwt_from_config = bool(args.jwt_secret)
    jwt_secret = args.jwt_secret or secrets.token_urlsafe(48)

    static_dir: str | None = None
    if args.static_dir:
        candidate = Path(args.static_dir).expanduser()
        if candidate.is_dir():
            static_dir = str(candidate.resolve())
        else:
            print(
                f"warning: static dir not found: {args.static_dir} "
                "(serving API only)",
                file=sys.stderr,
                flush=True,
            )

    config = ServerConfig(
        host=args.host,
        port=args.port,
        dsn=args.dsn,
        static_dir=static_dir,
        jwt_secret=jwt_secret,
    )
    try:
        server = create_server(config)
    except OSError as exc:
        print(
            f"error: cannot listen on {args.host}:{args.port}: {exc}",
            file=sys.stderr,
            flush=True,
        )
        return 1
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr, flush=True)
        return 2

    actual_port = server.server_address[1]
    print(
        "Farm Loop local backend listening on "
        f"http://{args.host}:{actual_port}",
        flush=True,
    )
    print(f"  database : {_describe_dsn(args.dsn)}", flush=True)
    print(
        f"  static   : {static_dir if static_dir else 'disabled (API only)'}",
        flush=True,
    )
    print(
        "  jwt      : "
        + (
            "configured via flag/env"
            if jwt_from_config
            else "ephemeral random (tokens reset on restart)"
        ),
        flush=True,
    )

    def _request_shutdown(_signum: int, _frame: object) -> None:
        # HTTPServer.shutdown() must be called from another thread than the
        # one running serve_forever().
        threading.Thread(target=server.shutdown, daemon=True).start()

    try:
        signal.signal(signal.SIGINT, _request_shutdown)
        if hasattr(signal, "SIGTERM"):
            try:
                signal.signal(signal.SIGTERM, _request_shutdown)
            except (ValueError, OSError):
                pass
    except ValueError:
        # Not in the main thread (e.g. embedded in tests): no signal hooks.
        pass

    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            server.server_close()
        except Exception:
            pass
    print("Farm Loop local backend stopped", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
