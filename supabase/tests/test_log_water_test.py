"""log_water_test RPC tests (docs/05 §8.5, §10.5, §10.6, §11)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from conftest import (
    act_as,
    add_org_member,
    add_site_member,
    call_expect_fl,
    new_alert,
    new_device,
    new_org,
    new_site,
    new_user,
    rows_as_dicts,
)

CALL_SQL = (
    "select public.log_water_test("
    "%s::uuid, %s::timestamptz, %s::numeric, %s::numeric, %s::numeric, "
    "%s::numeric, %s::text)"
)
CALL_SQL_5 = (
    "select public.log_water_test("
    "%s::uuid, %s::timestamptz, %s::numeric, %s::numeric, %s::numeric)"
)

WATER_CODES = (
    "WATER_PH_OUT_OF_RANGE",
    "WATER_AMMONIA_OUT_OF_RANGE",
    "WATER_NITRITE_OUT_OF_RANGE",
)


@pytest.fixture
def ctx(conn):
    org = new_org(conn, "Water Org")
    site = new_site(conn, org, "Water Site", is_demo=True)
    live_site = new_site(conn, org, "Live Site", is_demo=False)
    owner = new_user(conn, "water-owner")
    operator = new_user(conn, "water-operator")
    viewer = new_user(conn, "water-viewer")
    outsider = new_user(conn, "water-outsider")
    add_org_member(conn, org, owner, "org_owner")
    add_site_member(conn, site, owner, "owner")
    add_site_member(conn, site, operator, "operator")
    add_site_member(conn, site, viewer, "viewer")
    return SimpleNamespace(
        org=org, site=site, live_site=live_site, owner=owner,
        operator=operator, viewer=viewer, outsider=outsider, device=None,
    )


def log(conn, uid, site_id, *, tested_at=None, ph=7.2, ammonia=0.10,
        nitrite=0.05, temp=24.5, notes=None, five_args=False):
    if tested_at is None:
        tested_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    with act_as(conn, uid):
        if five_args:
            row = conn.execute(
                CALL_SQL_5, (site_id, tested_at, ph, ammonia, nitrite)
            ).fetchone()
        else:
            row = conn.execute(
                CALL_SQL, (site_id, tested_at, ph, ammonia, nitrite, temp, notes)
            ).fetchone()
    return row[0]


def expect_error(conn, ctx, code, *, uid=None, site_id=None, tested_at=None,
                 ph=7.2, ammonia=0.10, nitrite=0.05, temp=24.5, notes=None,
                 five_args=False):
    if uid is None:
        uid = ctx.owner
    if site_id is None:
        site_id = ctx.site
    if tested_at is None:
        tested_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    if five_args:
        return call_expect_fl(
            conn, uid, code, CALL_SQL_5,
            (site_id, tested_at, ph, ammonia, nitrite),
        )
    return call_expect_fl(
        conn, uid, code, CALL_SQL,
        (site_id, tested_at, ph, ammonia, nitrite, temp, notes),
    )


def water_test_count(conn, site_id=None):
    if site_id is None:
        return conn.execute("select count(*) from public.water_tests").fetchone()[0]
    return conn.execute(
        "select count(*) from public.water_tests where site_id = %s", (site_id,)
    ).fetchone()[0]


def active_alerts(conn, site_id=None):
    query = (
        "select * from public.alerts "
        "where status in ('open', 'acknowledged')"
        + (" and site_id = %s" if site_id else "")
        + " order by opened_at, code"
    )
    return rows_as_dicts(conn, query, (site_id,) if site_id else ())


# ---------------------------------------------------------------------------
# Authorization
# ---------------------------------------------------------------------------


def test_unauthenticated_forbidden(conn, ctx):
    before = water_test_count(conn, ctx.site)
    for uid in (None, ""):
        call_expect_fl(
            conn, uid, "FORBIDDEN", CALL_SQL,
            (ctx.site, datetime.now(timezone.utc), 7.2, 0.1, 0.05, None, None),
        )
    assert water_test_count(conn, ctx.site) == before


def test_roles_and_tenant_isolation(conn, ctx):
    before = water_test_count(conn, ctx.site)
    expect_error(conn, ctx, "FORBIDDEN", uid=ctx.viewer)
    expect_error(conn, ctx, "FORBIDDEN", uid=ctx.outsider)
    expect_error(conn, ctx, "FORBIDDEN", uid=ctx.outsider, site_id=str(uuid.uuid4()))
    expect_error(conn, ctx, "FORBIDDEN", site_id=str(uuid.uuid4()))

    # Other tenant's owner cannot log into this site.
    org_b = new_org(conn, "Water Org B")
    site_b = new_site(conn, org_b, "Water Site B", is_demo=False)
    owner_b = new_user(conn, "water-owner-b")
    add_site_member(conn, site_b, owner_b, "owner")
    expect_error(conn, ctx, "FORBIDDEN", uid=owner_b)
    expect_error(conn, ctx, "FORBIDDEN", uid=owner_b, site_id=str(uuid.uuid4()))
    assert water_test_count(conn, ctx.site) == before

    # Tenant B owner succeeds on their own site.
    res_b = log(conn, owner_b, site_b, five_args=True)
    assert res_b["test"]["site_id"] == site_b
    assert res_b["test"]["is_demo"] is False
    assert res_b["test"]["created_by"] == owner_b
    # Missing optional args default to NULL and is_demo comes from the site.
    assert res_b["test"]["temp_c"] is None
    assert res_b["test"]["notes"] is None

    # Tenant A owner and operator both succeed.
    res_owner = log(conn, ctx.owner, ctx.site)
    assert res_owner["test"]["is_demo"] is True
    assert res_owner["test"]["created_by"] == ctx.owner
    res_op = log(conn, ctx.operator, ctx.site)
    assert res_op["test"]["created_by"] == ctx.operator
    assert res_op["test"]["is_demo"] is True
    assert water_test_count(conn, ctx.site) == before + 2


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def test_required_fields_validation(conn, ctx):
    before = water_test_count(conn, ctx.site)
    now = datetime.now(timezone.utc)
    for kwargs in ({"ph": None}, {"ammonia": None}, {"nitrite": None}):
        expect_error(
            conn, ctx, "VALIDATION_ERROR", tested_at=now,
            ph=kwargs.get("ph", 7.2), ammonia=kwargs.get("ammonia", 0.1),
            nitrite=kwargs.get("nitrite", 0.05),
        )
    # NULL tested_at via explicit SQL.
    call_expect_fl(conn, ctx.owner, "VALIDATION_ERROR", CALL_SQL,
                   (ctx.site, None, 7.2, 0.1, 0.05, None, None))
    assert water_test_count(conn, ctx.site) == before


def test_tested_at_window_validation(conn, ctx):
    before = water_test_count(conn, ctx.site)
    now = datetime.now(timezone.utc)
    # Too old: 7 days + 1 minute.
    expect_error(conn, ctx, "VALIDATION_ERROR",
                 tested_at=now - timedelta(days=7, minutes=1))
    # Too far in the future: + 6 minutes.
    expect_error(conn, ctx, "VALIDATION_ERROR",
                 tested_at=now + timedelta(minutes=6))
    assert water_test_count(conn, ctx.site) == before

    # Inside the window: now - 6d 23h and now + 4 min succeed.
    ok_old = log(conn, ctx.owner, ctx.site, tested_at=now - timedelta(days=6, hours=23))
    ok_new = log(conn, ctx.owner, ctx.site, tested_at=now + timedelta(minutes=4))
    assert ok_old["test"]["id"] != ok_new["test"]["id"]
    assert water_test_count(conn, ctx.site) == before + 2


def test_notes_validation(conn, ctx):
    before = water_test_count(conn, ctx.site)
    expect_error(conn, ctx, "VALIDATION_ERROR", notes="x" * 501)
    assert water_test_count(conn, ctx.site) == before
    # Exactly 500 chars is allowed; empty notes allowed.
    ok = log(conn, ctx.owner, ctx.site, notes="x" * 500)
    assert ok["test"]["notes"] == "x" * 500
    ok2 = log(conn, ctx.owner, ctx.site, notes="")
    assert ok2["test"]["notes"] == ""


def test_numeric_range_validation(conn, ctx):
    before = water_test_count(conn, ctx.site)
    cases = [
        {"ph": -0.01}, {"ph": 14.01}, {"ph": -5}, {"ph": 20},
        {"ammonia": -0.001}, {"ammonia": 8.001}, {"ammonia": 100},
        {"nitrite": -0.001}, {"nitrite": 5.001}, {"nitrite": 99},
        {"temp": -0.1}, {"temp": 45.1}, {"temp": 100},
    ]
    for kwargs in cases:
        expect_error(conn, ctx, "WATER_TEST_RANGE", **kwargs)
    assert water_test_count(conn, ctx.site) == before

    # In-range temp NULL is allowed.
    ok = log(conn, ctx.owner, ctx.site, temp=None)
    assert ok["test"]["temp_c"] is None


def test_boundary_values_are_valid(conn, ctx):
    # pH 0 and 14, ammonia 0/8, nitrite 0/5, temp 0/45 all store successfully
    # (edge values trigger alerts but must not be rejected as out of range).
    res = log(conn, ctx.owner, ctx.site, ph=0, ammonia=0, nitrite=0, temp=0)
    assert res["test"]["ph"] == 0
    assert res["test"]["ammonia_ppm"] == 0
    assert res["test"]["nitrite_ppm"] == 0
    assert res["test"]["temp_c"] == 0
    res = log(conn, ctx.owner, ctx.site, ph=14, ammonia=8, nitrite=5, temp=45)
    assert res["test"]["ph"] == 14
    assert res["test"]["ammonia_ppm"] == 8
    assert res["test"]["nitrite_ppm"] == 5
    assert res["test"]["temp_c"] == 45


# ---------------------------------------------------------------------------
# Happy path / thresholds / alerts
# ---------------------------------------------------------------------------


def test_in_range_test_creates_no_alerts(conn, ctx):
    tested_at = datetime.now(timezone.utc) - timedelta(hours=1)
    # Threshold boundaries are inclusive (pH 6.5-8.5, ammonia/nitrite <= 0.25).
    for values in (
        {"ph": 7.2, "ammonia": 0.10, "nitrite": 0.05},
        {"ph": 6.5, "ammonia": 0.25, "nitrite": 0.25},
        {"ph": 8.5, "ammonia": 0.25, "nitrite": 0.25},
    ):
        res = log(conn, ctx.owner, ctx.site, tested_at=tested_at,
                  temp=24.5, notes="ok", **values)
        assert res["alerts"] == []
        assert res["test"]["site_id"] == ctx.site
        assert res["test"]["ph"] == values["ph"]
        assert res["test"]["ammonia_ppm"] == values["ammonia"]
        assert res["test"]["nitrite_ppm"] == values["nitrite"]
        assert res["test"]["temp_c"] == 24.5
        assert res["test"]["notes"] == "ok"
        assert res["test"]["is_demo"] is True
        assert res["test"]["created_by"] == ctx.owner
        assert res["test"]["tested_at"] is not None
        assert res["test"]["created_at"] is not None
    assert active_alerts(conn, ctx.site) == []


def test_ph_out_of_range_creates_warning_alert(conn, ctx):
    ph_changed = new_alert(conn, ctx.site, code="LOW_RAIN_WATER",
                           dedupe_key="device:x:LOW_RAIN_WATER")
    tested_at = datetime.now(timezone.utc) - timedelta(minutes=5)

    res = log(conn, ctx.owner, ctx.site, tested_at=tested_at, ph=8.9,
              ammonia=0.10, nitrite=0.05)
    test = res["test"]
    assert len(res["alerts"]) == 1
    alert = res["alerts"][0]
    assert alert["site_id"] == ctx.site
    assert alert["device_id"] is None
    assert alert["code"] == "WATER_PH_OUT_OF_RANGE"
    assert alert["severity"] == "warning"
    assert alert["status"] == "open"
    assert alert["source"] == "rpc"
    assert alert["dedupe_key"] == f"water:{test['id']}:WATER_PH_OUT_OF_RANGE"
    assert alert["opened_at"] is not None and alert["last_seen_at"] is not None
    assert alert["context"] == {
        "test_id": test["id"], "value": 8.9, "min": 6.5, "max": 8.5,
    }
    assert alert["resolved_at"] is None and alert["acknowledged_at"] is None

    # Returned alert matches the persisted row.
    rows = rows_as_dicts(conn, "select * from public.alerts where id = %s",
                         (alert["id"],))
    assert len(rows) == 1
    db = rows[0]
    assert str(db["id"]) == alert["id"]
    assert str(db["site_id"]) == ctx.site
    assert db["device_id"] is None
    assert db["code"] == "WATER_PH_OUT_OF_RANGE"
    assert db["severity"] == "warning"
    assert db["status"] == "open"
    assert db["source"] == "rpc"
    assert db["dedupe_key"] == alert["dedupe_key"]
    assert db["context"] == alert["context"]
    assert db["context"]["value"] == 8.9
    assert db["context"]["min"] == 6.5
    assert db["context"]["max"] == 8.5

    # The unrelated device alert was not touched.
    other = conn.execute(
        "select status from public.alerts where id = %s", (ph_changed["id"],)
    ).fetchone()
    assert other[0] == "open"

    # Low pH also triggers.
    res_low = log(conn, ctx.owner, ctx.site, ph=6.49, ammonia=0.1, nitrite=0.05)
    assert len(res_low["alerts"]) == 1
    assert res_low["alerts"][0]["code"] == "WATER_PH_OUT_OF_RANGE"
    assert res_low["alerts"][0]["context"]["value"] == 6.49


def test_ammonia_and_nitrite_thresholds_and_alerts(conn, ctx):
    res = log(conn, ctx.owner, ctx.site, ph=7.2, ammonia=0.251, nitrite=0.05)
    assert [a["code"] for a in res["alerts"]] == ["WATER_AMMONIA_OUT_OF_RANGE"]
    alert = res["alerts"][0]
    assert alert["severity"] == "warning"
    assert alert["source"] == "rpc"
    assert alert["device_id"] is None
    assert alert["dedupe_key"] == (
        f"water:{res['test']['id']}:WATER_AMMONIA_OUT_OF_RANGE"
    )
    assert alert["context"] == {
        "test_id": res["test"]["id"], "value": 0.251, "min": 0, "max": 0.25,
    }

    res2 = log(conn, ctx.owner, ctx.site, ph=7.2, ammonia=0.1, nitrite=0.251)
    assert [a["code"] for a in res2["alerts"]] == ["WATER_NITRITE_OUT_OF_RANGE"]
    alert2 = res2["alerts"][0]
    assert alert2["context"] == {
        "test_id": res2["test"]["id"], "value": 0.251, "min": 0, "max": 0.25,
    }


def test_three_out_of_range_params_creates_three_alerts(conn, ctx):
    res = log(conn, ctx.owner, ctx.site, ph=8.9, ammonia=0.4, nitrite=0.3)
    assert [a["code"] for a in res["alerts"]] == [
        "WATER_PH_OUT_OF_RANGE",
        "WATER_AMMONIA_OUT_OF_RANGE",
        "WATER_NITRITE_OUT_OF_RANGE",
    ]
    test_id = res["test"]["id"]
    for alert in res["alerts"]:
        assert alert["dedupe_key"] == f"water:{test_id}:{alert['code']}"
        assert alert["context"]["test_id"] == test_id
        assert alert["status"] == "open"
        assert alert["severity"] == "warning"
        assert alert["source"] == "rpc"
        assert alert["device_id"] is None
    db_count = conn.execute(
        "select count(*) from public.alerts where site_id = %s "
        "and dedupe_key like %s",
        (ctx.site, f"water:{test_id}:%"),
    ).fetchone()[0]
    assert db_count == 3


def test_thresholds_evaluated_on_stored_rounded_values(conn, ctx):
    # pH 8.504 -> stored numeric(4,2) = 8.50 (in range) -> no alert.
    res = log(conn, ctx.owner, ctx.site, ph=8.504, ammonia=0.2504, nitrite=0.2504)
    assert res["test"]["ph"] == 8.5
    assert res["test"]["ammonia_ppm"] == 0.25
    assert res["test"]["nitrite_ppm"] == 0.25
    assert res["alerts"] == []

    # pH 8.506 -> stored 8.51 (out of range); 0.2506 -> 0.251 -> alerts.
    res2 = log(conn, ctx.owner, ctx.site, ph=8.506, ammonia=0.2506, nitrite=0.2506)
    assert res2["test"]["ph"] == 8.51
    assert res2["test"]["ammonia_ppm"] == 0.251
    assert res2["test"]["nitrite_ppm"] == 0.251
    assert [a["code"] for a in res2["alerts"]] == list(WATER_CODES)

    # temp rounded to 1 decimal, notes NOT trimmed.
    res3 = log(conn, ctx.owner, ctx.site, ph=7.2, temp=24.56, notes="  spaced  ")
    assert res3["test"]["temp_c"] == 24.6
    assert res3["test"]["notes"] == "  spaced  "
    assert res3["alerts"] == []


def test_new_test_resolves_previous_active_water_alerts(conn, ctx):
    # First out-of-range test opens pH + ammonia alerts.
    first = log(conn, ctx.owner, ctx.site, ph=6.2, ammonia=0.5, nitrite=0.05)
    assert [a["code"] for a in first["alerts"]] == [
        "WATER_PH_OUT_OF_RANGE", "WATER_AMMONIA_OUT_OF_RANGE",
    ]
    first_alert_ids = [a["id"] for a in first["alerts"]]

    # Acknowledge the pH alert so we have one acknowledged, one open.
    with act_as(conn, ctx.owner):
        conn.execute("select public.ack_alert(%s)", (first["alerts"][0]["id"],))

    # A third water alert created by the RPC but with a non-water dedupe key
    # must not be resolved (only dedupe_key LIKE 'water:%' matches).
    manual_code_alert = new_alert(
        conn, ctx.site, code="WATER_PH_OUT_OF_RANGE",
        dedupe_key=f"manual:{uuid.uuid4()}", source="rpc",
    )
    # An unrelated device alert must not be resolved either.
    device_alert = new_alert(
        conn, ctx.site, code="LOW_RAIN_WATER",
        dedupe_key=f"device:x:{uuid.uuid4()}:LOW_RAIN_WATER",
    )
    # A water: key with a different code must not be resolved.
    other_code_alert = new_alert(
        conn, ctx.site, code="DHT_FAULT",
        dedupe_key=f"water:{uuid.uuid4()}:DHT_FAULT",
    )
    # An already-resolved water alert stays resolved with its original note.
    already = new_alert(conn, ctx.site, code="WATER_NITRITE_OUT_OF_RANGE",
                        status="resolved", dedupe_key=f"water:{uuid.uuid4()}:WATER_NITRITE_OUT_OF_RANGE")
    conn.execute(
        "update public.alerts set resolved_at = now() - interval '1 hour', "
        "resolution_note = 'original_note' where id = %s",
        (already["id"],),
    )
    already_before = rows_as_dicts(
        conn, "select * from public.alerts where id = %s", (already["id"],)
    )[0]

    # A new in-range test resolves the previous pH/ammonia alerts only.
    good = log(conn, ctx.operator, ctx.site, ph=7.2, ammonia=0.1, nitrite=0.05)
    assert good["alerts"] == []

    for alert_id in first_alert_ids:
        db = rows_as_dicts(conn, "select * from public.alerts where id = %s",
                           (alert_id,))[0]
        assert db["status"] == "resolved"
        assert db["resolved_at"] is not None
        assert db["resolution_note"] == "new_test_logged"

    for alert in (manual_code_alert, device_alert, other_code_alert):
        db = rows_as_dicts(conn, "select * from public.alerts where id = %s",
                           (alert["id"],))[0]
        assert db["status"] == "open", f"{alert['code']} should remain open"
        assert db["resolved_at"] is None

    already_after = rows_as_dicts(
        conn, "select * from public.alerts where id = %s", (already["id"],)
    )[0]
    assert already_after == already_before
    assert already_after["resolution_note"] == "original_note"

    # The next out-of-range test creates fresh alerts for the new test id.
    again = log(conn, ctx.owner, ctx.site, ph=9.0, ammonia=0.1, nitrite=0.05)
    assert [a["code"] for a in again["alerts"]] == ["WATER_PH_OUT_OF_RANGE"]
    assert again["alerts"][0]["dedupe_key"] == (
        f"water:{again['test']['id']}:WATER_PH_OUT_OF_RANGE"
    )
    assert again["alerts"][0]["id"] not in first_alert_ids


def test_resolution_stays_within_site(conn, ctx):
    org_b = new_org(conn, "Water Org Other")
    site_b = new_site(conn, org_b, "Water Site Other", is_demo=True)
    other_alert = new_alert(
        conn, site_b, code="WATER_PH_OUT_OF_RANGE",
        dedupe_key=f"water:{uuid.uuid4()}:WATER_PH_OUT_OF_RANGE",
    )
    log(conn, ctx.owner, ctx.site, ph=7.2, ammonia=0.1, nitrite=0.05)
    row = conn.execute(
        "select status from public.alerts where id = %s", (other_alert["id"],)
    ).fetchone()
    assert row[0] == "open"
