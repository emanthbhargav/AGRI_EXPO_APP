"""Scenario tests: debounces, alarms, fail-safes, auto rules and cooldowns."""
from __future__ import annotations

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

from simcore import default_config
from simcore.config import with_hash


def _cfg_v2(mutator):
    cfg = default_config()
    cfg["config_version"] = 2
    mutator(cfg)
    return with_hash(cfg)


# ---------------------------------------------------------------------------
# Rain tank low
# ---------------------------------------------------------------------------
def test_rain_low_debounce_alarm_and_stable_clear(engine, clock):
    first = engine.toggle_rain_low()
    assert engine.build_state()["sensors"]["rain_tank"] == {"low": False, "valid": True}
    assert events(first) == []

    clock.advance(2.9)
    msgs = engine.on_tick()
    assert engine.build_state()["sensors"]["rain_tank"]["low"] is False
    assert "LOW_RAIN_WATER" not in engine.build_state()["alarms"]

    clock.advance(0.1)  # exactly 3.0 s
    msgs = engine.on_tick()
    raised = events(msgs, "alarm.raised")
    assert len(raised) == 1
    assert raised[0]["code"] == "LOW_RAIN_WATER"
    assert raised[0]["severity"] == "critical"
    assert raised[0]["data"] == {"rain_tank_low": True}
    assert raised[0]["target"] is None
    st = engine.build_state()
    assert st["sensors"]["rain_tank"] == {"low": True, "valid": True}
    assert st["alarms"] == ["LOW_RAIN_WATER"]
    for z in st["actuators"]["irrigation"]:
        assert z["on"] is False and z["blocked_by"] == "LOW_RAIN_WATER"
    assert st["actuators"]["return_pump"]["on"] is True  # rain only blocks irrigation
    assert st["actuators"]["mist"]["blocked_by"] is None
    assert msgs[-1]["channel"] == "state" and msgs[-1]["retain"] is True
    assert_all_states_valid(msgs)

    # clear requires 5 s stable low=false
    engine.toggle_rain_low()
    clock.advance(4.9)
    engine.on_tick()
    assert engine.build_state()["sensors"]["rain_tank"]["low"] is True
    assert "LOW_RAIN_WATER" in engine.build_state()["alarms"]
    clock.advance(0.1)
    msgs = engine.on_tick()
    cleared = events(msgs, "alarm.cleared")
    assert len(cleared) == 1
    assert cleared[0]["code"] == "LOW_RAIN_WATER"
    assert cleared[0]["data"] == {"rain_tank_low": False}
    st = engine.build_state()
    assert st["sensors"]["rain_tank"]["low"] is False
    assert st["alarms"] == []
    assert all(z["blocked_by"] is None for z in st["actuators"]["irrigation"])
    assert msgs[-1]["retain"] is True
    assert_all_states_valid(msgs)


def test_raining_bounce_restarts_clear_debounce(engine, clock):
    engine.toggle_rain_low()
    clock.advance(3)
    engine.on_tick()
    assert engine.build_state()["sensors"]["rain_tank"]["low"] is True

    engine.toggle_rain_low()  # raw false -> pending clear
    clock.advance(4.0)
    engine.on_tick()
    engine.toggle_rain_low()  # raw true again before 5 s stable
    clock.advance(1.0)
    engine.on_tick()
    assert engine.build_state()["sensors"]["rain_tank"]["low"] is True
    clock.advance(10)
    engine.on_tick()
    assert engine.build_state()["sensors"]["rain_tank"]["low"] is True
    assert "LOW_RAIN_WATER" in engine.build_state()["alarms"]


def test_rain_low_interrupts_running_irrigation_with_failed_ack(engine, clock):
    cmd = make_cmd(engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 30}, cmd_id="rain-run")
    engine.handle_command(cmd)
    engine.toggle_rain_low()
    clock.advance(3)
    msgs = engine.on_tick()
    stopped = events(msgs, "actuator.stopped")
    assert len(stopped) == 1
    assert stopped[0]["target"] == "irrigation.zone.1"
    assert stopped[0]["data"] == {
        "source": "manual",
        "reason": "safe_block:LOW_RAIN_WATER",
        "runtime_s": 3,
    }
    failed = [a for a in acks(msgs) if a["cmd_id"] == "rain-run"]
    assert len(failed) == 1 and failed[0]["status"] == "failed"
    assert failed[0]["reason_code"] == "LOW_RAIN_WATER"
    raised = events(msgs, "alarm.raised")
    assert any(e["code"] == "LOW_RAIN_WATER" for e in raised)
    st = engine.build_state()
    assert st["actuators"]["irrigation"][0]["on"] is False
    assert st["actuators"]["irrigation"][0]["blocked_by"] == "LOW_RAIN_WATER"
    assert_all_states_valid(msgs)

    # commands rejected while the block is active
    rej = engine.handle_command(
        make_cmd(engine, clock, "run_actuator", "irrigation.zone.2", {"duration_s": 10}, cmd_id="rain-rej")
    )
    assert acks(rej)[0]["status"] == "rejected"
    assert acks(rej)[0]["reason_code"] == "LOW_RAIN_WATER"

    # clear after 5 s; irrigation unblocked
    engine.toggle_rain_low()
    clock.advance(5)
    clear_msgs = engine.on_tick()
    assert any(e["code"] == "LOW_RAIN_WATER" for e in events(clear_msgs, "alarm.cleared"))
    assert all(
        z["blocked_by"] is None
        for z in engine.build_state()["actuators"]["irrigation"]
    )


