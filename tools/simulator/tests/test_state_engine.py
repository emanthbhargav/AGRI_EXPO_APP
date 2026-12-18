"""State snapshot, invariant, cadence, clock and runtime-counter tests."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from conftest import (
    FakeClock,
    T0,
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

from simcore import (
    DEFAULT_CONFIG_HASH,
    DEFAULT_CONFIG_VERSION,
    SimulatorEngine,
    assert_state_invariants,
    is_valid_state,
    local_day,
)


def test_initial_state_matches_brief(engine):
    state = engine.build_state()
    assert_state_invariants(state)
    assert state["schema"] == 1
    assert state["source"] == "simulator"
    assert state["device_id"] == "fl-esp32-001"
    assert state["hardware_rev"] == "B"
    assert state["fw"] == "h0-0.1.0"
    assert re.fullmatch(r"[0-9a-f]{8}", state["boot_id"])
    assert state["seq"] == 2  # boot event consumed seq 1
    assert state["ts_utc"] == "2026-12-17T08:30:12Z"
    assert state["uptime_ms"] == 0
    assert state["clock_synced"] is True
    assert state["day"] == "2026-12-17"
    assert state["mode"] == "MANUAL"
    assert state["livestock_mode"] == "model"
    assert state["config_version"] == DEFAULT_CONFIG_VERSION == 1
    assert state["config_hash"] == DEFAULT_CONFIG_HASH == "8a8224ba"
    assert state["wifi"] == {"rssi_dbm": -66}
    assert state["alarms"] == []

    sensors = state["sensors"]
    assert sensors["soil"] == [
        {"zone": 1, "raw": 1840, "pct": 42.5, "valid": True},
        {"zone": 2, "raw": 1700, "pct": 50.0, "valid": True},
        {"zone": 3, "raw": 2050, "pct": 29.4, "valid": True},
        {"zone": 4, "raw": 1600, "pct": 46.0, "valid": True},
    ]
    assert sensors["air"] == {"temp_c": 28.4, "rh_pct": 61.0, "valid": True}
    assert sensors["tank_water"] == {"temp_c": 25.1, "valid": True}
    assert sensors["rain_tank"] == {"low": False, "valid": True}
    assert sensors["sump"] == {"low": False, "valid": True}
    assert sensors["estop"] == {"engaged": False, "valid": True}
    assert sensors["ir"] == [
        {"zone": z, "detected": False, "valid": True} for z in (1, 2, 3, 4)
    ]

    acts = state["actuators"]
    assert acts["irrigation"] == [
        {
            "zone": z,
            "on": False,
            "source": "off",
            "remaining_s": 0,
            "today_runtime_s": 0,
            "blocked_by": None,
        }
        for z in (1, 2, 3, 4)
    ]
    assert acts["mist"] == {
        "on": False,
        "source": "off",
        "remaining_s": 0,
        "today_runtime_s": 0,
        "blocked_by": None,
    }
    assert acts["return_pump"] == {
        "on": True,
        "source": "auto",
        "remaining_s": 0,
        "blocked_by": None,
    }
    assert acts["aerator"] == {"on": True, "paused": False, "remaining_s": 0}


def test_boot_emits_boot_event_then_retained_state(clock):
    eng = make_engine(clock)
    # make_engine drained the boot messages; rebuild through a fresh engine to inspect.
    eng2 = SimulatorEngine(
        clock=clock.now,
        boot_id="a3f91c2e",
        event_id_factory=lambda: "8b1f0e8e-3a5e-4e43-9f2e-7a1e6f2c1b10",
    )
    msgs = eng2.drain_outbox()
    assert len(msgs) == 2
    boot = msgs[0]
    assert boot["channel"] == "events"
    assert boot["retain"] is False and boot["qos"] == 1
    p = boot["payload"]
    assert p["type"] == "boot"
    assert p["seq"] == 1
    assert p["severity"] is None and p["code"] is None and p["target"] is None
    assert p["cmd_id"] is None and p["reason_code"] is None
    assert p["source"] == "simulator"
    assert p["boot_id"] == "a3f91c2e"
    assert p["ts_utc"] == "2026-12-17T08:30:12Z"
    assert p["data"] == {"reset_cause": "power_on", "mode": "MANUAL"}
    for key in (
        "schema",
        "event_id",
        "source",
        "device_id",
        "boot_id",
        "seq",
        "ts_utc",
        "type",
        "severity",
        "code",
        "target",
        "cmd_id",
        "reason_code",
        "data",
    ):
        assert key in p
    state_msg = msgs[1]
    assert state_msg["channel"] == "state"
    assert state_msg["retain"] is True and state_msg["qos"] == 1
    assert state_msg["payload"]["seq"] == 2
    assert is_valid_state(state_msg["payload"])


def test_boot_id_is_random_8_hex(clock):
    a = SimulatorEngine(clock=clock.now)
    b = SimulatorEngine(clock=clock.now)
    assert re.fullmatch(r"[0-9a-f]{8}", a.boot_id)
    assert re.fullmatch(r"[0-9a-f]{8}", b.boot_id)
    assert a.boot_id != b.boot_id


def test_initial_auto_mode_override_starts_dry_zone(clock):
    eng = make_engine(clock, initial_mode="AUTO")
    assert eng.build_state()["mode"] == "AUTO"
    msgs = eng.on_tick()
    started = events(msgs, "actuator.started")
    assert [(e["target"], e["data"]) for e in started] == [
        ("irrigation.zone.3", {"source": "auto", "reason": "soil_dry"})
    ]
    state = states(msgs)[-1]
    assert state["actuators"]["irrigation"][2]["on"] is True
    assert state["actuators"]["irrigation"][2]["source"] == "auto"
    assert state["actuators"]["irrigation"][2]["remaining_s"] == 8
    assert msgs[-1]["retain"] is True
    assert_all_states_valid(msgs)


def test_build_state_is_non_mutating(engine):
    before = engine.build_state()
    after = engine.build_state()
    assert before == after
    assert engine.drain_outbox() == []
    assert engine.build_state()["seq"] == 2


def test_periodic_non_retained_every_5s_and_retained_every_30s(engine, clock):
    for _ in range(4):
        clock.advance(1)
        assert engine.on_tick() == []
    clock.advance(1)  # t + 5
    m5 = engine.on_tick()
    assert [m["channel"] for m in m5] == ["state"]
    assert m5[0]["retain"] is False and m5[0]["qos"] == 0
    assert m5[0]["payload"]["ts_utc"] == "2026-12-17T08:30:17Z"

    for expected_ts, retain in (
        ("2026-12-17T08:30:22Z", False),
        ("2026-12-17T08:30:27Z", False),
        ("2026-12-17T08:30:32Z", False),
        ("2026-12-17T08:30:37Z", False),
        ("2026-12-17T08:30:42Z", True),  # t + 30 -> retained cadence wins
    ):
        for _ in range(5):
            clock.advance(1)
            msgs = engine.on_tick()
            if payloads(msgs, "state") and states(msgs)[-1]["ts_utc"] == expected_ts:
                break
        else:
            raise AssertionError(f"no state at {expected_ts}")
        assert msgs[-1]["retain"] is retain
        if retain:
            assert msgs[-1]["qos"] == 1
    assert states(m5)[0]["seq"] == 3
    # after a retained snapshot, periodic cadence continues from it
    clock.advance(5)
    m = engine.on_tick()
    assert m and m[0]["retain"] is False


def test_retained_state_on_important_changes(engine, clock):
    # mode change
    msgs = engine.handle_command(make_cmd(engine, clock, "set_mode", params={"mode": "AUTO"}))
    st = by_channel(msgs, "state")
    assert len(st) == 1 and st[0]["retain"] is True
    assert st[0]["payload"]["mode"] == "AUTO"

    # actuator start (auto zone 3 kicks in on tick; important retained)
    tick_msgs = engine.on_tick()
    assert any(e["type"] == "actuator.started" for e in events(tick_msgs))
    assert tick_msgs[-1]["channel"] == "state" and tick_msgs[-1]["retain"] is True

    # actuator stop at deadline
    clock.advance(8)
    stop_msgs = engine.on_tick()
    assert any(e["type"] == "actuator.stopped" for e in events(stop_msgs))
    assert stop_msgs[-1]["channel"] == "state" and stop_msgs[-1]["retain"] is True

    # alarm raise/clear retain
    engine.toggle_rain_low()
    clock.advance(3)
    rain_msgs = engine.on_tick()
    assert any(e["type"] == "alarm.raised" for e in events(rain_msgs))
    assert rain_msgs[-1]["channel"] == "state" and rain_msgs[-1]["retain"] is True
    engine.toggle_rain_low()
    clock.advance(5)
    clear_msgs = engine.on_tick()
    assert any(e["type"] == "alarm.cleared" for e in events(clear_msgs))
    assert clear_msgs[-1]["channel"] == "state" and clear_msgs[-1]["retain"] is True


def test_seq_monotonic_and_shared_across_states_and_events(engine, clock):
    all_msgs: list[dict] = []
    all_msgs += engine.handle_command(
        make_cmd(engine, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 10})
    )
    all_msgs += engine.handle_command(
        make_cmd(engine, clock, "run_actuator", "mist", {"duration_s": 5})
    )
    all_msgs += tick_for(engine, clock, 10, step=1)
    seqs = [
        m["payload"]["seq"]
        for m in all_msgs
        if m["channel"] in ("state", "events")
    ]
    assert seqs == list(range(seqs[0], seqs[0] + len(seqs)))
    assert seqs[0] == 3  # continues from boot event 1 + boot state 2
    assert seqs == sorted(set(seqs))
    assert_all_states_valid(all_msgs)


def test_clock_unsynced_state_ts_null_alarm_after_30s_and_clear(engine, clock):
    out = engine.toggle_clock_synced()
    st = states(out)[-1]
    assert st["clock_synced"] is False
    assert st["ts_utc"] is None
    assert st["day"] == "2026-12-17"
    assert st["alarms"] == []
    assert out[-1]["retain"] is True
    assert_all_states_valid(out)

    msgs = tick_for(engine, clock, 29, step=1)
    assert "CLOCK_UNSYNCED" not in engine.build_state()["alarms"]
    msgs = tick_for(engine, clock, 1, step=1)
    raised = [e for e in events(msgs, "alarm.raised") if e["code"] == "CLOCK_UNSYNCED"]
    assert len(raised) == 1
    assert raised[0]["severity"] == "warning"
    assert raised[0]["data"] == {"clock_synced": False}
    assert raised[0]["ts_utc"] is None
    assert "CLOCK_UNSYNCED" in engine.build_state()["alarms"]
    assert_all_states_valid(msgs)

    # all commands are rejected while clock is unsynced
    rej = engine.handle_command(make_cmd(engine, clock, "set_mode", params={"mode": "AUTO"}))
    a = acks(rej)
    assert [(x["status"], x["reason_code"]) for x in a] == [("rejected", "CLOCK_UNSYNCED")]
    assert rej[0]["payload"]["ts_utc"] is None
    assert events(rej, "command.rejected")[0]["reason_code"] == "CLOCK_UNSYNCED"

    resync = engine.toggle_clock_synced()
    cleared = [e for e in events(resync, "alarm.cleared") if e["code"] == "CLOCK_UNSYNCED"]
    assert len(cleared) == 1
    assert cleared[0]["data"] == {"clock_synced": True}
    assert engine.build_state()["clock_synced"] is True
    assert engine.build_state()["ts_utc"] == "2026-12-17T08:30:42Z"
    assert "CLOCK_UNSYNCED" not in engine.build_state()["alarms"]
    assert_all_states_valid(resync)


def test_boot_clock_unsynced_has_null_ts_and_raises_alarm(clock):
    eng = make_engine(clock, clock_synced=False)
    st = eng.build_state()
    assert st["ts_utc"] is None
    assert st["clock_synced"] is False
    assert_all_states_valid([{"channel": "state", "payload": st}])
    msgs = tick_for(eng, clock, 30, step=5)
    raised = [e for e in events(msgs, "alarm.raised") if e["code"] == "CLOCK_UNSYNCED"]
    assert len(raised) == 1
    assert raised[0]["ts_utc"] is None and raised[0]["severity"] == "warning"


def test_day_rollover_asia_kolkata_resets_runtime_counters(engine, clock):
    # 18:29:50Z == 2026-12-17 23:59:50 IST
    clock.set(datetime(2026, 12, 17, 18, 29, 50, tzinfo=timezone.utc))
    eng = make_engine(clock)
    msgs = eng.handle_command(
        make_cmd(eng, clock, "run_actuator", "irrigation.zone.1", {"duration_s": 40})
    )
    assert states(msgs)[-1]["day"] == "2026-12-17"
    # 4 s before local midnight
    tick_for(eng, clock, 4, step=1)
    assert eng.build_state()["actuators"]["irrigation"][0]["today_runtime_s"] == 4
    # cross midnight (2026-12-17T18:30:00Z == 2026-12-18 00:00:00 IST)
    msgs = tick_for(eng, clock, 11, step=1)
    st = eng.build_state()
    assert st["day"] == "2026-12-18"
    assert st["actuators"]["irrigation"][0]["today_runtime_s"] == 5
    assert any(s["day"] == "2026-12-18" for s in states(msgs))
    # finish the remaining 25 s; counter ends at 30 for the new day
    tick_for(eng, clock, 25, step=1)
    st = eng.build_state()
    assert st["actuators"]["irrigation"][0]["on"] is False
    assert st["actuators"]["irrigation"][0]["today_runtime_s"] == 30
    assert local_day(T0) == "2026-12-17"
    assert local_day(datetime(2026, 12, 17, 18, 30, tzinfo=timezone.utc)) == "2026-12-18"


def test_uptime_ms_tracks_clock_and_is_monotonic(engine, clock):
    clock.advance(1.5)
    msgs = tick_for(engine, clock, 5, step=2.5)
    st = engine.build_state()
    assert st["uptime_ms"] == 6500
    assert engine.build_state()["uptime_ms"] >= 0
    engine.toggle_rain_low()  # no earlier time can make uptime go backwards
    assert engine.build_state()["uptime_ms"] >= 6500


def test_stress_all_states_remain_valid_through_combined_scenarios(clock):
    eng = make_engine(clock, initial_mode="AUTO")
    all_msgs: list[dict] = []

    def collect(msgs):
        nonlocal all_msgs
        assert_all_states_valid(msgs)
        all_msgs.extend(msgs)

    collect(eng.on_tick())  # auto zone 3 starts
    clock.advance(2)
    collect(tick_for(eng, clock, 6, step=2))
    collect(eng.toggle_dht_fault())
    collect(tick_for(eng, clock, 6, step=2))
    collect(eng.toggle_dht_fault())
    collect(eng.toggle_soil_fault())
    collect(tick_for(eng, clock, 10, step=5))
    collect(eng.handle_command(make_cmd(eng, clock, "run_actuator", "irrigation.zone.3", {"duration_s": 10})))
    collect(tick_for(eng, clock, 10, step=5))
    collect(eng.toggle_rain_low())
    collect(tick_for(eng, clock, 3, step=1))
    collect(eng.toggle_sump_low())
    collect(tick_for(eng, clock, 3, step=1))
    collect(eng.toggle_estop())
    collect(tick_for(eng, clock, 0.2, step=0.1))
    collect(eng.handle_command(make_cmd(eng, clock, "enter_maintenance")))
    collect(eng.handle_command(make_cmd(eng, clock, "pause_aerator", "aerator", {"duration_s": 60})))
    collect(eng.handle_command(make_cmd(eng, clock, "pause_return_pump", "return_pump", {"duration_s": 60})))
    collect(eng.toggle_expander_fault())
    collect(eng.toggle_expander_fault())
    collect(eng.toggle_estop())
    collect(tick_for(eng, clock, 0.2, step=0.1))
    collect(eng.toggle_rain_low())
    collect(eng.toggle_sump_low())
    collect(tick_for(eng, clock, 5, step=1))
    collect(eng.handle_command(make_cmd(eng, clock, "exit_maintenance")))
    collect(eng.toggle_tank_temp_high())
    collect(tick_for(eng, clock, 10, step=5))
    collect(eng.toggle_clock_synced())
    collect(tick_for(eng, clock, 30, step=10))
    collect(eng.toggle_clock_synced())
    collect(eng.toggle_soil_fault())
    collect(tick_for(eng, clock, 10, step=5))
    collect(eng.toggle_tank_temp_low())
    collect(tick_for(eng, clock, 10, step=5))
    collect(eng.toggle_tank_temp_low())
    collect(tick_for(eng, clock, 10, step=5))

    # every emitted snapshot validated; build_state also valid at the end
    assert_state_invariants(eng.build_state())
    assert len(states(all_msgs)) > 10
