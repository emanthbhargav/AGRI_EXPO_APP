"""Real Postgres integration tests for PostgresRepository + WorkerEngine.

Requires ``TEST_DATABASE_URL`` pointing at a Postgres server where the user may
create a temporary database (and is a superuser or has CREATEDB). The test
creates ``farmloop_worker_it_<random>``, installs a minimal ``auth.users`` stub,
applies ``supabase/migrations/0001_schema.sql`` when available (else an
embedded subset of the same DDL), runs the worker engine against the real
repository with a fake MQTT transport, and drops the database afterwards.

When ``TEST_DATABASE_URL`` is unset the module is skipped cleanly.
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

from farmloop_worker.engine import WorkerEngine
from farmloop_worker.postgres_repository import PostgresRepository
from farmloop_worker.serialize import json_text
from fakes import FakeTransport
from fixtures import (
    CONFIG_HASH,
    DEVICE_ID,
    EXPIRES_AT,
    FIXED_NOW,
    ISSUED_AT,
    NEW_CONFIG_HASH,
    OTHER_DEVICE_ID,
    OTHER_SITE_ID,
    SITE_ID,
    USER_ID,
    ack,
    clean_state,
    config_ack,
    config_body,
    event,
    golden_state,
    low_water_state,
    make_uuid,
    state_bytes,
    status_offline,
    status_online,
    topic,
)

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL is not set; skipping real Postgres integration tests",
)

MIGRATION_PATH = (
    Path(__file__).resolve().parents[3] / "supabase" / "migrations" / "0001_schema.sql"
)
ORG_ID = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"

EMBEDDED_DDL = """
CREATE TABLE public.orgs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  plan text NOT NULL DEFAULT 'free',
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.sites (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id uuid NOT NULL REFERENCES public.orgs (id) ON DELETE CASCADE,
  name text NOT NULL,
  timezone text NOT NULL DEFAULT 'Asia/Kolkata',
  locale_default text NOT NULL DEFAULT 'en',
  livestock_mode text NOT NULL DEFAULT 'model' CHECK (livestock_mode IN ('model', 'live')),
  is_demo boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.devices (
  id text PRIMARY KEY CHECK (id ~ '^[a-z0-9-]{3,32}$'),
  site_id uuid NOT NULL REFERENCES public.sites (id) ON DELETE CASCADE,
  name text NOT NULL,
  hardware_rev text NOT NULL DEFAULT 'B',
  source text NOT NULL DEFAULT 'simulator' CHECK (source IN ('device', 'simulator')),
  online boolean NOT NULL DEFAULT false,
  last_seen_at timestamptz,
  firmware_version text,
  config_applied_version int,
  config_applied_hash text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.device_configs (
  device_id text PRIMARY KEY REFERENCES public.devices (id) ON DELETE CASCADE,
  site_id uuid NOT NULL REFERENCES public.sites (id) ON DELETE CASCADE,
  config_version int NOT NULL DEFAULT 1,
  config jsonb NOT NULL,
  config_hash text NOT NULL,
  updated_by uuid REFERENCES auth.users (id) ON DELETE SET NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.device_state_latest (
  device_id text PRIMARY KEY REFERENCES public.devices (id) ON DELETE CASCADE,
  site_id uuid NOT NULL REFERENCES public.sites (id) ON DELETE CASCADE,
  boot_id text,
  seq bigint,
  device_ts timestamptz,
  received_at timestamptz NOT NULL DEFAULT now(),
  source text NOT NULL CHECK (source IN ('device', 'simulator')),
  state jsonb NOT NULL
);
CREATE TABLE public.commands (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  site_id uuid NOT NULL REFERENCES public.sites (id) ON DELETE CASCADE,
  device_id text NOT NULL REFERENCES public.devices (id) ON DELETE CASCADE,
  type text NOT NULL,
  target text,
  params jsonb NOT NULL DEFAULT '{}'::jsonb,
  status text NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'sent', 'accepted', 'completed', 'rejected', 'failed', 'expired')),
  reason_code text,
  issued_by uuid NOT NULL REFERENCES auth.users (id),
  issued_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  sent_at timestamptz,
  acked_at timestamptz,
  completed_at timestamptz
);
CREATE TABLE public.alerts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  site_id uuid NOT NULL REFERENCES public.sites (id) ON DELETE CASCADE,
  device_id text REFERENCES public.devices (id) ON DELETE SET NULL,
  code text NOT NULL,
  severity text NOT NULL CHECK (severity IN ('critical', 'warning', 'info')),
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acknowledged', 'resolved')),
  source text NOT NULL CHECK (source IN ('device', 'simulator', 'worker', 'rpc')),
  dedupe_key text NOT NULL,
  opened_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  acknowledged_at timestamptz,
  acknowledged_by uuid REFERENCES auth.users (id) ON DELETE SET NULL,
  resolved_at timestamptz,
  resolution_note text,
  context jsonb NOT NULL DEFAULT '{}'::jsonb
);
CREATE UNIQUE INDEX alerts_site_dedupe_active_uidx
  ON public.alerts (site_id, dedupe_key) WHERE status <> 'resolved';
