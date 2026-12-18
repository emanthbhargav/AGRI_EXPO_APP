#!/usr/bin/env python3
"""One-command Farm Loop H0 local demo stack.

Starts (all on one machine, loopback-only device traffic):

1. the local Supabase-compatible backend (``services/local_backend``) serving
   the API and, when present, the Flutter web build (``app/build/web``) on
   ``0.0.0.0:<port>`` for PC preview + LAN phone access;
2. an ``amqtt`` loopback MQTT broker on ``127.0.0.1:<mqtt-port>``;
3. the bridge worker (``python -m farmloop_worker``) connected to that broker
   and to the local PostgreSQL database;
4. the device source: either the device simulator (``tools/simulator/farmloop_sim.py``)
   or, with ``--device-source esp32``, the USB-serial ESP32 bridge
   (``services/esp32_bridge``) reading a real AGRI_SYNC ESP32 on COM3.

The database is initialised/reset/seeded as needed using ``scripts/local_db.py``
and ``scripts/seed_h0.py --local-dsn``. Demo credentials come only from the
environment or ``.env.local`` (see ``.env.local.example``); the password is
never printed or hardcoded.

Example::

    python scripts/run_local_demo.py --reset

Then open ``http://127.0.0.1:54321/`` (PC) or ``http://<lan-ip>:54321/``
(phone on the same Wi-Fi). Ctrl+C stops every child process gracefully.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import webbrowser
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote, urlsplit, urlunsplit

import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import local_db  # noqa: E402

DEFAULT_ADMIN_DSN = "postgresql://postgres@127.0.0.1:55432/postgres"
DEFAULT_DB = "farmloop_demo"
DEFAULT_PORT = 54321
DEFAULT_MQTT_PORT = 18883
DEFAULT_CONTROL_PORT = 18765
DEFAULT_STATIC_DIR = "app/build/web"
DEFAULT_ENV_FILE = ".env.local"
DEFAULT_LOG_DIR = "qa/local_demo_logs"
PLACEHOLDER_PREFIX = "CHANGE_ME"

AMQTT = Path(PY).parent / "Scripts" / "amqtt.exe"
WORKER_DIR = ROOT / "services" / "worker"
SIMULATOR = ROOT / "tools" / "simulator" / "farmloop_sim.py"
ESP32_BRIDGE_RUN = ROOT / "services" / "esp32_bridge" / "run.py"
BACKEND_RUN = ROOT / "services" / "local_backend" / "run.py"
BROKER_YAML = ROOT / "qa" / "local_broker.yaml"
SEED_SCRIPT = ROOT / "scripts" / "seed_h0.py"


class DemoError(Exception):
    """User-actionable configuration/startup error."""


def log(message: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
    print(f"[{stamp}] {message}", flush=True)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def load_env_file(path: Path) -> dict[str, str]:
    """Parse simple KEY=VALUE lines; comments/blank lines ignored."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.3)
        return sock.connect_ex((host, port)) == 0


def wait_for(
    predicate: Callable[[], Any],
    *,
    timeout: float,
    what: str,
    interval: float = 0.25,
) -> Any:
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            value = predicate()
            if value:
                return value
        except RuntimeError:
            raise
        except Exception as exc:  # transient transport/DB races
            last_error = exc
        time.sleep(interval)
    detail = f" (last error: {last_error!r})" if last_error else ""
    raise DemoError(f"timed out after {timeout:g}s waiting for {what}{detail}")


def http_json(url: str, timeout: float = 3.0) -> Any:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    return "127.0.0.1"


def _resolve(path_text: str) -> Path:
    path = Path(path_text).expanduser()
    return path if path.is_absolute() else (ROOT / path)


def _tail(text: str, lines: int = 8) -> str:
    parts = [line for line in text.splitlines() if line.strip()]
    return "\n".join(parts[-lines:])


# ---------------------------------------------------------------------------
# Database preparation
# ---------------------------------------------------------------------------


