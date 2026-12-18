"""Seed script tests (docs/05 §8.3; docs/06 WP-01 acceptance).

Covers the local DSN mode end-to-end via the CLI on a fresh database:
smoke data + get_trial_summary docs/05 example, idempotency (counts, ids,
live worker rows and device state preserved), deterministic row building,
CLI credential guards, and a cloud-mode test that skips cleanly without real
Supabase credentials.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest

from conftest import REPO_ROOT, act_as, rows_as_dicts

import local_db  # noqa: E402  (scripts/ added to sys.path by conftest)
import seed_h0  # noqa: E402

SEED_SCRIPT = REPO_ROOT / "scripts" / "seed_h0.py"
DEMO_EMAIL = "demo@farmloop.test"
DEMO_PASSWORD = "local-test-password-123"
TRIAL_NAME = "Water trial \u2014 fixed vs sensor"
SENSOR_HISTORY = [80, 90, 60, 100, 75, 85, 70]
EMPTY_ENV_MARK = "__empty_env__"

CLOUD_ENV_KEYS = (
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "DEMO_EMAIL",
    "DEMO_PASSWORD",
    "SITE_ID",
    "DEVICE_ID",
)


# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def empty_env_file(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("seed-env") / "empty.env"
    path.write_text("", encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def seeded_db(admin_dsn):
    """Fresh database with bootstrap + migrations for the seed CLI tests."""
    dbname = f"farmloop_seed_{uuid.uuid4().hex[:10]}"
    local_db.create_database(dbname, admin_dsn)
    dsn = local_db.dsn_for_db(dbname, admin_dsn)
    try:
        local_db.bootstrap_local(dsn)
        local_db.apply_migrations(dsn)
    except Exception:
        local_db.drop_database(dbname, admin_dsn)
        raise
    try:
        yield dsn
    finally:
        local_db.drop_database(dbname, admin_dsn)


def build_env(overrides: dict[str, str] | None = None,
              remove: tuple[str, ...] = ()) -> dict[str, str]:
    env = os.environ.copy()
    for key in CLOUD_ENV_KEYS:
        env.pop(key, None)
    env["PYTHONIOENCODING"] = "utf-8"
    env["DEMO_EMAIL"] = DEMO_EMAIL
    env["DEMO_PASSWORD"] = DEMO_PASSWORD
    for key in remove:
        env.pop(key, None)
    if overrides:
        env.update(overrides)
    return env


def run_seed(args: list[str], *, env: dict[str, str] | None = None,
             timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SEED_SCRIPT), *args],
        cwd=str(REPO_ROOT),
        env=env if env is not None else build_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def run_local_seed(dsn: str, empty_env_file: Path, *,
                   overrides: dict[str, str] | None = None,
                   extra_args: list[str] | None = None) -> subprocess.CompletedProcess:
    args = ["--local-dsn", dsn, "--env-file", str(empty_env_file)]
    if extra_args:
        args.extend(extra_args)
    return run_seed(args, env=build_env(overrides))


def local_today(conn) -> date:
    return conn.execute(
        "select (now() at time zone 'Asia/Kolkata')::date"
    ).fetchone()[0]


# ---------------------------------------------------------------------------
# Pure (no DB) determinism tests
# ---------------------------------------------------------------------------


def test_config_v1_matches_contract_hash():
    config = seed_h0.build_config()
    assert config["schema"] == 1
    assert config["config_version"] == 1
    assert config["config_hash"] == "8a8224ba"
    # Independent recomputation of the canonical hash (excludes config_hash).
    body = {k: v for k, v in config.items() if k != "config_hash"}
    canonical = json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    assert hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:8] == "8a8224ba"
    assert seed_h0.compute_config_hash(config) == "8a8224ba"

    assert config["site"] == {"timezone": "Asia/Kolkata", "livestock_mode": "model"}
    assert config["irrigation"]["manual_max_s"] == 60
    assert len(config["irrigation"]["zones"]) == 4
    assert config["irrigation"]["zones"][0] == {
        "zone": 1, "enabled": True, "on_below_pct": 35, "off_above_pct": 55,
        "max_run_s": 8, "cooldown_s": 300, "max_runtime_per_day_s": 360,
        "calibration": {"dry_raw": 3000, "wet_raw": 1400},
    }
    assert config["mist"] == {
        "enabled": True, "on_below_rh": 55, "off_above_rh": 65,
        "max_run_s": 30, "cooldown_s": 60, "max_runtime_per_day_s": 1200,
        "manual_max_s": 30,
    }
    assert config["aquaponics"] == {
        "return_pump_mode": "on", "aerator_pause_max_s": 600,
        "return_pump_pause_max_s": 600,
    }
    assert config["tank_temp"] == {"min_c": 22, "max_c": 30, "offset_c": 0.0}
    assert config["sampling"] == {
        "sensor_ms": 2000, "temp_ms": 5000, "state_publish_s": 5,
        "state_retain_s": 30,
    }
    assert config["safety"] == {
        "command_ttl_s": 30, "float_debounce_ms": 3000,
        "estop_debounce_ms": 200,
    }
    assert config["driver"] == {"active_high": True}


def test_resolve_ids_deterministic_and_validated():
    a = seed_h0.resolve_ids()
    b = seed_h0.resolve_ids()
    assert a == b
    assert a.site_id == seed_h0.DEFAULT_SITE_ID
    assert a.org_id == seed_h0.DEFAULT_ORG_ID
    assert a.device_id == "fl-esp32-001"
    # Stable across process restarts by construction (UUIDv5 namespace).
    assert str(uuid.uuid5(seed_h0.SEED_NAMESPACE, "site:farm-loop-model-farm")) == a.site_id
    assert str(uuid.uuid5(seed_h0.SEED_NAMESPACE, "org:farm-loop-demo")) == a.org_id
    assert len(set(a.water_test_ids)) == 3
    assert len({a.water_alert_id, a.trial_id, a.flow_zone1_id,
                a.flow_zone2_id, *a.water_test_ids}) == 7

    custom_site = str(uuid.uuid4())
    c = seed_h0.resolve_ids(custom_site, "custom-dev-1")
    assert c.site_id == custom_site
    assert c.device_id == "custom-dev-1"
    assert c.trial_id == a.trial_id

    with pytest.raises(ValueError):
        seed_h0.resolve_ids("not-a-uuid")
    for bad in ("Bad_ID", "ab", "x" * 33, "has space"):
        with pytest.raises(ValueError):
            seed_h0.resolve_ids(None, bad)


def test_build_rows_is_deterministic_and_matches_brief():
    ids = seed_h0.resolve_ids()
    now = datetime(2026, 12, 17, 6, 30, 0, tzinfo=timezone.utc)
    user_id = str(uuid.uuid4())
    rows = seed_h0.build_rows(ids, user_id, now)
    again = seed_h0.build_rows(ids, user_id, now)
    assert rows == again
    assert rows["config_hash"] == "8a8224ba"
    assert rows["today"] == date(2026, 12, 17)

    # Trial window today-7 .. today+7 (Asia/Kolkata local dates).
    assert rows["trial"]["start_date"] == date(2026, 12, 10)
    assert rows["trial"]["end_date"] == date(2026, 12, 24)
    assert rows["trial"]["name"] == TRIAL_NAME
    assert rows["trial"]["crop"] == "Spinach (model bed)"
    assert rows["trial"]["status"] == "running"
    assert rows["trial"]["is_demo"] is True
    assert [a["arm"] for a in rows["trial_arms"]] == ["fixed", "sensor"]
    fixed_arm, sensor_arm = rows["trial_arms"]
    assert fixed_arm["zone"] == 1 and sensor_arm["zone"] == 2
    assert fixed_arm["schedule"]["duration_s"] == 15
    assert fixed_arm["schedule"]["slots"] == [
        "06:00", "08:00", "10:00", "12:00", "14:00", "16:00", "18:00",
    ]
    assert fixed_arm["thresholds"] is None
    assert sensor_arm["schedule"] is None
    assert sensor_arm["thresholds"] == {"on_below_pct": 35, "off_above_pct": 55}
    assert fixed_arm["flow_lpm"] == Decimal("0.8")
    assert sensor_arm["flow_lpm"] == Decimal("0.8")

    # History: 7 days before today, fixed 105 s/day, sensor 80/90/60/100/75/85/70.
    daily = rows["actuator_daily"]
    assert len(daily) == 14
    days = sorted({r["day"] for r in daily})
    assert days == [date(2026, 12, 10) + timedelta(days=i) for i in range(7)]
    assert rows["today"] not in days
    fixed_rows = [r for r in daily if r["actuator"] == "irrigation.zone.1"]
    sensor_rows = [r for r in daily if r["actuator"] == "irrigation.zone.2"]
    assert [r["day"] for r in fixed_rows] == days
    assert [r["day"] for r in sensor_rows] == days
    assert all(r["runtime_s"] == 105 for r in fixed_rows)
    assert sum(r["runtime_s"] for r in fixed_rows) == 735
    assert [r["runtime_s"] for r in sensor_rows] == SENSOR_HISTORY
    assert sum(SENSOR_HISTORY) == 560
    assert all(55 <= r["runtime_s"] <= 100 for r in sensor_rows)
    assert all(r["source"] == "seed" for r in daily)
    assert all(r["device_id"] == "fl-esp32-001" for r in daily)
    assert all(r["site_id"] == ids.site_id for r in daily)

    # Water tests: 3 deterministic rows, newest pH 8.9 alert.
    tests = rows["water_tests"]
    assert len(tests) == 3
    assert [t["id"] for t in tests] == list(ids.water_test_ids)
    assert [t["ph"] for t in tests] == [
        Decimal("7.20"), Decimal("7.40"), Decimal("8.90"),
    ]
    assert [t["ammonia_ppm"] for t in tests] == [
        Decimal("0.100"), Decimal("0.150"), Decimal("0.100"),
    ]
    assert [t["nitrite_ppm"] for t in tests] == [
        Decimal("0.050"), Decimal("0.080"), Decimal("0.050"),
    ]
    assert [t["temp_c"] for t in tests] == [
        Decimal("24.5"), Decimal("24.8"), Decimal("25.1"),
    ]
    assert tests[-1]["tested_at"] - tests[1]["tested_at"] == timedelta(hours=22)
    assert tests[1]["tested_at"] - tests[0]["tested_at"] == timedelta(days=2)
    assert all(t["is_demo"] is True for t in tests)
    assert all(t["created_by"] == user_id for t in tests)

    assert len(rows["alerts"]) == 1
    alert = rows["alerts"][0]
    latest_id = ids.water_test_ids[2]
    assert alert["id"] == ids.water_alert_id
    assert alert["code"] == "WATER_PH_OUT_OF_RANGE"
    assert alert["severity"] == "warning"
    assert alert["status"] == "open"
    assert alert["source"] == "rpc"
    assert alert["device_id"] is None
    assert alert["dedupe_key"] == f"water:{latest_id}:WATER_PH_OUT_OF_RANGE"
    assert alert["opened_at"] == tests[-1]["tested_at"]
    assert alert["last_seen_at"] == tests[-1]["tested_at"]
    assert alert["context"] == {
        "test_id": latest_id, "value": 8.9, "min": 6.5, "max": 8.5,
    }

    # Flow calibrations: zone 1 and 2, 0.8 L/min, demo.
    flows = rows["flow_calibrations"]
    assert len(flows) == 2
    assert {f["zone"] for f in flows} == {1, 2}
    assert all(f["l_per_min"] == Decimal("0.8") for f in flows)
    assert all(f["is_demo"] is True for f in flows)
    assert all(f["measured_at"] == now - timedelta(days=7) for f in flows)
    assert all(f["measured_by"] == user_id for f in flows)


def test_build_rows_local_date_boundary():
    ids = seed_h0.resolve_ids()
    user_id = str(uuid.uuid4())
    # 2026-12-17 18:20 UTC is already 2026-12-17 23:50 IST.
    late = seed_h0.build_rows(
        ids, user_id, datetime(2026, 12, 17, 18, 20, tzinfo=timezone.utc)
    )
    assert late["today"] == date(2026, 12, 17)
    # 2026-12-17 18:31 UTC is 2026-12-18 00:01 IST -> local date rolls over.
    after = seed_h0.build_rows(
        ids, user_id, datetime(2026, 12, 17, 18, 31, tzinfo=timezone.utc)
    )
    assert after["today"] == date(2026, 12, 18)
    assert after["trial"]["start_date"] == date(2026, 12, 11)


# ---------------------------------------------------------------------------
# Local DB smoke
# ---------------------------------------------------------------------------


def test_seed_local_smoke_and_trial_summary(seeded_db, empty_env_file):
    proc = run_local_seed(seeded_db, empty_env_file)
    assert proc.returncode == 0, proc.stderr
    assert "seed_h0 (local) complete" in proc.stdout
    assert "config    : v1 hash 8a8224ba" in proc.stdout

    ids = seed_h0.resolve_ids()
    with psycopg.connect(seeded_db, autocommit=True) as conn:
        # Demo auth user exists, can log in with the seeded password.
        user_row = conn.execute(
            "select id, email, email_confirmed_at, "
            "       encrypted_password = crypt(%s, encrypted_password) "
            "from auth.users where email = %s",
            (DEMO_PASSWORD, DEMO_EMAIL),
        ).fetchone()
        assert user_row is not None
        user_id, email, confirmed_at, password_ok = user_row
        user_id = str(user_id)
        assert email == DEMO_EMAIL
        assert confirmed_at is not None
        assert password_ok is True
        assert user_id == seed_h0._uuid(f"auth-user:{DEMO_EMAIL.lower()}")

        # Organisation, site, profile, memberships.
        org = rows_as_dicts(conn, "select * from public.orgs where id = %s",
                            (ids.org_id,))
        assert len(org) == 1
        assert org[0]["name"] == "Farm Loop Demo"
        site = rows_as_dicts(conn, "select * from public.sites where id = %s",
                             (ids.site_id,))
        assert len(site) == 1
        assert str(site[0]["org_id"]) == seed_h0.DEFAULT_ORG_ID
        assert site[0]["name"] == "Farm Loop Model Farm"
        assert site[0]["timezone"] == "Asia/Kolkata"
        assert site[0]["locale_default"] == "en"
        assert site[0]["livestock_mode"] == "model"
        assert site[0]["is_demo"] is True
        profile = conn.execute(
            "select full_name, locale from public.profiles where id = %s",
            (user_id,),
        ).fetchone()
        assert profile is not None and profile[1] == "en"
        assert conn.execute(
            "select role from public.org_members where org_id = %s and user_id = %s",
            (ids.org_id, user_id),
        ).fetchone() == ("org_owner",)
        assert conn.execute(
            "select role from public.site_members where site_id = %s and user_id = %s",
            (ids.site_id, user_id),
        ).fetchone() == ("owner",)

        # Device + config.
        device = rows_as_dicts(
            conn,
            "select id, site_id, name, hardware_rev, source from public.devices "
            "where id = 'fl-esp32-001'",
        )
        assert len(device) == 1
        assert str(device[0]["site_id"]) == ids.site_id
        assert device[0]["name"] == "Model Farm Controller"
        assert device[0]["hardware_rev"] == "B"
        assert device[0]["source"] == "simulator"
        config_row = rows_as_dicts(
            conn, "select * from public.device_configs where device_id = 'fl-esp32-001'"
        )
        assert len(config_row) == 1
        cfg = config_row[0]
        assert str(cfg["site_id"]) == ids.site_id
        assert cfg["config_version"] == 1
        assert cfg["config_hash"] == "8a8224ba"
        assert cfg["config"] == json.loads(json.dumps(seed_h0.build_config()))
        assert cfg["config"]["config_hash"] == "8a8224ba"
        assert str(cfg["updated_by"]) == user_id

        # Flow calibrations.
        flows = rows_as_dicts(
            conn, "select * from public.flow_calibrations where site_id = %s "
                  "order by zone", (ids.site_id,)
        )
        assert len(flows) == 2
        assert [f["zone"] for f in flows] == [1, 2]
        assert all(str(f["l_per_min"]) == "0.800" for f in flows)
        assert all(f["is_demo"] is True for f in flows)
        assert all(str(f["measured_by"]) == user_id for f in flows)

        today = local_today(conn)
        # Trial + arms.
        trials = rows_as_dicts(conn, "select * from public.trials where site_id = %s",
                               (ids.site_id,))
        assert len(trials) == 1
        trial = trials[0]
        assert str(trial["id"]) == ids.trial_id
        assert trial["name"] == TRIAL_NAME
        assert trial["crop"] == "Spinach (model bed)"
        assert trial["start_date"] == today - timedelta(days=7)
        assert trial["end_date"] == today + timedelta(days=7)
        assert trial["status"] == "running"
        assert trial["is_demo"] is True
        arms = rows_as_dicts(
            conn, "select * from public.trial_arms where trial_id = %s order by arm",
            (ids.trial_id,),
        )
        assert {a["arm"]: a["zone"] for a in arms} == {"fixed": 1, "sensor": 2}
        assert all(str(a["flow_lpm"]) == "0.800" for a in arms)
        arm_by_name = {a["arm"]: a for a in arms}
        assert arm_by_name["fixed"]["schedule"]["duration_s"] == 15
        assert arm_by_name["fixed"]["thresholds"] is None
        assert arm_by_name["sensor"]["schedule"] is None
        assert arm_by_name["sensor"]["thresholds"] == {
            "on_below_pct": 35, "off_above_pct": 55,
        }

        # actuator_daily: 14 seeded rows across the 7 days before today.
        daily = rows_as_dicts(
            conn, "select * from public.actuator_daily where site_id = %s "
                  "order by day, actuator", (ids.site_id,)
        )
        assert len(daily) == 14
        assert all(d["source"] == "seed" for d in daily)
        assert all(d["device_id"] == "fl-esp32-001" for d in daily)
        assert max(d["day"] for d in daily) == today - timedelta(days=1)
        assert min(d["day"] for d in daily) == today - timedelta(days=7)
        assert today not in {d["day"] for d in daily}
        fixed_daily = [d for d in daily if d["actuator"] == "irrigation.zone.1"]
        sensor_daily = [d for d in daily if d["actuator"] == "irrigation.zone.2"]
        assert len(fixed_daily) == 7 and all(d["runtime_s"] == 105 for d in fixed_daily)
        assert [d["runtime_s"] for d in sensor_daily] == SENSOR_HISTORY
        assert sum(d["runtime_s"] for d in fixed_daily) == 735
        assert sum(d["runtime_s"] for d in sensor_daily) == 560

        # Water tests: 3 rows, newest is the pH 8.9 demo test.
        tests = rows_as_dicts(
            conn, "select * from public.water_tests where site_id = %s "
                  "order by tested_at", (ids.site_id,)
        )
        assert len(tests) == 3
        assert [str(t["id"]) for t in tests] == list(ids.water_test_ids)
        assert [str(t["ph"]) for t in tests] == ["7.20", "7.40", "8.90"]
        assert [str(t["ammonia_ppm"]) for t in tests] == ["0.100", "0.150", "0.100"]
        assert [str(t["nitrite_ppm"]) for t in tests] == ["0.050", "0.080", "0.050"]
        assert [str(t["temp_c"]) for t in tests] == ["24.5", "24.8", "25.1"]
        assert [t["notes"] for t in tests] == [
            "Seeded demo test - baseline",
            "Seeded demo test - within range",
            "Seeded demo test - pH high warning",
        ]
        assert all(t["is_demo"] is True for t in tests)
        assert all(str(t["created_by"]) == user_id for t in tests)
        latest = tests[-1]
        assert latest["tested_at"] <= datetime.now(timezone.utc)
        assert latest["tested_at"] >= datetime.now(timezone.utc) - timedelta(hours=4)
        assert tests[0]["tested_at"] < tests[1]["tested_at"] < tests[2]["tested_at"]

        # Matching open water alert for the newest test.
        alerts = rows_as_dicts(
            conn, "select * from public.alerts where site_id = %s", (ids.site_id,)
        )
        assert len(alerts) == 1
        alert = alerts[0]
        assert str(alert["id"]) == ids.water_alert_id
        assert alert["device_id"] is None
        assert alert["code"] == "WATER_PH_OUT_OF_RANGE"
        assert alert["severity"] == "warning"
        assert alert["status"] == "open"
        assert alert["source"] == "rpc"
        assert alert["dedupe_key"] == (
            f"water:{ids.water_test_ids[2]}:WATER_PH_OUT_OF_RANGE"
        )
        assert alert["opened_at"] == latest["tested_at"]
        assert alert["last_seen_at"] == latest["tested_at"]
        assert alert["acknowledged_at"] is None
        assert alert["acknowledged_by"] is None
        assert alert["resolved_at"] is None
        assert alert["resolution_note"] is None
        assert alert["context"] == {
            "test_id": ids.water_test_ids[2],
            "value": 8.9, "min": 6.5, "max": 8.5,
        }

        # Docs/05 §8.5 example via get_trial_summary as the demo user.
        with act_as(conn, user_id):
            summary = rows_as_dicts(
                conn, "select public.get_trial_summary(%s)", (ids.trial_id,)
            )[0]["get_trial_summary"]
        assert summary["trial"] == {
            "id": ids.trial_id,
            "name": TRIAL_NAME,
            "crop": "Spinach (model bed)",
            "start_date": (today - timedelta(days=7)).isoformat(),
            "end_date": (today + timedelta(days=7)).isoformat(),
            "status": "running",
            "is_demo": True,
        }
        assert summary["site_id"] == ids.site_id
        assert summary["device_id"] == "fl-esp32-001"
        fixed, sensor = summary["arms"]
        assert (fixed["arm"], fixed["zone"]) == ("fixed", 1)
        assert fixed["runtime_s"] == 735
        assert fixed["estimated_litres"] == 9.8
        assert fixed["history_seed_s"] == 735
        assert fixed["live_today_s"] == 0
        assert fixed["flow_lpm"] == 0.8
        assert fixed["schedule"]["duration_s"] == 15
        assert fixed["thresholds"] is None
        assert (sensor["arm"], sensor["zone"]) == ("sensor", 2)
        assert sensor["runtime_s"] == 560
        assert sensor["estimated_litres"] == 7.5
        assert sensor["history_seed_s"] == 560
        assert sensor["live_today_s"] == 0
        assert sensor["flow_lpm"] == 0.8
        assert sensor["schedule"] is None
        assert sensor["thresholds"] == {"on_below_pct": 35, "off_above_pct": 55}
        assert summary["delta_litres"] == -2.3
        assert summary["formula"] == "estimated_litres = runtime_s * flow_lpm / 60"
        assert summary["notes"] == [
            "Estimated from runtime and calibrated flow.",
            "Demo trial uses seeded history; today's runtime is live from the "
            "simulator. No yield claim.",
        ]
        days = summary["days"]
        assert len(days) == 8
        assert days[0] == {
            "day": (today - timedelta(days=7)).isoformat(),
            "fixed_runtime_s": 105,
            "sensor_runtime_s": 80,
            "fixed_litres": 1.4,
            "sensor_litres": 1.1,
            "fixed_source": "seed",
            "sensor_source": "seed",
        }
        assert [d["sensor_runtime_s"] for d in days[:7]] == SENSOR_HISTORY
        assert days[7] == {
            "day": today.isoformat(),
            "fixed_runtime_s": 0,
            "sensor_runtime_s": 0,
            "fixed_litres": 0.0,
            "sensor_litres": 0.0,
            "fixed_source": "simulator",
            "sensor_source": "simulator",
        }


def test_seed_local_is_idempotent_and_preserves_live_state(seeded_db, empty_env_file):
    # Normalise to a seeded state regardless of test execution order.
    proc = run_local_seed(seeded_db, empty_env_file)
    assert proc.returncode == 0, proc.stderr

    ids = seed_h0.resolve_ids()
    with psycopg.connect(seeded_db, autocommit=True) as conn:
        user_id = str(conn.execute(
            "select id from auth.users where email = %s", (DEMO_EMAIL,)
        ).fetchone()[0])
        today = local_today(conn)

        # Simulate live worker/simulator state between seed runs.
        conn.execute(
            "insert into public.actuator_daily "
            "(site_id, device_id, day, actuator, runtime_s, source) "
            "values (%s, 'fl-esp32-001', %s, 'irrigation.zone.1', 30, 'simulator'), "
            "       (%s, 'fl-esp32-001', %s, 'irrigation.zone.2', 12, 'simulator')",
            (ids.site_id, today, ids.site_id, today),
        )
        conn.execute(
            "update public.devices set online = true, last_seen_at = now(), "
            "config_applied_version = 1, config_applied_hash = '8a8224ba', "
            "firmware_version = '0.1.0' where id = 'fl-esp32-001'"
        )
        conn.execute(
            "update public.alerts set status = 'acknowledged', "
            "acknowledged_at = now(), acknowledged_by = %s where id = %s",
            (user_id, ids.water_alert_id),
        )

        tracked_tables = [
            "orgs", "profiles", "org_members", "sites", "site_members",
            "devices", "device_configs", "commands", "alerts", "water_tests",
            "flow_calibrations", "trials", "trial_arms", "actuator_daily",
            "actuator_events",
        ]

        def snapshot() -> dict[str, int]:
            return {
                t: conn.execute(f"select count(*) from public.{t}").fetchone()[0]
                for t in tracked_tables
            }

        before = snapshot()
        water_before = rows_as_dicts(
            conn, "select id, notes, is_demo, created_by from public.water_tests "
                  "where site_id = %s order by id", (ids.site_id,)
        )

        # Second seed run (third overall) must change no row counts and keep ids.
        proc2 = run_local_seed(seeded_db, empty_env_file)
        assert proc2.returncode == 0, proc2.stderr
        assert snapshot() == before
        assert len(conn.execute(
            "select 1 from auth.users where email = %s", (DEMO_EMAIL,)
        ).fetchall()) == 1
        assert conn.execute(
            "select count(*) from public.sites where id = %s", (ids.site_id,)
        ).fetchone()[0] == 1
        assert conn.execute(
            "select count(*) from public.trials where id = %s", (ids.trial_id,)
        ).fetchone()[0] == 1
        assert conn.execute(
            "select count(*) from public.actuator_daily where site_id = %s "
            "and source = 'seed'", (ids.site_id,)
        ).fetchone()[0] == 14
        # Live today's rows survived the scoped delete-and-reseed.
        live_rows = rows_as_dicts(
            conn, "select actuator, runtime_s, source from public.actuator_daily "
                  "where site_id = %s and day = %s order by actuator",
            (ids.site_id, today),
        )
        assert live_rows == [
            {"actuator": "irrigation.zone.1", "runtime_s": 30, "source": "simulator"},
            {"actuator": "irrigation.zone.2", "runtime_s": 12, "source": "simulator"},
        ]
        # Same water test ids/notes; nothing duplicated.
        water_after = rows_as_dicts(
            conn, "select id, notes, is_demo, created_by from public.water_tests "
                  "where site_id = %s order by id", (ids.site_id,)
        )
        assert [r["id"] for r in water_after] == [r["id"] for r in water_before]
        assert [r["notes"] for r in water_after] == [r["notes"] for r in water_before]
        # Device live fields and applied config were not clobbered by the seed.
        device = conn.execute(
            "select online, last_seen_at, firmware_version, config_applied_version, "
            "       config_applied_hash, name, hardware_rev, source "
            "from public.devices where id = 'fl-esp32-001'"
        ).fetchone()
        assert device[0] is True
        assert device[1] is not None
        assert device[2] == "0.1.0"
        assert device[3] == 1
        assert device[4] == "8a8224ba"
        assert device[5:] == ("Model Farm Controller", "B", "simulator")
        # Seeded alert is restored to its deterministic open state, no duplicate.
        alerts = rows_as_dicts(
            conn, "select * from public.alerts where site_id = %s", (ids.site_id,)
        )
        assert len(alerts) == 1
        alert = alerts[0]
        assert alert["status"] == "open"
        assert alert["acknowledged_at"] is None
        assert alert["acknowledged_by"] is None
        assert alert["resolved_at"] is None
        assert alert["dedupe_key"] == (
            f"water:{ids.water_test_ids[2]}:WATER_PH_OUT_OF_RANGE"
        )

        # Summary now includes the live today rows.
        with act_as(conn, user_id):
            summary = rows_as_dicts(
                conn, "select public.get_trial_summary(%s)", (ids.trial_id,)
            )[0]["get_trial_summary"]
        fixed, sensor = summary["arms"]
        assert fixed["history_seed_s"] == 735
        assert fixed["live_today_s"] == 30
        assert fixed["runtime_s"] == 765
        assert fixed["estimated_litres"] == 10.2
        assert sensor["history_seed_s"] == 560
        assert sensor["live_today_s"] == 12
        assert sensor["runtime_s"] == 572
        assert sensor["estimated_litres"] == 7.6  # 572*0.8/60 = 7.6267 -> 7.6
        assert summary["delta_litres"] == -2.6
        today_row = summary["days"][-1]
        assert today_row["day"] == today.isoformat()
        assert today_row["fixed_runtime_s"] == 30
        assert today_row["sensor_runtime_s"] == 12
        assert today_row["fixed_litres"] == 0.4
        assert today_row["sensor_litres"] == 0.2  # 12*0.8/60 = 0.16 -> 0.2
        assert today_row["fixed_source"] == "simulator"
        assert today_row["sensor_source"] == "simulator"
        assert len(summary["days"]) == 8


def test_seed_local_custom_site_id_creates_separate_tenant(seeded_db, empty_env_file):
    custom_site = str(uuid.uuid4())
    proc = run_local_seed(seeded_db, empty_env_file,
                          overrides={"SITE_ID": custom_site})
    assert proc.returncode == 0, proc.stderr
    with psycopg.connect(seeded_db, autocommit=True) as conn:
        site = rows_as_dicts(conn, "select * from public.sites where id = %s",
                             (custom_site,))
        assert len(site) == 1
        assert site[0]["name"] == "Farm Loop Model Farm"
        # The custom-site trial lives on the custom site.
        trial = conn.execute(
            "select site_id from public.trials where id = %s",
            (seed_h0.TRIAL_ID,),
        ).fetchone()
        assert str(trial[0]) == custom_site
        # Deterministic trial id was re-pointed, so clean it up so other tests
        # on this module DB keep the default seeded site.
        conn.execute("delete from public.sites where id = %s", (custom_site,))
    # Re-seed the default site for remaining tests.
    proc2 = run_local_seed(seeded_db, empty_env_file)
    assert proc2.returncode == 0, proc2.stderr


# ---------------------------------------------------------------------------
# CLI guards / cloud handling
# ---------------------------------------------------------------------------


def test_cli_requires_demo_credentials(empty_env_file):
    # Missing DEMO_EMAIL.
    env = build_env(remove=("DEMO_EMAIL",))
    proc = run_seed(
        ["--local-dsn", "postgresql://postgres@127.0.0.1:55432/postgres",
         "--env-file", str(empty_env_file)],
        env=env,
    )
    assert proc.returncode != 0
    assert "DEMO_EMAIL" in proc.stderr

    # Missing DEMO_PASSWORD.
    env = build_env(remove=("DEMO_PASSWORD",))
    proc = run_seed(
        ["--local-dsn", "postgresql://postgres@127.0.0.1:55432/postgres",
         "--env-file", str(empty_env_file)],
        env=env,
    )
    assert proc.returncode != 0
    assert "DEMO_PASSWORD" in proc.stderr

    # Template placeholder password rejected.
    proc = run_local_seed(
        "postgresql://postgres@127.0.0.1:55432/postgres", empty_env_file,
        overrides={"DEMO_PASSWORD": "CHANGE_ME_DEMO_PASSWORD"},
    )
    assert proc.returncode != 0
    assert "placeholder" in proc.stderr.lower()

    # Invalid SITE_ID rejected before connecting.
    proc = run_local_seed(
        "postgresql://postgres@127.0.0.1:55432/postgres", empty_env_file,
        overrides={"SITE_ID": "not-a-uuid"},
    )
    assert proc.returncode != 0
    assert "SITE_ID" in proc.stderr

    # Invalid DEVICE_ID rejected before connecting.
    proc = run_local_seed(
        "postgresql://postgres@127.0.0.1:55432/postgres", empty_env_file,
        overrides={"DEVICE_ID": "Bad_ID"},
    )
    assert proc.returncode != 0
    assert "DEVICE_ID" in proc.stderr


def test_cli_cloud_mode_requires_real_credentials(empty_env_file):
    # Missing SUPABASE_URL in cloud mode.
    proc = run_seed(
        ["--env-file", str(empty_env_file)],
        env=build_env(overrides={"SUPABASE_SERVICE_ROLE_KEY": "sb_secret_x"}),
    )
    assert proc.returncode != 0
    assert "SUPABASE_URL" in proc.stderr

    # Missing service key.
    proc = run_seed(
        ["--env-file", str(empty_env_file)],
        env=build_env(overrides={"SUPABASE_URL": "https://example.supabase.co"}),
    )
    assert proc.returncode != 0
    assert "SUPABASE_SERVICE_ROLE_KEY" in proc.stderr

    # Template placeholders rejected (must never touch the network).
    proc = run_seed(
        ["--env-file", str(empty_env_file)],
        env=build_env(overrides={
            "SUPABASE_URL": "https://YOUR_PROJECT.supabase.co",
            "SUPABASE_SERVICE_ROLE_KEY": "YOUR_SERVICE_ROLE_KEY",
        }),
    )
    assert proc.returncode != 0
    assert "placeholder" in proc.stderr.lower()
    proc = run_seed(
        ["--env-file", str(empty_env_file)],
        env=build_env(overrides={
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SERVICE_ROLE_KEY": "YOUR_SERVICE_ROLE_KEY",
        }),
    )
    assert proc.returncode != 0
    assert "placeholder" in proc.stderr.lower()


def _cloud_creds_ready() -> bool:
    url = (os.environ.get("SUPABASE_URL") or "").strip()
    key = (os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    email = (os.environ.get("DEMO_EMAIL") or "").strip()
    password = (os.environ.get("DEMO_PASSWORD") or "").strip()
    if not (url and key and email and password):
        return False
    if "YOUR_PROJECT" in url or key.startswith("YOUR_"):
        return False
    if password.upper().startswith("CHANGE_ME"):
        return False
    return True


@pytest.mark.skipif(
    not _cloud_creds_ready(),
    reason=(
        "cloud Supabase credentials not configured (SUPABASE_URL / "
        "SUPABASE_SERVICE_ROLE_KEY / DEMO_EMAIL / DEMO_PASSWORD); "
        "local mode is covered by the other tests"
    ),
)
def test_seed_cloud_idempotent_smoke():
    """Runs only when real Supabase credentials exist in the environment."""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    for attempt in range(2):
        proc = subprocess.run(
            [sys.executable, str(SEED_SCRIPT)],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
        assert proc.returncode == 0, f"cloud seed attempt {attempt + 1} failed: {proc.stderr}"
        assert "seed_h0 (cloud) complete" in proc.stdout
        assert "config    : v1 hash 8a8224ba" in proc.stdout