CREATE TABLE public.actuator_daily (
  site_id uuid NOT NULL REFERENCES public.sites (id) ON DELETE CASCADE,
  device_id text NOT NULL REFERENCES public.devices (id) ON DELETE CASCADE,
  day date NOT NULL,
  actuator text NOT NULL,
  runtime_s int NOT NULL DEFAULT 0 CHECK (runtime_s >= 0),
  source text NOT NULL DEFAULT 'simulator' CHECK (source IN ('device', 'simulator', 'seed')),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (site_id, device_id, day, actuator)
);
CREATE TABLE public.actuator_events (
  id bigserial PRIMARY KEY,
  event_id text NOT NULL UNIQUE,
  site_id uuid NOT NULL REFERENCES public.sites (id) ON DELETE CASCADE,
  device_id text NOT NULL REFERENCES public.devices (id) ON DELETE CASCADE,
  ts timestamptz NOT NULL,
  actuator text NOT NULL,
  action text NOT NULL CHECK (action IN ('started', 'stopped', 'completed')),
  reason_code text,
  source text,
  cmd_id uuid,
  runtime_s int,
  data jsonb NOT NULL DEFAULT '{}'::jsonb
);
"""

TRUNCATE_TABLES = (
    "auth.users, public.orgs, public.sites, public.devices, public.device_configs, "
    "public.device_state_latest, public.commands, public.alerts, "
    "public.actuator_daily, public.actuator_events"
)


@pytest.fixture(scope="module")
def temp_database():
    admin = psycopg.connect(TEST_DATABASE_URL, autocommit=True)
    dbname = f"farmloop_worker_it_{uuid.uuid4().hex[:10]}"
    admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(dbname)))
    params = conninfo_to_dict(TEST_DATABASE_URL)
    params["dbname"] = dbname
    temp_dsn = make_conninfo(**params)
    setup = psycopg.connect(temp_dsn, autocommit=True)
    try:
        setup.execute("CREATE SCHEMA auth")
        setup.execute("CREATE TABLE auth.users (id uuid PRIMARY KEY)")
        setup.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
        if MIGRATION_PATH.is_file():
            setup.execute(MIGRATION_PATH.read_text(encoding="utf-8"))
        else:
            setup.execute(EMBEDDED_DDL)
    except Exception:
        setup.close()
        admin.execute(
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(dbname))
        )
        admin.close()
        raise
    setup.close()
    try:
        yield temp_dsn
    finally:
        try:
            admin.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(dbname))
            )
        finally:
            admin.close()


@pytest.fixture
def pg(temp_database, clock):
    conn = psycopg.connect(temp_database, autocommit=True, row_factory=dict_row)
    conn.execute(f"TRUNCATE TABLE {TRUNCATE_TABLES} RESTART IDENTITY CASCADE")
    conn.execute("INSERT INTO auth.users (id) VALUES (%s)", (USER_ID,))
    conn.execute(
        "INSERT INTO orgs (id, name) VALUES (%s, 'IT Farm')",
        (ORG_ID,),
    )
    conn.execute(
        "INSERT INTO sites (id, org_id, name, livestock_mode) VALUES (%s, %s, 'IT Site', 'model')",
        (SITE_ID, ORG_ID),
    )
    conn.execute(
        """
        INSERT INTO devices (
            id, site_id, name, hardware_rev, source, online, last_seen_at,
            firmware_version, config_applied_version, config_applied_hash
        )
        VALUES (%s, %s, 'IT device', 'B', 'simulator', false, NULL, 'h0-0.1.0', 1, %s)
        """,
        (DEVICE_ID, SITE_ID, CONFIG_HASH),
    )
    conn.execute(
        """
        INSERT INTO device_configs (
            device_id, site_id, config_version, config, config_hash, updated_by
        )
        VALUES (%s, %s, 1, %s::jsonb, %s, %s)
        """,
        (DEVICE_ID, SITE_ID, json_text(config_body()), CONFIG_HASH, USER_ID),
    )
    repo = PostgresRepository(temp_database)
    transport = FakeTransport()
    engine = WorkerEngine(repo, transport, clock=clock)
    env = SimpleNamespace(
        conn=conn,
        dsn=temp_database,
        repo=repo,
        transport=transport,
        engine=engine,
        clock=clock,
    )
    try:
        yield env
    finally:
        repo.close()
        conn.close()


def _add_device(conn, device_id, site_id, *, online=False, last_seen_at=None, desired=None):
    conn.execute(
        """
        INSERT INTO devices (
            id, site_id, name, hardware_rev, source, online, last_seen_at,
            firmware_version, config_applied_version, config_applied_hash
        )
        VALUES (%s, %s, %s, 'B', 'simulator', %s, %s, 'h0-0.1.0', 1, %s)
        """,
        (device_id, site_id, f"device {device_id}", online, last_seen_at, CONFIG_HASH),
    )
    if desired is not None:
        conn.execute(
            """
            INSERT INTO device_configs (
                device_id, site_id, config_version, config, config_hash, updated_by
            )
            VALUES (%s, %s, %s, %s::jsonb, %s, %s)
            """,
            (device_id, site_id, desired[0], json_text(desired[1]), desired[2], USER_ID),
        )


def _alerts(conn, dedupe_key=None):
    if dedupe_key is None:
        return conn.execute("SELECT * FROM alerts ORDER BY opened_at, id").fetchall()
    return conn.execute(
        "SELECT * FROM alerts WHERE dedupe_key = %s ORDER BY opened_at, id", (dedupe_key,)
    ).fetchall()


def _insert_command(
    conn,
    cmd_id,
    *,
    status="pending",
    command_type="run_actuator",
    target="irrigation.zone.1",
    params=None,
    issued_at=ISSUED_AT,
    expires_at=EXPIRES_AT,
    device_id=DEVICE_ID,
    site_id=SITE_ID,
    sent_at=None,
    acked_at=None,
    completed_at=None,
    reason_code=None,
):
    conn.execute(
        """
        INSERT INTO commands (
            id, site_id, device_id, type, target, params, status, reason_code,
            issued_by, issued_at, expires_at, sent_at, acked_at, completed_at
        )
        VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            cmd_id,
            site_id,
            device_id,
            command_type,
            target,
            json_text(params if params is not None else {"duration_s": 30}),
            status,
            reason_code,
            USER_ID,
            issued_at,
            expires_at,
            sent_at,
            acked_at,
            completed_at,
        ),
    )


# ---------------------------------------------------------------------------
# State ingest
# ---------------------------------------------------------------------------


