"""RLS two-tenant isolation, direct-write denial, anon denial, and RPC role tests.

docs/05 §2, §8.4; docs/06 WP-02 acceptance; contract CT-13/CT-14.
"""

from __future__ import annotations

import uuid

import psycopg
import pytest

from conftest import (
    act_as,
    add_org_member,
    add_site_member,
    call_expect_fl,
    new_device,
    new_org,
    new_site,
    new_user,
    rows_as_dicts,
)

# Unique-row key expression per table (used to compare visible row sets).
TABLE_KEY_SQL = {
    "orgs": "id::text",
    "profiles": "id::text",
    "org_members": "org_id::text || ':' || user_id::text",
    "sites": "id::text",
    "site_members": "site_id::text || ':' || user_id::text",
    "devices": "id",
    "device_configs": "device_id",
    "device_state_latest": "device_id",
    "commands": "id::text",
    "alerts": "id::text",
    "water_tests": "id::text",
    "flow_calibrations": "id::text",
    "trials": "id::text",
    "trial_arms": "trial_id::text || ':' || arm",
    "actuator_daily":
        "site_id::text || ':' || device_id || ':' || day::text || ':' || actuator",
    "actuator_events": "event_id",
}

TABLES = sorted(TABLE_KEY_SQL)

# A non-generated column per table for UPDATE privilege probes.
UPDATE_COL = {
    "orgs": "name",
    "profiles": "full_name",
    "org_members": "role",
    "sites": "name",
    "site_members": "role",
    "devices": "name",
    "device_configs": "config_version",
    "device_state_latest": "seq",
    "commands": "status",
    "alerts": "status",
    "water_tests": "notes",
    "flow_calibrations": "note",
    "trials": "name",
    "trial_arms": "zone",
    "actuator_daily": "runtime_s",
    "actuator_events": "runtime_s",
}


def _insert_tenant_rows(conn, *, suffix: str, owner: str, operator: str, viewer: str):
    """Insert org/site/domain rows for one tenant; return visible-key sets."""
    org = new_org(conn, f"Org {suffix}")
    add_org_member(conn, org, owner, "org_owner")
    add_org_member(conn, org, operator, "member")
    site = new_site(conn, org, f"Site {suffix}")
    add_site_member(conn, site, owner, "owner")
    add_site_member(conn, site, operator, "operator")
    add_site_member(conn, site, viewer, "viewer")
    device = new_device(conn, site, device_id=f"dev-{suffix}-{uuid.uuid4().hex[:6]}",
                        online=True)

    for uid in (owner, operator, viewer):
        conn.execute(
            "insert into public.profiles (id, full_name, locale) values (%s, %s, 'en')",
            (uid, f"User {uid[:8]}"),
        )

    conn.execute(
        "insert into public.device_configs "
        "(device_id, site_id, config_version, config, config_hash, updated_by) "
        "values (%s, %s, 1, '{}'::jsonb, 'aaaaaaaa', %s)",
        (device, site, owner),
    )
    conn.execute(
        "insert into public.device_state_latest "
        "(device_id, site_id, boot_id, seq, source, state) "
        "values (%s, %s, 'boot0001', 1, 'simulator', '{}'::jsonb)",
        (device, site),
    )
    cmd_id = str(uuid.uuid4())
    conn.execute(
        "insert into public.commands "
        "(id, site_id, device_id, type, status, issued_by, expires_at) "
        "values (%s, %s, %s, 'stop_irrigation', 'pending', %s, now() + interval '30 seconds')",
        (cmd_id, site, device, owner),
    )
    alert_id = str(uuid.uuid4())
    dedupe = f"device:{device}:LOW_RAIN_WATER"
    conn.execute(
        "insert into public.alerts "
        "(id, site_id, device_id, code, severity, status, source, dedupe_key) "
        "values (%s, %s, %s, 'LOW_RAIN_WATER', 'critical', 'open', 'simulator', %s)",
        (alert_id, site, device, dedupe),
    )
    wt_id = str(uuid.uuid4())
    conn.execute(
        "insert into public.water_tests "
        "(id, site_id, tested_at, ph, ammonia_ppm, nitrite_ppm, temp_c, is_demo, created_by) "
        "values (%s, %s, now(), 7.2, 0.1, 0.05, 24.0, true, %s)",
        (wt_id, site, owner),
    )
    fc_id = str(uuid.uuid4())
    conn.execute(
        "insert into public.flow_calibrations "
        "(id, site_id, zone, l_per_min, measured_at, measured_by, is_demo) "
        "values (%s, %s, 1, 0.8, now(), %s, true)",
        (fc_id, site, owner),
    )
    trial_id = str(uuid.uuid4())
    conn.execute(
        "insert into public.trials "
        "(id, site_id, name, crop, start_date, end_date, status, is_demo, created_by) "
        "values (%s, %s, 'Trial', 'Spinach', current_date - 7, current_date + 7, "
        "        'running', true, %s)",
        (trial_id, site, owner),
    )
    conn.execute(
        "insert into public.trial_arms (trial_id, arm, zone, flow_lpm, schedule, thresholds) "
        "values (%s, 'fixed', 1, 0.8, '{}'::jsonb, null), "
        "       (%s, 'sensor', 2, 0.8, null, '{}'::jsonb)",
        (trial_id, trial_id),
    )
    conn.execute(
        "insert into public.actuator_daily "
        "(site_id, device_id, day, actuator, runtime_s, source) "
        "values (%s, %s, current_date, 'irrigation.zone.1', 105, 'seed')",
        (site, device),
    )
    event_id = str(uuid.uuid4())
    conn.execute(
        "insert into public.actuator_events "
        "(event_id, site_id, device_id, ts, actuator, action, source) "
        "values (%s, %s, %s, now(), 'irrigation.zone.1', 'started', 'simulator')",
        (event_id, site, device),
    )

    org_keys = {org}
    org_member_keys = {f"{org}:{owner}", f"{org}:{operator}"}
    site_keys = {site}
    site_member_keys = {f"{site}:{owner}", f"{site}:{operator}", f"{site}:{viewer}"}
    shared = {
        "orgs": org_keys,
        "org_members": org_member_keys,
        "sites": site_keys,
        "site_members": site_member_keys,
        "devices": {device},
        "device_configs": {device},
        "device_state_latest": {device},
        "commands": {cmd_id},
        "alerts": {alert_id},
        "water_tests": {wt_id},
        "flow_calibrations": {fc_id},
        "trials": {trial_id},
        "trial_arms": {f"{trial_id}:fixed", f"{trial_id}:sensor"},
        "actuator_daily": {f"{site}:{device}:{conn.execute('select current_date::text').fetchone()[0]}:irrigation.zone.1"},
        "actuator_events": {event_id},
    }
    return {
        "org": org,
        "site": site,
        "device": device,
        "command": cmd_id,
        "alert": alert_id,
        "water_test": wt_id,
        "trial": trial_id,
        "shared": shared,
        "owner": owner,
        "operator": operator,
        "viewer": viewer,
    }


