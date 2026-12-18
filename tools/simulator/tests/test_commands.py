"""Command contract tests: lifecycle, validation, dedupe, all H0 command types."""
from __future__ import annotations

import json

from conftest import (
    acks,
    assert_all_states_valid,
    by_channel,
    events,
    make_cmd,
    make_engine,
    payloads,
    states,
    tick_for,
)

from simcore import DEFAULT_CONFIG_HASH


def _assert_rejected(msgs, reason: str, cmd_id: str | None = None):
    a = acks(msgs)
    assert len(a) == 1, msgs
    assert a[0]["status"] == "rejected"
    assert a[0]["reason_code"] == reason
    if cmd_id is not None:
        assert a[0]["cmd_id"] == cmd_id
    rej = events(msgs, "command.rejected")
    assert len(rej) == 1
    assert rej[0]["reason_code"] == reason
    assert rej[0]["cmd_id"] == cmd_id
    assert states(msgs) == []


# ---------------------------------------------------------------------------
# run_actuator happy path + early stop
# ---------------------------------------------------------------------------
def test_run_actuator_happy_path_accepted_started_completed(engine, clock):
    cmd = make_cmd(
        engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 30}, cmd_id="c-run1"
    )
    msgs = engine.handle_command(cmd)
    assert [m["channel"] for m in msgs] == ["ack", "events", "state"]
    assert acks(msgs)[0]["status"] == "accepted"
    assert acks(msgs)[0]["cmd_id"] == "c-run1"
    assert acks(msgs)[0]["reason_code"] is None
    assert acks(msgs)[0]["ts_utc"] == "2026-12-17T08:30:12Z"
    started = events(msgs, "actuator.started")[0]
    assert started["target"] == "irrigation.zone.1"
    assert started["cmd_id"] == "c-run1"
    assert started["data"] == {"source": "manual", "reason": "command"}
    st_msg = by_channel(msgs, "state")[0]
    assert st_msg["retain"] is True
    st = st_msg["payload"]
    z1 = st["actuators"]["irrigation"][0]
    assert z1 == {
        "zone": 1,
        "on": True,
        "source": "manual",
        "remaining_s": 30,
        "today_runtime_s": 0,
        "blocked_by": None,
    }
    assert_all_states_valid(msgs)

    # 10 s in: runtime +10, remaining 20, non-retained periodic snapshots only
    mid = tick_for(engine, clock, 10, step=5)
    mid_states = states(mid)
    assert mid_states and all(
        m["retain"] is False for m in mid if m["channel"] == "state"
    )
    assert mid_states[-1]["actuators"]["irrigation"][0]["today_runtime_s"] == 10
    assert mid_states[-1]["actuators"]["irrigation"][0]["remaining_s"] == 20
    assert events(mid) == []

    # deadline at +30 s
    clock.advance(20)
    done = engine.on_tick()
    assert [m["channel"] for m in done] == ["events", "events", "ack", "state"]
    stopped = events(done, "actuator.stopped")[0]
    assert stopped["target"] == "irrigation.zone.1"
    assert stopped["cmd_id"] == "c-run1"
    assert stopped["data"] == {
        "source": "manual",
        "reason": "duration_elapsed",
        "runtime_s": 30,
    }
    completed = events(done, "actuator.completed")[0]
    assert completed["target"] == "irrigation.zone.1"
    assert completed["cmd_id"] == "c-run1"
    assert completed["data"] == {"runtime_s": 30}
    a = acks(done)
    assert len(a) == 1 and a[0]["status"] == "completed" and a[0]["cmd_id"] == "c-run1"
    assert done[-1]["retain"] is True
    final = states(done)[-1]["actuators"]["irrigation"][0]
    assert final == {
        "zone": 1,
        "on": False,
        "source": "off",
        "remaining_s": 0,
        "today_runtime_s": 30,
        "blocked_by": None,
    }
    assert_all_states_valid(done)


