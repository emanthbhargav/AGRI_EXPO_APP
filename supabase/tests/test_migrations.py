"""Schema / migration / privilege tests for the Farm Loop H0 database.

Covers WP-02 acceptance: migrations apply cleanly to a fresh DB, all H0 tables
exist, RLS is enabled on each, Realtime publication has the four tables,
helpers/RPCs are security definer with a fixed search_path and correct
EXECUTE privileges, and the key constraints/indexes from docs/05 §8 exist.
"""

from __future__ import annotations

import uuid

import psycopg
import pytest

from conftest import (
    add_org_member,
    add_site_member,
    new_org,
    new_site,
    new_user,
    rows_as_dicts,
)

H0_TABLES = {
    "orgs",
    "profiles",
    "org_members",
    "sites",
    "site_members",
    "devices",
    "device_configs",
    "device_state_latest",
    "commands",
    "alerts",
    "water_tests",
    "flow_calibrations",
    "trials",
    "trial_arms",
    "actuator_daily",
    "actuator_events",
}

H1_ONLY_TABLES = {
    "sensor_readings",
    "trial_observations",
    "maintenance_tasks",
    "maintenance_logs",
    "calibration_records",
    "audit_logs",
    "push_tokens",
    "water_quality_targets",
    "device_claim_codes",
    "firmware_releases",
    "subscriptions",
}

REALTIME_TABLES = {"device_state_latest", "alerts", "commands", "actuator_daily"}

HELPERS = {"is_site_member", "has_site_role", "is_org_member"}
RPCS = {"request_command", "ack_alert", "log_water_test", "get_trial_summary"}
H1_RPCS = {"update_device_config", "create_trial", "record_observation",
           "update_site_settings", "create_claim_code", "acknowledge_all"}


def test_migrations_apply_cleanly_to_fresh_db(make_fresh_db):
    dsn = make_fresh_db()
    with psycopg.connect(dsn, autocommit=True) as c:
        tables = {
            r[0]
            for r in c.execute(
                "select tablename from pg_tables where schemaname = 'public'"
            )
        }
        assert tables == H0_TABLES
        pub = {
            r[0]
            for r in c.execute(
                "select tablename from pg_publication_tables "
                "where pubname = 'supabase_realtime' and schemaname = 'public'"
            )
        }
        assert pub == REALTIME_TABLES


def test_all_h0_tables_exist_and_no_h1_tables(conn):
    tables = {
        r[0]
        for r in conn.execute(
            "select tablename from pg_tables where schemaname = 'public'"
        )
    }
    assert tables == H0_TABLES
    assert tables.isdisjoint(H1_ONLY_TABLES)


def test_rls_enabled_on_every_table(conn):
    rows = rows_as_dicts(
        conn,
        "select relname, relrowsecurity from pg_class "
        "where relnamespace = 'public'::regnamespace and relkind = 'r'",
    )
    rls = {r["relname"]: r["relrowsecurity"] for r in rows}
    assert set(rls) == H0_TABLES
    for table in sorted(H0_TABLES):
        assert rls[table] is True, f"RLS not enabled on {table}"


def test_realtime_publication_contains_exactly_four_tables(conn):
    tables = {
        r[0]
        for r in conn.execute(
            "select tablename from pg_publication_tables "
            "where pubname = 'supabase_realtime' and schemaname = 'public'"
        )
    }
    assert tables == REALTIME_TABLES