# ---------------------------------------------------------------------------
# Sump low
# ---------------------------------------------------------------------------
def test_sump_low_debounce_stops_return_pump_and_resumes_on_clear(engine, clock):
    assert engine.build_state()["actuators"]["return_pump"]["on"] is True
    engine.toggle_sump_low()
    clock.advance(2.9)
    engine.on_tick()
    assert engine.build_state()["sensors"]["sump"]["low"] is False
    assert engine.build_state()["actuators"]["return_pump"]["on"] is True

    clock.advance(0.1)
    msgs = engine.on_tick()
    stopped = events(msgs, "actuator.stopped")
    assert [(e["target"], e["data"]) for e in stopped] == [
        ("return_pump", {"source": "auto", "reason": "safe_block:SUMP_LOW", "runtime_s": 0})
    ]
    raised = events(msgs, "alarm.raised")
    assert [(e["code"], e["severity"], e["data"]) for e in raised] == [
        ("SUMP_LOW", "critical", {"sump_low": True})
    ]
    st = engine.build_state()
    assert st["sensors"]["sump"] == {"low": True, "valid": True}
    assert st["alarms"] == ["SUMP_LOW"]
    assert st["actuators"]["return_pump"] == {
        "on": False,
        "source": "off",
        "remaining_s": 0,
        "blocked_by": "SUMP_LOW",
    }
    # sump low does not block irrigation/mist
    assert all(z["blocked_by"] is None for z in st["actuators"]["irrigation"])
    assert st["actuators"]["mist"]["blocked_by"] is None
    assert_all_states_valid(msgs)

    # clear: 5 s debounce, alarm cleared, pump restarts with block_cleared
    engine.toggle_sump_low()
    clock.advance(4.9)
    engine.on_tick()
    assert engine.build_state()["actuators"]["return_pump"]["on"] is False
    clock.advance(0.1)
    msgs = engine.on_tick()
    assert any(e["code"] == "SUMP_LOW" for e in events(msgs, "alarm.cleared"))
    started = events(msgs, "actuator.started")
    assert len(started) == 1
    assert started[0]["target"] == "return_pump"
    assert started[0]["data"] == {"source": "auto", "reason": "block_cleared"}
    st = engine.build_state()
    assert st["alarms"] == []
    assert st["actuators"]["return_pump"] == {
        "on": True,
        "source": "auto",
        "remaining_s": 0,
        "blocked_by": None,
    }
    assert_all_states_valid(msgs)


# ---------------------------------------------------------------------------
# E-stop
# ---------------------------------------------------------------------------
def test_estop_200ms_both_ways_blocks_all_but_aerator(engine, clock):
    engine.handle_command(
        make_cmd(engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 30}, cmd_id="es-z1")
    )
    engine.handle_command(
        make_cmd(engine, clock, "run_actuator", "mist", {"duration_s": 30}, cmd_id="es-mist")
    )
    engine.toggle_estop()
    clock.advance(0.1)
    msgs = engine.on_tick()
    assert engine.build_state()["sensors"]["estop"] == {"engaged": False, "valid": True}
    assert engine.build_state()["alarms"] == []
    assert not any(e["type"] == "alarm.raised" for e in events(msgs))

    clock.advance(0.1)  # 200 ms
    msgs = engine.on_tick()
    stopped = events(msgs, "actuator.stopped")
    assert [e["target"] for e in stopped] == [
        "return_pump",
        "irrigation.zone.1",
        "mist",
    ]
    assert all(e["data"]["reason"] == "safe_block:E_STOP_ENGAGED" for e in stopped)
    failed = {a["cmd_id"]: a for a in acks(msgs) if a["status"] == "failed"}
    assert set(failed) == {"es-z1", "es-mist"}
    assert all(a["reason_code"] == "E_STOP_ENGAGED" for a in failed.values())
    raised = events(msgs, "alarm.raised")
    assert [(e["code"], e["severity"], e["data"]) for e in raised] == [
        ("E_STOP_ENGAGED", "critical", {"estop": True})
    ]
    st = engine.build_state()
    assert st["sensors"]["estop"] == {"engaged": True, "valid": True}
    assert st["alarms"] == ["E_STOP_ENGAGED"]
    assert all(
        z["on"] is False and z["blocked_by"] == "E_STOP_ENGAGED"
        for z in st["actuators"]["irrigation"]
    )
    assert st["actuators"]["mist"]["on"] is False
    assert st["actuators"]["mist"]["blocked_by"] == "E_STOP_ENGAGED"
    assert st["actuators"]["return_pump"]["on"] is False
    assert st["actuators"]["return_pump"]["blocked_by"] == "E_STOP_ENGAGED"
    assert st["actuators"]["aerator"] == {"on": True, "paused": False, "remaining_s": 0}
    assert_all_states_valid(msgs)

    # release is also debounced 200 ms
    engine.toggle_estop()
    clock.advance(0.1)
    engine.on_tick()
    assert engine.build_state()["sensors"]["estop"]["engaged"] is True
    clock.advance(0.1)
    msgs = engine.on_tick()
    cleared = events(msgs, "alarm.cleared")
    assert [(e["code"], e["data"]) for e in cleared] == [
        ("E_STOP_ENGAGED", {"estop": False})
    ]
    started = events(msgs, "actuator.started")
    assert [(e["target"], e["data"]) for e in started] == [
        ("return_pump", {"source": "auto", "reason": "block_cleared"})
    ]
    st = engine.build_state()
    assert st["sensors"]["estop"] == {"engaged": False, "valid": True}
    assert st["alarms"] == []
    assert st["actuators"]["return_pump"]["on"] is True
    assert_all_states_valid(msgs)