def test_stop_actuator_early_completes_original_run(engine, clock):
    run_cmd = make_cmd(
        engine, clock, "run_actuator", "irrigation.zone.2", {"duration_s": 30}, cmd_id="c-run2"
    )
    engine.handle_command(run_cmd)
    tick_for(engine, clock, 4, step=2)
    stop_cmd = make_cmd(engine, clock, "stop_actuator", "irrigation.zone.2", cmd_id="c-stop2")
    msgs = engine.handle_command(stop_cmd)
    assert [a["cmd_id"] for a in acks(msgs)] == [
        "c-stop2",
        "c-run2",
        "c-stop2",
    ]
    assert [a["status"] for a in acks(msgs)] == ["accepted", "completed", "completed"]
    stopped = events(msgs, "actuator.stopped")[0]
    assert stopped["data"] == {"source": "manual", "reason": "command", "runtime_s": 4}
    completed = events(msgs, "actuator.completed")[0]
    assert completed["cmd_id"] == "c-run2"
    assert completed["data"] == {"runtime_s": 4}
    st = states(msgs)[-1]
    z2 = st["actuators"]["irrigation"][1]
    assert z2["on"] is False and z2["today_runtime_s"] == 4 and z2["remaining_s"] == 0
    assert msgs[-1]["retain"] is True
    assert_all_states_valid(msgs)

    # no further accrual after stop
    tick_for(engine, clock, 30, step=5)
    assert engine.build_state()["actuators"]["irrigation"][1]["today_runtime_s"] == 4


def test_stop_actuator_when_idle_is_idempotent(engine, clock):
    cmd = make_cmd(engine, clock, "stop_actuator", "mist", cmd_id="c-idle")
    msgs = engine.handle_command(cmd)
    assert [(a["status"], a["reason_code"]) for a in acks(msgs)] == [
        ("accepted", None),
        ("completed", None),
    ]
    assert events(msgs) == []
    assert states(msgs) == []


def test_manual_mist_run_and_limits(engine, clock):
    rej = engine.handle_command(
        make_cmd(engine, clock, "run_actuator", "mist", {"duration_s": 31}, cmd_id="m-too-long")
    )
    _assert_rejected(rej, "DURATION_EXCEEDS_LIMIT", "m-too-long")
    ok = engine.handle_command(
        make_cmd(engine, clock, "run_actuator", "mist", {"duration_s": 30}, cmd_id="m-ok")
    )
    st = states(ok)[-1]
    assert st["actuators"]["mist"]["on"] is True
    assert st["actuators"]["mist"]["source"] == "manual"
    assert st["actuators"]["mist"]["remaining_s"] == 30
    assert_all_states_valid(ok)
    done = tick_for(engine, clock, 30, step=5)
    assert acks(done)[-1]["status"] == "completed"
    assert engine.build_state()["actuators"]["mist"]["today_runtime_s"] == 30


def test_stop_irrigation_stops_all_zones_and_mist_but_not_return_or_aerator(engine, clock):
    c1 = make_cmd(engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 30}, cmd_id="i1")
    c2 = make_cmd(engine, clock, "run_actuator", "irrigation.zone.2", {"duration_s": 30}, cmd_id="i2")
    c3 = make_cmd(engine, clock, "run_actuator", "mist", {"duration_s": 30}, cmd_id="i3")
    engine.handle_command(c1)
    engine.handle_command(c2)
    engine.handle_command(c3)
    tick_for(engine, clock, 2, step=1)
    stop_all = make_cmd(engine, clock, "stop_irrigation", cmd_id="stop-all")
    msgs = engine.handle_command(stop_all)
    stopped_targets = [e["target"] for e in events(msgs, "actuator.stopped")]
    assert stopped_targets == [
        "irrigation.zone.1",
        "irrigation.zone.2",
        "mist",
    ]
    assert all(e["data"]["reason"] == "command" for e in events(msgs, "actuator.stopped"))
    stopped_acks = acks(msgs)
    assert stopped_acks[0]["cmd_id"] == "stop-all" and stopped_acks[0]["status"] == "accepted"
    assert stopped_acks[-1]["cmd_id"] == "stop-all" and stopped_acks[-1]["status"] == "completed"
    for cid in ("i1", "i2", "i3"):
        assert any(a["cmd_id"] == cid and a["status"] == "completed" for a in stopped_acks)
    assert not any(e["target"] in ("return_pump", "aerator") for e in events(msgs))
    st = states(msgs)[-1]
    assert all(not z["on"] for z in st["actuators"]["irrigation"])
    assert st["actuators"]["mist"]["on"] is False
    assert st["actuators"]["return_pump"]["on"] is True
    assert st["actuators"]["aerator"]["on"] is True
    assert_all_states_valid(msgs)


def test_stop_irrigation_when_nothing_running(engine, clock):
    msgs = engine.handle_command(make_cmd(engine, clock, "stop_irrigation", cmd_id="si"))
    assert [(a["status"], a["cmd_id"]) for a in acks(msgs)] == [
        ("accepted", "si"),
        ("completed", "si"),
    ]
    assert events(msgs) == []