def test_helper_and_rpc_functions_are_security_definer_with_search_path(conn):
    rows = rows_as_dicts(
        conn,
        "select proname, prosecdef, provolatile, proconfig, "
        "       pg_get_function_identity_arguments(oid) as args "
        "from pg_proc where pronamespace = 'public'::regnamespace",
    )
    by_name = {r["proname"]: r for r in rows}
    for name in HELPERS | RPCS:
        assert name in by_name, f"missing function {name}"
        fn = by_name[name]
        assert fn["prosecdef"] is True, f"{name} must be security definer"
        config = fn["proconfig"] or []
        assert any(c.replace(" ", "") == "search_path=public,pg_temp" for c in config), (
            f"{name} must set search_path = public, pg_temp (got {config})"
        )
    for name in HELPERS:
        assert by_name[name]["provolatile"] == "s", f"{name} should be stable"
    assert by_name["get_trial_summary"]["provolatile"] == "s"
    # No H1 RPCs slipped in.
    assert H1_RPCS.isdisjoint(set(by_name))

    # Exact contract signatures (argument types, in order).
    assert by_name["request_command"]["args"] == "p_cmd_id uuid, p_device_id text, p_type text, p_target text, p_params jsonb"
    assert by_name["ack_alert"]["args"] == "p_alert_id uuid"
    assert by_name["log_water_test"]["args"] == (
        "p_site_id uuid, p_tested_at timestamp with time zone, p_ph numeric, "
        "p_ammonia_ppm numeric, p_nitrite_ppm numeric, p_temp_c numeric, p_notes text"
    )
    assert by_name["get_trial_summary"]["args"] == "p_trial_id uuid"
    assert by_name["is_site_member"]["args"] == "p_site uuid"
    assert by_name["has_site_role"]["args"] == "p_site uuid, p_roles text[]"
    assert by_name["is_org_member"]["args"] == "p_org uuid"


def test_function_execute_privileges(conn):
    names = sorted(HELPERS | RPCS)
    rows = rows_as_dicts(
        conn,
        "select p.proname, "
        "       has_function_privilege('anon', p.oid, 'execute') as anon_exec, "
        "       has_function_privilege('authenticated', p.oid, 'execute') as auth_exec, "
        "       exists (select 1 from aclexplode(coalesce(p.proacl, "
        "           acldefault('f', p.proowner))) a "
        "         where a.grantee = 0 and a.privilege_type = 'EXECUTE') as public_exec "
        "from pg_proc p where p.pronamespace = 'public'::regnamespace "
        "  and p.proname = any(%s)",
        (names,),
    )
    assert {fn["proname"] for fn in rows} == set(names)
    for fn in rows:
        assert fn["public_exec"] is False, f"PUBLIC can execute {fn['proname']}"
        assert fn["anon_exec"] is False, f"anon can execute {fn['proname']}"
        assert fn["auth_exec"] is True, f"authenticated cannot execute {fn['proname']}"


def test_table_privileges(conn):
    for table in sorted(H0_TABLES):
        row = conn.execute(
            "select "
            " has_table_privilege('anon', %s, 'select') as anon_sel, "
            " has_table_privilege('anon', %s, 'insert') as anon_ins, "
            " has_table_privilege('anon', %s, 'update') as anon_upd, "
            " has_table_privilege('anon', %s, 'delete') as anon_del, "
            " has_table_privilege('authenticated', %s, 'select') as auth_sel, "
            " has_table_privilege('authenticated', %s, 'insert') as auth_ins, "
            " has_table_privilege('authenticated', %s, 'update') as auth_upd, "
            " has_table_privilege('authenticated', %s, 'delete') as auth_del",
            (table,) * 8,
        ).fetchone()
        assert row == (False, False, False, False, True, False, False, False), (
            f"unexpected privileges on {table}: {row}"
        )
        assert conn.execute(
            "select has_table_privilege('service_role', %s, 'select')", (table,)
        ).fetchone()[0] is True

    seq = conn.execute(
        "select has_sequence_privilege('anon', 'public.actuator_events_id_seq', 'usage'), "
        "       has_sequence_privilege('authenticated', 'public.actuator_events_id_seq', 'usage')"
    ).fetchone()
    assert seq == (False, False)


