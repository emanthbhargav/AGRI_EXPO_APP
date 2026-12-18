"""request_command RPC tests (docs/05 §7, §8.5; docs/06 WP-02)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from psycopg.types.json import Jsonb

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

IRRIGATION_TARGETS = [f"irrigation.zone.{z}" for z in range(1, 5)]
RUN_TARGETS = IRRIGATION_TARGETS + ["mist"]


@pytest.fixture
def ctx(conn):
    org = new_org(conn, "Command Org")
    site = new_site(conn, org, "Command Site", livestock_mode="model")
    owner = new_user(conn, "cmd-owner")
    operator = new_user(conn, "cmd-operator")
    viewer = new_user(conn, "cmd-viewer")
    outsider = new_user(conn, "cmd-outsider")
    add_org_member(conn, org, owner, "org_owner")
    add_site_member(conn, site, owner, "owner")
    add_site_member(conn, site, operator, "operator")
    add_site_member(conn, site, viewer, "viewer")
    device = new_device(conn, site, online=True,
                        last_seen_at=datetime.now(timezone.utc))
    return SimpleNamespace(
        org=org, site=site, owner=owner, operator=operator, viewer=viewer,
        outsider=outsider, device=device,
    )


def _params(params):
    return None if params is None else Jsonb(params)


def call_cmd(conn, uid, device_id, type_, target, params, cmd_id=None):
    cmd_id = str(cmd_id or uuid.uuid4())
    with act_as(conn, uid):
        return rows_as_dicts(
            conn,
            "select * from public.request_command(%s, %s, %s, %s, %s::jsonb)",
            (cmd_id, device_id, type_, target, _params(params)),
        )[0]


def expect_cmd_error(conn, ctx, code, type_, target, params, *,
                     uid=None, device_id=None, cmd_id=None):
    uid = uid if uid is not None else ctx.owner
    device_id = device_id if device_id is not None else ctx.device
    cmd_id = str(cmd_id or uuid.uuid4())
    return call_expect_fl(
        conn, uid, code,
        "select * from public.request_command(%s, %s, %s, %s, %s::jsonb)",
        (cmd_id, device_id, type_, target, _params(params)),
    )


def command_count(conn, site=None) -> int:
    if site is None:
        return conn.execute("select count(*) from public.commands").fetchone()[0]
    return conn.execute(
        "select count(*) from public.commands where site_id = %s", (site,)
    ).fetchone()[0]


# ---------------------------------------------------------------------------
# Happy paths, roles, TTL
# ---------------------------------------------------------------------------


def test_owner_run_actuator_success_and_shape(conn, ctx):
    cmd_id = str(uuid.uuid4())
    row = call_cmd(conn, ctx.owner, ctx.device, "run_actuator",
                   "irrigation.zone.1", {"duration_s": 30}, cmd_id=cmd_id)
    assert str(row["id"]) == cmd_id
    assert str(row["site_id"]) == ctx.site
    assert row["device_id"] == ctx.device
    assert row["type"] == "run_actuator"
    assert row["target"] == "irrigation.zone.1"
    assert row["params"] == {"duration_s": 30}
    assert row["status"] == "pending"
    assert row["reason_code"] is None
    assert str(row["issued_by"]) == ctx.owner
    assert row["sent_at"] is None and row["acked_at"] is None and row["completed_at"] is None
    assert row["expires_at"] - row["issued_at"] == timedelta(seconds=30)

    db_row = rows_as_dicts(conn, "select * from public.commands where id = %s", (cmd_id,))
    assert len(db_row) == 1
    assert db_row[0]["status"] == "pending"
    assert str(db_row[0]["issued_by"]) == ctx.owner
    # issued_at / expires_at come from the same now(); exactly 30 s apart in DB.
    delta = conn.execute(
        "select expires_at - issued_at from public.commands where id = %s", (cmd_id,)
    ).fetchone()[0]
    assert delta == timedelta(seconds=30)
    # issued_at is close to the database clock.
    age = conn.execute(
        "select now() - issued_at from public.commands where id = %s", (cmd_id,)
    ).fetchone()[0]
    assert timedelta(seconds=0) <= age < timedelta(seconds=5)
    assert isinstance(row["issued_at"], datetime)


def test_operator_can_issue_commands(conn, ctx):
    row = call_cmd(conn, ctx.operator, ctx.device, "set_mode", None, {"mode": "MANUAL"})
    assert str(row["issued_by"]) == ctx.operator
    assert row["status"] == "pending"
    assert row["type"] == "set_mode"
    assert row["params"] == {"mode": "MANUAL"}
    assert row["target"] is None


def test_viewer_and_outsider_denied_without_rows(conn, ctx):
    before = command_count(conn, ctx.site)
    expect_cmd_error(conn, ctx, "FORBIDDEN", "run_actuator", "irrigation.zone.1",
                     {"duration_s": 10}, uid=ctx.viewer)
    expect_cmd_error(conn, ctx, "FORBIDDEN", "stop_irrigation", None, {},
                     uid=ctx.viewer)
    expect_cmd_error(conn, ctx, "FORBIDDEN", "run_actuator", "irrigation.zone.1",
                     {"duration_s": 10}, uid=ctx.outsider)
    # Outsider gets the same FORBIDDEN for an unknown device id (no oracle).
    expect_cmd_error(conn, ctx, "FORBIDDEN", "run_actuator", "irrigation.zone.1",
                     {"duration_s": 10}, uid=ctx.outsider,
                     device_id="missing-device-xyz")
    assert command_count(conn, ctx.site) == before


def test_missing_device_not_found_for_site_operator(conn, ctx):
    before = command_count(conn, ctx.site)
    expect_cmd_error(conn, ctx, "NOT_FOUND", "stop_irrigation", None, {},
                     device_id="missing-device-xyz")
    expect_cmd_error(conn, ctx, "NOT_FOUND", "stop_irrigation", None, {},
                     uid=ctx.operator, device_id="missing-device-xyz")
    assert command_count(conn, ctx.site) == before


# ---------------------------------------------------------------------------
# Idempotency / conflict
# ---------------------------------------------------------------------------


def test_duplicate_cmd_id_same_issuer_device_is_idempotent(conn, ctx):
    cmd_id = str(uuid.uuid4())
    first = call_cmd(conn, ctx.owner, ctx.device, "run_actuator",
                     "irrigation.zone.2", {"duration_s": 30}, cmd_id=cmd_id)
    # Replay with a different payload still returns the original row unchanged.
    second = call_cmd(conn, ctx.owner, ctx.device, "stop_irrigation", None, {},
                      cmd_id=cmd_id)
    assert second == first
    assert conn.execute(
        "select count(*) from public.commands where id = %s", (cmd_id,)
    ).fetchone()[0] == 1

    # Replay still returns the existing row after it reached a terminal state
    # and even if the device went offline in the meantime.
    conn.execute(
        "update public.commands set status = 'completed', completed_at = now() "
        "where id = %s",
        (cmd_id,),
    )
    conn.execute(
        "update public.devices set online = false, last_seen_at = null where id = %s",
        (ctx.device,),
    )
    third = call_cmd(conn, ctx.owner, ctx.device, "run_actuator",
                     "irrigation.zone.2", {"duration_s": 30}, cmd_id=cmd_id)
    assert str(third["id"]) == cmd_id
    assert third["status"] == "completed"
    assert third["type"] == "run_actuator"
    assert conn.execute(
        "select count(*) from public.commands where id = %s", (cmd_id,)
    ).fetchone()[0] == 1


def test_duplicate_cmd_id_conflict_for_different_issuer_or_device(conn, ctx):
    cmd_id = str(uuid.uuid4())
    call_cmd(conn, ctx.owner, ctx.device, "stop_irrigation", None, {}, cmd_id=cmd_id)

    # Same cmd_id from a different issuer -> CONFLICT.
    expect_cmd_error(conn, ctx, "CONFLICT", "stop_irrigation", None, {},
                     uid=ctx.operator, cmd_id=cmd_id)
    assert conn.execute(
        "select count(*) from public.commands where id = %s", (cmd_id,)
    ).fetchone()[0] == 1

    # Same cmd_id from the same issuer but a different device -> CONFLICT.
    second_device = new_device(conn, ctx.site, online=True,
                               last_seen_at=datetime.now(timezone.utc))
    expect_cmd_error(conn, ctx, "CONFLICT", "stop_irrigation", None, {},
                     uid=ctx.owner, device_id=second_device, cmd_id=cmd_id)
    assert conn.execute(
        "select count(*) from public.commands where id = %s", (cmd_id,)
    ).fetchone()[0] == 1
    # The second device got no command row either.
    assert conn.execute(
        "select count(*) from public.commands where device_id = %s", (second_device,)
    ).fetchone()[0] == 0

    # Different cmd_id on the second device works for the same issuer.
    ok = call_cmd(conn, ctx.owner, second_device, "run_actuator",
                  "irrigation.zone.1", {"duration_s": 15})
    assert ok["device_id"] == second_device


# ---------------------------------------------------------------------------
# Device online / freshness
# ---------------------------------------------------------------------------


def test_device_offline_or_stale_rejected(conn, ctx):
    before = command_count(conn, ctx.site)

    # 1. online = false, recent last_seen_at
    conn.execute(
        "update public.devices set online = false, last_seen_at = now() where id = %s",
        (ctx.device,),
    )
    expect_cmd_error(conn, ctx, "DEVICE_OFFLINE", "stop_irrigation", None, {})

    # 2. online = true, last_seen_at NULL
    conn.execute(
        "update public.devices set online = true, last_seen_at = null where id = %s",
        (ctx.device,),
    )
    expect_cmd_error(conn, ctx, "DEVICE_OFFLINE", "stop_irrigation", None, {})

    # 3. online = true, stale by 91 s
    conn.execute(
        "update public.devices set online = true, "
        "last_seen_at = now() - interval '91 seconds' where id = %s",
        (ctx.device,),
    )
    expect_cmd_error(conn, ctx, "DEVICE_OFFLINE", "stop_irrigation", None, {})

    # 4. online = false AND stale
    conn.execute(
        "update public.devices set online = false, "
        "last_seen_at = now() - interval '500 seconds' where id = %s",
        (ctx.device,),
    )
    expect_cmd_error(conn, ctx, "DEVICE_OFFLINE", "stop_irrigation", None, {})

    assert command_count(conn, ctx.site) == before

    # Boundary: fresh within 90 s succeeds.
    conn.execute(
        "update public.devices set online = true, "
        "last_seen_at = now() - interval '89 seconds' where id = %s",
        (ctx.device,),
    )
    row = call_cmd(conn, ctx.owner, ctx.device, "stop_irrigation", None, {})
    assert row["status"] == "pending"

    conn.execute(
        "update public.devices set online = true, "
        "last_seen_at = now() - interval '5 seconds' where id = %s",
        (ctx.device,),
    )
    row = call_cmd(conn, ctx.owner, ctx.device, "stop_irrigation", None, {})
    assert row["status"] == "pending"


# ---------------------------------------------------------------------------
# Validation: all H0 types / targets / params / durations
# ---------------------------------------------------------------------------


def test_all_valid_h0_command_forms_accepted(conn, ctx):
    issued = []
    for mode in ("AUTO", "MANUAL", "MAINTENANCE"):
        row = call_cmd(conn, ctx.owner, ctx.device, "set_mode", None, {"mode": mode})
        assert row["params"] == {"mode": mode}
        issued.append(row["id"])

    for target in IRRIGATION_TARGETS:
        for duration in (5, 60):
            row = call_cmd(conn, ctx.owner, ctx.device, "run_actuator",
                           target, {"duration_s": duration})
            assert row["target"] == target
            assert row["params"] == {"duration_s": duration}
            assert row["params"] == {"duration_s": duration}
            issued.append(row["id"])

    for duration in (5, 30):
        row = call_cmd(conn, ctx.operator, ctx.device, "run_actuator",
                       "mist", {"duration_s": duration})
        assert row["target"] == "mist"
        issued.append(row["id"])

    for target in RUN_TARGETS:
        row = call_cmd(conn, ctx.owner, ctx.device, "stop_actuator", target, {})
        assert row["type"] == "stop_actuator"
        assert row["target"] == target
        assert row["params"] == {}
        issued.append(row["id"])

    for type_ in ("stop_irrigation", "enter_maintenance", "exit_maintenance"):
        row = call_cmd(conn, ctx.owner, ctx.device, type_, None, {})
        assert row["type"] == type_
        assert row["target"] is None and row["params"] == {}
        issued.append(row["id"])

    for type_, target in (("pause_aerator", "aerator"),
                          ("pause_return_pump", "return_pump")):
        for duration in (60, 600):
            row = call_cmd(conn, ctx.owner, ctx.device, type_, target,
                           {"duration_s": duration})
            assert row["type"] == type_ and row["target"] == target
            assert row["params"] == {"duration_s": duration}
            issued.append(row["id"])

    # NULL params object is treated as {} for commands that expect no params.
    row = call_cmd(conn, ctx.owner, ctx.device, "stop_irrigation", None, None)
    assert row["params"] == {}
    issued.append(row["id"])

    assert len(set(issued)) == len(issued)
    assert command_count(conn, ctx.site) == len(issued)


def test_run_actuator_duration_bounds_and_types(conn, ctx):
    before = command_count(conn, ctx.site)
    # irrigation: 5..60
    expect_cmd_error(conn, ctx, "INVALID_DURATION", "run_actuator",
                     "irrigation.zone.1", {"duration_s": 4})
    expect_cmd_error(conn, ctx, "INVALID_DURATION", "run_actuator",
                     "irrigation.zone.4", {"duration_s": 0})
    expect_cmd_error(conn, ctx, "INVALID_DURATION", "run_actuator",
                     "irrigation.zone.2", {"duration_s": -5})
    expect_cmd_error(conn, ctx, "DURATION_EXCEEDS_LIMIT", "run_actuator",
                     "irrigation.zone.1", {"duration_s": 61})
    expect_cmd_error(conn, ctx, "DURATION_EXCEEDS_LIMIT", "run_actuator",
                     "irrigation.zone.3", {"duration_s": 1000000000000})
    # mist: 5..30
    expect_cmd_error(conn, ctx, "INVALID_DURATION", "run_actuator",
                     "mist", {"duration_s": 4})
    expect_cmd_error(conn, ctx, "DURATION_EXCEEDS_LIMIT", "run_actuator",
                     "mist", {"duration_s": 31})
    expect_cmd_error(conn, ctx, "DURATION_EXCEEDS_LIMIT", "run_actuator",
                     "mist", {"duration_s": 61})
    # non-integer / wrong shape
    for bad_params in (
        {"duration_s": 30.5},
        {"duration_s": "30"},
        {"duration_s": None},
        {"duration_s": True},
        {"duration_s": [30]},
        {},
        {"duration": 30},
        {"duration_s": 30, "extra": 1},
        None,
    ):
        expect_cmd_error(conn, ctx, "INVALID_PARAMS", "run_actuator",
                         "irrigation.zone.1", bad_params)
    # non-object params
    expect_cmd_error(conn, ctx, "INVALID_PARAMS", "run_actuator",
                     "irrigation.zone.1", [30])
    assert command_count(conn, ctx.site) == before


def test_pause_duration_bounds(conn, ctx):
    before = command_count(conn, ctx.site)
    for type_, target in (("pause_aerator", "aerator"),
                          ("pause_return_pump", "return_pump")):
        expect_cmd_error(conn, ctx, "INVALID_DURATION", type_, target, {"duration_s": 59})
        expect_cmd_error(conn, ctx, "INVALID_DURATION", type_, target, {"duration_s": 0})
        expect_cmd_error(conn, ctx, "INVALID_DURATION", type_, target, {"duration_s": -1})
        expect_cmd_error(conn, ctx, "DURATION_EXCEEDS_LIMIT", type_, target, {"duration_s": 601})
        expect_cmd_error(conn, ctx, "DURATION_EXCEEDS_LIMIT", type_, target,
                         {"duration_s": 100000000000})
        for bad_params in (
            {"duration_s": 60.5},
            {"duration_s": "60"},
            {"duration_s": None},
            {},
            {"duration_s": 60, "extra": 1},
            None,
        ):
            expect_cmd_error(conn, ctx, "INVALID_PARAMS", type_, target, bad_params)
    assert command_count(conn, ctx.site) == before


def test_target_validation_for_every_type(conn, ctx):
    before = command_count(conn, ctx.site)

    # run_actuator / stop_actuator targets
    bad_targets = [None, "", "irrigation.zone.0", "irrigation.zone.5",
                   "irrigation.zone", "irrigation", "aerator", "return_pump",
                   "mist.1", "IRRIGATION.ZONE.1"]
    for bad in bad_targets:
        expect_cmd_error(conn, ctx, "INVALID_PARAMS", "run_actuator", bad,
                         {"duration_s": 10})
        expect_cmd_error(conn, ctx, "INVALID_PARAMS", "stop_actuator", bad, {})

    # pause targets
    for type_, good in (("pause_aerator", "aerator"),
                        ("pause_return_pump", "return_pump")):
        for bad in [None, "", "irrigation.zone.1", "mist",
                    "aerator " if good == "aerator" else "return_pump "]:
            expect_cmd_error(conn, ctx, "INVALID_PARAMS", type_, bad,
                             {"duration_s": 60})
    expect_cmd_error(conn, ctx, "INVALID_PARAMS", "pause_aerator",
                     "return_pump", {"duration_s": 60})
    expect_cmd_error(conn, ctx, "INVALID_PARAMS", "pause_return_pump",
                     "aerator", {"duration_s": 60})

    # set_mode target must be null
    expect_cmd_error(conn, ctx, "INVALID_PARAMS", "set_mode",
                     "irrigation.zone.1", {"mode": "AUTO"})

    # null-target commands reject non-null targets
    for type_ in ("stop_irrigation", "enter_maintenance", "exit_maintenance"):
        expect_cmd_error(conn, ctx, "INVALID_PARAMS", type_,
                         "irrigation.zone.1", {})
        expect_cmd_error(conn, ctx, "INVALID_PARAMS", type_,
                         "aerator", {})

    assert command_count(conn, ctx.site) == before


def test_params_validation_for_every_type(conn, ctx):
    before = command_count(conn, ctx.site)

    # set_mode modes
    for bad_params in (
        {"mode": "auto"},
        {"mode": "OFF"},
        {"mode": ""},
        {"mode": None},
        {"mode": 1},
        {},
        {"mode": "AUTO", "extra": True},
        None,
        ["AUTO"],
    ):
        expect_cmd_error(conn, ctx, "INVALID_PARAMS", "set_mode", None, bad_params)

    # no-param commands require {} (or null, which coalesces to {})
    for type_, target in (
        ("stop_actuator", "irrigation.zone.1"),
        ("stop_irrigation", None),
        ("enter_maintenance", None),
        ("exit_maintenance", None),
    ):
        for bad_params in ({"x": 1}, {"duration_s": 5}, {"mode": "AUTO"}):
            expect_cmd_error(conn, ctx, "INVALID_PARAMS", type_, target, bad_params)

    # unknown / H1 / malformed types
    for bad_type in ("resume_aerator", "resume_return_pump", "pause_pump",
                     "SET_MODE", "run", "", None):
        expect_cmd_error(conn, ctx, "INVALID_PARAMS", bad_type, None, {})

    # non-object params on a no-param command
    for bad_params in ([1, 2], "auto", 5, True):
        expect_cmd_error(conn, ctx, "INVALID_PARAMS", "stop_irrigation", None,
                         bad_params)

    assert command_count(conn, ctx.site) == before


# ---------------------------------------------------------------------------
# Livestock protection
# ---------------------------------------------------------------------------


def test_pause_commands_rejected_when_livestock_mode_live(conn, ctx):
    conn.execute(
        "update public.sites set livestock_mode = 'live' where id = %s", (ctx.site,)
    )
    before = command_count(conn, ctx.site)

    expect_cmd_error(conn, ctx, "LIVESTOCK_PROTECTED", "pause_aerator",
                     "aerator", {"duration_s": 60})
    expect_cmd_error(conn, ctx, "LIVESTOCK_PROTECTED", "pause_aerator",
                     "aerator", {"duration_s": 600}, uid=ctx.operator)
    expect_cmd_error(conn, ctx, "LIVESTOCK_PROTECTED", "pause_return_pump",
                     "return_pump", {"duration_s": 120})
    expect_cmd_error(conn, ctx, "LIVESTOCK_PROTECTED", "pause_return_pump",
                     "return_pump", {"duration_s": 600}, uid=ctx.operator)
    assert command_count(conn, ctx.site) == before

    # Other commands are not blocked by livestock_mode at the RPC layer.
    row = call_cmd(conn, ctx.owner, ctx.device, "run_actuator",
                   "irrigation.zone.1", {"duration_s": 10})
    assert row["status"] == "pending"
    row = call_cmd(conn, ctx.owner, ctx.device, "enter_maintenance", None, {})
    assert row["status"] == "pending"
    assert command_count(conn, ctx.site) == before + 2