# ---------------------------------------------------------------------------
# dedupe, expiry, clock
# ---------------------------------------------------------------------------
def test_duplicate_cmd_id_resends_last_ack_without_reexecuting(engine, clock):
    cmd = make_cmd(engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 10}, cmd_id="dup-1")
    first = engine.handle_command(cmd)
    assert acks(first)[0]["status"] == "accepted"
    second = engine.handle_command(cmd)
    assert len(second) == 1
    assert second[0]["channel"] == "ack"
    assert second[0]["payload"] == acks(first)[0]
    assert engine.build_state()["actuators"]["irrigation"][0]["remaining_s"] == 10

    # After completion the last ack is "completed"; duplicates resend that.
    tick_for(engine, clock, 10, step=5)
    third = engine.handle_command(cmd)
    assert len(third) == 1
    assert third[0]["payload"]["status"] == "completed"
    assert third[0]["payload"]["cmd_id"] == "dup-1"


def test_dedupe_runs_before_ttl_and_clock_checks(engine, clock):
    # No-op same-mode command settles as accepted+completed without starting a run.
    cmd = make_cmd(engine, clock, "set_mode", params={"mode": "MANUAL"}, cmd_id="dup-ttl")
    first = engine.handle_command(cmd)
    assert [a["status"] for a in acks(first)] == ["accepted", "completed"]
    last_ack = acks(first)[-1]
    clock.advance(121)  # well past the 30 s TTL
    engine.toggle_clock_synced()  # clock unsynced, retained state emitted
    engine.drain_outbox()
    resend = engine.handle_command(cmd)
    assert len(resend) == 1
    assert resend[0]["channel"] == "ack"
    assert resend[0]["payload"] == last_ack
    assert events(resend) == []


def test_command_expiry_and_ttl_boundary(engine, clock):
    expired = make_cmd(engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 10}, ttl=10, cmd_id="exp1")
    clock.advance(11)
    msgs = engine.handle_command(expired)
    _assert_rejected(msgs, "COMMAND_EXPIRED", "exp1")
    assert acks(msgs)[0]["ts_utc"] == "2026-12-17T08:30:23Z"

    # now == expires_at is still valid
    exact = make_cmd(engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 10}, ttl=10, cmd_id="exp2")
    ok = engine.handle_command(exact)
    assert acks(ok)[0]["status"] == "accepted"
    # stop that run so the next command's message slice is not polluted by its completion
    engine.handle_command(make_cmd(engine, clock, "stop_actuator", "irrigation.zone.1", cmd_id="exp2-stop"))
    engine.drain_outbox()

    clock.advance(1)
    too_late = make_cmd(engine, clock, "run_actuator", "irrigation.zone.2", {"duration_s": 10}, ttl=10, cmd_id="exp3")
    clock.advance(11)
    _assert_rejected(engine.handle_command(too_late), "COMMAND_EXPIRED", "exp3")


def test_clock_unsynced_precedes_expiry(engine, clock):
    engine.toggle_clock_synced()
    engine.drain_outbox()
    cmd = make_cmd(engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 10}, ttl=5, cmd_id="cu-exp")
    clock.advance(20)
    msgs = engine.handle_command(cmd)
    _assert_rejected(msgs, "CLOCK_UNSYNCED", "cu-exp")
    assert acks(msgs)[0]["ts_utc"] is None


# ---------------------------------------------------------------------------
# malformed payloads and validation
# ---------------------------------------------------------------------------
def test_malformed_json_emits_rejected_event_without_ack(engine, clock):
    for raw in ("not json", "[]", "42", b"\xff\xfe", None, {"type": "set_mode"}):
        engine.drain_outbox()
        msgs = engine.handle_command(raw)
        assert [m["channel"] for m in msgs] == ["events"]
        ev = msgs[0]["payload"]
        assert ev["type"] == "command.rejected"
        assert ev["reason_code"] == "INVALID_COMMAND"
        assert ev["cmd_id"] is None
        expected_type = raw.get("type") if isinstance(raw, dict) else None
        assert ev["data"] == {"type": expected_type, "target": None}


def test_missing_cmd_id_emits_event_without_ack(engine, clock):
    cmd = make_cmd(engine, clock, "set_mode", params={"mode": "AUTO"})
    for bad_cmd_id in (None, "", "   ", 123):
        cmd["cmd_id"] = bad_cmd_id
        msgs = engine.handle_command(cmd)
        assert [m["channel"] for m in msgs] == ["events"]
        assert msgs[0]["payload"]["type"] == "command.rejected"
        assert msgs[0]["payload"]["reason_code"] == "INVALID_COMMAND"
        assert msgs[0]["payload"]["data"] == {"type": "set_mode", "target": None}