def _read_db_info(dsn: str) -> dict[str, Any] | None:
    """Return seeded site/device/user ids, or None when not seeded."""
    try:
        with psycopg.connect(dsn, connect_timeout=5, row_factory=dict_row) as conn:
            sites = conn.execute(
                "select count(*) as n from public.sites"
            ).fetchone()["n"]
            users = conn.execute(
                "select count(*) as n from auth.users"
            ).fetchone()["n"]
            if not sites or not users:
                return None
            site = conn.execute(
                "select id, name from public.sites order by created_at limit 1"
            ).fetchone()
            device = conn.execute(
                "select id from public.devices where site_id = %s "
                "order by id limit 1",
                (site["id"],),
            ).fetchone()
            user = conn.execute(
                "select email from auth.users order by created_at limit 1"
            ).fetchone()
            emails = [
                row["email"]
                for row in conn.execute(
                    "select email from auth.users order by created_at"
                ).fetchall()
            ]
            if device is None:
                return None
            return {
                "site_id": str(site["id"]),
                "site_name": site["name"],
                "device_id": device["id"],
                "demo_email": user["email"] if user else None,
                "emails": [email for email in emails if email],
            }
    except psycopg.Error:
        return None


def _db_schema_ready(dsn: str) -> bool:
    try:
        with psycopg.connect(dsn, connect_timeout=5, row_factory=dict_row) as conn:
            row = conn.execute(
                "select to_regclass('public.sites') is not null as sites, "
                "to_regclass('auth.users') is not null as users"
            ).fetchone()
            return bool(row and row["sites"] and row["users"])
    except psycopg.Error:
        return False