def test_state_ingest_persists_state_device_daily_and_reconciles_alerts(pg):
    engine = pg.engine
    first = engine.handle_message(topic("state"), state_bytes(golden_state()), now=FIXED_NOW)
    assert first.outcome == "processed"

    device = pg.conn.execute("SELECT * FROM devices WHERE id = %s", (DEVICE_ID,)).fetchone()
    assert device["online"] is True
    assert device["last_seen_at"] == FIXED_NOW
    assert device["firmware_version"] == "h0-0.1.0"
    assert device["config_applied_version"] == 3
    assert device["config_applied_hash"] == CONFIG_HASH
    assert device["source"] == "device"

    state_row = pg.conn.execute(
        "SELECT * FROM device_state_latest WHERE device_id = %s", (DEVICE_ID,)
    ).fetchone()
    assert state_row["boot_id"] == "a3f91c2e"
    assert state_row["seq"] == 1024
    assert state_row["device_ts"] == datetime(2026, 12, 17, 8, 30, 12, tzinfo=timezone.utc)
    assert state_row["received_at"] == FIXED_NOW
    assert state_row["source"] == "device"
    stored_state = state_row["state"]
    assert stored_state["schema"] == 1
    assert stored_state["alarms"] == ["SOIL_SENSOR_FAULT"]
    assert stored_state["sensors"]["soil"][3]["valid"] is False
    assert stored_state["ts_utc"].startswith("2026-12-17T08:30:12")

    key = f"device:{DEVICE_ID}:SOIL_SENSOR_FAULT"
    alerts = _alerts(pg.conn, key)
    assert len(alerts) == 1
    alert = alerts[0]
    assert alert["status"] == "open"
    assert alert["severity"] == "warning"
    assert alert["source"] == "device"
    assert alert["device_id"] == DEVICE_ID
    assert alert["context"] == {"zones": [4]}
    assert alert["opened_at"] == FIXED_NOW
    assert alert["last_seen_at"] == FIXED_NOW

    daily = pg.conn.execute(
        """
        SELECT actuator, runtime_s, source FROM actuator_daily
        WHERE site_id = %s AND device_id = %s AND day = %s
        ORDER BY actuator
        """,
        (SITE_ID, DEVICE_ID, date(2026, 12, 17)),
    ).fetchall()
    assert [(row["actuator"], row["runtime_s"], row["source"]) for row in daily] == [
        ("irrigation.zone.1", 140, "device"),
        ("irrigation.zone.2", 165, "device"),
        ("irrigation.zone.3", 0, "device"),
        ("irrigation.zone.4", 0, "device"),
        ("mist", 0, "device"),
    ]

    # Duplicate seq is ignored: no writes, last_seen_at untouched.
    later = FIXED_NOW + timedelta(seconds=5)
    duplicate = engine.handle_message(topic("state"), state_bytes(golden_state()), now=later)
    assert duplicate.outcome == "duplicate"
    assert pg.conn.execute("SELECT last_seen_at FROM devices WHERE id = %s", (DEVICE_ID,)).fetchone()[
        "last_seen_at"
    ] == FIXED_NOW
    assert len(_alerts(pg.conn, key)) == 1
    assert _alerts(pg.conn, key)[0]["last_seen_at"] == FIXED_NOW

    # Next state still raising SOIL_SENSOR_FAULT updates the same open alert.
    still_alarm = golden_state()
    still_alarm["seq"] = 1025
    still_alarm["actuators"]["irrigation"][0]["today_runtime_s"] = 155
    assert (
        engine.handle_message(topic("state"), state_bytes(still_alarm), now=later).outcome
        == "processed"
    )
    alerts = _alerts(pg.conn, key)
    assert len(alerts) == 1
    assert alerts[0]["opened_at"] == FIXED_NOW
    assert alerts[0]["last_seen_at"] == later
    runtime = pg.conn.execute(
        "SELECT runtime_s FROM actuator_daily WHERE actuator = 'irrigation.zone.1' AND device_id = %s",
        (DEVICE_ID,),
    ).fetchone()["runtime_s"]
    assert runtime == 155

    # Next state clears the alarm -> alert resolved as condition_cleared.
    cleared_at = FIXED_NOW + timedelta(seconds=10)
    cleared = clean_state(seq=1026)
    result = engine.handle_message(topic("state"), state_bytes(cleared), now=cleared_at)
    assert result.detail["resolved_codes"] == ["SOIL_SENSOR_FAULT"]
    alerts = _alerts(pg.conn, key)
    assert len(alerts) == 1
    assert alerts[0]["status"] == "resolved"
    assert alerts[0]["resolution_note"] == "condition_cleared"
    assert alerts[0]["resolved_at"] == cleared_at
    assert alerts[0]["context"] == {"zones": [4]}

    # Re-raising after resolution inserts a new open alert (partial unique index).
    reopened_at = FIXED_NOW + timedelta(seconds=20)
    reopened = low_water_state(seq=1027)
    reopened["seq"] = 1027
    reopened["boot_id"] = "b0000002"
    result = engine.handle_message(topic("state"), state_bytes(reopened), now=reopened_at)
    assert result.outcome == "processed"
    low_key = f"device:{DEVICE_ID}:LOW_RAIN_WATER"
    low_alerts = _alerts(pg.conn, low_key)
    assert len(low_alerts) == 1
    assert low_alerts[0]["severity"] == "critical"
    assert low_alerts[0]["context"] == {"rain_tank_low": True}
    assert low_alerts[0]["opened_at"] == reopened_at
    # Boot change reset seq tracking, so seq=1027 was accepted after 1026.
    assert pg.conn.execute(
        "SELECT boot_id, seq FROM device_state_latest WHERE device_id = %s", (DEVICE_ID,)
    ).fetchone() == {"boot_id": "b0000002", "seq": 1027}