def test_envelope_validation_rejections(engine, clock):
    base = dict(ctype="set_mode", params={"mode": "AUTO"})
    cases = []
    cases.append(("schema", make_cmd(engine, clock, schema=2, cmd_id="e-schema", **base)))
    cases.append(("schema-bool", make_cmd(engine, clock, schema=True, cmd_id="e-schema2", **base)))
    cases.append(("device", make_cmd(engine, clock, device_id="fl-other", cmd_id="e-dev", **base)))
    cases.append(("site", make_cmd(engine, clock, site_id="other-site", cmd_id="e-site", **base)))
    c = make_cmd(engine, clock, cmd_id="e-exp", **base)
    c["expires_at"] = "not-a-timestamp"
    cases.append(("expires-bad", c))
    c = make_cmd(engine, clock, cmd_id="e-exp-missing", **base)
    del c["expires_at"]
    cases.append(("expires-missing", c))
    for name, cmd in cases:
        engine.drain_outbox()
        msgs = engine.handle_command(cmd)
        _assert_rejected(msgs, "INVALID_COMMAND", cmd["cmd_id"])
        # dedupe of a rejected command resends only the rejected ack
        again = engine.handle_command(cmd)
        assert len(again) == 1 and again[0]["channel"] == "ack"
        assert again[0]["payload"]["status"] == "rejected"
        assert engine.build_state()["mode"] == "MANUAL"


def test_type_params_target_validation(engine, clock):
    cases = [
        ("unknown-type", dict(ctype="reboot"), "UNKNOWN_COMMAND"),
        ("run-no-target", dict(ctype="run_actuator", params={"duration_s": 10}), "UNKNOWN_TARGET"),
        ("run-bad-zone", dict(ctype="run_actuator", target="irrigation.zone.5", params={"duration_s": 10}), "UNKNOWN_TARGET"),
        ("run-bad-zone-str", dict(ctype="run_actuator", target="irrigation.zone.a", params={"duration_s": 10}), "UNKNOWN_TARGET"),
        ("run-params-str", dict(ctype="run_actuator", target="irrigation.zone.1", params="x"), "INVALID_PARAMS"),
        ("run-params-missing-dur", dict(ctype="run_actuator", target="irrigation.zone.1", params={}), "INVALID_PARAMS"),
        ("run-dur-str", dict(ctype="run_actuator", target="irrigation.zone.1", params={"duration_s": "10"}), "INVALID_DURATION"),
        ("run-dur-float", dict(ctype="run_actuator", target="irrigation.zone.1", params={"duration_s": 4.5}), "INVALID_DURATION"),
        ("run-dur-zero", dict(ctype="run_actuator", target="irrigation.zone.1", params={"duration_s": 0}), "INVALID_DURATION"),
        ("run-dur-low", dict(ctype="run_actuator", target="irrigation.zone.1", params={"duration_s": 4}), "INVALID_DURATION"),
        ("run-dur-bool", dict(ctype="run_actuator", target="irrigation.zone.1", params={"duration_s": True}), "INVALID_DURATION"),
        ("run-dur-zone-high", dict(ctype="run_actuator", target="irrigation.zone.1", params={"duration_s": 61}), "DURATION_EXCEEDS_LIMIT"),
        ("stop-no-target", dict(ctype="stop_actuator"), "UNKNOWN_TARGET"),
        ("stop-bad-target", dict(ctype="stop_actuator", target="return_pump"), "UNKNOWN_TARGET"),
        ("stop-irr-target", dict(ctype="stop_irrigation", target="mist"), "INVALID_PARAMS"),
        ("set-mode-missing", dict(ctype="set_mode", params={}), "INVALID_PARAMS"),
        ("set-mode-bad", dict(ctype="set_mode", params={"mode": "IDLE"}), "INVALID_PARAMS"),
        ("set-mode-int", dict(ctype="set_mode", params={"mode": 1}), "INVALID_PARAMS"),
        ("set-mode-target", dict(ctype="set_mode", target="x", params={"mode": "AUTO"}), "INVALID_PARAMS"),
        ("enter-maint-target", dict(ctype="enter_maintenance", target="x"), "INVALID_PARAMS"),
        ("pause-aerator-target", dict(ctype="pause_aerator", target="mist", params={"duration_s": 60}), "UNKNOWN_TARGET"),
        ("pause-aerator-no-target", dict(ctype="pause_aerator", params={"duration_s": 60}), "UNKNOWN_TARGET"),
        ("pause-return-target", dict(ctype="pause_return_pump", target="aerator", params={"duration_s": 60}), "UNKNOWN_TARGET"),
    ]
    for cid, kwargs, reason in cases:
        engine.drain_outbox()
        cmd = make_cmd(engine, clock, cmd_id=cid, **kwargs)
        _assert_rejected(engine.handle_command(cmd), reason, cid)


