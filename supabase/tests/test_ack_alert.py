"""ack_alert RPC tests (docs/05 §8.5, §10.6)."""

from __future__ import annotations

import uuid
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

ACK_SQL = "select * from public.ack_alert(%s)"


@pytest.fixture
def ctx(conn):
    org = new_org(conn, "Ack Org")
    site = new_site(conn, org, "Ack Site")
    owner = new_user(conn, "ack-owner")
    operator = new_user(conn, "ack-operator")
    operator2 = new_user(conn, "ack-operator2")
    viewer = new_user(conn, "ack-viewer")
    outsider = new_user(conn, "ack-outsider")
    add_org_member(conn, org, owner, "org_owner")
    add_site_member(conn, site, owner, "owner")
    add_site_member(conn, site, operator, "operator")
    add_site_member(conn, site, operator2, "operator")
    add_site_member(conn, site, viewer, "viewer")
    device = new_device(conn, site)
    alert = new_alert(conn, site, code="LOW_RAIN_WATER", dedupe_key=f"device:{device}:LOW_RAIN_WATER")
    return SimpleNamespace(
        org=org, site=site, owner=owner, operator=operator, operator2=operator2,
        viewer=viewer, outsider=outsider, device=device, alert=alert,
    )


def ack(conn, uid, alert_id):
    with act_as(conn, uid):
        return rows_as_dicts(conn, ACK_SQL, (alert_id,))[0]


def test_unauthenticated_forbidden(conn, ctx):
    call_expect_fl(conn, None, "FORBIDDEN", ACK_SQL, (ctx.alert["id"],))
    # Empty-string JWT claim behaves like NULL auth.uid().
    call_expect_fl(conn, "", "FORBIDDEN", ACK_SQL, (ctx.alert["id"],))
    row = conn.execute(
        "select status from public.alerts where id = %s", (ctx.alert["id"],)
    ).fetchone()
    assert row[0] == "open"


def test_missing_alert_not_found(conn, ctx):
    call_expect_fl(conn, ctx.owner, "NOT_FOUND", ACK_SQL, (str(uuid.uuid4()),))
    call_expect_fl(conn, ctx.owner, "NOT_FOUND", ACK_SQL, (None,))


def test_owner_and_operator_ack_open_alert(conn, ctx):
    # Operator acknowledges.
    acked = ack(conn, ctx.operator, ctx.alert["id"])
    assert str(acked["id"]) == str(ctx.alert["id"])
    assert str(acked["site_id"]) == ctx.site
    assert acked["code"] == "LOW_RAIN_WATER"
    assert acked["severity"] == "critical"
    assert acked["status"] == "acknowledged"
    assert acked["acknowledged_by"] is not None
    assert str(acked["acknowledged_by"]) == ctx.operator
    assert acked["acknowledged_at"] is not None
    # Ack must not resolve.
    assert acked["resolved_at"] is None
    assert acked["resolution_note"] is None
    # opened_at / last_seen_at are untouched.
    assert acked["opened_at"] == ctx.alert["opened_at"]
    assert acked["last_seen_at"] == ctx.alert["last_seen_at"]

    db = rows_as_dicts(conn, "select * from public.alerts where id = %s", (ctx.alert["id"],))[0]
    assert db["status"] == "acknowledged"
    assert db["acknowledged_by"] == acked["acknowledged_by"]
    assert db["acknowledged_at"] == acked["acknowledged_at"]
    assert db["resolved_at"] is None


def test_owner_can_ack_open_alert(conn, ctx):
    other = new_alert(conn, ctx.site, code="SUMP_LOW", dedupe_key=f"device:{ctx.device}:SUMP_LOW")
    acked = ack(conn, ctx.owner, other["id"])
    assert acked["status"] == "acknowledged"
    assert str(acked["acknowledged_by"]) == ctx.owner


def test_ack_is_idempotent_and_does_not_overwrite(conn, ctx):
    first = ack(conn, ctx.owner, ctx.alert["id"])
    second = ack(conn, ctx.operator, ctx.alert["id"])
    assert second["status"] == "acknowledged"
    assert second["acknowledged_by"] == first["acknowledged_by"]
    assert second["acknowledged_at"] == first["acknowledged_at"]
    # Re-ack by the original acknowledger also unchanged.
    third = ack(conn, ctx.owner, ctx.alert["id"])
    assert third == first


def test_ack_resolved_alert_returns_unchanged(conn, ctx):
    conn.execute(
        "update public.alerts set status = 'resolved', resolved_at = now(), "
        "resolution_note = 'alarm_cleared' where id = %s",
        (ctx.alert["id"],),
    )
    before = rows_as_dicts(
        conn, "select * from public.alerts where id = %s", (ctx.alert["id"],)
    )[0]
    result = ack(conn, ctx.owner, ctx.alert["id"])
    assert result["status"] == "resolved"
    assert result["resolved_at"] == before["resolved_at"]
    assert result["resolution_note"] == "alarm_cleared"
    assert result["acknowledged_at"] is None
    assert result["acknowledged_by"] is None
    # Still resolved in the DB, never re-opened or acknowledged.
    after = rows_as_dicts(
        conn, "select * from public.alerts where id = %s", (ctx.alert["id"],)
    )[0]
    assert after == before


def test_ack_only_touches_target_alert(conn, ctx):
    other_open = new_alert(conn, ctx.site, code="DHT_FAULT", dedupe_key=f"device:{ctx.device}:DHT_FAULT")
    other_ack = new_alert(conn, ctx.site, code="TANK_TEMP_HIGH", status="acknowledged",
                          dedupe_key=f"device:{ctx.device}:TANK_TEMP_HIGH")
    ack(conn, ctx.owner, ctx.alert["id"])
    statuses = {
        str(r["id"]): r["status"]
        for r in rows_as_dicts(
            conn, "select id, status from public.alerts where site_id = %s", (ctx.site,)
        )
    }
    assert statuses[str(ctx.alert["id"])] == "acknowledged"
    assert statuses[str(other_open["id"])] == "open"
    assert statuses[str(other_ack["id"])] == "acknowledged"


def test_role_and_tenant_checks(conn, ctx):
    call_expect_fl(conn, ctx.viewer, "FORBIDDEN", ACK_SQL, (ctx.alert["id"],))
    call_expect_fl(conn, ctx.outsider, "NOT_FOUND", ACK_SQL, (ctx.alert["id"],))
    call_expect_fl(conn, ctx.outsider, "NOT_FOUND", ACK_SQL, (str(uuid.uuid4()),))

    # Another tenant's owner gets NOT_FOUND for this alert (no existence leak).
    org_b = new_org(conn, "Ack Org B")
    site_b = new_site(conn, org_b, "Ack Site B")
    owner_b = new_user(conn, "ack-owner-b")
    add_site_member(conn, site_b, owner_b, "owner")
    call_expect_fl(conn, owner_b, "NOT_FOUND", ACK_SQL, (ctx.alert["id"],))
    # ...but can ack their own tenant's alert.
    alert_b = new_alert(conn, site_b, code="LOW_RAIN_WATER",
                        dedupe_key=f"device:x-b:LOW_RAIN_WATER")
    acked_b = ack(conn, owner_b, alert_b["id"])
    assert acked_b["status"] == "acknowledged"
    assert str(acked_b["acknowledged_by"]) == owner_b

    # Site A alert is still open after all denied attempts.
    row = conn.execute(
        "select status, acknowledged_by from public.alerts where id = %s",
        (ctx.alert["id"],),
    ).fetchone()
    assert row == ("open", None)