def _run_seed(
    dsn: str,
    email: str,
    password: str,
    *,
    site_id: str | None,
    device_id: str | None,
    log_dir: Path,
) -> None:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["DEMO_EMAIL"] = email
    env["DEMO_PASSWORD"] = password
    if site_id:
        env["SITE_ID"] = site_id
    else:
        env.pop("SITE_ID", None)
    if device_id:
        env["DEVICE_ID"] = device_id
    else:
        env.pop("DEVICE_ID", None)
    run = subprocess.run(
        [PY, str(SEED_SCRIPT), "--local-dsn", dsn],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    seed_log = log_dir / "seed.log"
    seed_log.write_text(
        (run.stdout or "") + ("\n" + run.stderr if run.stderr else ""),
        encoding="utf-8",
    )
    if run.returncode != 0:
        raise DemoError(
            f"seed_h0 failed with code {run.returncode}; see {seed_log}\n"
            + _tail(run.stderr or run.stdout or "")
        )


def _uri_for_db(dbname: str, admin_dsn: str) -> str:
    """Return a ``postgresql://`` URI for ``dbname`` (worker needs a URI)."""
    if "://" in admin_dsn:
        parts = urlsplit(admin_dsn)
        return urlunsplit((parts.scheme, parts.netloc, "/" + dbname, parts.query, ""))
    try:
        params = psycopg.conninfo.conninfo_to_dict(admin_dsn)
    except Exception as exc:
        raise DemoError(f"invalid --admin-dsn: {exc}") from None
    user = str(params.get("user") or "postgres")
    host = str(params.get("host") or "127.0.0.1")
    port = str(params.get("port") or "5432")
    return f"postgresql://{quote(user)}@{host}:{port}/{dbname}"


def _resolve_target(args: argparse.Namespace) -> tuple[str, str]:
    if args.dsn:
        try:
            params = psycopg.conninfo.conninfo_to_dict(args.dsn)
        except Exception as exc:
            raise DemoError(f"invalid --dsn: {exc}") from None
        dbname = str(params.get("dbname") or args.db)
        try:
            local_db.validate_dbname(dbname)
        except ValueError as exc:
            raise DemoError(str(exc)) from None
        return dbname, args.dsn
    try:
        dbname = local_db.validate_dbname(args.db)
    except ValueError as exc:
        raise DemoError(str(exc)) from None
    return dbname, _uri_for_db(dbname, args.admin_dsn)


def ensure_database(
    args: argparse.Namespace,
    *,
    email: str | None,
    password: str | None,
    env_path: Path,
    log_dir: Path,
) -> tuple[str, dict[str, Any]]:
    """Create/reset/migrate/seed as needed; return (dsn, demo info)."""
    dbname, dsn = _resolve_target(args)

    try:
        exists = local_db.database_exists(dbname, args.admin_dsn)
    except Exception as exc:
        raise DemoError(
            "cannot reach PostgreSQL with the admin DSN; is the local server "
            f"running on 127.0.0.1:55432? ({type(exc).__name__})"
        ) from None

    need_init = False
    need_seed = False
    if args.reset:
        need_init = True
        need_seed = not args.no_seed
    elif not exists:
        need_init = True
        need_seed = not args.no_seed
    elif not _db_schema_ready(dsn):
        need_init = True
        need_seed = not args.no_seed
    else:
        need_seed = _read_db_info(dsn) is None and not args.no_seed

    if need_seed:
        missing = []
        if not email:
            missing.append("DEMO_EMAIL")
        if not password:
            missing.append("DEMO_PASSWORD")
        if missing:
            raise DemoError(
                f"{' and '.join(missing)} required to seed the local demo "
                f"database. Set them in the environment or in {env_path}\n"
                "(copy .env.local.example to .env.local and replace the "
                "placeholders; never commit .env.local)."
            )
        assert password is not None
        if password.upper().startswith(PLACEHOLDER_PREFIX):
            raise DemoError(
                "DEMO_PASSWORD is still the template placeholder; set a real "
                f"local password in {env_path} or the environment."
            )

    if need_init:
        action = "resetting" if args.reset else "initialising"
        log(f"{action} database '{dbname}' (bootstrap + migrations)")
        try:
            local_db.init_database(dbname, args.admin_dsn, reset=args.reset)
        except Exception as exc:
            raise DemoError(
                f"database {action} failed for '{dbname}': {exc}"
            ) from None

    if need_seed:
        assert email is not None and password is not None
        log("seeding demo data (seed_h0.py --local-dsn)")
        _run_seed(
            dsn,
            email,
            password,
            site_id=os.environ.get("SITE_ID") or None,
            device_id=os.environ.get("DEVICE_ID") or None,
            log_dir=log_dir,
        )

    info = _read_db_info(dsn)
    if info is None:
        raise DemoError(
            f"database '{dbname}' has no seeded demo site/device/user. "
            "Run again without --no-seed, with DEMO_EMAIL and DEMO_PASSWORD "
            f"set in {env_path} or the environment."
        )
    # Prefer the email that was actually seeded when DEMO_EMAIL is provided.
    if email and email in info.get("emails", []):
        info["demo_email"] = email
    if not args.no_seed and need_seed and email:
        info["demo_email"] = email
    info["dbname"] = dbname
    return dsn, info


# ---------------------------------------------------------------------------
# Child processes
# ---------------------------------------------------------------------------


@dataclass
class Child:
    name: str
    proc: subprocess.Popen
    log_path: Path
    log_handle: Any = field(repr=False, default=None)


def start_child(
    name: str,
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None,
    log_dir: Path,
    stdin_pipe: bool = False,
) -> Child:
    log_path = log_dir / f"{name}.log"
    handle = open(log_path, "wb")
    # Keep children out of the launcher's console process group so the
    # launcher alone handles Ctrl+C / Ctrl+Break and stops them in order.
    popen_extra: dict[str, Any] = {}
    if os.name == "nt":
        popen_extra["creationflags"] = getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
    else:
        popen_extra["start_new_session"] = True
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            env=env,
            stdin=subprocess.PIPE if stdin_pipe else subprocess.DEVNULL,
            stdout=handle,
            stderr=subprocess.STDOUT,
            **popen_extra,
        )
    except Exception:
        handle.close()
        raise
    return Child(name=name, proc=proc, log_path=log_path, log_handle=handle)