# ---------------------------------------------------------------------------
# modes
# ---------------------------------------------------------------------------
def test_set_mode_same_mode_is_noop_and_switch_emits_mode_changed(engine, clock):
    same = make_cmd(engine, clock, "set_mode", params={"mode": "MANUAL"}, cmd_id="same")
    msgs = engine.handle_command(same)
    assert [(a["status"], a["cmd_id"]) for a in acks(msgs)] == [
        ("accepted", "same"),
        ("completed", "same"),
    ]
    assert events(msgs) == []
    assert states(msgs) == []

    to_auto = make_cmd(engine, clock, "set_mode", params={"mode": "AUTO"}, cmd_id="to-auto")
    msgs = engine.handle_command(to_auto)
    assert [m["channel"] for m in msgs] == ["ack", "events", "ack", "state"]
    assert acks(msgs)[0]["status"] == "accepted"
    changed = events(msgs, "mode.changed")[0]
    assert changed["cmd_id"] == "to-auto"
    assert changed["data"] == {"from": "MANUAL", "to": "AUTO", "source": "app"}
    assert acks(msgs)[1]["status"] == "completed"
    assert states(msgs)[0]["mode"] == "AUTO"
    assert msgs[-1]["retain"] is True

    to_manual = make_cmd(engine, clock, "set_mode", params={"mode": "MANUAL"}, cmd_id="to-manual")
    msgs = engine.handle_command(to_manual)
    assert events(msgs, "mode.changed")[0]["data"] == {
        "from": "AUTO",
        "to": "MANUAL",
        "source": "app",
    }
    assert states(msgs)[0]["mode"] == "MANUAL"


def test_set_mode_manual_stops_auto_runs_but_keeps_manual_runs(engine, clock):
    # Start a manual run on zone 1, then switch to AUTO (zone 3 auto starts on tick).
    manual = make_cmd(engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 30}, cmd_id="m1")
    engine.handle_command(manual)
    engine.handle_command(make_cmd(engine, clock, "set_mode", params={"mode": "AUTO"}, cmd_id="s1"))
    tick_msgs = engine.on_tick()
    assert any(
        e["target"] == "irrigation.zone.3" and e["data"] == {"source": "auto", "reason": "soil_dry"}
        for e in events(tick_msgs, "actuator.started")
    )
    # Tick starts both z3 auto and z1 stays manual
    st = engine.build_state()
    assert st["actuators"]["irrigation"][0]["source"] == "manual"
    assert st["actuators"]["irrigation"][2]["source"] == "auto"

    clock.advance(2)
    msgs = engine.handle_command(make_cmd(engine, clock, "set_mode", params={"mode": "MANUAL"}, cmd_id="s2"))
    stopped = events(msgs, "actuator.stopped")
    assert [(e["target"], e["data"]["reason"], e["data"]["source"]) for e in stopped] == [
        ("irrigation.zone.3", "mode_changed", "auto")
    ]
    st = states(msgs)[-1]
    assert st["mode"] == "MANUAL"
    assert st["actuators"]["irrigation"][2]["on"] is False
    assert st["actuators"]["irrigation"][0]["on"] is True  # manual run survived
    assert_all_states_valid(msgs)