def test_estop_resumes_paused_aerator_but_keeps_return_pause_timer(engine, clock):
    engine.handle_command(make_cmd(engine, clock, "enter_maintenance", cmd_id="em"))
    engine.handle_command(
        make_cmd(engine, clock, "pause_aerator", "aerator", {"duration_s": 60}, cmd_id="pa")
    )
    engine.handle_command(
        make_cmd(engine, clock, "pause_return_pump", "return_pump", {"duration_s": 60}, cmd_id="pr")
    )
    assert engine.build_state()["actuators"]["aerator"]["paused"] is True
    assert engine.build_state()["actuators"]["return_pump"]["on"] is False
    engine.drain_outbox()

    engine.toggle_estop()
    clock.advance(0.2)
    msgs = engine.on_tick()
    started = events(msgs, "actuator.started")
    assert [(e["target"], e["data"]) for e in started] == [
        ("aerator", {"source": "maintenance", "reason": "estop_fail_safe"})
    ]
    st = engine.build_state()
    assert st["actuators"]["aerator"] == {"on": True, "paused": False, "remaining_s": 0}
    assert st["actuators"]["return_pump"]["on"] is False
    assert st["actuators"]["return_pump"]["blocked_by"] == "E_STOP_ENGAGED"
    assert st["actuators"]["return_pump"]["remaining_s"] > 0
    assert_all_states_valid(msgs)

    engine.toggle_estop()
    clock.advance(0.2)
    msgs = engine.on_tick()
    assert any(e["code"] == "E_STOP_ENGAGED" for e in events(msgs, "alarm.cleared"))
    st = engine.build_state()
    # Return pump pause timer survived the E-stop; still paused (not blocked anymore).
    assert st["mode"] == "MAINTENANCE"
    assert st["actuators"]["return_pump"]["on"] is False
    assert st["actuators"]["return_pump"]["blocked_by"] is None
    assert st["actuators"]["return_pump"]["remaining_s"] > 0
    assert st["actuators"]["aerator"]["on"] is True
    assert_all_states_valid(msgs)

    # pause expiry resumes the return pump
    clock.advance(60)
    msgs = engine.on_tick()
    started = events(msgs, "actuator.started")
    assert [e for e in started if e["target"] == "return_pump"][0]["data"] == {
        "source": "maintenance",
        "reason": "pause_expired",
    }
    assert engine.build_state()["actuators"]["return_pump"]["on"] is True


def test_block_priority_estop_over_rain_and_expander_over_all(engine, clock):
    engine.toggle_rain_low()
    clock.advance(3)
    engine.on_tick()
    engine.toggle_estop()
    clock.advance(0.2)
    msgs = engine.on_tick()
    st = engine.build_state()
    assert all(z["blocked_by"] == "E_STOP_ENGAGED" for z in st["actuators"]["irrigation"])
    assert st["actuators"]["return_pump"]["blocked_by"] == "E_STOP_ENGAGED"
    assert set(st["alarms"]) == {"LOW_RAIN_WATER", "E_STOP_ENGAGED"}
    assert_all_states_valid(msgs)

    msgs = engine.toggle_expander_fault()
    st = engine.build_state()
    assert all(z["blocked_by"] == "IO_EXPANDER_FAULT" for z in st["actuators"]["irrigation"])
    assert st["actuators"]["mist"]["blocked_by"] == "IO_EXPANDER_FAULT"
    assert st["actuators"]["return_pump"]["blocked_by"] == "IO_EXPANDER_FAULT"
    assert st["sensors"]["sump"]["valid"] is False
    assert st["sensors"]["estop"]["valid"] is False
    assert st["actuators"]["aerator"]["on"] is True
    assert set(st["alarms"]) == {
        "LOW_RAIN_WATER",
        "E_STOP_ENGAGED",
        "IO_EXPANDER_FAULT",
    }
    assert_all_states_valid(msgs)

    msgs = engine.toggle_expander_fault()
    st = engine.build_state()
    assert all(z["blocked_by"] == "E_STOP_ENGAGED" for z in st["actuators"]["irrigation"])
    assert st["actuators"]["mist"]["blocked_by"] == "E_STOP_ENGAGED"
    assert st["actuators"]["return_pump"]["blocked_by"] == "E_STOP_ENGAGED"
    assert st["sensors"]["sump"]["valid"] is True
    assert st["sensors"]["estop"]["valid"] is True
    assert "IO_EXPANDER_FAULT" not in st["alarms"]
    assert_all_states_valid(msgs)

    engine.toggle_estop()
    clock.advance(0.2)
    msgs = engine.on_tick()
    st = engine.build_state()
    assert all(z["blocked_by"] == "LOW_RAIN_WATER" for z in st["actuators"]["irrigation"])
    assert st["actuators"]["mist"]["blocked_by"] is None
    assert st["actuators"]["return_pump"]["blocked_by"] is None
    assert st["actuators"]["return_pump"]["on"] is True
    assert set(st["alarms"]) == {"LOW_RAIN_WATER"}
    assert_all_states_valid(msgs)


