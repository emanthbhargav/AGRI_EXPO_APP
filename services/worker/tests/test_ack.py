"""Command ack state machine and ack ingest handler (docs/05 §5.3, §10.2)."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest

from farmloop_worker.state_machine import ack_transition
from fixtures import (
    DEVICE_ID,
    FIXED_NOW,
    OTHER_DEVICE_ID,
    ack,
    make_uuid,
    topic,
)


@pytest.mark.parametrize(
    "current,ack_status,expected",
    [
        ("pending", "accepted", "accepted"),
        ("pending", "completed", "completed"),
        ("pending", "rejected", "rejected"),
        ("pending", "failed", "failed"),
        ("sent", "accepted", "accepted"),
        ("sent", "completed", "completed"),
        ("sent", "rejected", "rejected"),
        ("sent", "failed", "failed"),
        ("accepted", "accepted", None),
        ("accepted", "completed", "completed"),
        ("accepted", "rejected", "rejected"),
        ("accepted", "failed", "failed"),
        ("completed", "accepted", None),
        ("completed", "completed", None),
        ("completed", "rejected", None),
        ("rejected", "accepted", None),
        ("rejected", "completed", None),
        ("failed", "accepted", None),
        ("expired", "accepted", None),
        ("expired", "completed", None),
        ("unknown", "accepted", None),
    ],
)
def test_ack_transition_matrix(current, ack_status, expected):
    assert ack_transition(current, ack_status) == expected


def test_ack_transition_rejects_unknown_ack_status():
    with pytest.raises(ValueError):
        ack_transition("sent", "done")


def _deliver(engine, payload, now=FIXED_NOW):
    return engine.handle_message(topic("ack"), json.dumps(payload), now=now)


def test_ack_accepted_then_completed(repo, engine):
    cmd = repo.add_command(status="sent", sent_at=FIXED_NOW)
    accepted_time = FIXED_NOW + timedelta(seconds=1)
    result = _deliver(engine, ack(cmd.id, "accepted"), now=accepted_time)
    assert result.kind == "ack"
    assert result.outcome == "processed"
    assert result.detail["previous_status"] == "sent"
    assert result.detail["new_status"] == "accepted"

    command = repo.commands[cmd.id]
    assert command.status == "accepted"
    assert command.acked_at == accepted_time
    assert command.completed_at is None
    assert command.reason_code is None

    completed_time = accepted_time + timedelta(seconds=30)
    result = _deliver(engine, ack(cmd.id, "completed"), now=completed_time)
    assert result.outcome == "processed"
    command = repo.commands[cmd.id]
    assert command.status == "completed"
    assert command.acked_at == accepted_time  # preserved from accepted ack
    assert command.completed_at == completed_time
    assert command.reason_code is None


def test_ack_completed_directly_from_sent_sets_acked_and_completed(repo, engine):
    cmd = repo.add_command(status="sent")
    result = _deliver(engine, ack(cmd.id, "completed"))
    assert result.outcome == "processed"
    command = repo.commands[cmd.id]
    assert command.status == "completed"
    assert command.acked_at == FIXED_NOW
    assert command.completed_at == FIXED_NOW
    assert command.reason_code is None


def test_ack_rejected_carries_reason_code(repo, engine):
    cmd = repo.add_command(status="sent")
    result = _deliver(engine, ack(cmd.id, "rejected", reason_code="LOW_RAIN_WATER"))
    assert result.outcome == "processed"
    command = repo.commands[cmd.id]
    assert command.status == "rejected"
    assert command.reason_code == "LOW_RAIN_WATER"
    assert command.acked_at == FIXED_NOW
    assert command.completed_at == FIXED_NOW


def test_ack_failed_carries_reason_code(repo, engine):
    cmd = repo.add_command(status="sent")
    _deliver(engine, ack(cmd.id, "failed", reason_code="E_STOP_ENGAGED"))
    command = repo.commands[cmd.id]
    assert command.status == "failed"
    assert command.reason_code == "E_STOP_ENGAGED"
    assert command.acked_at == FIXED_NOW
    assert command.completed_at == FIXED_NOW


def test_ack_retries_are_idempotent_and_never_regress_terminal(repo, engine):
    cmd = repo.add_command(status="sent")
    accepted_time = FIXED_NOW + timedelta(seconds=1)
    _deliver(engine, ack(cmd.id, "accepted"), now=accepted_time)

    duplicate = _deliver(engine, ack(cmd.id, "accepted"), now=FIXED_NOW + timedelta(seconds=2))
    assert duplicate.outcome == "ignored"
    assert duplicate.detail["reason"] == "noop"
    assert duplicate.detail["current_status"] == "accepted"
    assert repo.commands[cmd.id].acked_at == accepted_time

    completed_time = accepted_time + timedelta(seconds=10)
    _deliver(engine, ack(cmd.id, "completed"), now=completed_time)
    after_terminal = _deliver(
        engine, ack(cmd.id, "rejected", reason_code="TOO_LATE"), now=completed_time
    )
    assert after_terminal.outcome == "ignored"
    assert after_terminal.detail["reason"] == "noop"
    command = repo.commands[cmd.id]
    assert command.status == "completed"
    assert command.reason_code is None
    assert command.completed_at == completed_time

    for terminal in ("completed", "rejected", "failed", "expired"):
        repo.add_command(cmd_id=make_uuid(900), status=terminal)
        result = _deliver(engine, ack(make_uuid(900), "accepted"))
        assert result.outcome == "ignored"
        assert result.detail["reason"] == "noop"


def test_ack_for_unknown_command_or_other_device_is_ignored(repo, engine):
    unknown = _deliver(engine, ack(make_uuid(7777), "accepted"))
    assert unknown.outcome == "ignored"
    assert unknown.detail["reason"] == "not_found"

    cmd = repo.add_command(status="sent", device_id=OTHER_DEVICE_ID)
    mismatch = _deliver(engine, ack(cmd.id, "accepted"))
    assert mismatch.outcome == "ignored"
    assert mismatch.detail["reason"] == "device_mismatch"
    assert repo.commands[cmd.id].status == "sent"
    assert repo.commands[cmd.id].acked_at is None


def test_ack_validation_rejections(repo, engine):
    cmd = repo.add_command(status="sent")
    bad = [
        ack(cmd.id, "rejected"),  # reason_code required
        ack(cmd.id, "failed"),
        ack(cmd.id, "done"),
        ack("not-a-uuid", "accepted"),
        ack(cmd.id, "accepted", device_id="fl-esp32-999"),
        ack(cmd.id, "accepted", schema=2),
    ]
    for payload in bad:
        assert _deliver(engine, payload).outcome == "rejected"
    assert repo.commands[cmd.id].status == "sent"
    assert repo.commands[cmd.id].acked_at is None