def test_enter_and_exit_maintenance_and_pause_commands(engine, clock):
    # outside maintenance pause is rejected
    _assert_rejected(
        engine.handle_command(
            make_cmd(engine, clock, "pause_aerator", "aerator", {"duration_s": 60}, cmd_id="p-out")
        ),
        "MAINTENANCE_REQUIRED",
        "p-out",
    )
    _assert_rejected(
        engine.handle_command(make_cmd(engine, clock, "exit_maintenance", cmd_id="x-out")),
        "MODE_NOT_ALLOWED",
        "x-out",
    )

    enter = make_cmd(engine, clock, "enter_maintenance", cmd_id="enter1")
    msgs = engine.handle_command(enter)
    assert [(a["status"], a["cmd_id"]) for a in acks(msgs)] == [
        ("accepted", "enter1"),
        ("completed", "enter1"),
    ]
    assert events(msgs, "mode.changed")[0]["data"] == {
        "from": "MANUAL",
        "to": "MAINTENANCE",
        "source": "app",
    }
    st = states(msgs)[-1]
    assert st["mode"] == "MAINTENANCE"
    assert st["actuators"]["return_pump"] == {
        "on": True,
        "source": "maintenance",
        "remaining_s": 0,
        "blocked_by": None,
    }
    assert st["actuators"]["aerator"]["on"] is True
    assert_all_states_valid(msgs)

    # already in maintenance
    _assert_rejected(
        engine.handle_command(make_cmd(engine, clock, "enter_maintenance", cmd_id="enter2")),
        "MODE_NOT_ALLOWED",
        "enter2",
    )
    for mode in ("AUTO", "MANUAL", "MAINTENANCE"):
        _assert_rejected(
            engine.handle_command(make_cmd(engine, clock, "set_mode", params={"mode": mode}, cmd_id=f"sm-{mode}")),
            "MODE_NOT_ALLOWED",
            f"sm-{mode}",
        )
    # run_actuator is rejected in maintenance
    _assert_rejected(
        engine.handle_command(
            make_cmd(engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 10}, cmd_id="run-m")
        ),
        "MODE_NOT_ALLOWED",
        "run-m",
    )

    # pause aerator: validation
    _assert_rejected(
        engine.handle_command(make_cmd(engine, clock, "pause_aerator", "aerator", {}, cmd_id="pa-missing")),
        "INVALID_PARAMS",
        "pa-missing",
    )
    _assert_rejected(
        engine.handle_command(make_cmd(engine, clock, "pause_aerator", "aerator", {"duration_s": 59}, cmd_id="pa-low")),
        "INVALID_DURATION",
        "pa-low",
    )
    _assert_rejected(
        engine.handle_command(make_cmd(engine, clock, "pause_aerator", "aerator", {"duration_s": 601}, cmd_id="pa-high")),
        "DURATION_EXCEEDS_LIMIT",
        "pa-high",
    )
    _assert_rejected(
        engine.handle_command(make_cmd(engine, clock, "pause_aerator", "aerator", {"duration_s": 60.0}, cmd_id="pa-float")),
        "INVALID_DURATION",
        "pa-float",
    )

    pa = make_cmd(engine, clock, "pause_aerator", "aerator", {"duration_s": 60}, cmd_id="pa-ok")
    msgs = engine.handle_command(pa)
    assert [(a["status"], a["cmd_id"]) for a in acks(msgs)] == [
        ("accepted", "pa-ok"),
        ("completed", "pa-ok"),
    ]
    stopped = events(msgs, "actuator.stopped")[0]
    assert stopped["target"] == "aerator"
    assert stopped["cmd_id"] == "pa-ok"
    assert stopped["data"] == {"source": "maintenance", "reason": "command", "runtime_s": 0}
    st = states(msgs)[-1]
    assert st["actuators"]["aerator"] == {"on": False, "paused": True, "remaining_s": 60}
    assert msgs[-1]["retain"] is True
    assert_all_states_valid(msgs)

    _assert_rejected(
        engine.handle_command(make_cmd(engine, clock, "pause_aerator", "aerator", {"duration_s": 60}, cmd_id="pa-again")),
        "ALREADY_RUNNING",
        "pa-again",
    )

    # remaining decrements and expiry auto-resumes with actuator.started
    tick_for(engine, clock, 10, step=5)
    assert engine.build_state()["actuators"]["aerator"]["remaining_s"] == 50
    clock.advance(50)
    msgs = engine.on_tick()
    started = events(msgs, "actuator.started")
    assert len(started) == 1
    assert started[0]["target"] == "aerator"
    assert started[0]["data"] == {"source": "maintenance", "reason": "pause_expired"}
    st = states(msgs)[-1]
    assert st["actuators"]["aerator"] == {"on": True, "paused": False, "remaining_s": 0}
    assert_all_states_valid(msgs)

    # pause return pump
    _assert_rejected(
        engine.handle_command(make_cmd(engine, clock, "pause_return_pump", "return_pump", {}, cmd_id="pr-missing")),
        "INVALID_PARAMS",
        "pr-missing",
    )
    _assert_rejected(
        engine.handle_command(make_cmd(engine, clock, "pause_return_pump", "return_pump", {"duration_s": 59}, cmd_id="pr-low")),
        "INVALID_DURATION",
        "pr-low",
    )
    _assert_rejected(
        engine.handle_command(make_cmd(engine, clock, "pause_return_pump", "return_pump", {"duration_s": 601}, cmd_id="pr-high")),
        "DURATION_EXCEEDS_LIMIT",
        "pr-high",
    )
    pr = make_cmd(engine, clock, "pause_return_pump", "return_pump", {"duration_s": 600}, cmd_id="pr-ok")
    msgs = engine.handle_command(pr)
    assert [(a["status"], a["cmd_id"]) for a in acks(msgs)] == [
        ("accepted", "pr-ok"),
        ("completed", "pr-ok"),
    ]
    stopped = events(msgs, "actuator.stopped")[0]
    assert stopped["target"] == "return_pump"
    assert stopped["cmd_id"] == "pr-ok"
    assert stopped["data"] == {"source": "maintenance", "reason": "command", "runtime_s": 0}
    st = states(msgs)[-1]
    assert st["actuators"]["return_pump"] == {
        "on": False,
        "source": "off",
        "remaining_s": 600,
        "blocked_by": None,
    }
    assert_all_states_valid(msgs)
    _assert_rejected(
        engine.handle_command(make_cmd(engine, clock, "pause_return_pump", "return_pump", {"duration_s": 60}, cmd_id="pr-again")),
        "ALREADY_RUNNING",
        "pr-again",
    )

    # exit maintenance clears pauses and resumes return pump
    msgs = engine.handle_command(make_cmd(engine, clock, "exit_maintenance", cmd_id="exit1"))
    started = events(msgs, "actuator.started")
    assert any(
        e["target"] == "return_pump" and e["data"]["reason"] == "maintenance_exit"
        for e in started
    )
    st = states(msgs)[-1]
    assert st["mode"] == "MANUAL"
    assert st["actuators"]["return_pump"] == {
        "on": True,
        "source": "auto",
        "remaining_s": 0,
        "blocked_by": None,
    }
    assert st["actuators"]["aerator"]["on"] is True
    assert_all_states_valid(msgs)