# ---------------------------------------------------------------------------
# DHT fault
# ---------------------------------------------------------------------------
def test_dht_fault_immediate_invalid_alarm_after_3_samples_and_clear(engine, clock):
    mist = make_cmd(engine, clock, "run_actuator", "mist", {"duration_s": 30}, cmd_id="dht-mist")
    engine.handle_command(mist)
    assert engine.build_state()["actuators"]["mist"]["on"] is True

    msgs = engine.toggle_dht_fault()
    st = states(msgs)[-1]
    assert st["sensors"]["air"] == {"temp_c": None, "rh_pct": None, "valid": False}
    assert st["actuators"]["mist"]["blocked_by"] == "DHT_INVALID"
    assert st["alarms"] == []  # alarm waits for 3 consecutive invalid samples
    stopped = events(msgs, "actuator.stopped")
    assert len(stopped) == 1 and stopped[0]["target"] == "mist"
    assert stopped[0]["data"]["reason"] == "safe_block:DHT_INVALID"
    failed = [a for a in acks(msgs) if a["cmd_id"] == "dht-mist"]
    assert failed[0]["status"] == "failed" and failed[0]["reason_code"] == "DHT_INVALID"
    assert msgs[-1]["retain"] is True
    assert_all_states_valid(msgs)

    rej = engine.handle_command(
        make_cmd(engine, clock, "run_actuator", "mist", {"duration_s": 10}, cmd_id="dht-rej")
    )
    assert acks(rej)[0]["reason_code"] == "DHT_INVALID"

    # 3 invalid samples at sensor_ms=2000 -> 6 s
    clock.advance(5.9)
    engine.on_tick()
    assert "DHT_FAULT" not in engine.build_state()["alarms"]
    clock.advance(0.1)
    msgs = engine.on_tick()
    raised = events(msgs, "alarm.raised")
    assert [(e["code"], e["severity"], e["data"]) for e in raised] == [
        ("DHT_FAULT", "warning", {"consecutive_failures": 3})
    ]
    assert engine.build_state()["alarms"] == ["DHT_FAULT"]
    assert_all_states_valid(msgs)

    # release: air valid immediately, alarm clears after 3 valid samples (6 s)
    msgs = engine.toggle_dht_fault()
    st = states(msgs)[-1]
    assert st["sensors"]["air"] == {"temp_c": 28.4, "rh_pct": 61.0, "valid": True}
    assert "DHT_FAULT" in st["alarms"]
    clock.advance(5.9)
    engine.on_tick()
    assert "DHT_FAULT" in engine.build_state()["alarms"]
    clock.advance(0.1)
    msgs = engine.on_tick()
    cleared = events(msgs, "alarm.cleared")
    assert [(e["code"], e["severity"], e["data"]) for e in cleared] == [
        ("DHT_FAULT", "warning", {"consecutive_valid": 3})
    ]
    st = engine.build_state()
    assert st["alarms"] == []
    assert st["actuators"]["mist"]["blocked_by"] is None
    assert_all_states_valid(msgs)

    # mist allowed again once air is valid (even while alarm was still clearing)
    ok = make_cmd(engine, clock, "run_actuator", "mist", {"duration_s": 5}, cmd_id="dht-ok")
    assert acks(engine.handle_command(ok))[0]["status"] == "accepted"