def test_state_ingest_water_alerts_are_never_resolved_by_state(pg):
    pg.conn.execute(
        """
        INSERT INTO alerts (site_id, device_id, code, severity, status, source, dedupe_key, context)
        VALUES (%s, NULL, 'WATER_PH_OUT_OF_RANGE', 'warning', 'open', 'rpc', %s, '{}'::jsonb)
        """,
        (SITE_ID, f"water:{make_uuid(500)}:WATER_PH_OUT_OF_RANGE"),
    )
    # Even a device-keyed water code alert must not be auto-resolved.
    pg.conn.execute(
        """
        INSERT INTO alerts (site_id, device_id, code, severity, status, source, dedupe_key, context)
        VALUES (%s, %s, 'WATER_AMMONIA_OUT_OF_RANGE', 'warning', 'open', 'rpc', %s, '{}'::jsonb)
        """,
        (SITE_ID, DEVICE_ID, f"device:{DEVICE_ID}:WATER_AMMONIA_OUT_OF_RANGE"),
    )
    result = pg.engine.handle_message(topic("state"), state_bytes(clean_state()), now=FIXED_NOW)
    assert result.outcome == "processed"
    rows = _alerts(pg.conn)
    assert [row["status"] for row in rows] == ["open", "open"]


def test_state_ingest_tank_temp_context_uses_desired_config(pg):
    pg.conn.execute(
        "UPDATE device_configs SET config = %s::jsonb WHERE device_id = %s",
        (json_text({**config_body(), "tank_temp": {"min_c": 21, "max_c": 29}}), DEVICE_ID),
    )
    state = clean_state(alarms=["TANK_TEMP_HIGH"])
    state["sensors"]["tank_water"]["temp_c"] = 31.5
    result = pg.engine.handle_message(topic("state"), state_bytes(state), now=FIXED_NOW)
    assert result.outcome == "processed"
    alert = _alerts(pg.conn, f"device:{DEVICE_ID}:TANK_TEMP_HIGH")[0]
    assert alert["severity"] == "warning"
    assert alert["context"] == {"temp_c": 31.5, "min_c": 21, "max_c": 29}


# ---------------------------------------------------------------------------
# Status + config sync
# ---------------------------------------------------------------------------


def test_status_online_offline_config_sync_and_config_ack(pg):
    engine = pg.engine

    # In-sync online status: no config publish.
    result = engine.handle_message(
        topic("status"),
        json.dumps(status_online(source="device", fw="h0-0.2.0")),
        now=FIXED_NOW,
    )
    assert result.outcome == "processed"
    assert result.detail["config_published"] is False
    device = pg.conn.execute("SELECT * FROM devices WHERE id = %s", (DEVICE_ID,)).fetchone()
    assert device["online"] is True
    assert device["last_seen_at"] == FIXED_NOW
    assert device["firmware_version"] == "h0-0.2.0"
    assert device["source"] == "device"
    assert pg.transport.published == []

    # Shutdown status marks offline and opens DEVICE_OFFLINE (worker, warning).
    offline_at = FIXED_NOW + timedelta(seconds=1)
    result = engine.handle_message(
        topic("status"), json.dumps(status_offline("shutdown")), now=offline_at
    )
    assert result.outcome == "processed"
    device = pg.conn.execute("SELECT * FROM devices WHERE id = %s", (DEVICE_ID,)).fetchone()
    assert device["online"] is False
    offline_key = f"device:{DEVICE_ID}:DEVICE_OFFLINE"
    alerts = _alerts(pg.conn, offline_key)
    assert len(alerts) == 1
    assert alerts[0]["source"] == "worker"
    assert alerts[0]["severity"] == "warning"
    assert alerts[0]["context"] == {
        "last_seen_at": "2026-12-17T08:30:12Z",
        "reason": "shutdown",
    }
    assert alerts[0]["opened_at"] == offline_at

    # LWT arriving 2 s after the last state (< 5 s) is ignored.
    lwt_at = FIXED_NOW + timedelta(seconds=2)
    lwt = engine.handle_message(topic("status"), json.dumps(status_offline("lwt")), now=lwt_at)
    assert lwt.outcome == "ignored"
    assert lwt.detail["reason"] == "stale_lwt_fresh_state"

    # Reconnect online resolves the offline alert.
    online_at = FIXED_NOW + timedelta(seconds=3)
    result = engine.handle_message(
        topic("status"), json.dumps(status_online()), now=online_at
    )
    assert result.outcome == "processed"
    assert result.detail["config_published"] is False
    resolved = _alerts(pg.conn, offline_key)[0]
    assert resolved["status"] == "resolved"
    assert resolved["resolution_note"] == "device_online"
    assert resolved["resolved_at"] == online_at
    assert pg.conn.execute("SELECT online FROM devices WHERE id = %s", (DEVICE_ID,)).fetchone()[
        "online"
    ] is True

    # Live-site offline alert is critical.
    live_site = "22222222-3333-4444-8555-666666666666"
    pg.conn.execute(
        "INSERT INTO sites (id, org_id, name, livestock_mode) VALUES (%s, %s, 'Live Site', 'live')",
        (live_site, ORG_ID),
    )
    live_device = "fl-esp32-live"
    _add_device(pg.conn, live_device, live_site, online=True, last_seen_at=FIXED_NOW)
    result = engine.handle_message(
        topic("status", site_id=live_site, device_id=live_device),
        json.dumps({**status_offline("shutdown"), "device_id": live_device}),
        now=FIXED_NOW + timedelta(seconds=10),
    )
    assert result.detail["severity"] == "critical"
    live_alert = _alerts(pg.conn, f"device:{live_device}:DEVICE_OFFLINE")[0]
    assert live_alert["severity"] == "critical"
    assert live_alert["source"] == "worker"

    # Desired config changes (v2, with embedded metadata keys that must be overridden).
    body_with_meta = {
        **config_body(),
        "schema": 99,
        "config_version": 1,
        "config_hash": "deadbeef",
    }
    pg.conn.execute(
        """
        UPDATE device_configs
        SET config_version = 2, config = %s::jsonb, config_hash = %s, updated_at = %s
        WHERE device_id = %s
        """,
        (json_text(body_with_meta), NEW_CONFIG_HASH, online_at, DEVICE_ID),
    )
    publish_at = FIXED_NOW + timedelta(seconds=4)
    result = engine.handle_message(
        topic("status"), json.dumps(status_online()), now=publish_at
    )
    assert result.detail["config_published"] is True
    config_messages = pg.transport.for_device(DEVICE_ID, "config")
    assert len(config_messages) == 1
    message = config_messages[0]
    assert message.topic == topic("config")
    assert message.qos == 1
    assert message.retain is True
    payload = message.json
    assert payload["schema"] == 1
    assert payload["config_version"] == 2
    assert payload["config_hash"] == NEW_CONFIG_HASH
    assert payload["site"] == config_body()["site"]
    assert payload["irrigation"] == config_body()["irrigation"]
    assert payload["mist"] == config_body()["mist"]

    # config_ack applied matching desired -> device row updated, stays in sync.
    ack_at = FIXED_NOW + timedelta(seconds=5)
    result = engine.handle_message(
        topic("config_ack"),
        json.dumps(
            config_ack(
                "applied",
                attempted_version=2,
                applied_version=2,
                applied_hash=NEW_CONFIG_HASH,
            )
        ),
        now=ack_at,
    )
    assert result.outcome == "processed"
    assert result.detail["in_sync"] is True
    device = pg.conn.execute("SELECT * FROM devices WHERE id = %s", (DEVICE_ID,)).fetchone()
    assert device["config_applied_version"] == 2
    assert device["config_applied_hash"] == NEW_CONFIG_HASH

    # Sweeper sees everything in sync -> no publish.
    tick_at = FIXED_NOW + timedelta(seconds=20)
    report = engine.offline_tick(now=tick_at)
    assert report.config_published == []
    assert len(pg.transport.for_device(DEVICE_ID, "config")) == 1

    # New desired v3; device acks that it applied stale v2 -> republish scheduled.
    desired_v3_hash = "0a1b2c3d"
    pg.conn.execute(
        """
        UPDATE device_configs
        SET config_version = 3, config = %s::jsonb, config_hash = %s
        WHERE device_id = %s
        """,
        (json_text(config_body()), desired_v3_hash, DEVICE_ID),
    )
    stale_ack_at = FIXED_NOW + timedelta(seconds=30)
    result = engine.handle_message(
        topic("config_ack"),
        json.dumps(
            config_ack(
                "applied",
                attempted_version=1,
                applied_version=2,
                applied_hash=NEW_CONFIG_HASH,
            )
        ),
        now=stale_ack_at,
    )
    assert result.detail["in_sync"] is False
    assert result.detail["republish_scheduled"] is True
    assert len(pg.transport.for_device(DEVICE_ID, "config")) == 1
    # Not before the 2 s delay.
    engine.dispatch_tick(now=stale_ack_at + timedelta(seconds=1))
    assert len(pg.transport.for_device(DEVICE_ID, "config")) == 1
    # Due at +2 s -> retained v3 published.
    engine.dispatch_tick(now=stale_ack_at + timedelta(seconds=2))
    config_messages = pg.transport.for_device(DEVICE_ID, "config")
    assert len(config_messages) == 2
    assert config_messages[1].retain is True
    assert config_messages[1].json["config_version"] == 3
    assert config_messages[1].json["config_hash"] == desired_v3_hash

    # Rejected config_ack does not change applied fields or publish.
    rejected_at = stale_ack_at + timedelta(seconds=5)
    result = engine.handle_message(
        topic("config_ack"),
        json.dumps(
            config_ack(
                "rejected",
                attempted_version=3,
                applied_version=2,
                applied_hash=NEW_CONFIG_HASH,
                reason_code="CONFIG_OUT_OF_RANGE",
            )
        ),
        now=rejected_at,
    )
    assert result.outcome == "processed"
    device = pg.conn.execute("SELECT * FROM devices WHERE id = %s", (DEVICE_ID,)).fetchone()
    assert device["config_applied_version"] == 2
    assert device["config_applied_hash"] == NEW_CONFIG_HASH
    assert len(pg.transport.for_device(DEVICE_ID, "config")) == 2