def test_alerts_partial_unique_index_behavior(conn):
    idx = rows_as_dicts(
        conn,
        "select indexname, indexdef from pg_indexes "
        "where schemaname = 'public' and tablename = 'alerts'",
    )
    active = [
        i for i in idx
        if "UNIQUE" in i["indexdef"].upper() and "dedupe_key" in i["indexdef"]
        and "WHERE" in i["indexdef"].upper() and "resolved" in i["indexdef"]
    ]
    assert len(active) == 1, f"partial unique alert index not found: {idx}"

    org = new_org(conn, "Alert Index Org")
    site = new_site(conn, org)
    key = f"test:{uuid.uuid4()}"
    first = conn.execute(
        "insert into public.alerts (site_id, code, severity, status, source, dedupe_key) "
        "values (%s, 'LOW_RAIN_WATER', 'critical', 'open', 'simulator', %s) returning id",
        (site, key),
    ).fetchone()[0]

    # Second non-resolved row with the same dedupe key is rejected.
    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute(
            "insert into public.alerts (site_id, code, severity, status, source, dedupe_key) "
            "values (%s, 'LOW_RAIN_WATER', 'critical', 'acknowledged', 'simulator', %s)",
            (site, key),
        )

    # Once resolved, a new active alert with the same key is allowed.
    conn.execute(
        "update public.alerts set status = 'resolved', resolved_at = now() where id = %s",
        (first,),
    )
    second = conn.execute(
        "insert into public.alerts (site_id, code, severity, status, source, dedupe_key) "
        "values (%s, 'LOW_RAIN_WATER', 'critical', 'open', 'simulator', %s) returning id",
        (site, key),
    ).fetchone()[0]

    # Multiple resolved rows may share the dedupe key.
    conn.execute("update public.alerts set status = 'resolved' where id = %s", (second,))
    conn.execute(
        "insert into public.alerts (site_id, code, severity, status, source, dedupe_key, resolved_at) "
        "values (%s, 'LOW_RAIN_WATER', 'critical', 'resolved', 'simulator', %s, now())",
        (site, key),
    )
    count = conn.execute(
        "select count(*) from public.alerts where site_id = %s and dedupe_key = %s",
        (site, key),
    ).fetchone()[0]
    assert count == 3

    # Same dedupe key in another site is independent.
    org2 = new_org(conn, "Alert Index Org 2")
    site2 = new_site(conn, org2)
    conn.execute(
        "insert into public.alerts (site_id, code, severity, status, source, dedupe_key) "
        "values (%s, 'LOW_RAIN_WATER', 'critical', 'open', 'simulator', %s)",
        (site2, key),
    )


def test_required_indexes(conn):
    def has_index(table: str, fragments: list[str]) -> bool:
        rows = rows_as_dicts(
            conn,
            "select indexdef from pg_indexes where schemaname = 'public' and tablename = %s",
            (table,),
        )
        for row in rows:
            d = row["indexdef"]
            if all(f in d for f in fragments):
                return True
        return False

    assert has_index("commands", ["(status, expires_at)"])
    assert has_index("commands", ["(site_id, issued_at DESC)"])
    assert has_index("water_tests", ["(site_id, tested_at DESC)"])
    assert has_index("actuator_events", ["(site_id, ts DESC)"])
    assert has_index("flow_calibrations", ["(site_id, zone, measured_at DESC)"])