# ---------------------------------------------------------------------------
# Soil sensor fault (zone 3)
# ---------------------------------------------------------------------------
def test_soil_fault_immediate_invalid_blocks_auto_but_allows_manual(engine, clock):
    eng = make_engine(clock, initial_mode="AUTO")
    # zone 3 auto-starts on tick (29.4% < 35%)
    eng.on_tick()
    assert eng.build_state()["actuators"]["irrigation"][2]["on"] is True

    msgs = eng.toggle_soil_fault()
    st = states(msgs)[-1]
    assert st["sensors"]["soil"][2] == {"zone": 3, "raw": 0, "pct": 0, "valid": False}
    assert st["sensors"]["soil"][0] == {"zone": 1, "raw": 1840, "pct": 42.5, "valid": True}
    assert st["alarms"] == []  # 30 s persistence before SOIL_SENSOR_FAULT
    assert st["actuators"]["irrigation"][2]["on"] is False
    assert st["actuators"]["irrigation"][2]["blocked_by"] == "SENSOR_INVALID"
    assert all(
        z["blocked_by"] is None for i, z in enumerate(st["actuators"]["irrigation"]) if i != 2
    )
    stopped = events(msgs, "actuator.stopped")
    assert len(stopped) == 1 and stopped[0]["target"] == "irrigation.zone.3"
    assert stopped[0]["data"]["reason"] == "safe_block:SENSOR_INVALID"
    assert msgs[-1]["retain"] is True
    assert_all_states_valid(msgs)

    # manual run on the invalid zone is allowed
    man = make_cmd(eng, clock, "run_actuator", "irrigation.zone.3", {"duration_s": 5}, cmd_id="soil-man")
    run_msgs = eng.handle_command(man)
    assert acks(run_msgs)[0]["status"] == "accepted"
    st = states(run_msgs)[-1]["actuators"]["irrigation"][2]
    assert st["on"] is True and st["source"] == "manual" and st["blocked_by"] is None
    assert_all_states_valid(run_msgs)
    done = tick_for(eng, clock, 5, step=5)
    assert any(a["cmd_id"] == "soil-man" and a["status"] == "completed" for a in acks(done))
    assert eng.build_state()["actuators"]["irrigation"][2]["blocked_by"] == "SENSOR_INVALID"

    # SOIL_SENSOR_FAULT raised once at 30 s total invalid time
    tick_for(eng, clock, 24.9, step=5)
    assert "SOIL_SENSOR_FAULT" not in eng.build_state()["alarms"]
    clock.advance(0.1)
    msgs = eng.on_tick()
    raised = [e for e in events(msgs, "alarm.raised") if e["code"] == "SOIL_SENSOR_FAULT"]
    assert len(raised) == 1
    assert raised[0]["severity"] == "warning"
    assert raised[0]["data"] == {"zones": [3]}
    assert eng.build_state()["alarms"] == ["SOIL_SENSOR_FAULT"]
    assert_all_states_valid(msgs)

    # release: valid immediately, alarm clears after 10 s all-valid
    rel = eng.toggle_soil_fault()
    st = states(rel)[-1]
    assert st["sensors"]["soil"][2] == {"zone": 3, "raw": 2050, "pct": 29.4, "valid": True}
    assert "SOIL_SENSOR_FAULT" in st["alarms"]
    assert st["actuators"]["irrigation"][2]["blocked_by"] is None
    clock.advance(9.9)
    eng.on_tick()
    assert "SOIL_SENSOR_FAULT" in eng.build_state()["alarms"]
    clock.advance(0.1)
    msgs = eng.on_tick()
    cleared = [e for e in events(msgs, "alarm.cleared") if e["code"] == "SOIL_SENSOR_FAULT"]
    assert len(cleared) == 1
    assert cleared[0]["data"] == {"zones": []}
    assert eng.build_state()["alarms"] == []
    assert_all_states_valid(msgs)


# ---------------------------------------------------------------------------
# IO expander fault
# ---------------------------------------------------------------------------
def test_expander_fault_immediate_failsafe_and_release(clock):
    eng = make_engine(clock)
    eng.handle_command(
        make_cmd(eng, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 30}, cmd_id="ex-z1")
    )
    eng.handle_command(
        make_cmd(eng, clock, "run_actuator", "mist", {"duration_s": 30}, cmd_id="ex-mist")
    )
    eng.drain_outbox()
    clock.advance(2)
    eng.on_tick()
    eng.drain_outbox()

    msgs = eng.toggle_expander_fault()
    st = states(msgs)[-1]
    assert st["alarms"] == ["IO_EXPANDER_FAULT"]
    assert st["sensors"]["sump"]["valid"] is False
    assert st["sensors"]["estop"]["valid"] is False
    assert st["sensors"]["rain_tank"]["valid"] is True
    assert all(
        z["on"] is False and z["blocked_by"] == "IO_EXPANDER_FAULT"
        for z in st["actuators"]["irrigation"]
    )
    assert st["actuators"]["mist"]["on"] is False
    assert st["actuators"]["mist"]["blocked_by"] == "IO_EXPANDER_FAULT"
    assert st["actuators"]["return_pump"]["on"] is False
    assert st["actuators"]["return_pump"]["blocked_by"] == "IO_EXPANDER_FAULT"
    assert st["actuators"]["aerator"] == {"on": True, "paused": False, "remaining_s": 0}
    raised = events(msgs, "alarm.raised")
    assert [(e["code"], e["severity"], e["data"]) for e in raised] == [
        ("IO_EXPANDER_FAULT", "critical", {"expander_fault": True})
    ]
    stopped = {e["target"]: e for e in events(msgs, "actuator.stopped")}
    assert set(stopped) == {"return_pump", "irrigation.zone.1", "mist"}
    assert all(e["data"]["reason"] == "safe_block:IO_EXPANDER_FAULT" for e in stopped.values())
    failed = {a["cmd_id"]: a for a in acks(msgs) if a["status"] == "failed"}
    assert set(failed) == {"ex-z1", "ex-mist"}
    assert all(a["reason_code"] == "IO_EXPANDER_FAULT" for a in failed.values())
    assert msgs[-1]["retain"] is True
    assert_all_states_valid(msgs)

    msgs = eng.toggle_expander_fault()
    st = states(msgs)[-1]
    assert st["alarms"] == []
    assert st["sensors"]["sump"] == {"low": False, "valid": True}
    assert st["sensors"]["estop"] == {"engaged": False, "valid": True}
    assert st["actuators"]["return_pump"]["on"] is True
    assert st["actuators"]["return_pump"]["blocked_by"] is None
    assert all(z["blocked_by"] is None for z in st["actuators"]["irrigation"])
    assert st["actuators"]["mist"]["blocked_by"] is None
    cleared = events(msgs, "alarm.cleared")
    assert [(e["code"], e["data"]) for e in cleared] == [
        ("IO_EXPANDER_FAULT", {"expander_fault": False})
    ]
    started = events(msgs, "actuator.started")
    assert [(e["target"], e["data"]) for e in started] == [
        ("return_pump", {"source": "auto", "reason": "block_cleared"})
    ]
    assert_all_states_valid(msgs)