@pytest.fixture
def world(conn):
    suffix_a = uuid.uuid4().hex[:8]
    suffix_b = uuid.uuid4().hex[:8]
    owner_a = new_user(conn, "owner-a")
    operator_a = new_user(conn, "operator-a")
    viewer_a = new_user(conn, "viewer-a")
    owner_b = new_user(conn, "owner-b")
    operator_b = new_user(conn, "operator-b")
    viewer_b = new_user(conn, "viewer-b")
    outsider = new_user(conn, "outsider")

    a = _insert_tenant_rows(conn, suffix=f"a{suffix_a}", owner=owner_a,
                            operator=operator_a, viewer=viewer_a)
    b = _insert_tenant_rows(conn, suffix=f"b{suffix_b}", owner=owner_b,
                            operator=operator_b, viewer=viewer_b)

    def expected_for_tenant(tenant: dict, user: str, org_access: bool) -> dict[str, set]:
        exp = {
            table: (set(tenant["shared"].get(table, ())))
            for table in TABLES
        }
        exp["profiles"] = {user}
        if not org_access:
            exp["orgs"] = set()
            exp["org_members"] = set()
        return exp

    return {
        "tenants": {"a": a, "b": b},
        "users": {
            "owner_a": owner_a,
            "operator_a": operator_a,
            "viewer_a": viewer_a,
            "owner_b": owner_b,
            "operator_b": operator_b,
            "viewer_b": viewer_b,
            "outsider": outsider,
        },
        "expected": {
            "owner_a": expected_for_tenant(a, owner_a, org_access=True),
            "operator_a": expected_for_tenant(a, operator_a, org_access=True),
            "viewer_a": expected_for_tenant(a, viewer_a, org_access=False),
            "owner_b": expected_for_tenant(b, owner_b, org_access=True),
            "operator_b": expected_for_tenant(b, operator_b, org_access=True),
            "viewer_b": expected_for_tenant(b, viewer_b, org_access=False),
            "outsider": {table: set() for table in TABLES},
        },
    }


def _visible_keys(conn, user_id, table: str) -> set[str]:
    with act_as(conn, user_id):
        rows = conn.execute(
            f"select {TABLE_KEY_SQL[table]} from public.{table}"
        ).fetchall()
    return {str(r[0]) for r in rows}


@pytest.mark.parametrize(
    "user_key", ["owner_a", "operator_a", "viewer_a", "owner_b", "operator_b", "viewer_b"]
)
def test_members_see_only_their_tenant_rows(conn, world, user_key):
    uid = world["users"][user_key]
    expected = world["expected"][user_key]
    for table in TABLES:
        visible = _visible_keys(conn, uid, table)
        assert visible == expected[table], (
            f"{user_key} on {table}: visible={sorted(visible)} expected={sorted(expected[table])}"
        )