# ---------------------------------------------------------------------------
# Commands: dispatch, ack, timeout, expiry
# ---------------------------------------------------------------------------


def test_dispatcher_and_ack_state_machine_against_postgres(pg):
    engine = pg.engine
    c1 = make_uuid(1001)
    c2 = make_uuid(1002)
    _insert_command(
        pg.conn,
        c1,
        issued_at=ISSUED_AT,
        expires_at=EXPIRES_AT,
        target="irrigation.zone.3",
        params={"duration_s": 45},
    )
    _insert_command(
        pg.conn,
        c2,
        issued_at=ISSUED_AT + timedelta(seconds=1),
        expires_at=EXPIRES_AT + timedelta(seconds=10),
        command_type="set_mode",
        target=None,
        params={"mode": "MANUAL"},
    )

    report = engine.dispatch_tick(now=ISSUED_AT)
    assert report.dispatched == [c1, c2]
    published = pg.transport.for_device(DEVICE_ID, "cmd")
    assert len(published) == 2
    assert all(msg.qos == 1 and msg.retain is False for msg in published)
    assert published[0].topic == topic("cmd")
    assert published[0].json == {
        "schema": 1,
        "cmd_id": c1,
        "site_id": SITE_ID,
        "device_id": DEVICE_ID,
        "type": "run_actuator",
        "target": "irrigation.zone.3",
        "params": {"duration_s": 45},
        "issued_at": "2026-12-17T08:31:00Z",
        "expires_at": "2026-12-17T08:31:30Z",
        "actor_id": USER_ID,
    }
    assert published[1].json["cmd_id"] == c2
    rows = {
        str(row["id"]): row
        for row in pg.conn.execute("SELECT * FROM commands").fetchall()
    }
    assert rows[c1]["status"] == "sent"
    assert rows[c1]["sent_at"] == ISSUED_AT
    assert rows[c2]["status"] == "sent"
    assert rows[c2]["sent_at"] == ISSUED_AT

    # Publish failure leaves a pending command for the next tick.
    c3 = make_uuid(1003)
    _insert_command(pg.conn, c3, issued_at=ISSUED_AT, expires_at=EXPIRES_AT)
    pg.transport.fail_next = 1
    report = engine.dispatch_tick(now=ISSUED_AT + timedelta(seconds=2))
    assert report.failed == [c3]
    row = pg.conn.execute("SELECT * FROM commands WHERE id = %s", (c3,)).fetchone()
    assert row["status"] == "pending"
    assert row["sent_at"] is None
    report = engine.dispatch_tick(now=ISSUED_AT + timedelta(seconds=3))
    assert report.dispatched == [c3]
    row = pg.conn.execute("SELECT * FROM commands WHERE id = %s", (c3,)).fetchone()
    assert row["status"] == "sent"
    assert row["sent_at"] == ISSUED_AT + timedelta(seconds=3)

    # accepted -> completed preserves acked_at, clears reason.
    ack_at = ISSUED_AT + timedelta(seconds=4)
    engine.handle_message(topic("ack"), json.dumps(ack(c1, "accepted")), now=ack_at)
    row = pg.conn.execute("SELECT * FROM commands WHERE id = %s", (c1,)).fetchone()
    assert row["status"] == "accepted"
    assert row["acked_at"] == ack_at
    assert row["completed_at"] is None
    assert row["reason_code"] is None

    dup_at = ack_at + timedelta(seconds=1)
    duplicate = engine.handle_message(topic("ack"), json.dumps(ack(c1, "accepted")), now=dup_at)
    assert duplicate.outcome == "ignored"
    assert duplicate.detail["reason"] == "noop"
    row = pg.conn.execute("SELECT * FROM commands WHERE id = %s", (c1,)).fetchone()
    assert row["acked_at"] == ack_at

    completed_at = ack_at + timedelta(seconds=20)
    engine.handle_message(topic("ack"), json.dumps(ack(c1, "completed")), now=completed_at)
    row = pg.conn.execute("SELECT * FROM commands WHERE id = %s", (c1,)).fetchone()
    assert row["status"] == "completed"
    assert row["acked_at"] == ack_at
    assert row["completed_at"] == completed_at
    assert row["reason_code"] is None

    # Terminal command never regresses on late ack.
    late = engine.handle_message(
        topic("ack"), json.dumps(ack(c1, "rejected", reason_code="TOO_LATE")), now=completed_at
    )
    assert late.outcome == "ignored"
    assert late.detail["reason"] == "noop"
    row = pg.conn.execute("SELECT * FROM commands WHERE id = %s", (c1,)).fetchone()
    assert row["status"] == "completed"
    assert row["completed_at"] == completed_at
    assert row["reason_code"] is None

    # rejected ack from sent records reason and both timestamps.
    rejected_at = ISSUED_AT + timedelta(seconds=5)
    engine.handle_message(
        topic("ack"),
        json.dumps(ack(c2, "rejected", reason_code="LOW_RAIN_WATER")),
        now=rejected_at,
    )
    row = pg.conn.execute("SELECT * FROM commands WHERE id = %s", (c2,)).fetchone()
    assert row["status"] == "rejected"
    assert row["reason_code"] == "LOW_RAIN_WATER"
    assert row["acked_at"] == rejected_at
    assert row["completed_at"] == rejected_at

    # Device mismatch (command belongs to a different device) is ignored.
    other_device = "fl-esp32-002"
    _add_device(pg.conn, other_device, SITE_ID)
    mismatch = engine.handle_message(
        topic("ack", device_id=other_device),
        json.dumps(ack(c3, "accepted", device_id=other_device)),
        now=ack_at,
    )
    assert mismatch.outcome == "ignored"
    assert mismatch.detail["reason"] == "device_mismatch"
    assert pg.conn.execute("SELECT status FROM commands WHERE id = %s", (c3,)).fetchone()[
        "status"
    ] == "sent"
    unknown = engine.handle_message(
        topic("ack"), json.dumps(ack(make_uuid(9999), "accepted")), now=ack_at
    )
    assert unknown.outcome == "ignored"
    assert unknown.detail["reason"] == "not_found"

    # command.rejected event rejects a non-terminal command without touching acked_at.
    c4 = make_uuid(1004)
    _insert_command(pg.conn, c4, status="sent", sent_at=ISSUED_AT)
    event_at = ISSUED_AT + timedelta(seconds=6)
    engine.handle_message(
        topic("events"),
        json.dumps(
            event(
                "command.rejected",
                cmd_id=c4,
                reason_code="E_STOP_ENGAGED",
                target="irrigation.zone.1",
            )
        ),
        now=event_at,
    )
    row = pg.conn.execute("SELECT * FROM commands WHERE id = %s", (c4,)).fetchone()
    assert row["status"] == "rejected"
    assert row["reason_code"] == "E_STOP_ENGAGED"
    assert row["completed_at"] == event_at
    assert row["acked_at"] is None


