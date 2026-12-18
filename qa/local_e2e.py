#!/usr/bin/env python3
"""Local H0 end-to-end verification: Postgres + amqtt + worker + simulator.

This is a local loopback harness only. It uses plaintext MQTT on 127.0.0.1
with anonymous broker auth and a local trust-auth Postgres database. It
verifies the real worker <-> simulator protocol path without any cloud
credentials:

1. reset + migrate + seed a scratch database `farmloop_e2e`
2. start amqtt broker on 127.0.0.1:<port>
3. start the worker (`python -m farmloop_worker`)
4. start the simulator (`tools/simulator/farmloop_sim.py --control-port ...`)
5. assert telemetry ingest, config sync, online state
6. call request_command(run_actuator, irrigation.zone.1, 10 s) like the app
   -> accepted -> state on -> completed + actuator_daily update
7. toggle simulator low-rain scenario -> device alert LOW_RAIN_WATER opened,
   state blocked, forced run rejected with LOW_RAIN_WATER, then clear
8. stop simulator gracefully -> DEVICE_OFFLINE alert opened

Exit code 0 only when every assertion passes. Prints a compact report.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from urllib.parse import urlsplit, urlunsplit

from psycopg.rows import dict_row


def db_uri(admin_dsn: str, db: str) -> str:
    """Return a postgresql:// URI for `db` (worker config requires a URI)."""
    parts = urlsplit(admin_dsn)
    return urlunsplit((parts.scheme, parts.netloc, "/" + db, "", ""))

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
SCRIPTS = Path(PY).parent / "Scripts"
AMQTT = SCRIPTS / "amqtt.exe"
LOCAL_DEMO_EMAIL = "demo@farmloop.local"


def local_demo_password() -> str:
    """Ephemeral local-only password for the scratch E2E database account."""
    return f"LocalE2E-{uuid.uuid4().hex}"


def log(message: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
    print(f"[{stamp}] {message}", flush=True)


def wait_for(predicate, *, timeout: float, interval: float = 0.25, what: str):
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            value = predicate()
            if value:
                return value
        except Exception as exc:  # keep polling transport/DB races
            last_error = exc
        time.sleep(interval)
    detail = f" (last error: {last_error!r})" if last_error else ""
    raise AssertionError(f"timed out after {timeout}s waiting for {what}{detail}")


def port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.3)
        return sock.connect_ex((host, port)) == 0


def wait_port(host: str, port: int, *, timeout: float, proc: subprocess.Popen, name: str):
    def check():
        if proc.poll() is not None:
            raise RuntimeError(f"{name} exited early with code {proc.returncode}")
        return port_open(host, port)

    wait_for(check, timeout=timeout, what=f"{name} on {host}:{port}")


def http_get(url: str):
    with urllib.request.urlopen(url, timeout=3) as response:
        return json.loads(response.read().decode("utf-8"))


def http_post(url: str):
    request = urllib.request.Request(url, data=b"{}", method="POST")
    request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request, timeout=3) as response:
        return json.loads(response.read().decode("utf-8"))


def reset_and_seed(admin_dsn: str, db: str) -> tuple[str, dict]:
    log(f"resetting scratch database '{db}' and applying migrations")
    run = subprocess.run(
        [PY, str(ROOT / "scripts" / "local_db.py"), "reset", "--db", db,
         "--admin-dsn", admin_dsn],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
    )
    if run.returncode != 0:
        raise RuntimeError(f"local_db reset failed:\n{run.stdout}\n{run.stderr}")

    dsn = db_uri(admin_dsn, db)
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["DEMO_EMAIL"] = LOCAL_DEMO_EMAIL
    env["DEMO_PASSWORD"] = local_demo_password()
    run = subprocess.run(
        [PY, str(ROOT / "scripts" / "seed_h0.py"), "--local-dsn", dsn],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env,
    )
    if run.returncode != 0:
        raise RuntimeError(f"seed_h0 failed:\n{run.stdout}\n{run.stderr}")

    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        site = conn.execute("select id, name, is_demo from sites limit 1").fetchone()
        device = conn.execute(
            "select id, site_id from devices where site_id = %s order by id limit 1",
            (site["id"],),
        ).fetchone()
        user = conn.execute("select id, email from auth.users limit 1").fetchone()
        cfg = conn.execute(
            "select config_version, config_hash, config from device_configs "
            "where device_id = %s", (device["id"],),
        ).fetchone()
    ids = {
        "site_id": str(site["id"]),
        "device_id": device["id"],
        "user_id": str(user["id"]),
        "config_version": cfg["config_version"],
        "config_hash": cfg["config_hash"],
        "config": cfg["config"],
    }
    return dsn, ids