def test_key_check_constraints(conn):
    org = new_org(conn, "Constraints Org")
    owner = new_user(conn, "constraints-owner")
    add_org_member(conn, org, owner)
    site = new_site(conn, org)
    add_site_member(conn, site, owner, "owner")
    device = f"c-{uuid.uuid4().hex[:10]}"
    conn.execute(
        "insert into public.devices (id, site_id, name) values (%s, %s, 'Dev')",
        (device, site),
    )

    def assert_check(sql: str, params: tuple = ()) -> None:
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(sql, params)

    # sites enums
    assert_check(
        "insert into public.sites (org_id, name, locale_default) values (%s, 'X', 'fr')",
        (org,),
    )
    assert_check(
        "insert into public.sites (org_id, name, livestock_mode) values (%s, 'X', 'fish')",
        (org,),
    )
    # org_members / site_members role enums
    assert_check(
        "insert into public.org_members (org_id, user_id, role) values (%s, %s, 'boss')",
        (org, owner),
    )
    assert_check(
        "insert into public.site_members (site_id, user_id, role) values (%s, %s, 'admin')",
        (site, owner),
    )
    # device id slug + enums
    assert_check(
        "insert into public.devices (id, site_id, name) values ('Bad_ID', %s, 'Dev')",
        (site,),
    )
    assert_check(
        "insert into public.devices (id, site_id, name, source) values ('ok-slug', %s, 'Dev', 'cloud')",
        (site,),
    )
    # device_state_latest source
    assert_check(
        "insert into public.device_state_latest (device_id, site_id, source, state) "
        "values (%s, %s, 'seed', '{}'::jsonb)",
        (device, site),
    )
    # commands status
    assert_check(
        "insert into public.commands (site_id, device_id, type, status, issued_by, expires_at) "
        "values (%s, %s, 'stop_irrigation', 'running', %s, now())",
        (site, device, owner),
    )
    # alerts enums
    assert_check(
        "insert into public.alerts (site_id, code, severity, source, dedupe_key) "
        "values (%s, 'X', 'fatal', 'worker', 'k1')",
        (site,),
    )
    assert_check(
        "insert into public.alerts (site_id, code, severity, source, dedupe_key) "
        "values (%s, 'X', 'warning', 'app', 'k2')",
        (site,),
    )
    assert_check(
        "insert into public.alerts (site_id, code, severity, source, dedupe_key, status) "
        "values (%s, 'X', 'warning', 'worker', 'k3', 'closed')",
        (site,),
    )
    # water_tests ranges + notes length
    wt = (
        "insert into public.water_tests "
        "(site_id, tested_at, ph, ammonia_ppm, nitrite_ppm, temp_c, notes, created_by) "
        "values (%s, now(), %s, %s, %s, %s, %s, %s)"
    )
    assert_check(wt, (site, 14.01, 0.1, 0.1, None, None, owner))
    assert_check(wt, (site, 7.0, 8.01, 0.1, None, None, owner))
    assert_check(wt, (site, 7.0, 0.1, 5.01, None, None, owner))
    assert_check(wt, (site, -0.01, 0.1, 0.1, None, None, owner))
    assert_check(wt, (site, 7.0, 0.1, 0.1, 45.1, None, owner))
    assert_check(wt, (site, 7.0, 0.1, 0.1, None, "x" * 501, owner))
    # valid boundary row inserts cleanly (then clean up)
    row = conn.execute(wt + " returning id", (site, 0, 0, 0, 0, "a" * 500, owner)).fetchone()
    conn.execute("delete from public.water_tests where id = %s", (row[0],))
    # flow calibrations
    assert_check(
        "insert into public.flow_calibrations (site_id, zone, l_per_min, measured_at) "
        "values (%s, 5, 0.8, now())",
        (site,),
    )
    assert_check(
        "insert into public.flow_calibrations (site_id, zone, l_per_min, measured_at) "
        "values (%s, 1, 20.001, now())",
        (site,),
    )
    assert_check(
        "insert into public.flow_calibrations (site_id, zone, l_per_min, measured_at) "
        "values (%s, 1, 0, now())",
        (site,),
    )
    # trials + trial_arms
    assert_check(
        "insert into public.trials (site_id, name, start_date, status) "
        "values (%s, 'T', current_date, 'paused')",
        (site,),
    )
    assert_check(
        "insert into public.trials (site_id, name, start_date, end_date) "
        "values (%s, 'T', current_date, current_date - 1)",
        (site,),
    )
    trial = conn.execute(
        "insert into public.trials (site_id, name, start_date) "
        "values (%s, 'T', current_date) returning id",
        (site,),
    ).fetchone()[0]
    assert_check(
        "insert into public.trial_arms (trial_id, arm, zone, flow_lpm) "
        "values (%s, 'control', 1, 0.8)",
        (trial,),
    )
    assert_check(
        "insert into public.trial_arms (trial_id, arm, zone, flow_lpm) "
        "values (%s, 'fixed', 0, 0.8)",
        (trial,),
    )
    assert_check(
        "insert into public.trial_arms (trial_id, arm, zone, flow_lpm) "
        "values (%s, 'fixed', 1, 0)",
        (trial,),
    )
    # actuator_daily + actuator_events
    assert_check(
        "insert into public.actuator_daily (site_id, device_id, day, actuator, runtime_s) "
        "values (%s, %s, current_date, 'irrigation.zone.1', -1)",
        (site, device),
    )
    assert_check(
        "insert into public.actuator_daily (site_id, device_id, day, actuator, source) "
        "values (%s, %s, current_date, 'irrigation.zone.1', 'cloud')",
        (site, device),
    )
    assert_check(
        "insert into public.actuator_events (event_id, site_id, device_id, ts, actuator, action) "
        "values (%s, %s, %s, now(), 'mist', 'paused')",
        (str(uuid.uuid4()), site, device),
    )