def test_expiry_and_completion_timeout_against_postgres(pg):
    engine = pg.engine
    t0 = FIXED_NOW
    expired_pending = make_uuid(2001)
    expired_sent = make_uuid(2002)
    accepted_run = make_uuid(2003)
    accepted_mode = make_uuid(2004)
    _insert_command(
        pg.conn, expired_pending, status="pending", expires_at=t0 - timedelta(seconds=1)
    )
    _insert_command(
        pg.conn,
        expired_sent,
        status="sent",
        sent_at=t0 - timedelta(seconds=30),
        expires_at=t0,
    )
    _insert_command(
        pg.conn,
        accepted_run,
        status="accepted",
        params={"duration_s": 45},
        acked_at=t0,
        expires_at=t0 - timedelta(seconds=100),
    )
    _insert_command(
        pg.conn,
        accepted_mode,
        status="accepted",
        command_type="set_mode",
        target=None,
        params={"mode": "AUTO"},
        acked_at=t0,
        expires_at=t0 - timedelta(seconds=100),
    )
    fresh_pending = make_uuid(2005)
    _insert_command(
        pg.conn, fresh_pending, status="pending", expires_at=t0 + timedelta(seconds=5)
    )

    report = engine.expiry_tick(now=t0)
    assert {item.id for item in report.expired} == {expired_pending, expired_sent}
    # set_mode accepted at t0 times out after 30 s, i.e. strictly after t0 + 30 s.
    assert report.timed_out == []

    for cmd_id in (expired_pending, expired_sent):
        row = pg.conn.execute("SELECT * FROM commands WHERE id = %s", (cmd_id,)).fetchone()
        assert row["status"] == "expired"
        assert row["completed_at"] == t0
        assert row["reason_code"] == "COMMAND_EXPIRED"

    # Pending command is still dispatchable and expired ones are not.
    dispatch = engine.dispatch_tick(now=t0)
    assert dispatch.dispatched == [fresh_pending]
    assert len(pg.transport.for_device(DEVICE_ID, "cmd")) == 1

    # At exactly t0 + 30 s the non-actuator command has not yet timed out.
    assert engine.expiry_tick(now=t0 + timedelta(seconds=30)).timed_out == []
    # Just after t0 + 30 s the set_mode command fails.
    assert [item.id for item in engine.expiry_tick(now=t0 + timedelta(seconds=30, microseconds=1)).timed_out] == [
        accepted_mode
    ]
    row = pg.conn.execute("SELECT * FROM commands WHERE id = %s", (accepted_mode,)).fetchone()
    assert row["status"] == "failed"
    assert row["reason_code"] == "COMPLETION_TIMEOUT"
    assert row["completed_at"] == t0 + timedelta(seconds=30, microseconds=1)

    # run_actuator with duration_s=45 has 75 s grace.
    assert engine.expiry_tick(now=t0 + timedelta(seconds=75)).timed_out == []
    timeout_at = t0 + timedelta(seconds=75, microseconds=1)
    assert [item.id for item in engine.expiry_tick(now=timeout_at).timed_out] == [accepted_run]
    row = pg.conn.execute("SELECT * FROM commands WHERE id = %s", (accepted_run,)).fetchone()
    assert row["status"] == "failed"
    assert row["reason_code"] == "COMPLETION_TIMEOUT"
    assert row["completed_at"] == timeout_at


