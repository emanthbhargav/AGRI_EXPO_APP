"""Command dispatcher (docs/05 §7.1, §10.3): payload, ordering, mark-sent, failures."""

from __future__ import annotations

from datetime import timedelta

from farmloop_worker.engine import WorkerEngine
from fixtures import (
    DEVICE_ID,
    EXPIRES_AT,
    OTHER_SITE_ID,
    ISSUED_AT,
    SITE_ID,
    USER_ID,
    make_uuid,
)


def test_dispatches_exact_contract_payload_oldest_first(repo, engine):
    first_time = ISSUED_AT
    second_time = ISSUED_AT + timedelta(seconds=1)
    # Insert out of order to verify ordering by issued_at then id.
    second = repo.add_command(
        cmd_id=make_uuid(2),
        type="set_mode",
        target=None,
        params={"mode": "MANUAL"},
        issued_at=second_time,
        expires_at=EXPIRES_AT + timedelta(seconds=10),
    )
    first = repo.add_command(
        cmd_id=make_uuid(1),
        type="run_actuator",
        target="irrigation.zone.3",
        params={"duration_s": 45},
        issued_at=first_time,
        expires_at=EXPIRES_AT,
    )

    report = engine.dispatch_tick(now=ISSUED_AT)

    assert report.dispatched == [first.id, second.id]
    assert report.failed == []
    published = engine.transport.for_device(DEVICE_ID, "cmd")
    assert len(published) == 2
    assert all(msg.qos == 1 and msg.retain is False for msg in published)

    # Topics carry the command's site/device.
    assert published[0].topic == f"farmloop/v1/sites/{SITE_ID}/devices/{DEVICE_ID}/cmd"
    payload = published[0].json
    assert set(payload.keys()) == {
        "schema",
        "cmd_id",
        "site_id",
        "device_id",
        "type",
        "target",
        "params",
        "issued_at",
        "expires_at",
        "actor_id",
    }
    assert payload == {
        "schema": 1,
        "cmd_id": first.id,
        "site_id": SITE_ID,
        "device_id": DEVICE_ID,
        "type": "run_actuator",
        "target": "irrigation.zone.3",
        "params": {"duration_s": 45},
        "issued_at": "2026-12-17T08:31:00Z",
        "expires_at": "2026-12-17T08:31:30Z",
        "actor_id": USER_ID,
    }
    assert published[1].json["cmd_id"] == second.id
    assert published[1].json["target"] is None
    assert published[1].json["params"] == {"mode": "MANUAL"}

    stored_first = repo.commands[first.id]
    assert stored_first.status == "sent"
    assert stored_first.sent_at == ISSUED_AT
    stored_second = repo.commands[second.id]
    assert stored_second.status == "sent"
    assert stored_second.sent_at == ISSUED_AT

    # Second tick does not republish already-sent commands.
    again = engine.dispatch_tick(now=ISSUED_AT + timedelta(seconds=1))
    assert again.dispatched == []
    assert len(engine.transport.for_device(DEVICE_ID, "cmd")) == 2


def test_dispatches_only_pending_unexpired_commands(repo, engine):
    expired_pending = repo.add_command(
        cmd_id=make_uuid(10), expires_at=ISSUED_AT - timedelta(seconds=1)
    )
    expiring_exactly_now = repo.add_command(
        cmd_id=make_uuid(11), expires_at=ISSUED_AT
    )
    sent = repo.add_command(cmd_id=make_uuid(12), status="sent")
    accepted = repo.add_command(cmd_id=make_uuid(13), status="accepted")
    completed = repo.add_command(cmd_id=make_uuid(14), status="completed")
    ok = repo.add_command(cmd_id=make_uuid(15), expires_at=ISSUED_AT + timedelta(seconds=1))

    report = engine.dispatch_tick(now=ISSUED_AT)

    assert report.dispatched == [ok.id]
    published_ids = [msg.json["cmd_id"] for msg in engine.transport.for_device(DEVICE_ID, "cmd")]
    assert published_ids == [ok.id]
    assert repo.commands[expired_pending.id].status == "pending"
    assert repo.commands[expiring_exactly_now.id].status == "pending"
    assert repo.commands[sent.id].status == "sent"
    assert repo.commands[accepted.id].status == "accepted"
    assert repo.commands[completed.id].status == "completed"
    assert repo.commands[ok.id].status == "sent"


