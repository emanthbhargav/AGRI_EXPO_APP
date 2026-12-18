"""UT-06: command expiry, dedupe, durations, modes and targets."""

from helpers import (
    BASE_EPOCH,
    make_cmd,
    make_engine,
    make_sensors,
    send,
)


def test_ut06_command_rejected_when_clock_unsynced():
    engine = make_engine(mode="MANUAL", clock_synced=False)
    acks = send(
        engine, "set_mode", now_ms=0, now_utc=BASE_EPOCH,
        params={"mode": "AUTO"}, cmd_id="clock-1",
    )
    assert len(acks) == 1
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "CLOCK_UNSYNCED"
    assert engine.mode == "MANUAL"
    rejected = [e for e in engine.event_queue if e["type"] == "command.rejected"]
    assert rejected[-1]["cmd_id"] == "clock-1"
    assert rejected[-1]["reason_code"] == "CLOCK_UNSYNCED"


def test_ut06_command_expiry_boundary_and_no_execution():
    engine = make_engine(mode="MANUAL")
    acks = send(
        engine, "run_actuator", now_ms=0, now_utc=BASE_EPOCH,
        target="irrigation.zone.1", params={"duration_s": 10},
        cmd_id="expired-1", expires=BASE_EPOCH - 1,
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "COMMAND_EXPIRED"
    assert engine.actions["irrigation.zone.1"]["on"] is False

    # now == expires_at is still valid (TTL boundary).
    acks = send(
        engine, "run_actuator", now_ms=0, now_utc=BASE_EPOCH,
        target="irrigation.zone.1", params={"duration_s": 10},
        cmd_id="expires-now", expires=BASE_EPOCH,
    )
    assert acks[0]["status"] == "accepted"
    assert engine.actions["irrigation.zone.1"]["on"] is True


def test_ut06_malformed_unknown_and_invalid_command_payloads():
    engine = make_engine(mode="MANUAL")
    acks = engine.handle_command("not-a-dict", 0, BASE_EPOCH)
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "INVALID_COMMAND"

    bad = make_cmd(engine, "set_mode", params={"mode": "AUTO"}, cmd_id="bad-dev",
                   device_id="someone-else")
    acks = engine.handle_command(bad, 0, BASE_EPOCH)
    assert acks[0]["reason_code"] == "INVALID_COMMAND"

    bad = make_cmd(engine, "set_mode", params={"mode": "AUTO"}, cmd_id="bad-schema",
                   schema=2)
    acks = engine.handle_command(bad, 0, BASE_EPOCH)
    assert acks[0]["reason_code"] == "INVALID_COMMAND"

    bad = make_cmd(engine, "set_mode", params={"mode": "AUTO"}, cmd_id=None)
    acks = engine.handle_command(bad, 0, BASE_EPOCH)
    assert acks[0]["reason_code"] == "INVALID_COMMAND"

    acks = send(
        engine, "not_a_command", cmd_id="unknown-type",
    )
    assert acks[0]["reason_code"] == "UNKNOWN_COMMAND"

    for index, target in enumerate(
        ("irrigation.zone.9", "return_pump", "aerator", "mist.nope")
    ):
        acks = send(
            engine, "run_actuator", target=target,
            params={"duration_s": 10}, cmd_id="unknown-target-%d" % index,
            now_utc=BASE_EPOCH,
        )
        assert acks[0]["status"] == "rejected"
        assert acks[0]["reason_code"] == "UNKNOWN_TARGET"

    acks = send(
        engine, "run_actuator", target="irrigation.zone.1",
        params={"duration_s": 10, "extra": 1}, cmd_id="target-ok-extra",
    )
    # Extra params are tolerated; duration is still an integer in range.
    assert acks[0]["status"] == "accepted"


def test_ut06_duration_limits_for_irrigation_and_mist():
    engine = make_engine(mode="MANUAL")
    cases = [
        ("irrigation.zone.1", 4, "INVALID_DURATION"),
        ("irrigation.zone.1", 0, "INVALID_DURATION"),
        ("irrigation.zone.1", -5, "INVALID_DURATION"),
        ("irrigation.zone.1", 61, "DURATION_EXCEEDS_LIMIT"),
        ("irrigation.zone.1", 4.5, "INVALID_DURATION"),
        ("irrigation.zone.1", "10", "INVALID_DURATION"),
        ("irrigation.zone.1", True, "INVALID_DURATION"),
        ("mist", 4, "INVALID_DURATION"),
        ("mist", 31, "DURATION_EXCEEDS_LIMIT"),
        ("mist", 30, None),
        ("irrigation.zone.4", 5, None),
        ("irrigation.zone.4", 60, None),
    ]
    for index, (target, duration, reason) in enumerate(cases):
        if index >= 9:
            # Use a fresh engine for accepted cases so ALREADY_RUNNING does
            # not interfere; stop any target started earlier.
            engine = make_engine(mode="MANUAL")
        acks = send(
            engine, "run_actuator", target=target,
            params={"duration_s": duration}, cmd_id="dur-%d" % index,
            now_utc=BASE_EPOCH,
        )
        if reason is None:
            assert acks[0]["status"] == "accepted", (target, duration, acks)
            assert acks[0]["reason_code"] is None
        else:
            assert acks[0]["status"] == "rejected"
            assert acks[0]["reason_code"] == reason, (target, duration)


def test_ut06_run_actuator_already_running_and_completion_ack():
    engine = make_engine(mode="MANUAL")
    acks = send(
        engine, "run_actuator", now_ms=0, target="irrigation.zone.1",
        params={"duration_s": 10}, cmd_id="run-10",
    )
    assert [a["status"] for a in acks] == ["accepted"]
    engine.drain_acks()

    acks = send(
        engine, "run_actuator", now_ms=3000, target="irrigation.zone.1",
        params={"duration_s": 10}, cmd_id="run-again",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "ALREADY_RUNNING"
    engine.drain_acks()

    snap = engine.tick(5000)
    zone1 = snap["actuators"]["irrigation"][0]
    assert zone1["on"] is True
    assert zone1["remaining_s"] == 5
    assert zone1["source"] == "manual"

    snap = engine.tick(10000)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    final = engine.drain_acks()
    assert len(final) == 1
    assert final[0]["cmd_id"] == "run-10"
    assert final[0]["status"] == "completed"
    assert final[0]["reason_code"] is None
    completed = [
        e for e in engine.event_queue
        if e["type"] == "actuator.completed"
    ]
    assert any(e["cmd_id"] == "run-10" and e["data"]["runtime_s"] == 10
               for e in completed)


def test_ut06_duplicate_cmd_id_is_not_re_executed():
    engine = make_engine(mode="MANUAL")
    cmd = make_cmd(
        engine, "run_actuator", target="irrigation.zone.1",
        params={"duration_s": 10}, cmd_id="dup-1",
    )
    first = engine.handle_command(cmd, 0, BASE_EPOCH)
    assert first[0]["status"] == "accepted"
    assert engine.actions["irrigation.zone.1"]["started_ms"] == 0
    engine.tick(1000)
    started_events = [
        e for e in engine.event_queue if e["type"] == "actuator.started"
    ]
    assert len(started_events) == 1

    # Re-delivery at a later uptime must not extend or restart the run.
    second = engine.handle_command(cmd, 2000, BASE_EPOCH)
    assert second[0]["status"] == "accepted"
    assert second[0]["cmd_id"] == "dup-1"
    assert engine.actions["irrigation.zone.1"]["started_ms"] == 0
    assert engine.actions["irrigation.zone.1"]["deadline_ms"] == 10000
    started_events = [
        e for e in engine.event_queue if e["type"] == "actuator.started"
    ]
    assert len(started_events) == 1

    # After completion, duplicate delivery re-sends the terminal ack only.
    engine.tick(10000)
    engine.drain_acks()
    third = engine.handle_command(cmd, 11000, BASE_EPOCH)
    assert third[0]["status"] == "completed"
    assert engine.actions["irrigation.zone.1"]["on"] is False


def test_ut06_dedupe_cache_keeps_last_32_ids():
    engine = make_engine(mode="MANUAL")
    for index in range(40):
        send(
            engine, "not_a_command", cmd_id="cache-%02d" % index,
            now_ms=index, now_utc=BASE_EPOCH,
        )
    assert len(engine.commands.seen) == 32
    assert "cache-00" not in engine.commands.seen
    assert "cache-39" in engine.commands.seen


def test_ut06_set_mode_transitions_and_stops_auto_runs():
    engine = make_engine(
        mode="AUTO",
        sensors=make_sensors(soil_pct=(30, 50, 50, 50), air_rh=50),
    )
    snap = engine.tick(0)
    assert snap["actuators"]["irrigation"][0]["on"] is True
    assert snap["actuators"]["mist"]["on"] is True
    engine.drain_events()

    acks = send(
        engine, "set_mode", now_ms=100, params={"mode": "MANUAL"},
        cmd_id="mode-manual",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    assert engine.mode == "MANUAL"
    snap = engine.tick(200)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["mist"]["on"] is False
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["actuators"]["aerator"]["on"] is True
    changed = [e for e in engine.event_queue if e["type"] == "mode.changed"]
    assert changed[-1]["data"] == {
        "from": "AUTO", "to": "MANUAL", "source": "app",
    }

    acks = send(
        engine, "set_mode", now_ms=300, params={"mode": "AUTO"},
        cmd_id="mode-auto",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    assert engine.mode == "AUTO"

    acks = send(
        engine, "set_mode", now_ms=400, params={"mode": "BOGUS"},
        cmd_id="mode-bogus",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "MODE_NOT_ALLOWED"

    acks = send(
        engine, "set_mode", now_ms=500, params={"mode": "MAINTENANCE"},
        cmd_id="mode-maint",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    assert engine.mode == "MAINTENANCE"
    acks = send(
        engine, "exit_maintenance", now_ms=600, cmd_id="mode-exit",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    assert engine.mode == "AUTO"


def test_ut06_maintenance_stops_manual_runs_and_rejects_new_runs():
    engine = make_engine(mode="MANUAL")
    send(
        engine, "run_actuator", now_ms=0, target="irrigation.zone.1",
        params={"duration_s": 30}, cmd_id="maint-manual-run",
    )
    engine.drain_acks()
    engine.tick(1000)
    assert engine.actions["irrigation.zone.1"]["on"] is True

    acks = send(
        engine, "enter_maintenance", now_ms=2000, cmd_id="maint-enter",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    assert engine.mode == "MAINTENANCE"
    snap = engine.tick(2000)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    failed = engine.drain_acks()
    assert any(
        a["cmd_id"] == "maint-manual-run" and a["status"] == "failed"
        and a["reason_code"] == "MODE_CHANGE"
        for a in failed
    )

    acks = send(
        engine, "run_actuator", now_ms=3000, target="irrigation.zone.1",
        params={"duration_s": 10}, cmd_id="maint-run-reject",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "MODE_NOT_ALLOWED"

    acks = send(
        engine, "enter_maintenance", now_ms=3000, cmd_id="maint-again",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "MODE_NOT_ALLOWED"


def test_ut06_stop_actuator_and_stop_irrigation():
    engine = make_engine(mode="MANUAL")
    # Stop of a non-running target is idempotent and completes.
    acks = send(
        engine, "stop_actuator", now_ms=0, target="irrigation.zone.3",
        cmd_id="stop-idle",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]

    # Stop target validation.
    acks = send(
        engine, "stop_actuator", now_ms=0, target="return_pump",
        cmd_id="stop-bad-target",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "UNKNOWN_TARGET"

    send(
        engine, "run_actuator", now_ms=0, target="irrigation.zone.1",
        params={"duration_s": 30}, cmd_id="stop-run-1",
    )
    send(
        engine, "run_actuator", now_ms=0, target="mist",
        params={"duration_s": 20}, cmd_id="stop-run-mist",
    )
    engine.drain_acks()
    snap = engine.tick(1000)
    assert snap["actuators"]["irrigation"][0]["on"] is True
    assert snap["actuators"]["mist"]["on"] is True
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["actuators"]["aerator"]["on"] is True

    acks = send(
        engine, "stop_actuator", now_ms=2000, target="irrigation.zone.1",
        cmd_id="stop-one",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    snap = engine.tick(2000)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["mist"]["on"] is True
    assert snap["actuators"]["return_pump"]["on"] is True

    # Start zone 2 too, then stop_irrigation clears irrigation + mist only.
    send(
        engine, "run_actuator", now_ms=2000, target="irrigation.zone.2",
        params={"duration_s": 30}, cmd_id="stop-run-2",
    )
    engine.drain_acks()
    acks = send(
        engine, "stop_irrigation", now_ms=3000, cmd_id="stop-all-irr",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    snap = engine.tick(3000)
    for zone in snap["actuators"]["irrigation"]:
        assert zone["on"] is False
    assert snap["actuators"]["mist"]["on"] is False
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["actuators"]["aerator"]["on"] is True

    acks = send(
        engine, "stop_irrigation", now_ms=4000, target="mist",
        cmd_id="stop-all-bad",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "INVALID_PARAMS"