def test_outsider_sees_zero_rows_on_every_table(conn, world):
    outsider = world["users"]["outsider"]
    for table in TABLES:
        keys = _visible_keys(conn, outsider, table)
        assert keys == set(), f"outsider saw rows in {table}: {sorted(keys)}"


def test_tenant_b_never_sees_tenant_a_rows(conn, world):
    a = world["tenants"]["a"]
    b = world["tenants"]["b"]
    owner_b = world["users"]["owner_b"]
    owner_a = world["users"]["owner_a"]
    domain_tables = (
        "devices", "device_configs", "device_state_latest", "commands", "alerts",
        "water_tests", "flow_calibrations", "trials", "trial_arms",
        "actuator_daily", "actuator_events",
    )
    for table in domain_tables:
        visible_b = _visible_keys(conn, owner_b, table)
        assert visible_b == b["shared"][table], f"owner_b on {table}"
        assert visible_b.isdisjoint(a["shared"][table]), f"cross-tenant leak on {table}"
    # Owner A cannot see tenant B's alert, trial, device, or site rows either.
    assert b["alert"] not in _visible_keys(conn, owner_a, "alerts")
    assert b["trial"] not in _visible_keys(conn, owner_a, "trials")
    assert b["device"] not in _visible_keys(conn, owner_a, "devices")
    assert b["site"] not in _visible_keys(conn, owner_a, "sites")


@pytest.mark.parametrize(
    "user_key", ["owner_a", "operator_a", "viewer_a", "owner_b", "outsider"]
)
def test_direct_insert_update_delete_denied_on_every_table(conn, world, user_key):
    uid = world["users"][user_key]
    for table in TABLES:
        statements = [
            # INSERT ... SELECT WHERE false: privilege is checked even for 0 rows.
            (f"insert into public.{table} select * from public.{table} where false", ()),
            (f"update public.{table} set {UPDATE_COL[table]} = {UPDATE_COL[table]} where false", ()),
            (f"delete from public.{table} where false", ()),
        ]
        for sql_text, params in statements:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                with act_as(conn, uid):
                    conn.execute(sql_text, params)
    # Nothing was mutated.
    alert_a = world["tenants"]["a"]["alert"]
    status = conn.execute(
        "select status from public.alerts where id = %s", (alert_a,)
    ).fetchone()[0]
    assert status == "open"


def test_anon_cannot_select_or_call_anything(conn, world):
    device = world["tenants"]["a"]["device"]
    site = world["tenants"]["a"]["site"]
    alert = world["tenants"]["a"]["alert"]
    trial = world["tenants"]["a"]["trial"]

    for table in TABLES:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with act_as(conn, None, role="anon"):
                conn.execute(f"select 1 from public.{table} limit 0")

    rpc_calls = [
        ("select * from public.request_command(%s, %s, 'stop_irrigation', null, '{}'::jsonb)",
         (str(uuid.uuid4()), device)),
        ("select * from public.ack_alert(%s)", (alert,)),
        ("select public.log_water_test(%s, now(), 7.2, 0.1, 0.05)", (site,)),
        ("select public.get_trial_summary(%s)", (trial,)),
    ]
    for sql_text, params in rpc_calls:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with act_as(conn, None, role="anon"):
                conn.execute(sql_text, params)

    # Sanity: no water test was created by the denied anon attempts.
    assert conn.execute(
        "select count(*) from public.water_tests where id = %s", (world["tenants"]["a"]["water_test"],)
    ).fetchone()[0] == 1


def test_request_command_denies_outsider_viewer_and_other_tenant(conn, world):
    device = world["tenants"]["a"]["device"]
    sql_text = "select * from public.request_command(%s, %s, 'stop_irrigation', null, '{}'::jsonb)"
    before = conn.execute("select count(*) from public.commands").fetchone()[0]

    call_expect_fl(conn, world["users"]["outsider"], "FORBIDDEN",
                   sql_text, (str(uuid.uuid4()), device))
    call_expect_fl(conn, world["users"]["viewer_a"], "FORBIDDEN",
                   sql_text, (str(uuid.uuid4()), device))
    call_expect_fl(conn, world["users"]["owner_b"], "FORBIDDEN",
                   sql_text, (str(uuid.uuid4()), device))

    # Outsider gets the same FORBIDDEN for an existing and a missing device:
    # no existence oracle.
    call_expect_fl(conn, world["users"]["outsider"], "FORBIDDEN",
                   sql_text, (str(uuid.uuid4()), "no-such-device"))
    # An owner/operator of another site gets NOT_FOUND for a missing device.
    call_expect_fl(conn, world["users"]["owner_b"], "NOT_FOUND",
                   sql_text, (str(uuid.uuid4()), "no-such-device"))

    after = conn.execute("select count(*) from public.commands").fetchone()[0]
    assert after == before, "denied RPC calls must not create commands"

    # The operator of site A succeeds.
    cmd = str(uuid.uuid4())
    with act_as(conn, world["users"]["operator_a"]):
        row = conn.execute(sql_text, (cmd, device)).fetchone()
    assert row is not None