def test_expander_fault_clears_maintenance_pauses(clock):
    eng = make_engine(clock)
    eng.handle_command(make_cmd(eng, clock, "enter_maintenance", cmd_id="em"))
    eng.handle_command(
        make_cmd(eng, clock, "pause_aerator", "aerator", {"duration_s": 60}, cmd_id="pa")
    )
    eng.handle_command(
        make_cmd(eng, clock, "pause_return_pump", "return_pump", {"duration_s": 60}, cmd_id="pr")
    )
    eng.drain_outbox()
    msgs = eng.toggle_expander_fault()
    started = events(msgs, "actuator.started")
    assert [(e["target"], e["data"]) for e in started] == [
        ("aerator", {"source": "maintenance", "reason": "expander_fail_safe"})
    ]
    st = states(msgs)[-1]
    assert st["actuators"]["aerator"] == {"on": True, "paused": False, "remaining_s": 0}
    assert st["actuators"]["return_pump"] == {
        "on": False,
        "source": "off",
        "remaining_s": 0,
        "blocked_by": "IO_EXPANDER_FAULT",
    }
    assert_all_states_valid(msgs)

    msgs = eng.toggle_expander_fault()
    st = states(msgs)[-1]
    assert st["mode"] == "MAINTENANCE"
    # return pump resumes in maintenance mode after the block clears
    assert st["actuators"]["return_pump"]["on"] is True
    assert st["actuators"]["return_pump"]["source"] == "maintenance"
    assert_all_states_valid(msgs)


# ---------------------------------------------------------------------------
# Tank temperature
# ---------------------------------------------------------------------------
def test_tank_temp_high_alarm_10s_and_hysteresis(engine, clock):
    msgs = engine.set_tank_temp(31.0)
    assert states(msgs)[-1]["sensors"]["tank_water"] == {"temp_c": 31.0, "valid": True}
    clock.advance(9.9)
    engine.on_tick()
    assert "TANK_TEMP_HIGH" not in engine.build_state()["alarms"]
    clock.advance(0.1)
    msgs = engine.on_tick()
    raised = events(msgs, "alarm.raised")
    assert [(e["code"], e["severity"]) for e in raised] == [("TANK_TEMP_HIGH", "warning")]
    assert raised[0]["data"] == {"temp_c": 31.0, "min_c": 22, "max_c": 30}
    assert engine.build_state()["alarms"] == ["TANK_TEMP_HIGH"]
    assert_all_states_valid(msgs)

    # 29.6 is not below 30 - 0.5 -> cannot clear
    engine.set_tank_temp(29.6)
    clock.advance(10)
    msgs = engine.on_tick()
    assert "TANK_TEMP_HIGH" in engine.build_state()["alarms"]
    assert not any(e["type"] == "alarm.cleared" for e in events(msgs))

    # 29.4 < 29.5 for 10 s clears
    engine.set_tank_temp(29.4)
    clock.advance(9.9)
    engine.on_tick()
    assert "TANK_TEMP_HIGH" in engine.build_state()["alarms"]
    clock.advance(0.1)
    msgs = engine.on_tick()
    cleared = events(msgs, "alarm.cleared")
    assert [(e["code"], e["severity"]) for e in cleared] == [("TANK_TEMP_HIGH", "warning")]
    assert cleared[0]["data"] == {"temp_c": 29.4, "min_c": 22, "max_c": 30}
    assert engine.build_state()["alarms"] == []
    assert_all_states_valid(msgs)


