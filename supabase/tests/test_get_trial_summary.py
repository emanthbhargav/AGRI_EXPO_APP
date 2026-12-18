"""get_trial_summary RPC tests (docs/05 §8.5).

Assertions cover the exact response shape/keys, formula/totals, rounding,
history vs live-today split, day window clipping, per-day sources, and null
flow handling. Values mirror the docs/05 example: fixed 735 s -> 9.8 L,
sensor 560 s -> 7.5 L, delta -2.3 L.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import psycopg
import pytest
from psycopg.types.json import Jsonb

from conftest import (
    act_as,
    add_org_member,
    add_site_member,
    call_expect_fl,
    new_org,
    new_site,
    new_user,
    rows_as_dicts,
)

TRIAL_SQL = "select public.get_trial_summary(%s)"

FIXED_SCHEDULE = {
    "slots": ["06:00", "08:00", "10:00", "12:00", "14:00", "16:00", "18:00"],
    "duration_s": 15,
}
SENSOR_THRESHOLDS = {"on_below_pct": 35, "off_above_pct": 55}
SENSOR_HISTORY = [80, 90, 60, 100, 75, 85, 70]


def local_today(conn, tz: str = "Asia/Kolkata") -> date:
    return conn.execute(
        "select (now() at time zone %s)::date", (tz,)
    ).fetchone()[0]


@pytest.fixture
def base(conn):
    org = new_org(conn, "Trial Org")
    site = new_site(conn, org, "Trial Site", timezone="Asia/Kolkata")
    owner = new_user(conn, "trial-owner")
    operator = new_user(conn, "trial-operator")
    viewer = new_user(conn, "trial-viewer")
    outsider = new_user(conn, "trial-outsider")
    add_org_member(conn, org, owner, "org_owner")
    add_site_member(conn, site, owner, "owner")
    add_site_member(conn, site, operator, "operator")
    add_site_member(conn, site, viewer, "viewer")
    return SimpleNamespace(
        org=org, site=site, owner=owner, operator=operator,
        viewer=viewer, outsider=outsider,
    )


def add_device(conn, site: str, *, source: str = "simulator",
               device_id: str | None = None,
               created_at: datetime | None = None) -> str:
    device_id = device_id or f"dev-{uuid.uuid4().hex[:12]}"
    created_at = created_at or datetime.now(timezone.utc)
    conn.execute(
        "insert into public.devices "
        "(id, site_id, name, hardware_rev, source, created_at) "
        "values (%s, %s, 'Controller', 'B', %s, %s)",
        (device_id, site, source, created_at),
    )
    return device_id


def add_trial(conn, site: str, *, start: date, end: date | None = None,
              status: str = "running", is_demo: bool = True,
              name: str = "Water trial — fixed vs sensor",
              crop: str = "Spinach (model bed)",
              created_by: str | None = None) -> str:
    row = conn.execute(
        "insert into public.trials "
        "(site_id, name, crop, start_date, end_date, status, is_demo, created_by) "
        "values (%s, %s, %s, %s, %s, %s, %s, %s) returning id",
        (site, name, crop, start, end, status, is_demo, created_by),
    ).fetchone()
    return str(row[0])


def set_arm(conn, trial_id: str, arm: str, zone: int, flow_lpm: float,
            schedule: dict | None = None, thresholds: dict | None = None) -> None:
    conn.execute(
        "insert into public.trial_arms "
        "(trial_id, arm, zone, flow_lpm, schedule, thresholds) "
        "values (%s, %s, %s, %s, %s, %s)",
        (
            trial_id, arm, zone, flow_lpm,
            Jsonb(schedule) if schedule is not None else None,
            Jsonb(thresholds) if thresholds is not None else None,
        ),
    )


def add_daily(conn, site: str, device: str, day: date, actuator: str,
              runtime_s: int, source: str = "seed",
              updated_at: datetime | None = None) -> None:
    conn.execute(
        "insert into public.actuator_daily "
        "(site_id, device_id, day, actuator, runtime_s, source, updated_at) "
        "values (%s, %s, %s, %s, %s, %s, %s)",
        (
            site, device, day, actuator, runtime_s, source,
            updated_at or datetime.now(timezone.utc),
        ),
    )


def summary(conn, uid, trial_id):
    with act_as(conn, uid):
        return rows_as_dicts(conn, TRIAL_SQL, (trial_id,))[0]["get_trial_summary"]


# ---------------------------------------------------------------------------
# Auth / membership
# ---------------------------------------------------------------------------


def test_unauthenticated_forbidden(conn, base):
    trial = add_trial(conn, base.site, start=local_today(conn))
    for uid in (None, ""):
        call_expect_fl(conn, uid, "FORBIDDEN", TRIAL_SQL, (trial,))


def test_missing_trial_and_non_member_not_found(conn, base):
    trial = add_trial(conn, base.site, start=local_today(conn))
    call_expect_fl(conn, base.owner, "NOT_FOUND", TRIAL_SQL, (str(uuid.uuid4()),))
    call_expect_fl(conn, base.outsider, "NOT_FOUND", TRIAL_SQL, (trial,))
    call_expect_fl(conn, base.outsider, "NOT_FOUND", TRIAL_SQL, (str(uuid.uuid4()),))

    # Another tenant's owner cannot read this trial.
    org_b = new_org(conn, "Trial Org B")
    site_b = new_site(conn, org_b, "Trial Site B")
    owner_b = new_user(conn, "trial-owner-b")
    add_site_member(conn, site_b, owner_b, "owner")
    call_expect_fl(conn, owner_b, "NOT_FOUND", TRIAL_SQL, (trial,))
    # ...but can read a trial on their own site.
    trial_b = add_trial(conn, site_b, start=local_today(conn))
    res_b = summary(conn, owner_b, trial_b)
    assert res_b["trial"]["id"] == trial_b
    assert res_b["site_id"] == site_b

    # Members (including viewer) can read.
    for uid in (base.owner, base.operator, base.viewer):
        res = summary(conn, uid, trial)
        assert res["trial"]["id"] == trial


# ---------------------------------------------------------------------------
# Exact docs/05 example scenario
# ---------------------------------------------------------------------------


def test_doc_example_totals_shape_and_formula(conn, base):
    today = local_today(conn)
    start = today - timedelta(days=7)
    end = today + timedelta(days=7)
    device = add_device(conn, base.site, source="simulator",
                        device_id=f"fl-{uuid.uuid4().hex[:8]}")
    trial = add_trial(conn, base.site, start=start, end=end,
                      status="running", is_demo=True, created_by=base.owner)
    set_arm(conn, trial, "fixed", 1, 0.8, schedule=FIXED_SCHEDULE)
    set_arm(conn, trial, "sensor", 2, 0.8, thresholds=SENSOR_THRESHOLDS)
    for offset in range(7):
        day = start + timedelta(days=offset)
        add_daily(conn, base.site, device, day, "irrigation.zone.1", 105)
        add_daily(conn, base.site, device, day, "irrigation.zone.2",
                  SENSOR_HISTORY[offset])
    # No rows for today (worker/simulator has not written any yet).

    res = summary(conn, base.operator, trial)

    assert set(res) == {
        "trial", "site_id", "device_id", "arms", "days", "delta_litres",
        "formula", "notes",
    }
    assert res["trial"] == {
        "id": trial,
        "name": "Water trial — fixed vs sensor",
        "crop": "Spinach (model bed)",
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "status": "running",
        "is_demo": True,
    }
    assert res["site_id"] == base.site
    assert res["device_id"] == device

    assert len(res["arms"]) == 2
    fixed, sensor = res["arms"]
    assert fixed == {
        "arm": "fixed",
        "zone": 1,
        "flow_lpm": 0.8,
        "schedule": FIXED_SCHEDULE,
        "thresholds": None,
        "runtime_s": 735,
        "estimated_litres": 9.8,
        "history_seed_s": 735,
        "live_today_s": 0,
    }
    assert sensor == {
        "arm": "sensor",
        "zone": 2,
        "flow_lpm": 0.8,
        "schedule": None,
        "thresholds": SENSOR_THRESHOLDS,
        "runtime_s": 560,
        "estimated_litres": 7.5,
        "history_seed_s": 560,
        "live_today_s": 0,
    }

    # Formula sanity: runtime_s * flow_lpm / 60 rounded to 1 decimal.
    for arm in res["arms"]:
        assert arm["estimated_litres"] == round(
            arm["runtime_s"] * arm["flow_lpm"] / 60.0, 1
        )
        assert arm["runtime_s"] == arm["history_seed_s"] + arm["live_today_s"]

    assert res["delta_litres"] == -2.3
    assert res["formula"] == "estimated_litres = runtime_s * flow_lpm / 60"
    assert res["notes"] == [
        "Estimated from runtime and calibrated flow.",
        "Demo trial uses seeded history; today's runtime is live from the "
        "simulator. No yield claim.",
    ]

    # Days: inclusive start..today (8 rows), seeded history then today's zero row.
    days = res["days"]
    assert len(days) == 8
    assert [d["day"] for d in days] == [
        (start + timedelta(days=i)).isoformat() for i in range(8)
    ]
    assert set(days[0]) == {
        "day", "fixed_runtime_s", "sensor_runtime_s", "fixed_litres",
        "sensor_litres", "fixed_source", "sensor_source",
    }
    assert days[0] == {
        "day": start.isoformat(),
        "fixed_runtime_s": 105,
        "sensor_runtime_s": 80,
        "fixed_litres": 1.4,
        "sensor_litres": 1.1,
        "fixed_source": "seed",
        "sensor_source": "seed",
    }
    for i in range(7):
        d = days[i]
        assert d["fixed_runtime_s"] == 105
        assert d["sensor_runtime_s"] == SENSOR_HISTORY[i]
        assert d["fixed_litres"] == 1.4
        assert d["sensor_litres"] == round(SENSOR_HISTORY[i] * 0.8 / 60.0, 1)
        assert d["fixed_source"] == "seed"
        assert d["sensor_source"] == "seed"
    assert days[7] == {
        "day": today.isoformat(),
        "fixed_runtime_s": 0,
        "sensor_runtime_s": 0,
        "fixed_litres": 0.0,
        "sensor_litres": 0.0,
        "fixed_source": "simulator",
        "sensor_source": "simulator",
    }

    # Totals equal sums of the per-day rows.
    assert sum(d["fixed_runtime_s"] for d in days) == fixed["runtime_s"]
    assert sum(d["sensor_runtime_s"] for d in days) == sensor["runtime_s"]
    # delta = sensor.estimated_litres - fixed.estimated_litres.
    assert res["delta_litres"] == round(
        sensor["estimated_litres"] - fixed["estimated_litres"], 1
    )


def test_live_today_rows_mixed_sources_and_positive_delta(conn, base):
    today = local_today(conn)
    start = today - timedelta(days=3)
    end = today + timedelta(days=5)
    device = add_device(conn, base.site)
    trial = add_trial(conn, base.site, start=start, end=end)
    set_arm(conn, trial, "fixed", 1, 0.6)
    set_arm(conn, trial, "sensor", 2, 1.2)
    add_daily(conn, base.site, device, start, "irrigation.zone.1", 10)
    add_daily(conn, base.site, device, today - timedelta(days=2),
              "irrigation.zone.1", 20)
    add_daily(conn, base.site, device, start, "irrigation.zone.2", 30)
    add_daily(conn, base.site, device, today - timedelta(days=2),
              "irrigation.zone.2", 40)
    add_daily(conn, base.site, device, today, "irrigation.zone.1", 30,
              source="simulator")
    add_daily(conn, base.site, device, today, "irrigation.zone.2", 18,
              source="device")

    res = summary(conn, base.viewer, trial)
    fixed, sensor = res["arms"]
    assert fixed["runtime_s"] == 60
    assert fixed["history_seed_s"] == 30
    assert fixed["live_today_s"] == 30
    assert fixed["estimated_litres"] == 0.6
    assert sensor["runtime_s"] == 88
    assert sensor["history_seed_s"] == 70
    assert sensor["live_today_s"] == 18
    assert sensor["estimated_litres"] == 1.8
    # Positive delta: sensor used more than fixed.
    assert res["delta_litres"] == 1.2

    days = res["days"]
    assert [d["day"] for d in days] == [
        (start + timedelta(days=i)).isoformat() for i in range(4)
    ]
    # Day with no rows: zeros, earlier days flagged seed.
    assert days[2] == {
        "day": (today - timedelta(days=1)).isoformat(),
        "fixed_runtime_s": 0,
        "sensor_runtime_s": 0,
        "fixed_litres": 0.0,
        "sensor_litres": 0.0,
        "fixed_source": "seed",
        "sensor_source": "seed",
    }
    assert days[3] == {
        "day": today.isoformat(),
        "fixed_runtime_s": 30,
        "sensor_runtime_s": 18,
        "fixed_litres": 0.3,
        "sensor_litres": 0.4,
        "fixed_source": "simulator",
        "sensor_source": "device",
    }
    # History rows report 'seed' default source (rows were inserted as seed).
    assert days[0]["fixed_source"] == "seed"
    assert days[1]["sensor_source"] == "seed"


def test_day_source_prefers_latest_updated_row_across_devices(conn, base):
    today = local_today(conn)
    trial = add_trial(conn, base.site, start=today, end=today)
    set_arm(conn, trial, "fixed", 1, 0.8)
    set_arm(conn, trial, "sensor", 2, 0.8)
    dev_a = add_device(conn, base.site)
    dev_b = add_device(conn, base.site)
    earlier = datetime.now(timezone.utc) - timedelta(minutes=10)
    later = datetime.now(timezone.utc)
    # Two devices contribute to the same actuator/day; latest updated_at wins.
    add_daily(conn, base.site, dev_a, today, "irrigation.zone.1", 20,
              source="seed", updated_at=earlier)
    add_daily(conn, base.site, dev_b, today, "irrigation.zone.1", 10,
              source="device", updated_at=later)
    add_daily(conn, base.site, dev_a, today, "irrigation.zone.2", 15,
              source="simulator", updated_at=earlier)
    add_daily(conn, base.site, dev_b, today, "irrigation.zone.2", 5,
              source="device", updated_at=later)

    res = summary(conn, base.owner, trial)
    fixed, sensor = res["arms"]
    assert fixed["runtime_s"] == 30
    assert fixed["live_today_s"] == 30
    assert fixed["history_seed_s"] == 0
    assert fixed["estimated_litres"] == 0.4
    assert sensor["runtime_s"] == 20
    assert sensor["live_today_s"] == 20
    assert sensor["estimated_litres"] == 0.3
    assert res["delta_litres"] == -0.1
    day = res["days"][0]
    assert day["fixed_runtime_s"] == 30
    assert day["sensor_runtime_s"] == 20
    assert day["fixed_source"] == "device"
    assert day["sensor_source"] == "device"


# ---------------------------------------------------------------------------
# Window clipping and date boundaries
# ---------------------------------------------------------------------------


def test_end_date_in_past_clips_days_and_totals(conn, base):
    today = local_today(conn)
    start = today - timedelta(days=7)
    end = today - timedelta(days=3)
    device = add_device(conn, base.site)
    trial = add_trial(conn, base.site, start=start, end=end)
    set_arm(conn, trial, "fixed", 1, 0.8, schedule=FIXED_SCHEDULE)
    set_arm(conn, trial, "sensor", 2, 0.8, thresholds=SENSOR_THRESHOLDS)
    for offset in range(8):  # start..today inclusive
        day = start + timedelta(days=offset)
        add_daily(conn, base.site, device, day, "irrigation.zone.1", 100)
        add_daily(conn, base.site, device, day, "irrigation.zone.2", 50)

    res = summary(conn, base.owner, trial)
    days = res["days"]
    # start..end inclusive = 5 days; days after end are excluded.
    assert len(days) == 5
    assert [d["day"] for d in days] == [
        (start + timedelta(days=i)).isoformat() for i in range(5)
    ]
    fixed, sensor = res["arms"]
    # Window runtime: 5 * 100 = 500; 500 * 0.8 / 60 = 6.666 -> 6.7.
    assert fixed["runtime_s"] == 500
    assert fixed["history_seed_s"] == 500
    assert fixed["live_today_s"] == 0
    assert fixed["estimated_litres"] == 6.7
    assert sensor["runtime_s"] == 250
    assert sensor["history_seed_s"] == 250
    assert sensor["live_today_s"] == 0
    assert sensor["estimated_litres"] == 3.3
    assert res["delta_litres"] == -3.4


def test_null_end_date_uses_today(conn, base):
    today = local_today(conn)
    start = today - timedelta(days=2)
    device = add_device(conn, base.site)
    trial = add_trial(conn, base.site, start=start, end=None)
    set_arm(conn, trial, "fixed", 3, 1.0)
    set_arm(conn, trial, "sensor", 4, 1.0)
    add_daily(conn, base.site, device, start, "irrigation.zone.3", 60, source="seed")
    add_daily(conn, base.site, device, today, "irrigation.zone.3", 30, source="simulator")
    add_daily(conn, base.site, device, today, "irrigation.zone.4", 15, source="simulator")
    # Rows outside the trial window (before start, future) are ignored.
    add_daily(conn, base.site, device, start - timedelta(days=1),
              "irrigation.zone.3", 999, source="seed")
    add_daily(conn, base.site, device, today + timedelta(days=1),
              "irrigation.zone.3", 999, source="seed")

    res = summary(conn, base.owner, trial)
    assert res["trial"]["end_date"] is None
    assert [d["day"] for d in res["days"]] == [
        (start + timedelta(days=i)).isoformat() for i in range(3)
    ]
    fixed, sensor = res["arms"]
    assert fixed["runtime_s"] == 90
    assert fixed["history_seed_s"] == 60
    assert fixed["live_today_s"] == 30
    assert fixed["estimated_litres"] == 1.5
    assert sensor["runtime_s"] == 15
    assert sensor["history_seed_s"] == 0
    assert sensor["live_today_s"] == 15
    # 15 * 1.0 / 60 = 0.25; numeric rounds half away from zero -> 0.3.
    assert sensor["estimated_litres"] == 0.3
    assert res["delta_litres"] == -1.2


def test_today_only_trial_has_single_day_row(conn, base):
    today = local_today(conn)
    device = add_device(conn, base.site)
    trial = add_trial(conn, base.site, start=today, end=today)
    set_arm(conn, trial, "fixed", 1, 0.8)
    set_arm(conn, trial, "sensor", 2, 0.8)
    add_daily(conn, base.site, device, today, "irrigation.zone.1", 30)
    add_daily(conn, base.site, device, today, "irrigation.zone.2", 15)
    res = summary(conn, base.owner, trial)
    assert len(res["days"]) == 1
    assert res["days"][0]["day"] == today.isoformat()
    assert res["days"][0]["fixed_runtime_s"] == 30
    assert res["days"][0]["sensor_runtime_s"] == 15


def test_future_trial_has_no_days_and_zero_totals(conn, base):
    today = local_today(conn)
    trial = add_trial(conn, base.site, start=today + timedelta(days=1),
                      end=today + timedelta(days=10))
    set_arm(conn, trial, "fixed", 1, 0.8)
    set_arm(conn, trial, "sensor", 2, 0.8)
    res = summary(conn, base.owner, trial)
    assert res["days"] == []
    for arm in res["arms"]:
        assert arm["runtime_s"] == 0
        assert arm["history_seed_s"] == 0
        assert arm["live_today_s"] == 0
        assert arm["estimated_litres"] == 0.0
    assert res["delta_litres"] == 0.0


def test_no_device_and_no_rows_defaults(conn, base):
    today = local_today(conn)
    trial = add_trial(conn, base.site, start=today - timedelta(days=1), end=None)
    set_arm(conn, trial, "fixed", 1, 0.8)
    set_arm(conn, trial, "sensor", 2, 0.8)
    res = summary(conn, base.owner, trial)
    assert res["device_id"] is None
    days = res["days"]
    assert len(days) == 2
    assert days[0]["fixed_source"] == "seed"
    assert days[0]["sensor_source"] == "seed"
    assert days[1]["fixed_source"] == "simulator"
    assert days[1]["sensor_source"] == "simulator"
    assert all(d["fixed_runtime_s"] == 0 and d["sensor_runtime_s"] == 0 for d in days)
    assert all(d["fixed_litres"] == 0.0 and d["sensor_litres"] == 0.0 for d in days)
    assert res["delta_litres"] == 0.0


def test_device_id_is_first_device_by_created_at_then_id(conn, base):
    today = local_today(conn)
    earlier = datetime.now(timezone.utc) - timedelta(hours=1)
    # Insert later-created devices first to ensure ordering is by created_at.
    dev_late = add_device(conn, base.site, device_id=f"z-{uuid.uuid4().hex[:8]}",
                          created_at=datetime.now(timezone.utc))
    dev_early_b = add_device(conn, base.site, device_id="m-earlier",
                             created_at=earlier)
    dev_early_a = add_device(conn, base.site, device_id="a-earlier",
                             created_at=earlier)
    trial = add_trial(conn, base.site, start=today, end=today)
    set_arm(conn, trial, "fixed", 1, 0.8)
    set_arm(conn, trial, "sensor", 2, 0.8)
    res = summary(conn, base.owner, trial)
    # Both created at the same earliest timestamp; id ascending breaks the tie.
    assert res["device_id"] == "a-earlier"
    assert res["device_id"] not in (dev_late, dev_early_b)
    conn.execute("delete from public.devices where id = %s", (dev_early_a,))
    res2 = summary(conn, base.owner, trial)
    assert res2["device_id"] == "m-earlier"


def test_device_source_fallback_for_empty_today(conn, base):
    today = local_today(conn)
    trial = add_trial(conn, base.site, start=today, end=today)
    set_arm(conn, trial, "fixed", 1, 0.8)
    set_arm(conn, trial, "sensor", 2, 0.8)
    add_device(conn, base.site, source="device")
    res = summary(conn, base.owner, trial)
    day = res["days"][0]
    # No row today: falls back to the device source.
    assert day["fixed_source"] == "device"
    assert day["sensor_source"] == "device"
    assert day["fixed_runtime_s"] == 0


# ---------------------------------------------------------------------------
# Rounding / delta / missing flow
# ---------------------------------------------------------------------------


def test_litres_round_before_delta_and_half_up(conn, base):
    today = local_today(conn)
    device = add_device(conn, base.site)
    trial = add_trial(conn, base.site, start=today, end=today)
    set_arm(conn, trial, "fixed", 1, 0.8)
    set_arm(conn, trial, "sensor", 2, 0.8)
    add_daily(conn, base.site, device, today, "irrigation.zone.1", 5)
    add_daily(conn, base.site, device, today, "irrigation.zone.2", 10)
    res = summary(conn, base.owner, trial)
    fixed, sensor = res["arms"]
    # 5 * 0.8 / 60 = 0.0667 -> 0.1; 10 * 0.8 / 60 = 0.1333 -> 0.1.
    assert fixed["estimated_litres"] == 0.1
    assert sensor["estimated_litres"] == 0.1
    # Delta uses the rounded arm litres (0.1 - 0.1 = 0.0), not raw values.
    assert res["delta_litres"] == 0.0
    assert res["days"][0]["fixed_litres"] == 0.1
    assert res["days"][0]["sensor_litres"] == 0.1

    # numeric rounding is half-away-from-zero: 0.25 -> 0.3.
    trial2 = add_trial(conn, base.site, start=today, end=today)
    set_arm(conn, trial2, "fixed", 3, 1.0)
    set_arm(conn, trial2, "sensor", 4, 1.0)
    add_daily(conn, base.site, device, today, "irrigation.zone.3", 15)  # 0.25
    add_daily(conn, base.site, device, today, "irrigation.zone.4", 3)   # 0.05 -> 0.1
    res2 = summary(conn, base.owner, trial2)
    fixed2, sensor2 = res2["arms"]
    assert fixed2["estimated_litres"] == 0.3
    assert sensor2["estimated_litres"] == 0.1
    assert res2["delta_litres"] == -0.2


def test_missing_flow_lpm_returns_null_litres(make_fresh_db):
    """Schema requires flow_lpm; if relaxed, summary returns null litres."""
    dsn = make_fresh_db()
    with psycopg.connect(dsn, autocommit=True) as conn:
        org = new_org(conn, "Null Flow Org")
        site = new_site(conn, org, "Null Flow Site")
        owner = new_user(conn, "null-flow-owner")
        add_org_member(conn, org, owner, "org_owner")
        add_site_member(conn, site, owner, "owner")
        today = local_today(conn)
        device = add_device(conn, site)
        trial = add_trial(conn, site, start=today, end=today)
        conn.execute(
            "alter table public.trial_arms alter column flow_lpm drop not null"
        )
        set_arm(conn, trial, "fixed", 1, None)  # type: ignore[arg-type]
        set_arm(conn, trial, "sensor", 2, None)  # type: ignore[arg-type]
        add_daily(conn, site, device, today, "irrigation.zone.1", 60)
        add_daily(conn, site, device, today, "irrigation.zone.2", 30)

        res = summary(conn, owner, trial)
        for arm in res["arms"]:
            assert arm["flow_lpm"] is None
            assert arm["estimated_litres"] is None
            assert arm["runtime_s"] > 0
        assert res["delta_litres"] is None
        for day in res["days"]:
            assert day["fixed_litres"] is None
            assert day["sensor_litres"] is None