# ---------------------------------------------------------------------------
# Offline sweeper + events
# ---------------------------------------------------------------------------


def test_offline_sweeper_marks_stale_online_devices_and_publishes_config(pg):
    engine = pg.engine
    stale_seen = FIXED_NOW - timedelta(seconds=100)
    fresh_device = OTHER_DEVICE_ID
    live_site = OTHER_SITE_ID
    pg.conn.execute(
        "INSERT INTO sites (id, org_id, name, livestock_mode) VALUES (%s, %s, 'Live Site', 'live')",
        (live_site, ORG_ID),
    )
    pg.conn.execute(
        "UPDATE devices SET online = true, last_seen_at = %s WHERE id = %s",
        (stale_seen, DEVICE_ID),
    )
    _add_device(pg.conn, fresh_device, SITE_ID, online=True, last_seen_at=FIXED_NOW)
    _add_device(
        pg.conn,
        "fl-esp32-live",
        live_site,
        online=True,
        last_seen_at=stale_seen,
        desired=(2, config_body(), NEW_CONFIG_HASH),
    )
    # DEVICE_ID has out-of-sync desired v2 but is stale -> goes offline, no config.
    pg.conn.execute(
        """
        UPDATE device_configs SET config_version = 2, config_hash = %s WHERE device_id = %s
        """,
        (NEW_CONFIG_HASH, DEVICE_ID),
    )
    # Fresh device is out of sync and online -> config published, stays online.
    pg.conn.execute(
        """
        INSERT INTO device_configs (device_id, site_id, config_version, config, config_hash, updated_by)
        VALUES (%s, %s, 2, %s::jsonb, %s, %s)
        """,
        (fresh_device, SITE_ID, json_text(config_body()), NEW_CONFIG_HASH, USER_ID),
    )

    report = engine.offline_tick(now=FIXED_NOW)

    offline_ids = {item.device_id for item in report.offline}
    assert offline_ids == {DEVICE_ID, "fl-esp32-live"}
    assert report.config_published == [fresh_device]

    device = pg.conn.execute("SELECT * FROM devices WHERE id = %s", (DEVICE_ID,)).fetchone()
    assert device["online"] is False
    assert device["last_seen_at"] == stale_seen
    alert = _alerts(pg.conn, f"device:{DEVICE_ID}:DEVICE_OFFLINE")
    assert len(alert) == 1
    assert alert[0]["source"] == "worker"
    assert alert[0]["severity"] == "warning"
    assert alert[0]["context"] == {"last_seen_at": "2026-12-17T08:28:32Z"}
    assert alert[0]["opened_at"] == FIXED_NOW

    live_alert = _alerts(pg.conn, "device:fl-esp32-live:DEVICE_OFFLINE")[0]
    assert live_alert["severity"] == "critical"
    live_row = pg.conn.execute("SELECT online FROM devices WHERE id = 'fl-esp32-live'").fetchone()
    assert live_row["online"] is False

    # Live device went offline this tick, so its out-of-sync config was not published.
    assert pg.transport.for_device("fl-esp32-live", "config") == []
    # Fresh device stayed online and got its retained config.
    fresh_row = pg.conn.execute("SELECT online FROM devices WHERE id = %s", (fresh_device,)).fetchone()
    assert fresh_row["online"] is True
    published = pg.transport.for_device(fresh_device, "config")
    assert len(published) == 1
    assert published[0].retain is True
    assert published[0].qos == 1
    assert published[0].json["config_version"] == 2
    assert published[0].json["config_hash"] == NEW_CONFIG_HASH

    # Repeated sweeps do not duplicate the open DEVICE_OFFLINE alert.
    again = engine.offline_tick(now=FIXED_NOW + timedelta(seconds=15))
    assert again.offline == []
    assert len(_alerts(pg.conn, f"device:{DEVICE_ID}:DEVICE_OFFLINE")) == 1
    # Fresh device keeps getting config until it acks (still out of sync).
    assert again.config_published == [fresh_device]
    assert len(pg.transport.for_device(fresh_device, "config")) == 2