def test_tank_temp_low_alarm_10s_and_hysteresis(engine, clock):
    engine.set_tank_temp(21.0)
    clock.advance(9.9)
    engine.on_tick()
    assert "TANK_TEMP_LOW" not in engine.build_state()["alarms"]
    clock.advance(0.1)
    msgs = engine.on_tick()
    raised = events(msgs, "alarm.raised")
    assert [(e["code"], e["severity"]) for e in raised] == [("TANK_TEMP_LOW", "warning")]
    assert raised[0]["data"] == {"temp_c": 21.0, "min_c": 22, "max_c": 30}
    assert engine.build_state()["alarms"] == ["TANK_TEMP_LOW"]
    assert_all_states_valid(msgs)

    # 22.4 is not above 22 + 0.5 -> cannot clear
    engine.set_tank_temp(22.4)
    clock.advance(10)
    engine.on_tick()
    assert "TANK_TEMP_LOW" in engine.build_state()["alarms"]

    # 22.6 > 22.5 for 10 s clears
    engine.set_tank_temp(22.6)
    clock.advance(9.9)
    engine.on_tick()
    assert "TANK_TEMP_LOW" in engine.build_state()["alarms"]
    clock.advance(0.1)
    msgs = engine.on_tick()
    cleared = events(msgs, "alarm.cleared")
    assert [(e["code"], e["severity"]) for e in cleared] == [("TANK_TEMP_LOW", "warning")]
    assert engine.build_state()["alarms"] == []
    assert_all_states_valid(msgs)


def test_tank_temp_adjust_and_toggle_helpers(engine, clock):
    msgs = engine.adjust_tank_temp(+1.0)
    assert states(msgs)[-1]["sensors"]["tank_water"]["temp_c"] == 26.1
    msgs = engine.adjust_tank_temp(-1.0)
    assert states(msgs)[-1]["sensors"]["tank_water"]["temp_c"] == 25.1
    high = engine.set_tank_temp(31)
    assert states(high)[-1]["sensors"]["tank_water"]["temp_c"] == 31.0
    reset = engine.toggle_tank_temp_high()
    assert states(reset)[-1]["sensors"]["tank_water"]["temp_c"] == 25.1
    low = engine.toggle_tank_temp_low()
    assert states(low)[-1]["sensors"]["tank_water"]["temp_c"] == 21.0
    back = engine.toggle_tank_temp_low()
    assert states(back)[-1]["sensors"]["tank_water"]["temp_c"] == 25.1


# ---------------------------------------------------------------------------
# Auto irrigation / mist rules
# ---------------------------------------------------------------------------
def test_manual_mode_never_auto_starts(engine, clock):
    msgs = tick_for(engine, clock, 15, step=5)
    assert events(msgs, "actuator.started") == []
    assert engine.build_state()["actuators"]["irrigation"][2]["on"] is False


def test_auto_mode_starts_dry_zone_3_runs_8s_and_respects_cooldown(engine, clock):
    engine.handle_command(make_cmd(engine, clock, "set_mode", params={"mode": "AUTO"}, cmd_id="auto"))
    msgs = engine.on_tick()
    started = events(msgs, "actuator.started")
    assert [(e["target"], e["data"]) for e in started] == [
        ("irrigation.zone.3", {"source": "auto", "reason": "soil_dry"})
    ]
    st = states(msgs)[-1]
    z3 = st["actuators"]["irrigation"][2]
    assert z3["on"] is True and z3["source"] == "auto" and z3["remaining_s"] == 8
    assert st["mode"] == "AUTO"
    assert_all_states_valid(msgs)

    clock.advance(8)
    msgs = engine.on_tick()
    stopped = events(msgs, "actuator.stopped")
    assert len(stopped) == 1
    assert stopped[0]["target"] == "irrigation.zone.3"
    assert stopped[0]["data"] == {
        "source": "auto",
        "reason": "duration_elapsed",
        "runtime_s": 8,
    }
    assert events(msgs, "actuator.completed") == []  # auto runs have no cmd_id
    assert acks(msgs) == []
    st = engine.build_state()
    assert st["actuators"]["irrigation"][2]["on"] is False
    assert st["actuators"]["irrigation"][2]["today_runtime_s"] == 8
    assert st["actuators"]["irrigation"][2]["blocked_by"] is None  # COOLDOWN never reported
    assert_all_states_valid(msgs)

    # within cooldown: no restart
    clock.advance(1)
    msgs = engine.on_tick()
    assert events(msgs, "actuator.started") == []
    clock.advance(298)  # t_stop + 299
    msgs = engine.on_tick()
    assert events(msgs, "actuator.started") == []

    # at exactly cooldown_s (300 s) auto starts again
    clock.advance(1)
    msgs = engine.on_tick()
    started = events(msgs, "actuator.started")
    assert [(e["target"], e["data"]["source"]) for e in started] == [
        ("irrigation.zone.3", "auto")
    ]
    assert_all_states_valid(msgs)


def test_manual_run_allowed_during_auto_cooldown(engine, clock):
    engine.handle_command(make_cmd(engine, clock, "set_mode", params={"mode": "AUTO"}, cmd_id="auto"))
    engine.on_tick()  # auto starts zone 3
    clock.advance(8)
    engine.on_tick()  # auto stops, cooldown 300 s
    assert engine.build_state()["actuators"]["irrigation"][2]["blocked_by"] is None

    clock.advance(10)
    cmd = make_cmd(engine, clock, "run_actuator", "irrigation.zone.3", {"duration_s": 5}, cmd_id="cd-manual")
    msgs = engine.handle_command(cmd)
    assert acks(msgs)[0]["status"] == "accepted"
    st = states(msgs)[-1]["actuators"]["irrigation"][2]
    assert st["on"] is True and st["source"] == "manual" and st["blocked_by"] is None
    done = tick_for(engine, clock, 5, step=5)
    assert any(a["cmd_id"] == "cd-manual" and a["status"] == "completed" for a in acks(done))
    assert engine.build_state()["actuators"]["irrigation"][2]["today_runtime_s"] == 13
    assert_all_states_valid(msgs + done)