def test_maintenance_stops_manual_runs_and_exit_restores_auto_mode(clock):
    eng = make_engine(clock, initial_mode="AUTO")
    eng.on_tick()  # auto zone 3
    st = eng.build_state()
    assert st["mode"] == "AUTO"
    msgs = eng.handle_command(make_cmd(eng, clock, "enter_maintenance", cmd_id="em"))
    assert events(msgs, "mode.changed")[0]["data"] == {
        "from": "AUTO",
        "to": "MAINTENANCE",
        "source": "app",
    }
    stopped = events(msgs, "actuator.stopped")
    assert len(stopped) == 1 and stopped[0]["target"] == "irrigation.zone.3"
    assert stopped[0]["data"]["reason"] == "mode_changed"
    assert_all_states_valid(msgs)

    exit_msgs = eng.handle_command(make_cmd(eng, clock, "exit_maintenance", cmd_id="xm"))
    assert states(exit_msgs)[-1]["mode"] == "AUTO"
    # exit does not automatically start; a tick re-runs auto rules unless cooldown
    # (zone 3 is in cooldown from the interrupted run, so no immediate restart)
    tick_msgs = eng.on_tick()
    assert events(tick_msgs, "actuator.started") == []
    assert_all_states_valid(tick_msgs)


def test_enter_maintenance_interrupts_manual_run_with_failed_ack(engine, clock):
    run = make_cmd(engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 30}, cmd_id="m-run")
    engine.handle_command(run)
    tick_for(engine, clock, 3, step=1)
    msgs = engine.handle_command(make_cmd(engine, clock, "enter_maintenance", cmd_id="m-enter"))
    stopped = events(msgs, "actuator.stopped")
    assert stopped[0]["target"] == "irrigation.zone.1"
    assert stopped[0]["cmd_id"] == "m-run"
    assert stopped[0]["data"] == {
        "source": "manual",
        "reason": "mode_changed",
        "runtime_s": 3,
    }
    failed = [a for a in acks(msgs) if a["cmd_id"] == "m-run"]
    assert len(failed) == 1
    assert failed[0]["status"] == "failed"
    assert failed[0]["reason_code"] == "MODE_NOT_ALLOWED"
    st = states(msgs)[-1]
    assert st["mode"] == "MAINTENANCE"
    assert st["actuators"]["irrigation"][0]["on"] is False
    assert st["actuators"]["irrigation"][0]["today_runtime_s"] == 3
    assert_all_states_valid(msgs)