def test_ack_alert_denies_outsider_and_viewer(conn, world):
    alert = world["tenants"]["a"]["alert"]
    sql_text = "select * from public.ack_alert(%s)"

    call_expect_fl(conn, world["users"]["outsider"], "NOT_FOUND", sql_text, (alert,))
    call_expect_fl(conn, world["users"]["owner_b"], "NOT_FOUND", sql_text, (alert,))
    call_expect_fl(conn, world["users"]["viewer_a"], "FORBIDDEN", sql_text, (alert,))

    row = conn.execute(
        "select status, acknowledged_by from public.alerts where id = %s", (alert,)
    ).fetchone()
    assert row == ("open", None)

    # Operator succeeds; viewer is still forbidden afterwards.
    with act_as(conn, world["users"]["operator_a"]):
        acked = rows_as_dicts(conn, "select * from public.ack_alert(%s)", (alert,))[0]
    assert acked["status"] == "acknowledged"
    assert str(acked["acknowledged_by"]) == world["users"]["operator_a"]
    call_expect_fl(conn, world["users"]["viewer_a"], "FORBIDDEN", sql_text, (alert,))


def test_log_water_test_denies_outsider_viewer_and_other_tenant(conn, world):
    site = world["tenants"]["a"]["site"]
    sql_text = "select public.log_water_test(%s, now(), 7.2, 0.1, 0.05)"
    before = conn.execute(
        "select count(*) from public.water_tests where site_id = %s", (site,)
    ).fetchone()[0]

    call_expect_fl(conn, world["users"]["outsider"], "FORBIDDEN", sql_text, (site,))
    call_expect_fl(conn, world["users"]["viewer_a"], "FORBIDDEN", sql_text, (site,))
    call_expect_fl(conn, world["users"]["owner_b"], "FORBIDDEN", sql_text, (site,))

    # Nonexistent site yields the same FORBIDDEN for outsiders (no leak).
    call_expect_fl(conn, world["users"]["outsider"], "FORBIDDEN", sql_text,
                   (str(uuid.uuid4()),))
    call_expect_fl(conn, world["users"]["owner_b"], "FORBIDDEN", sql_text,
                   (str(uuid.uuid4()),))

    after = conn.execute(
        "select count(*) from public.water_tests where site_id = %s", (site,)
    ).fetchone()[0]
    assert after == before

    # Site A operator succeeds.
    with act_as(conn, world["users"]["operator_a"]):
        res = conn.execute(sql_text, (site,)).fetchone()[0]
    assert res["test"]["site_id"] == site


def test_get_trial_summary_membership_and_viewer_read(conn, world):
    trial_a = world["tenants"]["a"]["trial"]
    trial_b = world["tenants"]["b"]["trial"]
    sql_text = "select public.get_trial_summary(%s)"

    outsider = world["users"]["outsider"]
    viewer_a = world["users"]["viewer_a"]
    owner_a = world["users"]["owner_a"]
    owner_b = world["users"]["owner_b"]

    call_expect_fl(conn, outsider, "NOT_FOUND", sql_text, (trial_a,))
    call_expect_fl(conn, owner_b, "NOT_FOUND", sql_text, (trial_a,))
    call_expect_fl(conn, outsider, "NOT_FOUND", sql_text, (str(uuid.uuid4()),))
    call_expect_fl(conn, owner_a, "NOT_FOUND", sql_text, (str(uuid.uuid4()),))

    # Viewer may read (read-only role); data belongs to its own site.
    with act_as(conn, viewer_a):
        summary = conn.execute(sql_text, (trial_a,)).fetchone()[0]
    assert summary["trial"]["id"] == trial_a
    assert summary["site_id"] == world["tenants"]["a"]["site"]

    # Owner A sees A's trial, owner B sees B's trial, and never the other.
    with act_as(conn, owner_a):
        assert conn.execute(sql_text, (trial_a,)).fetchone()[0]["trial"]["id"] == trial_a
    with act_as(conn, owner_b):
        assert conn.execute(sql_text, (trial_b,)).fetchone()[0]["trial"]["id"] == trial_b
    call_expect_fl(conn, owner_b, "NOT_FOUND", sql_text, (trial_a,))
    call_expect_fl(conn, owner_a, "NOT_FOUND", sql_text, (trial_b,))