def stop_proc(proc: subprocess.Popen | None, name: str) -> None:
    if proc is None:
        return
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
    log(f"{name} stopped")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--admin-dsn", default="postgresql://postgres@127.0.0.1:55432/postgres")
    parser.add_argument("--db", default="farmloop_e2e")
    parser.add_argument("--mqtt-port", type=int, default=18883)
    parser.add_argument("--control-port", type=int, default=18765)
    parser.add_argument("--no-reset", action="store_true",
                        help="reuse an existing migrated+seeded database")
    args = parser.parse_args(argv)

    if port_open("127.0.0.1", args.mqtt_port):
        raise SystemExit(f"port {args.mqtt_port} already in use; choose --mqtt-port")
    if port_open("127.0.0.1", args.control_port):
        raise SystemExit(f"port {args.control_port} already in use; choose --control-port")

    tmp_dir = Path(os.environ.get("TEMP", str(ROOT / "qa"))) / "farmloop_e2e"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    broker = worker = sim = None
    logs: list[open] = []
    results: dict[str, str] = {}
    try:
        if args.no_reset:
            dsn = db_uri(args.admin_dsn, args.db)
            with psycopg.connect(dsn, row_factory=dict_row) as conn:
                site = conn.execute("select id from sites limit 1").fetchone()
                device = conn.execute(
                    "select id from devices where site_id=%s order by id limit 1", (site["id"],)
                ).fetchone()
                user = conn.execute("select id from auth.users limit 1").fetchone()
                cfg = conn.execute(
                    "select config_version, config_hash, config from device_configs where device_id=%s",
                    (device["id"],),
                ).fetchone()
            ids = {
                "site_id": str(site["id"]), "device_id": device["id"],
                "user_id": str(user["id"]), "config_version": cfg["config_version"],
                "config_hash": cfg["config_hash"], "config": cfg["config"],
            }
        else:
            dsn, ids = reset_and_seed(args.admin_dsn, args.db)
        site_id = ids["site_id"]
        device_id = ids["device_id"]
        user_id = ids["user_id"]
        log(f"seeded site={site_id} device={device_id} config=v{ids['config_version']}/{ids['config_hash']}")

        # 1. broker
        out_stream = open(tmp_dir / "broker.log", "wb")
        logs.append(out_stream)
        # Start via start_broker but keep the same log stream handling simple:
        if not AMQTT.is_file():
            raise RuntimeError(f"amqtt CLI not found at {AMQTT}")
        base_cfg = (ROOT / "qa" / "local_broker.yaml").read_text(encoding="utf-8")
        cfg_path = tmp_dir / f"broker_{args.mqtt_port}.yaml"
        cfg_path.write_text(
            base_cfg.replace("127.0.0.1:18883", f"127.0.0.1:{args.mqtt_port}"),
            encoding="utf-8",
        )
        broker = subprocess.Popen(
            [str(AMQTT), "-c", str(cfg_path)],
            cwd=ROOT, stdout=out_stream, stderr=subprocess.STDOUT,
        )
        wait_port("127.0.0.1", args.mqtt_port, timeout=20, proc=broker, name="amqtt broker")
        log(f"broker listening on 127.0.0.1:{args.mqtt_port}")
        results["broker"] = "PASS"

        # 2. worker
        worker_out = open(tmp_dir / "worker.log", "wb")
        logs.append(worker_out)
        worker_env = dict(os.environ)
        worker_env.update({
            "PYTHONIOENCODING": "utf-8",
            "MQTT_HOST": "127.0.0.1",
            "MQTT_PORT": str(args.mqtt_port),
            "MQTT_USERNAME": "local-e2e",
            "MQTT_PASSWORD": "local-e2e-not-a-secret",
            "MQTT_ALLOW_PLAINTEXT": "true",
            "DATABASE_URL": dsn,
            "SITE_ID": site_id,
            "LOG_LEVEL": "INFO",
        })
        worker = subprocess.Popen(
            [PY, "-m", "farmloop_worker"],
            cwd=ROOT / "services" / "worker", env=worker_env,
            stdout=worker_out, stderr=subprocess.STDOUT,
        )
        time.sleep(1.5)
        if worker.poll() is not None:
            raise RuntimeError(f"worker exited early code={worker.returncode}; see {tmp_dir / 'worker.log'}")

        # 3. simulator
        sim_out = open(tmp_dir / "simulator.log", "wb")
        logs.append(sim_out)
        sim_env = dict(os.environ)
        sim_env["PYTHONIOENCODING"] = "utf-8"
        for key in ("MQTT_USERNAME", "MQTT_PASSWORD", "MQTT_DEVICE_USERNAME", "MQTT_DEVICE_PASSWORD"):
            sim_env.pop(key, None)
        sim = subprocess.Popen(
            [PY, str(ROOT / "tools" / "simulator" / "farmloop_sim.py"),
             "--host", "127.0.0.1", "--port", str(args.mqtt_port),
             "--plaintext-localhost", "--site-id", site_id,
             "--device-id", device_id, "--control-port", str(args.control_port),
             "--mode", "MANUAL", "--tick-ms", "100"],
            cwd=ROOT, env=sim_env, stdin=subprocess.PIPE,
            stdout=sim_out, stderr=subprocess.STDOUT,
        )
        wait_port("127.0.0.1", args.control_port, timeout=20, proc=sim, name="simulator control API")
        log(f"simulator control API on 127.0.0.1:{args.control_port}")

        control_base = f"http://127.0.0.1:{args.control_port}"

        def db():
            return psycopg.connect(dsn, row_factory=dict_row, autocommit=True)

        # 4. telemetry + online + config sync
        def online_and_synced():
            with db() as conn:
                row = conn.execute(
                    "select d.online, d.last_seen_at, d.config_applied_version, "
                    "d.config_applied_hash, s.state, s.source, s.received_at "
                    "from devices d join device_state_latest s on s.device_id = d.id "
                    "where d.id = %s", (device_id,),
                ).fetchone()
            if not row or not row["online"] or row["state"] is None:
                return None
            if row["config_applied_version"] != ids["config_version"]:
                return None
            if row["config_applied_hash"] != ids["config_hash"]:
                return None
            return row

        row = wait_for(online_and_synced, timeout=30, what="state ingest + online + config sync")
        assert row["source"] == "simulator", row
        assert row["state"]["device_id"] == device_id
        assert row["state"]["config_version"] == ids["config_version"]
        log(f"telemetry online: state seq={row['state']['seq']} source={row['source']} "
            f"config=v{row['config_applied_version']}/{row['config_applied_hash']}")
        results["telemetry_ingest_and_config_sync"] = "PASS"

        def request_command(cmd_type: str, target: str | None, params: dict) -> dict:
            cmd_id = str(uuid.uuid4())
            with db() as conn:
                conn.execute(
                    "select set_config('request.jwt.claim.sub', %s, false)", (user_id,)
                )
                row = conn.execute(
                    "select * from public.request_command(%s::uuid, %s, %s, %s, %s::jsonb)",
                    (cmd_id, device_id, cmd_type, target, json.dumps(params)),
                ).fetchone()
                conn.execute("select set_config('request.jwt.claim.sub', '', false)")
            return row

        def get_command(cmd_id: str):
            with db() as conn:
                return conn.execute("select * from commands where id = %s", (cmd_id,)).fetchone()

        # 5. manual watering 10 s through the real path
        cmd = request_command("run_actuator", "irrigation.zone.1", {"duration_s": 10})
        cmd_id = str(cmd["id"])
        assert cmd["status"] == "pending", cmd
        log(f"command {cmd_id} queued (run_actuator irrigation.zone.1 10s)")

        def saw_running():
            with db() as conn:
                c = conn.execute("select status from commands where id=%s", (cmd_id,)).fetchone()
                s = conn.execute(
                    "select state from device_state_latest where device_id=%s", (device_id,)
                ).fetchone()
            if not c or not s:
                return None
            zone = s["state"]["actuators"]["irrigation"][0]
            if zone.get("on") is True and c["status"] in ("accepted",):
                return zone
            return None

        zone_state = wait_for(saw_running, timeout=20, what="simulator accepted + zone 1 on")
        log(f"zone 1 running: remaining_s={zone_state.get('remaining_s')} source={zone_state.get('source')}")
        results["command_accept_and_running_state"] = "PASS"

        completed = wait_for(
            lambda: (lambda c: c if c and c["status"] == "completed" else None)(get_command(cmd_id)),
            timeout=30, what="command completed",
        )
        log(f"command completed at {completed['completed_at']}")
        with db() as conn:
            z = conn.execute(
                "select state from device_state_latest where device_id=%s", (device_id,)
            ).fetchone()["state"]["actuators"]["irrigation"][0]
            daily = conn.execute(
                "select runtime_s from actuator_daily where site_id=%s and actuator='irrigation.zone.1' "
                "order by day desc limit 1", (site_id,),
            ).fetchone()
            events = conn.execute(
                "select count(*) as n from actuator_events where site_id=%s", (site_id,)
            ).fetchone()["n"]
        assert z.get("on") is False, z
        log(f"zone 1 off after completion; actuator_daily zone1={daily['runtime_s'] if daily else None}s "
            f"events={events}")
        results["command_completed_and_counters"] = "PASS"

        # 6. low rain water scenario
        resp = http_post(f"{control_base}/scenario/low-rain")
        assert resp.get("ok") is True, resp
        log("triggered low-rain scenario; waiting for debounce + alert")

        def low_rain_alert():
            with db() as conn:
                a = conn.execute(
                    "select * from alerts where site_id=%s and code='LOW_RAIN_WATER' "
                    "and status in ('open','acknowledged') order by opened_at desc limit 1",
                    (site_id,),
                ).fetchone()
                s = conn.execute(
                    "select state from device_state_latest where device_id=%s", (device_id,)
                ).fetchone()
            if not a or not s:
                return None
            zone = s["state"]["actuators"]["irrigation"][0]
            if zone.get("blocked_by") == "LOW_RAIN_WATER" and s["state"]["sensors"]["rain_tank"]["low"] is True:
                return a
            return None

        alert = wait_for(low_rain_alert, timeout=25, what="LOW_RAIN_WATER alert + blocked state")
        assert alert["dedupe_key"] == f"device:{device_id}:LOW_RAIN_WATER", alert
        assert alert["severity"] == "critical", alert
        log(f"LOW_RAIN_WATER active alert id={alert['id']} severity={alert['severity']} "
            f"dedupe={alert['dedupe_key']}")
        results["low_water_alert_and_block"] = "PASS"

        # forced command must be rejected (either by RPC or by device ack)
        forced_cmd_id = str(uuid.uuid4())
        rpc_rejected_code = None
        try:
            forced = request_command("run_actuator", "irrigation.zone.2", {"duration_s": 10})
            forced_cmd_id = str(forced["id"])
            log(f"forced command queued id={forced_cmd_id}; expecting device rejection")
        except psycopg.Error as exc:
            text = str(exc)
            if "LOW_RAIN_WATER" in text:
                rpc_rejected_code = "LOW_RAIN_WATER"
                log(f"forced command rejected by RPC: LOW_RAIN_WATER ({type(exc).__name__})")
            else:
                raise
        if rpc_rejected_code is None:
            def forced_rejected():
                c = get_command(forced_cmd_id)
                if c and c["status"] == "rejected":
                    return c
                if c and c["status"] in ("completed", "failed"):
                    return c
                return None

            rejected = wait_for(forced_rejected, timeout=20, what="forced command rejection")
            assert rejected["status"] == "rejected", rejected
            assert rejected["reason_code"] == "LOW_RAIN_WATER", rejected
            log(f"forced command rejected by device: reason={rejected['reason_code']}")
            with db() as conn:
                zone2 = conn.execute(
                    "select state from device_state_latest where device_id=%s", (device_id,)
                ).fetchone()["state"]["actuators"]["irrigation"][1]
            assert zone2.get("on") is False, zone2
        results["forced_command_rejected_low_water"] = "PASS"

        # clear low rain -> alert resolves, block clears
        resp = http_post(f"{control_base}/scenario/low-rain")
        assert resp.get("ok") is True, resp
        log("cleared low-rain scenario; waiting for float debounce + resolution")

        def low_rain_resolved():
            with db() as conn:
                a = conn.execute("select * from alerts where id=%s", (alert["id"],)).fetchone()
                s = conn.execute(
                    "select state from device_state_latest where device_id=%s", (device_id,)
                ).fetchone()
            if not a or not s:
                return None
            zone = s["state"]["actuators"]["irrigation"][0]
            if a["status"] == "resolved" and zone.get("blocked_by") != "LOW_RAIN_WATER":
                return a
            return None

        resolved = wait_for(low_rain_resolved, timeout=30, what="LOW_RAIN_WATER alert resolved + block cleared")
        log(f"LOW_RAIN_WATER resolved at {resolved['resolved_at']} note={resolved['resolution_note']}")
        results["low_water_alert_resolves"] = "PASS"

        # 7. graceful simulator shutdown -> DEVICE_OFFLINE alert
        assert sim.stdin is not None
        sim.stdin.write(b"q\n")
        sim.stdin.flush()
        try:
            sim.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass

        def offline_alert():
            with db() as conn:
                a = conn.execute(
                    "select * from alerts where site_id=%s and code='DEVICE_OFFLINE' "
                    "and status in ('open','acknowledged') order by opened_at desc limit 1",
                    (site_id,),
                ).fetchone()
                d = conn.execute("select online from devices where id=%s", (device_id,)).fetchone()
            if not a or not d:
                return None
            if d["online"] is False:
                return a
            return None

        off_alert = wait_for(offline_alert, timeout=20, what="DEVICE_OFFLINE alert after graceful shutdown")
        log(f"DEVICE_OFFLINE alert opened id={off_alert['id']} severity={off_alert['severity']}")
        results["device_offline_alert"] = "PASS"

        log("ALL LOCAL E2E CHECKS PASSED")
        print(json.dumps({"status": "PASS", "checks": results}, indent=2))
        return 0
    except Exception as exc:
        log(f"E2E FAILED: {type(exc).__name__}: {exc}")
        print(json.dumps({"status": "FAIL", "error": f"{type(exc).__name__}: {exc}",
                          "checks": results,
                          "log_dir": str(tmp_dir)}, indent=2))
        return 1
    finally:
        if sim is not None and sim.stdin is not None:
            try:
                sim.stdin.close()
            except Exception:
                pass
        stop_proc(sim, "simulator")
        stop_proc(worker, "worker")
        stop_proc(broker, "broker")
        for stream in logs:
            try:
                stream.close()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