def test_auto_blocked_by_rain_low_and_disabled_zone(clock):
    eng = make_engine(clock, initial_mode="AUTO")
    eng.toggle_rain_low()
    clock.advance(3)
    eng.on_tick()
    assert eng.build_state()["alarms"] == ["LOW_RAIN_WATER"]
    msgs = eng.on_tick()
    assert events(msgs, "actuator.started") == []
    st = eng.build_state()
    assert all(z["blocked_by"] == "LOW_RAIN_WATER" and not z["on"] for z in st["actuators"]["irrigation"])

    # disabled zone is skipped even with dry soil (configure in MANUAL, then switch to AUTO)
    clock2 = type(clock)(clock.now())
    eng2 = make_engine(clock2, initial_mode="MANUAL")
    cfg = _cfg_v2(lambda c: c["irrigation"]["zones"][2].update({"enabled": False}))
    eng2.handle_config(cfg)
    eng2.drain_outbox()
    eng2.handle_command(make_cmd(eng2, clock2, "set_mode", params={"mode": "AUTO"}, cmd_id="m-auto"))
    eng2.drain_outbox()
    msgs = eng2.on_tick()
    assert events(msgs, "actuator.started") == []
    assert eng2.build_state()["actuators"]["irrigation"][2]["on"] is False
    assert_all_states_valid(msgs)


def test_auto_daily_limit_stops_automatic_runs(clock):
    eng = make_engine(clock, initial_mode="MANUAL")

    def tune(c):
        z3 = c["irrigation"]["zones"][2]
        z3.update({"max_run_s": 30, "cooldown_s": 30, "max_runtime_per_day_s": 60})

    eng.handle_config(_cfg_v2(tune))
    eng.handle_command(make_cmd(eng, clock, "set_mode", params={"mode": "AUTO"}, cmd_id="m-auto"))
    eng.drain_outbox()
    msgs = eng.on_tick()
    assert [(e["target"], e["data"]["source"]) for e in events(msgs, "actuator.started")] == [
        ("irrigation.zone.3", "auto")
    ]
    clock.advance(30)
    eng.on_tick()
    assert eng.build_state()["actuators"]["irrigation"][2]["today_runtime_s"] == 30

    clock.advance(30)
    msgs = eng.on_tick()
    assert len(events(msgs, "actuator.started")) == 1
    clock.advance(30)
    eng.on_tick()
    st = eng.build_state()
    z3 = st["actuators"]["irrigation"][2]
    assert z3["today_runtime_s"] == 60
    assert z3["on"] is False
    assert z3["blocked_by"] == "DAILY_LIMIT"

    clock.advance(30)
    msgs = eng.on_tick()
    assert events(msgs, "actuator.started") == []
    rej = eng.handle_command(
        make_cmd(eng, clock, "run_actuator", "irrigation.zone.3", {"duration_s": 5}, cmd_id="auto-dl")
    )
    assert acks(rej)[0]["status"] == "rejected"
    assert acks(rej)[0]["reason_code"] == "DAILY_LIMIT"


def test_auto_mist_starts_when_below_rh_threshold_and_respects_cooldown(clock):
    eng = make_engine(clock, initial_mode="MANUAL")

    def tune(c):
        c["mist"].update(
            {
                "on_below_rh": 70,
                "off_above_rh": 80,
                "max_run_s": 5,
                "cooldown_s": 30,
                "max_runtime_per_day_s": 60,
            }
        )

    eng.handle_config(_cfg_v2(tune))
    eng.handle_command(make_cmd(eng, clock, "set_mode", params={"mode": "AUTO"}, cmd_id="m-auto"))
    eng.drain_outbox()
    msgs = eng.on_tick()
    started = events(msgs, "actuator.started")
    # RH 61 < 70; zone 3 is also dry and starts in AUTO.
    mist_started = [e for e in started if e["target"] == "mist"]
    assert len(mist_started) == 1
    assert mist_started[0]["data"] == {"source": "auto", "reason": "low_humidity"}
    mist = states(msgs)[-1]["actuators"]["mist"]
    assert mist["on"] is True and mist["source"] == "auto" and mist["remaining_s"] == 5
    assert_all_states_valid(msgs)

    clock.advance(5)
    msgs = eng.on_tick()
    assert any(
        e["target"] == "mist" and e["data"]["reason"] == "duration_elapsed"
        for e in events(msgs, "actuator.stopped")
    )
    assert eng.build_state()["actuators"]["mist"]["today_runtime_s"] == 5
    assert eng.build_state()["actuators"]["mist"]["blocked_by"] is None

    clock.advance(29)
    msgs = eng.on_tick()
    assert not any(e["target"] == "mist" for e in events(msgs, "actuator.started"))
    clock.advance(1)
    msgs = eng.on_tick()
    assert any(
        e["target"] == "mist" and e["data"] == {"source": "auto", "reason": "low_humidity"}
        for e in events(msgs, "actuator.started")
    )