def test_events_alarms_actuators_boot_and_idempotence_against_postgres(pg):
    engine = pg.engine

    # alarm.raised uses catalog severity (critical) despite device's "info".
    raised_at = FIXED_NOW
    result = engine.handle_message(
        topic("events"),
        json.dumps(
            event(
                "alarm.raised",
                event_id="evt-alarm-1",
                code="LOW_RAIN_WATER",
                severity="info",
                data={"rain_tank_low": True, "pct": 8.5},
            )
        ),
        now=raised_at,
    )
    assert result.outcome == "processed"
    key = f"device:{DEVICE_ID}:LOW_RAIN_WATER"
    alerts = _alerts(pg.conn, key)
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "critical"
    assert alerts[0]["source"] == "device"
    assert alerts[0]["context"] == {"rain_tank_low": True, "pct": 8.5}

    # Duplicate alarm.raised updates the same alert (dedupe index, no duplicates).
    again_at = FIXED_NOW + timedelta(seconds=5)
    engine.handle_message(
        topic("events"),
        json.dumps(
            event(
                "alarm.raised",
                event_id="evt-alarm-2",
                code="LOW_RAIN_WATER",
                severity="warning",
                data={"rain_tank_low": True, "pct": 7.0},
            )
        ),
        now=again_at,
    )
    alerts = _alerts(pg.conn, key)
    assert len(alerts) == 1
    assert alerts[0]["opened_at"] == raised_at
    assert alerts[0]["last_seen_at"] == again_at
    assert alerts[0]["severity"] == "critical"
    assert alerts[0]["context"] == {"rain_tank_low": True, "pct": 7.0}

    # alarm.cleared resolves and merges context.
    cleared_at = FIXED_NOW + timedelta(seconds=10)
    result = engine.handle_message(
        topic("events"),
        json.dumps(
            event(
                "alarm.cleared",
                event_id="evt-alarm-3",
                code="LOW_RAIN_WATER",
                severity="critical",
                data={"rain_tank_low": False},
            )
        ),
        now=cleared_at,
    )
    assert result.detail["resolved"] is True
    alert = _alerts(pg.conn, key)[0]
    assert alert["status"] == "resolved"
    assert alert["resolution_note"] == "condition_cleared"
    assert alert["resolved_at"] == cleared_at
    assert alert["context"] == {"rain_tank_low": False, "pct": 7.0}

    # Actuator events insert once per event_id.
    cmd_id = make_uuid(3001)
    started = event(
        "actuator.started",
        event_id="evt-act-1",
        target="irrigation.zone.2",
        cmd_id=cmd_id,
        data={"source": "manual", "runtime_s": 0},
    )
    stopped = event(
        "actuator.stopped",
        event_id="evt-act-2",
        target="irrigation.zone.2",
        cmd_id=cmd_id,
        reason_code="MANUAL_STOP",
        data={"source": "manual", "runtime_s": 12},
    )
    engine.handle_message(topic("events"), json.dumps(started), now=FIXED_NOW + timedelta(seconds=11))
    dup = engine.handle_message(
        topic("events"), json.dumps(started), now=FIXED_NOW + timedelta(seconds=12)
    )
    assert dup.outcome == "duplicate"
    engine.handle_message(topic("events"), json.dumps(stopped), now=FIXED_NOW + timedelta(seconds=13))
    rows = pg.conn.execute("SELECT * FROM actuator_events ORDER BY id").fetchall()
    assert len(rows) == 2
    assert rows[0]["event_id"] == "evt-act-1"
    assert rows[0]["actuator"] == "irrigation.zone.2"
    assert rows[0]["action"] == "started"
    assert str(rows[0]["cmd_id"]) == cmd_id
    assert rows[0]["source"] == "manual"
    assert rows[0]["runtime_s"] == 0
    assert rows[0]["data"] == {"source": "manual", "runtime_s": 0}
    assert rows[1]["action"] == "stopped"
    assert rows[1]["reason_code"] == "MANUAL_STOP"
    assert rows[1]["runtime_s"] == 12

    # Log-only event touches no tables.
    log_only = event("mode.changed", event_id="evt-mode-1", data={"to": "MAINTENANCE"})
    result = engine.handle_message(
        topic("events"), json.dumps(log_only), now=FIXED_NOW + timedelta(seconds=14)
    )
    assert result.outcome == "logged"
    assert len(pg.conn.execute("SELECT * FROM actuator_events").fetchall()) == 2

    # Boot event marks online, updates last_seen_at, resolves DEVICE_OFFLINE.
    offline_at = FIXED_NOW + timedelta(seconds=15)
    pg.conn.execute(
        "UPDATE devices SET online = false WHERE id = %s", (DEVICE_ID,)
    )
    pg.conn.execute(
        """
        INSERT INTO alerts (site_id, device_id, code, severity, status, source, dedupe_key, context)
        VALUES (%s, %s, 'DEVICE_OFFLINE', 'warning', 'open', 'worker', %s, '{}'::jsonb)
        """,
        (SITE_ID, DEVICE_ID, f"device:{DEVICE_ID}:DEVICE_OFFLINE"),
    )
    boot_at = FIXED_NOW + timedelta(seconds=16)
    result = engine.handle_message(
        topic("events"),
        json.dumps(event("boot", event_id="evt-boot-1", data={"reset_cause": "power_on"})),
        now=boot_at,
    )
    assert result.outcome == "processed"
    device = pg.conn.execute("SELECT * FROM devices WHERE id = %s", (DEVICE_ID,)).fetchone()
    assert device["online"] is True
    assert device["last_seen_at"] == boot_at
    assert device["source"] == "device"  # boot event source identifies the device
    offline_alert = _alerts(pg.conn, f"device:{DEVICE_ID}:DEVICE_OFFLINE")[0]
    assert offline_alert["status"] == "resolved"
    assert offline_alert["resolution_note"] == "device_online"
    assert offline_alert["resolved_at"] == boot_at