def test_set_mode_maintenance_alias_and_livestock_protection(clock):
    eng = make_engine(clock, initial_mode="AUTO")
    msgs = eng.handle_command(make_cmd(eng, clock, "set_mode", params={"mode": "MAINTENANCE"}, cmd_id="s-m"))
    assert states(msgs)[-1]["mode"] == "MAINTENANCE"
    # switch livestock to live via config
    from simcore import default_config
    from simcore.config import with_hash

    cfg = default_config()
    cfg["config_version"] = 2
    cfg["site"]["livestock_mode"] = "live"
    cfg = with_hash(cfg)
    apply_msgs = eng.handle_config(cfg)
    assert states(apply_msgs)[-1]["livestock_mode"] == "live"

    _assert_rejected(
        eng.handle_command(make_cmd(eng, clock, "pause_aerator", "aerator", {"duration_s": 60}, cmd_id="pa-live")),
        "LIVESTOCK_PROTECTED",
        "pa-live",
    )
    _assert_rejected(
        eng.handle_command(make_cmd(eng, clock, "pause_return_pump", "return_pump", {"duration_s": 60}, cmd_id="pr-live")),
        "LIVESTOCK_PROTECTED",
        "pr-live",
    )


def test_expander_fault_rejects_actuation_and_pauses_but_allows_mode_and_stops(clock):
    eng = make_engine(clock)
    eng.toggle_expander_fault()
    eng.drain_outbox()
    _assert_rejected(
        eng.handle_command(make_cmd(eng, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 10}, cmd_id="ef-run")),
        "IO_EXPANDER_FAULT",
        "ef-run",
    )
    _assert_rejected(
        eng.handle_command(make_cmd(eng, clock, "run_actuator", "mist", {"duration_s": 10}, cmd_id="ef-mist")),
        "IO_EXPANDER_FAULT",
        "ef-mist",
    )
    # stops remain accepted while the expander is faulted
    stop_msgs = eng.handle_command(make_cmd(eng, clock, "stop_irrigation", cmd_id="ef-stop"))
    assert [(a["status"], a["cmd_id"]) for a in acks(stop_msgs)] == [
        ("accepted", "ef-stop"),
        ("completed", "ef-stop"),
    ]
    mode_msgs = eng.handle_command(make_cmd(eng, clock, "set_mode", params={"mode": "AUTO"}, cmd_id="ef-mode"))
    assert [(a["status"], a["cmd_id"]) for a in acks(mode_msgs)] == [
        ("accepted", "ef-mode"),
        ("completed", "ef-mode"),
    ]
    assert states(mode_msgs)[-1]["mode"] == "AUTO"
    # enter maintenance allowed during expander fault, but pause commands stay blocked
    eng.handle_command(make_cmd(eng, clock, "enter_maintenance", cmd_id="ef-enter"))
    _assert_rejected(
        eng.handle_command(make_cmd(eng, clock, "pause_aerator", "aerator", {"duration_s": 60}, cmd_id="ef-pa")),
        "IO_EXPANDER_FAULT",
        "ef-pa",
    )
    _assert_rejected(
        eng.handle_command(make_cmd(eng, clock, "pause_return_pump", "return_pump", {"duration_s": 60}, cmd_id="ef-pr")),
        "IO_EXPANDER_FAULT",
        "ef-pr",
    )


def test_daily_limit_blocks_manual_run(clock):
    from simcore import default_config
    from simcore.config import with_hash

    eng = make_engine(clock)
    cfg = default_config()
    cfg["config_version"] = 2
    cfg["irrigation"]["zones"][0]["max_runtime_per_day_s"] = 60
    cfg["irrigation"]["zones"][0]["cooldown_s"] = 30
    cfg = with_hash(cfg)
    eng.handle_config(cfg)
    eng.drain_outbox()
    first = make_cmd(eng, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 30}, cmd_id="dl1")
    assert acks(eng.handle_command(first))[0]["status"] == "accepted"
    tick_for(eng, clock, 30, step=5)
    second = make_cmd(eng, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 30}, cmd_id="dl2")
    assert acks(eng.handle_command(second))[0]["status"] == "accepted"
    tick_for(eng, clock, 30, step=5)
    st = eng.build_state()
    assert st["actuators"]["irrigation"][0]["today_runtime_s"] == 60
    assert st["actuators"]["irrigation"][0]["blocked_by"] == "DAILY_LIMIT"
    third = make_cmd(eng, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 5}, cmd_id="dl3")
    _assert_rejected(eng.handle_command(third), "DAILY_LIMIT", "dl3")
    # other zones are unaffected
    other = make_cmd(eng, clock, "run_actuator", "irrigation.zone.2", {"duration_s": 5}, cmd_id="dl4")
    assert acks(eng.handle_command(other))[0]["status"] == "accepted"