def test_publish_failure_leaves_command_pending_and_retries_next_tick(repo, transport, engine):
    cmd = repo.add_command()
    transport.fail_next = 1

    report = engine.dispatch_tick(now=ISSUED_AT)
    assert report.dispatched == []
    assert report.failed == [cmd.id]
    assert repo.commands[cmd.id].status == "pending"
    assert repo.commands[cmd.id].sent_at is None
    assert transport.for_device(DEVICE_ID, "cmd") == []

    retry = engine.dispatch_tick(now=ISSUED_AT + timedelta(seconds=1))
    assert retry.dispatched == [cmd.id]
    assert repo.commands[cmd.id].status == "sent"
    assert repo.commands[cmd.id].sent_at == ISSUED_AT + timedelta(seconds=1)
    assert len(transport.for_device(DEVICE_ID, "cmd")) == 1


def test_failure_stops_batch_so_order_is_preserved(repo, transport, engine):
    first = repo.add_command(cmd_id=make_uuid(21), issued_at=ISSUED_AT)
    second = repo.add_command(
        cmd_id=make_uuid(22), issued_at=ISSUED_AT + timedelta(seconds=1)
    )
    transport.fail_next = 1
    report = engine.dispatch_tick(now=ISSUED_AT + timedelta(seconds=2))
    assert report.failed == [first.id]
    # Later command is not published ahead of the failed oldest one.
    assert second.id not in report.dispatched
    assert repo.commands[second.id].status == "pending"
    assert transport.for_device(DEVICE_ID, "cmd") == []


def test_batch_limit_ten_per_tick(repo, engine):
    commands = [
        repo.add_command(
            cmd_id=make_uuid(100 + index),
            issued_at=ISSUED_AT + timedelta(milliseconds=index),
        )
        for index in range(12)
    ]
    first = engine.dispatch_tick(now=ISSUED_AT + timedelta(seconds=1))
    assert len(first.dispatched) == 10
    second = engine.dispatch_tick(now=ISSUED_AT + timedelta(seconds=2))
    assert second.dispatched == [commands[10].id, commands[11].id]


def test_dispatcher_respects_site_filter(repo, transport, clock):
    repo.add_site(OTHER_SITE_ID, "model")
    other_device = "fl-esp32-777"
    repo.add_device(other_device, OTHER_SITE_ID, config_applied_version=1, config_applied_hash="a1b2c3d4")
    repo.add_command(cmd_id=make_uuid(31), site_id=OTHER_SITE_ID, device_id=other_device)
    mine = repo.add_command(cmd_id=make_uuid(32), site_id=SITE_ID, device_id=DEVICE_ID)

    scoped = WorkerEngine(repo, transport, site_id=SITE_ID, clock=clock)
    report = scoped.dispatch_tick(now=ISSUED_AT)
    assert report.dispatched == [mine.id]
    assert repo.commands[make_uuid(31)].status == "pending"
    assert [msg.json["site_id"] for msg in transport.published] == [SITE_ID]


def test_mark_sent_race_is_skipped_without_regressing_status(repo, transport, clock):
    cmd = repo.add_command()

    original_fetch = repo.fetch_dispatchable_commands

    def fetch_then_expire(now, *, site_id=None, limit=10):
        rows = original_fetch(now, site_id=site_id, limit=limit)
        # Simulate the expiry sweeper changing the row between fetch and mark.
        repo.commands[cmd.id] = repo.commands[cmd.id].__class__(
            **{**repo.commands[cmd.id].__dict__, "status": "expired"}
        )
        return rows

    repo.fetch_dispatchable_commands = fetch_then_expire  # type: ignore[method-assign]
    engine = WorkerEngine(repo, transport, clock=clock)
    report = engine.dispatch_tick(now=ISSUED_AT)
    assert report.dispatched == []
    assert repo.commands[cmd.id].status == "expired"
    # The publish did happen (at-least-once, device dedupes by cmd_id), but the
    # row was not overwritten back to sent.
    assert len(transport.for_device(DEVICE_ID, "cmd")) == 1


def test_dispatcher_default_clock_used_when_now_omitted(repo, transport, clock, engine):
    cmd = repo.add_command()
    report = engine.dispatch_tick()
    assert report.dispatched == [cmd.id]
    assert repo.commands[cmd.id].sent_at == clock.now


def test_command_payload_has_no_extra_fields_even_with_rich_params(repo, engine):
    cmd = repo.add_command(
        target="mist",
        type="run_actuator",
        params={"duration_s": 15, "nested": {"a": [1, 2]}, "flag": True, "note": "tr\u00e9s"},
    )
    engine.dispatch_tick(now=ISSUED_AT)
    payload = engine.transport.for_device(DEVICE_ID, "cmd")[0].json
    assert payload["params"] == {"duration_s": 15, "nested": {"a": [1, 2]}, "flag": True, "note": "tr\u00e9s"}
    assert payload["cmd_id"] == cmd.id