def stop_child(child: Child) -> None:
    proc = child.proc
    if proc.poll() is None:
        if child.name == "simulator" and proc.stdin is not None:
            # Ask the simulator to publish its retained offline status.
            try:
                proc.stdin.write(b"q\n")
                proc.stdin.flush()
                proc.stdin.close()
            except Exception:
                pass
            try:
                proc.wait(timeout=5)
                return
            except subprocess.TimeoutExpired:
                pass
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass
        except Exception:
            pass
    try:
        if child.log_handle is not None:
            child.log_handle.close()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Start the full Farm Loop H0 local demo stack: local backend "
            "(Supabase-compatible API + optional Flutter web build), amqtt "
            "broker, worker and device simulator."
        )
    )
    parser.add_argument(
        "--db",
        default=None,
        help=(
            "database name (default: LOCAL_DB_NAME from env/.env.local, "
            f"else {DEFAULT_DB})"
        ),
    )
    parser.add_argument(
        "--admin-dsn",
        default=None,
        help=(
            "PostgreSQL maintenance DSN (default: LOCAL_PG_ADMIN_DSN or "
            "127.0.0.1:55432/postgres)"
        ),
    )
    parser.add_argument(
        "--dsn",
        default=None,
        help=(
            "explicit PostgreSQL DSN (default: LOCAL_DB_DSN from "
            "env/.env.local when --db is not passed; reset applies to its "
            "database name)"
        ),
    )
    parser.add_argument("--host", default="0.0.0.0", help="backend bind host")
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help=(
            "backend listen port (default: LOCAL_API_PORT from "
            f"env/.env.local, else {DEFAULT_PORT})"
        ),
    )
    parser.add_argument(
        "--static-dir",
        default=DEFAULT_STATIC_DIR,
        help="Flutter web build directory (default: app/build/web)",
    )
    parser.add_argument(
        "--env-file",
        default=DEFAULT_ENV_FILE,
        help="env file with DEMO_EMAIL / DEMO_PASSWORD (default: .env.local)",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="drop + recreate + migrate + seed the database first",
    )
    parser.add_argument(
        "--no-seed", action="store_true", help="skip seeding the database"
    )
    parser.add_argument(
        "--mqtt-port",
        type=int,
        default=None,
        help=(
            "amqtt port (default: LOCAL_MQTT_PORT from env/.env.local, "
            f"else {DEFAULT_MQTT_PORT})"
        ),
    )
    parser.add_argument(
        "--control-port",
        type=int,
        default=None,
        help=(
            "simulator HTTP control API port (default: LOCAL_CONTROL_PORT "
            f"from env/.env.local, else {DEFAULT_CONTROL_PORT})"
        ),
    )
    parser.add_argument(
        "--device-source",
        choices=("simulator", "esp32"),
        default=None,
        help=(
            "device source for telemetry (default: LOCAL_DEVICE_SOURCE from "
            "env/.env.local, else simulator)"
        ),
    )
    parser.add_argument(
        "--esp32-port",
        default=None,
        help="ESP32 USB serial port for --device-source esp32 (default: ESP32_PORT or COM3)",
    )
    parser.add_argument(
        "--esp32-baud",
        type=int,
        default=None,
        help="ESP32 serial baud (default: ESP32_BAUD or 115200)",
    )
    parser.add_argument(
        "--log-dir",
        default=DEFAULT_LOG_DIR,
        help="directory for child process logs (default: qa/local_demo_logs)",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="do not open the PC preview URL in a browser",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    # Ctrl+C sends SIGINT; on Windows a console CTRL_BREAK arrives as SIGBREAK.
    # Convert all of them into KeyboardInterrupt so the finally block stops
    # children in order (simulator -> worker -> backend -> broker).
    def _request_stop(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt

    for _signal_name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        _sig = getattr(signal, _signal_name, None)
        if _sig is not None:
            try:
                signal.signal(_sig, _request_stop)
            except (ValueError, OSError):
                pass

    for path, label in (
        (AMQTT, "amqtt CLI"),
        (SIMULATOR, "simulator"),
        (ESP32_BRIDGE_RUN, "ESP32 serial bridge"),
        (BACKEND_RUN, "local backend launcher"),
        (BROKER_YAML, "broker config qa/local_broker.yaml"),
    ):
        if not path.is_file():
            print(f"error: missing {label}: {path}", file=sys.stderr)
            return 1

    env_path = _resolve(args.env_file)
    explicit_env_file = args.env_file != DEFAULT_ENV_FILE
    if explicit_env_file and not env_path.is_file():
        print(f"error: env file not found: {env_path}", file=sys.stderr)
        return 1
    file_values = load_env_file(env_path)

    def setting(name: str) -> str | None:
        # Real environment variables win; the env file fills missing values.
        value = os.environ.get(name)
        if value is not None and value != "":
            return value
        value = file_values.get(name)
        return value if value != "" else None

    def resolve_port(
        flag_value: int | None,
        env_name: str,
        default: int,
        label: str,
    ) -> int:
        if flag_value is not None:
            return flag_value
        raw = setting(env_name)
        if raw is None:
            return default
        try:
            return int(str(raw).strip())
        except ValueError:
            raise DemoError(
                f"{env_name} in env/{env_path.name} is not a valid port: {raw!r}"
            ) from None

    try:
        # CLI flags win; otherwise LOCAL_DB_DSN / LOCAL_DB_NAME and the
        # LOCAL_*_PORT keys from the environment or .env.local are honoured.
        args.admin_dsn = (
            args.admin_dsn
            or setting("LOCAL_PG_ADMIN_DSN")
            or DEFAULT_ADMIN_DSN
        )
        if args.dsn is None and args.db is None:
            args.dsn = setting("LOCAL_DB_DSN") or None
        if args.db is None:
            args.db = setting("LOCAL_DB_NAME") or DEFAULT_DB
        args.port = resolve_port(
            args.port, "LOCAL_API_PORT", DEFAULT_PORT, "backend port"
        )
        args.mqtt_port = resolve_port(
            args.mqtt_port, "LOCAL_MQTT_PORT", DEFAULT_MQTT_PORT, "mqtt port"
        )
        args.control_port = resolve_port(
            args.control_port,
            "LOCAL_CONTROL_PORT",
            DEFAULT_CONTROL_PORT,
            "simulator control port",
        )
        args.device_source = (
            args.device_source or setting("LOCAL_DEVICE_SOURCE") or "simulator"
        ).lower()
        if args.device_source not in ("simulator", "esp32"):
            raise DemoError(
                "LOCAL_DEVICE_SOURCE/--device-source must be simulator or esp32"
            )
        args.esp32_port = (args.esp32_port or setting("ESP32_PORT") or "COM3").strip()
        raw_baud = args.esp32_baud
        if raw_baud is None:
            raw_baud_str = setting("ESP32_BAUD")
            try:
                raw_baud = int(raw_baud_str) if raw_baud_str else 115200
            except ValueError:
                raise DemoError("ESP32_BAUD must be an integer") from None
        args.esp32_baud = int(raw_baud)
        if args.esp32_baud <= 0:
            raise DemoError("ESP32_BAUD must be positive")
    except DemoError as exc:
        print(f"error: {exc}", file=sys.stderr, flush=True)
        return 2

    ports = {
        "backend": args.port,
        "mqtt": args.mqtt_port,
    }
    if args.device_source == "simulator":
        ports["simulator control"] = args.control_port
    if len(set(ports.values())) != len(ports):
        print(
            "error: --port, --mqtt-port and --control-port must be distinct",
            file=sys.stderr,
        )
        return 1
    for label, port in ports.items():
        if not (1 <= port <= 65535):
            print(f"error: invalid {label} port {port}", file=sys.stderr)
            return 1
        if port_open("127.0.0.1", port):
            print(
                f"error: {label} port {port} is already in use; choose another "
                "port with the matching flag",
                file=sys.stderr,
            )
            return 1

    email = (setting("DEMO_EMAIL") or "").strip() or None
    password = setting("DEMO_PASSWORD")

    static_path = _resolve(args.static_dir)
    static_ok = (static_path / "index.html").is_file()
    if not static_ok:
        if static_path.is_dir():
            log(
                f"warning: {static_path} has no index.html; serving API only"
            )
        else:
            log(
                f"warning: static dir not found ({static_path}); serving API "
                "only (build the web app to enable the preview page)"
            )

    log_dir = _resolve(args.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    try:
        dsn, info = ensure_database(
            args,
            email=email,
            password=password,
            env_path=env_path,
            log_dir=log_dir,
        )
    except DemoError as exc:
        print(f"error: {exc}", file=sys.stderr, flush=True)
        return 2

    site_id = info["site_id"]
    device_id = info["device_id"]
    demo_email = info.get("demo_email") or email or "(unknown)"
    log(
        f"database ready: site={site_id} device={device_id} "
        f"demo_user={demo_email}"
    )

    tmp_root = Path(tempfile.mkdtemp(prefix="farmloop_demo_"))
    children: list[Child] = []
    result = 0
    try:
        # 1) MQTT broker (loopback plaintext, anonymous; local demo only).
        base_cfg = BROKER_YAML.read_text(encoding="utf-8")
        broker_cfg_text, count = re.subn(
            r"bind:\s*127\.0\.0\.1:\d+",
            f"bind: 127.0.0.1:{args.mqtt_port}",
            base_cfg,
            count=1,
        )
        if count == 0:
            broker_cfg_text = base_cfg.replace(
                "127.0.0.1:18883", f"127.0.0.1:{args.mqtt_port}"
            )
        broker_cfg = tmp_root / f"broker_{args.mqtt_port}.yaml"
        broker_cfg.write_text(broker_cfg_text, encoding="utf-8")
        broker = start_child(
            "broker",
            [str(AMQTT), "-c", str(broker_cfg)],
            cwd=ROOT,
            env=None,
            log_dir=log_dir,
        )
        children.append(broker)

        def broker_ready() -> bool:
            if broker.proc.poll() is not None:
                raise RuntimeError(
                    f"broker exited early with code {broker.proc.returncode}; "
                    f"see {broker.log_path}"
                )
            return port_open("127.0.0.1", args.mqtt_port)

        wait_for(
            broker_ready,
            timeout=20,
            what=f"amqtt broker on 127.0.0.1:{args.mqtt_port}",
        )
        log(f"MQTT broker listening on 127.0.0.1:{args.mqtt_port}")

        # 2) Bridge worker.
        worker_env = dict(os.environ)
        worker_env.update(
            {
                "PYTHONIOENCODING": "utf-8",
                "MQTT_HOST": "127.0.0.1",
                "MQTT_PORT": str(args.mqtt_port),
                "MQTT_USERNAME": "local-demo",
                "MQTT_PASSWORD": "local-demo-not-a-secret",
                "MQTT_ALLOW_PLAINTEXT": "true",
                "DATABASE_URL": dsn,
                "SITE_ID": site_id,
                "LOG_LEVEL": "INFO",
            }
        )
        worker_env.pop("MQTT_CA_PATH", None)
        worker = start_child(
            "worker",
            [PY, "-m", "farmloop_worker"],
            cwd=WORKER_DIR,
            env=worker_env,
            log_dir=log_dir,
        )
        children.append(worker)
        time.sleep(1.2)
        if worker.proc.poll() is not None:
            raise RuntimeError(
                f"worker exited early with code {worker.proc.returncode}; "
                f"see {worker.log_path}"
            )

        # 3) Device source: simulator or real ESP32 over USB serial bridge.
        simulator = None
        esp32_bridge = None
        device_env = dict(os.environ)
        device_env["PYTHONIOENCODING"] = "utf-8"
        for key in (
            "MQTT_USERNAME",
            "MQTT_PASSWORD",
            "MQTT_DEVICE_USERNAME",
            "MQTT_DEVICE_PASSWORD",
            "MQTT_CA_PATH",
        ):
            device_env.pop(key, None)
        if args.device_source == "esp32":
            esp32_bridge = start_child(
                "esp32_bridge",
                [
                    PY,
                    str(ESP32_BRIDGE_RUN),
                    "--port",
                    args.esp32_port,
                    "--baud",
                    str(args.esp32_baud),
                    "--site-id",
                    site_id,
                    "--device-id",
                    device_id,
                    "--mqtt-host",
                    "127.0.0.1",
                    "--mqtt-port",
                    str(args.mqtt_port),
                    "--plaintext-localhost",
                    "--poll-interval",
                    "2.0",
                ],
                cwd=ROOT,
                env=device_env,
                log_dir=log_dir,
            )
            children.append(esp32_bridge)
            log(
                f"ESP32 serial bridge starting on {args.esp32_port} @ "
                f"{args.esp32_baud} baud (serial JSON -> MQTT)"
            )
            # Opening the CP210x port resets the ESP32 into safe boot; give
            # the bridge a moment to connect and publish the first snapshot.
            time.sleep(0.6)
            if esp32_bridge.proc.poll() is not None:
                raise RuntimeError(
                    "esp32 bridge exited early with code "
                    f"{esp32_bridge.proc.returncode}; see {esp32_bridge.log_path}"
                )
        else:
            simulator = start_child(
                "simulator",
                [
                    PY,
                    str(SIMULATOR),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(args.mqtt_port),
                    "--plaintext-localhost",
                    "--site-id",
                    site_id,
                    "--device-id",
                    device_id,
                    "--mode",
                    "MANUAL",
                    "--control-port",
                    str(args.control_port),
                    "--tick-ms",
                    "100",
                ],
                cwd=ROOT,
                env=device_env,
                log_dir=log_dir,
                stdin_pipe=True,
            )
            children.append(simulator)

            def sim_ready() -> bool:
                if simulator.proc.poll() is not None:
                    raise RuntimeError(
                        "simulator exited early with code "
                        f"{simulator.proc.returncode}; see {simulator.log_path}"
                    )
                return port_open("127.0.0.1", args.control_port)

            wait_for(
                sim_ready,
                timeout=20,
                what=f"simulator control API on 127.0.0.1:{args.control_port}",
            )
            log(f"simulator control API listening on 127.0.0.1:{args.control_port}")

        # 4) Local Supabase-compatible backend.
        backend_env = dict(os.environ)
        backend_env["PYTHONIOENCODING"] = "utf-8"
        backend_env["LOCAL_JWT_SECRET"] = (
            setting("LOCAL_JWT_SECRET") or secrets.token_urlsafe(48)
        )
        backend_cmd = [
            PY,
            str(BACKEND_RUN),
            "--host",
            args.host,
            "--port",
            str(args.port),
            "--dsn",
            dsn,
        ]
        if static_ok:
            backend_cmd += ["--static-dir", str(static_path)]
        backend = start_child(
            "backend",
            backend_cmd,
            cwd=ROOT,
            env=backend_env,
            log_dir=log_dir,
        )
        children.append(backend)

        def backend_ready() -> bool:
            if backend.proc.poll() is not None:
                raise RuntimeError(
                    "backend exited early with code "
                    f"{backend.proc.returncode}; see {backend.log_path}"
                )
            try:
                data = http_json(
                    f"http://127.0.0.1:{args.port}/health", timeout=2.0
                )
            except Exception:
                return False
            return isinstance(data, dict) and data.get("ok") is True

        wait_for(backend_ready, timeout=15, what="backend /health")
        log(f"backend listening on http://{args.host}:{args.port}")

        if simulator is not None:
            def sim_status_ok() -> bool:
                if simulator.proc.poll() is not None:
                    raise RuntimeError(
                        "simulator exited early; see " f"{simulator.log_path}"
                    )
                data = http_json(
                    f"http://127.0.0.1:{args.control_port}/status", timeout=2.0
                )
                return isinstance(data, dict)

            wait_for(sim_status_ok, timeout=10, what="simulator /status")

        device_children = (
            (worker, esp32_bridge) if esp32_bridge is not None else (worker, simulator)
        )

        def device_online() -> bool:
            for child in device_children:
                if child.proc.poll() is not None:
                    raise RuntimeError(
                        f"{child.name} exited early with code "
                        f"{child.proc.returncode}; see {child.log_path}"
                    )
            try:
                with psycopg.connect(
                    dsn, connect_timeout=5, row_factory=dict_row
                ) as conn:
                    row = conn.execute(
                        "select d.online, s.device_id as state_device, "
                        "s.source as state_source "
                        "from public.devices d "
                        "left join public.device_state_latest s "
                        "  on s.device_id = d.id "
                        "where d.id = %s",
                        (device_id,),
                    ).fetchone()
                if not row or not row["online"] or not row["state_device"]:
                    return False
                expected_source = (
                    "device" if args.device_source == "esp32" else "simulator"
                )
                return row["state_source"] == expected_source
            except psycopg.Error:
                return False

        wait_for(
            device_online,
            timeout=45 if args.device_source == "esp32" else 30,
            what=(
                "ESP32 telemetry (serial -> MQTT -> worker -> device online + state row)"
                if args.device_source == "esp32"
                else "worker telemetry (device online + device_state_latest row)"
            ),
        )
        log("device online; worker telemetry and config sync active")

        # Ready: print the demo summary (never the password or JWT secret).
        lan = lan_ip()
        preview_pc = f"http://127.0.0.1:{args.port}/"
        preview_lan = f"http://{lan}:{args.port}/"
        print("", flush=True)
        print("Farm Loop local demo is running.", flush=True)
        if static_ok:
            print(f"  PC preview     : {preview_pc}", flush=True)
            print(f"  LAN preview    : {preview_lan}", flush=True)
        else:
            print(
                f"  PC API base    : http://127.0.0.1:{args.port}/  "
                "(static preview disabled: no app/build/web build found)",
                flush=True,
            )
            print(
                f"  LAN API base   : http://{lan}:{args.port}/", flush=True
            )
        print(
            f"  Health         : http://127.0.0.1:{args.port}/health",
            flush=True,
        )
        print(f"  Demo email     : {demo_email}", flush=True)
        print(
            "  Demo password  : use DEMO_PASSWORD from .env.local / "
            "environment (never printed)",
            flush=True,
        )
        print(
            f"  Demo device    : {device_id}  (database: {info.get('dbname', args.db)}, "
            f"site: {info['site_name']} / {site_id})",
            flush=True,
        )
        if args.device_source == "esp32":
            print(
                f"  Device source  : REAL ESP32 serial bridge on {args.esp32_port} "
                f"@ {args.esp32_baud} baud (serial JSON -> MQTT; see esp32_bridge.log)",
                flush=True,
            )
        else:
            print(
                f"  Simulator API  : http://127.0.0.1:{args.control_port}/status  "
                "(POST /scenario/<name>, e.g. low-rain, sump-low, estop, reset)",
                flush=True,
            )
            print(
                "  Simulator keys : w/s/e/f/p/o/t/T/c/status/q "
                "(simulator CLI; see tools/simulator/README.md)",
                flush=True,
            )
        print(f"  Logs           : {log_dir}", flush=True)
        device_word = "ESP32 bridge" if args.device_source == "esp32" else "simulator"
        print(
            f"  Press Ctrl+C to stop the backend, {device_word}, worker and broker.",
            flush=True,
        )
        print("", flush=True)

        if static_ok and not args.no_browser:
            try:
                webbrowser.open(preview_pc)
            except Exception:
                pass

        # Stay alive and watch child health.
        while True:
            for child in children:
                return_code = child.proc.poll()
                if return_code is not None:
                    raise RuntimeError(
                        f"{child.name} exited unexpectedly with code "
                        f"{return_code}; see {child.log_path}"
                    )
            time.sleep(0.5)
    except KeyboardInterrupt:
        log("stopping Farm Loop local demo...")
        result = 0
    except (DemoError, RuntimeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr, flush=True)
        print(
            f"logs: {log_dir} (broker.log, worker.log, simulator.log, "
            "esp32_bridge.log, backend.log, seed.log)",
            file=sys.stderr,
            flush=True,
        )
        result = 1
    finally:
        # Stop backend, simulator (publishes offline), worker, then broker.
        for child in reversed(children):
            stop_child(child)
        for child in children:
            try:
                if child.log_handle is not None and not child.log_handle.closed:
                    child.log_handle.close()
            except Exception:
                pass
        shutil.rmtree(tmp_root, ignore_errors=True)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
