"""Named regression tests for SAFE-01..SAFE-15 (docs/03 section 3.2).

Each rule has a clearly named ``test_safe_NN_...`` test so the safety matrix
can be audited mechanically.  These are pure CPython logic tests; physical
verification is tracked separately in docs/handoffs/firmware_hitl.md.
"""

import copy
import json
import os
import runpy
import sys
import types

from farmloop.domain import constants
from farmloop.domain.config import config_hash, default_config, validate_config
from farmloop.domain.engine import FarmEngine
from farmloop.domain.safety import (
    aerator_is_on,
    invariant_violations,
    relay_energised_map,
    safe_boot_levels,
)
from helpers import (
    BASE_EPOCH,
    config_payload,
    make_cmd,
    make_engine,
    make_sensors,
    send,
)

FIRMWARE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _enter_maintenance(engine, now_ms=0, cmd_id="safe-enter-maint"):
    acks = send(
        engine, "enter_maintenance", now_ms=now_ms, cmd_id=cmd_id,
        now_utc=BASE_EPOCH,
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    engine.drain_acks()
    assert engine.mode == "MAINTENANCE"


# ---------------------------------------------------------------------------
# SAFE-01
# ---------------------------------------------------------------------------
def test_safe_01_low_rain_blocks_all_irrigation_rejects_new_starts_and_stops_within_one_cycle():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 30, 30, 30))
    )
    assert [z["on"] for z in engine.tick(0)["actuators"]["irrigation"]] == [
        True, True, True, True
    ]

    engine.update_fast_inputs(
        rain_tank={"low": True, "valid": True}, now_ms=100
    )
    snap = engine.tick(100)
    for zone in snap["actuators"]["irrigation"]:
        assert zone["on"] is False
        assert zone["blocked_by"] == "LOW_RAIN_WATER"
    # The hard block is immediate; the LOW_RAIN_WATER alarm edge needs 3 s.
    assert "LOW_RAIN_WATER" not in snap["alarms"]
    stopped = [
        e for e in engine.event_queue
        if e["type"] == "actuator.stopped"
        and e["target"].startswith("irrigation.")
    ]
    assert len(stopped) == 4
    assert all(e["data"]["reason"] == "LOW_RAIN_WATER" for e in stopped)

    # New manual starts are rejected with LOW_RAIN_WATER.
    acks = send(
        engine, "run_actuator", now_ms=200, target="irrigation.zone.1",
        params={"duration_s": 10}, cmd_id="safe01-reject",
        now_utc=BASE_EPOCH + 1,
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "LOW_RAIN_WATER"
    assert invariant_violations(snap) == []


# ---------------------------------------------------------------------------
# SAFE-02
# ---------------------------------------------------------------------------
def test_safe_02_sump_low_blocks_return_pump_stops_running_pump_and_rejects_start_attempts():
    engine = make_engine(mode="AUTO")
    snap = engine.tick(0)
    assert snap["actuators"]["return_pump"]["on"] is True

    engine.update_fast_inputs(sump={"low": True, "valid": True}, now_ms=100)
    snap = engine.tick(100)
    ret = snap["actuators"]["return_pump"]
    assert ret == {
        "on": False, "source": "off", "remaining_s": 0,
        "blocked_by": "SUMP_LOW",
    }
    assert engine.relay_energised()["return_pump"] is False

    # There is no manual run target for the return pump and pause is blocked.
    acks = send(
        engine, "run_actuator", now_ms=200, target="return_pump",
        params={"duration_s": 10}, cmd_id="safe02-run",
    )
    assert acks[0]["reason_code"] == "UNKNOWN_TARGET"
    _enter_maintenance(engine, now_ms=300)
    acks = send(
        engine, "pause_return_pump", now_ms=300, target="return_pump",
        params={"duration_s": 60}, cmd_id="safe02-pause",
    )
    assert acks[0]["reason_code"] == "SUMP_LOW"
    assert engine.tick(300)["actuators"]["return_pump"]["on"] is False


# ---------------------------------------------------------------------------
# SAFE-03
# ---------------------------------------------------------------------------
def test_safe_03_estop_blocks_pumps_and_mist_keeps_aerator_powered_and_clears():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 30, 30, 30), air_rh=50)
    )
    snap = engine.tick(0)
    assert all(z["on"] for z in snap["actuators"]["irrigation"])
    assert snap["actuators"]["mist"]["on"] is True
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["actuators"]["aerator"]["on"] is True

    engine.update_fast_inputs(
        estop={"engaged": True, "valid": True}, now_ms=100
    )
    snap = engine.tick(100)
    for zone in snap["actuators"]["irrigation"]:
        assert zone["on"] is False
        assert zone["blocked_by"] == "E_STOP_ENGAGED"
    for name in ("mist", "return_pump"):
        assert snap["actuators"][name]["on"] is False
        assert snap["actuators"][name]["blocked_by"] == "E_STOP_ENGAGED"
    assert snap["actuators"]["aerator"]["on"] is True
    # K7 is de-energised during E-stop so the NC contact powers the aerator.
    relay = engine.relay_energised()
    assert relay["aerator_paused"] is False
    assert relay_energised_map(aerator_paused=False)["K7"] is False
    assert invariant_violations(snap) == []
    # The block is immediate; the E_STOP_ENGAGED alarm edge needs 200 ms.
    assert "E_STOP_ENGAGED" not in snap["alarms"]
    assert engine.tick(299)["alarms"] == []
    assert "E_STOP_ENGAGED" in engine.tick(300)["alarms"]

    for target in ("irrigation.zone.1", "mist"):
        acks = send(
            engine, "run_actuator", now_ms=200, target=target,
            params={"duration_s": 10}, cmd_id="safe03-" + target,
        )
        assert acks[0]["reason_code"] == "E_STOP_ENGAGED"

    # Releasing the E-stop unblocks actuation immediately; the alarm clears
    # only after the 200 ms clear debounce.
    engine.update_fast_inputs(
        estop={"engaged": False, "valid": True}, now_ms=400
    )
    snap = engine.tick(400)
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["actuators"]["aerator"]["on"] is True
    engine.tick(599)
    assert "E_STOP_ENGAGED" in engine.alarms.snapshot()
    engine.tick(600)
    assert "E_STOP_ENGAGED" not in engine.alarms.snapshot()


# ---------------------------------------------------------------------------
# SAFE-04
# ---------------------------------------------------------------------------
def test_safe_04_aerator_is_fail_safe_on_and_pause_is_bounded_maintenance_model_only():
    engine = make_engine(mode="MANUAL")
    assert engine.tick(0)["actuators"]["aerator"] == {
        "on": True, "paused": False, "remaining_s": 0,
    }
    assert safe_boot_levels(active_high=True)["K7"] is False
    assert relay_energised_map()["K7"] is False

    # Outside maintenance it cannot be paused.
    acks = send(
        engine, "pause_aerator", now_ms=100, target="aerator",
        params={"duration_s": 60}, cmd_id="safe04-outside",
    )
    assert acks[0]["reason_code"] == "MAINTENANCE_REQUIRED"

    _enter_maintenance(engine, now_ms=200)
    acks = send(
        engine, "pause_aerator", now_ms=200, target="aerator",
        params={"duration_s": 601}, cmd_id="safe04-too-long",
    )
    assert acks[0]["reason_code"] == "DURATION_EXCEEDS_LIMIT"
    acks = send(
        engine, "pause_aerator", now_ms=200, target="aerator",
        params={"duration_s": 59}, cmd_id="safe04-too-short",
    )
    assert acks[0]["reason_code"] == "INVALID_DURATION"

    acks = send(
        engine, "pause_aerator", now_ms=200, target="aerator",
        params={"duration_s": 60}, cmd_id="safe04-pause",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    snap = engine.tick(200)
    assert snap["actuators"]["aerator"] == {
        "on": False, "paused": True, "remaining_s": 60,
    }
    assert relay_energised_map(aerator_paused=True)["K7"] is True
    assert invariant_violations(snap) == []

    # Live mode is protected: existing pause is cancelled and new ones reject.
    live = config_payload(version=1, site__livestock_mode="live")
    assert engine.apply_config(live)["status"] == "applied"
    snap = engine.tick(300)
    assert snap["actuators"]["aerator"]["on"] is True
    assert snap["actuators"]["aerator"]["paused"] is False
    acks = send(
        engine, "pause_aerator", now_ms=400, target="aerator",
        params={"duration_s": 60}, cmd_id="safe04-live",
    )
    assert acks[0]["reason_code"] == "LIVESTOCK_PROTECTED"

    # Back to model; pause auto-resumes at expiry and on mode exit.
    model = config_payload(version=2, site__livestock_mode="model")
    assert engine.apply_config(model)["status"] == "applied"
    assert send(
        engine, "pause_aerator", now_ms=500, target="aerator",
        params={"duration_s": 60}, cmd_id="safe04-pause2",
    )[0]["status"] == "accepted"
    assert engine.tick(500)["actuators"]["aerator"]["on"] is False
    assert engine.tick(60500)["actuators"]["aerator"]["on"] is True

    assert send(
        engine, "pause_aerator", now_ms=60600, target="aerator",
        params={"duration_s": 60}, cmd_id="safe04-pause3",
    )[0]["status"] == "accepted"
    assert engine.tick(60600)["actuators"]["aerator"]["on"] is False
    assert send(
        engine, "exit_maintenance", now_ms=60700, cmd_id="safe04-exit",
        now_utc=BASE_EPOCH + 2,
    )[0]["status"] == "accepted"
    snap = engine.tick(60700)
    assert snap["mode"] == "MANUAL"
    assert snap["actuators"]["aerator"]["on"] is True
    assert aerator_is_on(False, "MANUAL", "model", 0) is True
    assert aerator_is_on(True, "MAINTENANCE", "live", 60) is True


# ---------------------------------------------------------------------------
# SAFE-05
# ---------------------------------------------------------------------------
def test_safe_05_aeration_pause_not_possible_from_manual_ui_or_stale_replayed_command():
    engine = make_engine(mode="MANUAL")
    # The ordinary manual-run target set does not include the aerator.
    acks = send(
        engine, "run_actuator", now_ms=0, target="aerator",
        params={"duration_s": 10}, cmd_id="safe05-manual-aerator",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "UNKNOWN_TARGET"
    assert engine.tick(0)["actuators"]["aerator"]["on"] is True

    _enter_maintenance(engine, now_ms=100)
    # Stale/expired pause command is rejected before any actuation.
    acks = send(
        engine, "pause_aerator", now_ms=100, target="aerator",
        params={"duration_s": 60}, cmd_id="safe05-stale",
        now_utc=BASE_EPOCH + 5, expires=BASE_EPOCH + 4,
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "COMMAND_EXPIRED"
    assert engine.tick(100)["actuators"]["aerator"]["on"] is True

    # An accepted pause is remembered; replaying the same cmd_id after leaving
    # maintenance re-sends the ack but must not energise K7 again.
    pause_cmd = make_cmd(
        engine, "pause_aerator", target="aerator",
        params={"duration_s": 60}, cmd_id="safe05-replay",
        issued=BASE_EPOCH, expires=BASE_EPOCH + 30,
    )
    first = engine.handle_command(pause_cmd, 200, BASE_EPOCH)
    assert [a["status"] for a in first] == ["accepted", "completed"]
    assert engine.tick(200)["actuators"]["aerator"]["on"] is False
    assert send(
        engine, "exit_maintenance", now_ms=300, cmd_id="safe05-exit",
        now_utc=BASE_EPOCH + 1,
    )[0]["status"] == "accepted"
    assert engine.tick(300)["actuators"]["aerator"]["on"] is True
    assert engine.aerator_pause.paused is False

    replay = engine.handle_command(pause_cmd, 400, BASE_EPOCH + 2)
    assert replay[0]["cmd_id"] == "safe05-replay"
    assert engine.aerator_pause.paused is False
    assert engine.mode == "MANUAL"
    assert engine.tick(400)["actuators"]["aerator"]["on"] is True


# ---------------------------------------------------------------------------
# SAFE-06
# ---------------------------------------------------------------------------
def test_safe_06_boot_and_safe_boot_leave_all_outputs_inactive_and_aerator_on(monkeypatch):
    pin_calls = []

    class FakePin:
        OUT = 1
        IN = 0

        def __init__(self, pin_no, mode=None, value=None):
            self.pin_no = pin_no
            self.mode = mode
            self._value = 0 if value is None else int(value)
            pin_calls.append((pin_no, mode, value))

        def value(self, new_value=None):
            if new_value is None:
                return self._value
            self._value = int(new_value)
            return None

    fake_machine = types.ModuleType("machine")
    fake_machine.Pin = FakePin
    monkeypatch.setitem(sys.modules, "machine", fake_machine)
    monkeypatch.delitem(sys.modules, "farmloop.hal.outputs", raising=False)

    # boot.py asserts K1-K5 inactive (LOW baseline) before main.py runs.
    runpy.run_path(os.path.join(FIRMWARE_DIR, "boot.py"))
    assert [call[0] for call in pin_calls] == [16, 17, 18, 19, 23]
    assert all(call[2] == 0 for call in pin_calls)

    # OutputBank.safe_boot drives K1-K8 de-energised: MCP GPA latches = 0.
    from farmloop.hal.outputs import OutputBank

    class FakeMcp:
        def __init__(self):
            self.gpa = None
            self.fail = False

        def set_gpa_outputs(self, mask):
            if self.fail:
                raise OSError("I2C fault")
            self.gpa = mask

    mcp = FakeMcp()
    pin_calls.clear()
    bank = OutputBank(mcp, active_high=True)
    bank.safe_boot()
    assert all(call[2] == 0 for call in pin_calls)
    assert mcp.gpa == 0
    # De-energised K7 (NC) means aerator powered; K6 return off.
    assert bank.gpio_pins["K1"].value() == 0
    assert bank.gpio_pins["K5"].value() == 0

    # Pausing the aerator is the only case that energises K7 (GPA1).
    bank.apply_logical(
        irrigation_on=(False, False, False, False),
        mist_on=False, return_on=False, aerator_paused=True, spare_on=False,
    )
    assert mcp.gpa == 0b000010

    # On an expander write failure the direct channels are forced inactive.
    bank.apply_logical(
        irrigation_on=(True, True, True, True),
        mist_on=True, return_on=True, aerator_paused=False,
    )
    assert [bank.gpio_pins[ch].value() for ch in ("K1", "K2", "K3", "K4", "K5")] == [
        1, 1, 1, 1, 1
    ]
    mcp.fail = True
    bank.apply_energised(
        relay_energised_map(irrigation_on=(True, True, True, True), mist_on=True)
    )
    assert [bank.gpio_pins[ch].value() for ch in ("K1", "K2", "K3", "K4", "K5")] == [
        0, 0, 0, 0, 0
    ]


# ---------------------------------------------------------------------------
# SAFE-07
# ---------------------------------------------------------------------------
def test_safe_07_expander_fault_blocks_all_actuation_except_fail_safe_aerator():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 30, 30, 30), air_rh=50)
    )
    engine.tick(0)
    engine.set_expander(False, 100)
    snap = engine.tick(100)
    for zone in snap["actuators"]["irrigation"]:
        assert zone["on"] is False
        assert zone["blocked_by"] == "IO_EXPANDER_FAULT"
    for name in ("mist", "return_pump"):
        assert snap["actuators"][name]["on"] is False
        assert snap["actuators"][name]["blocked_by"] == "IO_EXPANDER_FAULT"
    assert snap["actuators"]["aerator"]["on"] is True
    assert snap["sensors"]["sump"]["valid"] is False
    assert snap["sensors"]["estop"]["valid"] is False
    assert "IO_EXPANDER_FAULT" in snap["alarms"]
    assert invariant_violations(snap) == []

    for target in ("irrigation.zone.1", "mist"):
        acks = send(
            engine, "run_actuator", now_ms=200, target=target,
            params={"duration_s": 10}, cmd_id="safe07-" + target,
        )
        assert acks[0]["reason_code"] == "IO_EXPANDER_FAULT"

    # Recovery requires 3 consecutive OK reads.
    engine.set_expander(True, 200)
    engine.set_expander(True, 300)
    assert engine.expander_ok is False
    engine.set_expander(True, 400)
    snap = engine.tick(400)
    assert engine.expander_ok is True
    assert snap["actuators"]["return_pump"]["on"] is True
    assert "IO_EXPANDER_FAULT" not in snap["alarms"]


# ---------------------------------------------------------------------------
# SAFE-08
# ---------------------------------------------------------------------------
def test_safe_08_dht_invalid_turns_mist_off_immediately_and_blocks_until_valid():
    engine = make_engine(mode="AUTO", sensors=make_sensors(air_rh=50))
    assert engine.tick(0)["actuators"]["mist"]["on"] is True

    engine.update_air({"temp_c": None, "rh_pct": None, "valid": False}, 100)
    snap = engine.tick(100)
    assert snap["actuators"]["mist"]["on"] is False
    assert snap["actuators"]["mist"]["blocked_by"] == "DHT_INVALID"
    stopped = [
        e for e in engine.event_queue
        if e["type"] == "actuator.stopped" and e["target"] == "mist"
    ]
    assert stopped[-1]["data"]["reason"] == "DHT_INVALID"

    acks = send(
        engine, "run_actuator", now_ms=200, target="mist",
        params={"duration_s": 10}, cmd_id="safe08-manual",
    )
    assert acks[0]["reason_code"] == "DHT_INVALID"
    # Stays disabled even after cooldown while DHT remains invalid.
    assert engine.tick(70000)["actuators"]["mist"]["on"] is False

    engine.update_air({"temp_c": 28.0, "rh_pct": 50.0, "valid": True}, 70100)
    snap = engine.tick(70100)
    assert snap["actuators"]["mist"]["on"] is True
    assert snap["actuators"]["mist"]["blocked_by"] is None


# ---------------------------------------------------------------------------
# SAFE-09
# ---------------------------------------------------------------------------
def test_safe_09_invalid_soil_blocks_auto_only_and_manual_watering_remains_possible():
    engine = make_engine(
        mode="AUTO",
        sensors=make_sensors(
            soil_pct=(30, 30, 50, 50),
            soil_valid=(False, True, True, True),
        ),
    )
    snap = engine.tick(0)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["irrigation"][0]["blocked_by"] == "SENSOR_INVALID"
    # Zone 2 is valid and dry, so AUTO still waters it.
    assert snap["actuators"]["irrigation"][1]["on"] is True

    # Manual watering of the invalid zone is accepted (no other block).
    acks = send(
        engine, "run_actuator", now_ms=100, target="irrigation.zone.1",
        params={"duration_s": 10}, cmd_id="safe09-manual",
    )
    assert [a["status"] for a in acks] == ["accepted"]
    snap = engine.tick(200)
    assert snap["actuators"]["irrigation"][0]["on"] is True
    assert snap["actuators"]["irrigation"][0]["source"] == "manual"

    # An auto watering run stops when its sensor becomes invalid.
    engine.update_soil(
        make_sensors(soil_pct=(30, 30, 50, 50),
                     soil_valid=(False, False, True, True))["soil"],
        300,
    )
    snap = engine.tick(300)
    assert snap["actuators"]["irrigation"][1]["on"] is False
    assert snap["actuators"]["irrigation"][1]["blocked_by"] == "SENSOR_INVALID"
    # Manual zone 1 keeps running because SENSOR_INVALID does not block manual.
    assert snap["actuators"]["irrigation"][0]["on"] is True

    # Any other safety block still stops the manual run (failed ack).
    engine.update_fast_inputs(rain_tank={"low": True, "valid": True}, now_ms=400)
    snap = engine.tick(400)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["irrigation"][0]["blocked_by"] == "LOW_RAIN_WATER"
    failed = [
        a for a in engine.drain_acks()
        if a["cmd_id"] == "safe09-manual" and a["status"] == "failed"
    ]
    assert failed and failed[0]["reason_code"] == "LOW_RAIN_WATER"


# ---------------------------------------------------------------------------
# SAFE-10
# ---------------------------------------------------------------------------
def test_safe_10_no_pump_can_latch_on_auto_8s_manual_60s_and_no_trial_schedule_path():
    # Contract has no schedule command in H0; only these command types exist.
    assert "schedule" not in " ".join(constants.COMMAND_TYPES).lower()
    engine = make_engine(mode="MANUAL")
    acks = send(
        engine, "schedule_trial", now_ms=0, target="irrigation.zone.1",
        params={"duration_s": 60}, cmd_id="safe10-schedule",
    )
    assert acks[0]["reason_code"] == "UNKNOWN_COMMAND"

    # Manual run above 60 s is rejected; exactly 60 s stops at deadline.
    acks = send(
        engine, "run_actuator", now_ms=0, target="irrigation.zone.1",
        params={"duration_s": 61}, cmd_id="safe10-61",
    )
    assert acks[0]["reason_code"] == "DURATION_EXCEEDS_LIMIT"
    acks = send(
        engine, "run_actuator", now_ms=0, target="irrigation.zone.1",
        params={"duration_s": 60}, cmd_id="safe10-60",
    )
    assert acks[0]["status"] == "accepted"
    snap = engine.tick(0)
    assert snap["actuators"]["irrigation"][0]["remaining_s"] == 60
    snap = engine.tick(59999)
    assert snap["actuators"]["irrigation"][0]["on"] is True
    assert snap["actuators"]["irrigation"][0]["remaining_s"] == 1
    snap = engine.tick(60000)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["irrigation"][0]["remaining_s"] == 0

    # AUTO run is clamped to max_run_s (default 8 s).
    auto_engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 50, 50, 50))
    )
    assert auto_engine.tick(0)["actuators"]["irrigation"][0]["remaining_s"] == 8
    assert auto_engine.tick(7999)["actuators"]["irrigation"][0]["on"] is True
    assert auto_engine.tick(8000)["actuators"]["irrigation"][0]["on"] is False

    # Manual max is fixed at 60 in config; trial/task schedules are H1 only.
    config = default_config()
    config["irrigation"]["manual_max_s"] = 120
    ok, reason = validate_config(config)
    assert ok is False
    assert reason == "CONFIG_OUT_OF_RANGE"
    assert "trial" not in default_config()


# ---------------------------------------------------------------------------
# SAFE-11
# ---------------------------------------------------------------------------
def test_safe_11_auto_irrigation_requires_cooldown_elapsed_and_daily_cap_headroom():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 50, 50, 50))
    )
    assert engine.tick(0)["actuators"]["irrigation"][0]["on"] is True
    snap = engine.tick(8000)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["irrigation"][0]["blocked_by"] == "COOLDOWN"
    # 299.999 s after the stop is still cooldown.
    snap = engine.tick(8000 + 299999)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["irrigation"][0]["blocked_by"] == "COOLDOWN"
    # At 300 s the next run starts, provided the daily cap allows it.
    snap = engine.tick(8000 + 300000)
    assert snap["actuators"]["irrigation"][0]["on"] is True

    capped = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 50, 50, 50))
    )
    capped.counters._runtime_ms["irrigation.zone.1"] = 360 * 1000
    snap = capped.tick(0)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["irrigation"][0]["blocked_by"] == "DAILY_LIMIT"


# ---------------------------------------------------------------------------
# SAFE-12
# ---------------------------------------------------------------------------
def test_safe_12_commands_expire_require_synced_clock_and_never_re_execute_duplicates():
    unsynced = make_engine(mode="MANUAL", clock_synced=False)
    acks = send(
        unsynced, "set_mode", now_ms=0,
        params={"mode": "AUTO"}, cmd_id="safe12-unsynced",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "CLOCK_UNSYNCED"
    assert unsynced.mode == "MANUAL"

    engine = make_engine(mode="MANUAL")
    acks = send(
        engine, "run_actuator", now_ms=0, target="irrigation.zone.1",
        params={"duration_s": 10}, cmd_id="safe12-expired",
        expires=BASE_EPOCH - 1,
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "COMMAND_EXPIRED"
    assert engine.actions["irrigation.zone.1"]["on"] is False

    cmd = make_cmd(
        engine, "run_actuator", target="irrigation.zone.1",
        params={"duration_s": 10}, cmd_id="safe12-once",
        issued=BASE_EPOCH, expires=BASE_EPOCH + 30,
    )
    first = engine.handle_command(cmd, 0, BASE_EPOCH)
    assert first[0]["status"] == "accepted"
    assert engine.actions["irrigation.zone.1"]["started_ms"] == 0
    engine.tick(4000)
    second = engine.handle_command(cmd, 4000, BASE_EPOCH)
    assert second[0]["cmd_id"] == "safe12-once"
    assert engine.actions["irrigation.zone.1"]["started_ms"] == 0
    assert engine.actions["irrigation.zone.1"]["deadline_ms"] == 10000
    started = [
        e for e in engine.event_queue if e["type"] == "actuator.started"
    ]
    assert len(started) == 1


# ---------------------------------------------------------------------------
# SAFE-13
# ---------------------------------------------------------------------------
def test_safe_13_no_command_target_or_config_path_connects_rain_cistern_to_fish_tank():
    expected_commands = (
        "set_mode", "run_actuator", "stop_actuator", "stop_irrigation",
        "enter_maintenance", "exit_maintenance", "pause_aerator",
        "pause_return_pump",
    )
    assert constants.COMMAND_TYPES == expected_commands
    for forbidden in ("transfer", "cistern", "fill_tank", "rain_to"):
        assert forbidden not in " ".join(constants.COMMAND_TYPES).lower()
        assert forbidden not in " ".join(constants.RUN_TARGETS).lower()
    for forbidden_target in (
        "rain_cistern", "fish_tank", "transfer_water", "cistern_to_tank",
    ):
        assert forbidden_target not in constants.ALL_ACTUATOR_TARGETS

    # Only the documented relay loads exist; none connects the two tanks.
    loads = [channel["load"] for channel in constants.RELAY_CHANNELS.values()]
    assert sorted(loads) == sorted([
        "irrigation.zone.1", "irrigation.zone.2", "irrigation.zone.3",
        "irrigation.zone.4", "mist", "return_pump", "aerator", "spare",
    ])
    config_text = json.dumps(default_config()).lower()
    assert "cistern" not in config_text
    assert "transfer" not in config_text
    assert "trial" not in config_text

    engine = make_engine(mode="MANUAL")
    for command_type in ("transfer_water", "fill_fish_tank", "open_valve"):
        acks = send(
            engine, command_type, now_ms=0, target="fish_tank",
            params={"duration_s": 10}, cmd_id="safe13-" + command_type,
        )
        assert acks[0]["status"] == "rejected"
        assert acks[0]["reason_code"] == "UNKNOWN_COMMAND"
    acks = send(
        engine, "run_actuator", now_ms=0, target="rain_cistern",
        params={"duration_s": 10}, cmd_id="safe13-target",
    )
    assert acks[0]["reason_code"] == "UNKNOWN_TARGET"
    snap = engine.tick(0)
    assert sorted(snap["actuators"].keys()) == [
        "aerator", "irrigation", "mist", "return_pump",
    ]


# ---------------------------------------------------------------------------
# SAFE-14
# ---------------------------------------------------------------------------
def test_safe_14_watchdog_boot_keeps_outputs_inactive_aerator_on_and_gates_actuation_on_validity():
    # A stored MAINTENANCE reboots to MANUAL (never restored), default is
    # MANUAL, and a valid stored AUTO/MANUAL is restored per docs/03 8.1.
    asserts = FarmEngine(stored_mode=None, boot_id="safe14a")
    assert asserts.mode == "MANUAL"
    maint = FarmEngine(stored_mode="MAINTENANCE", boot_id="safe14b")
    assert maint.mode == "MANUAL"
    maint.record_boot("WDT_RESET", "MAINTENANCE")
    events = maint.drain_events()
    assert events[0]["type"] == "boot"
    assert events[0]["data"]["reset_cause"] == "WDT_RESET"
    assert any(e["type"] == "maintenance.aborted_on_boot" for e in events)
    mode_event = [e for e in events if e["type"] == "mode.changed"][0]
    assert mode_event["data"] == {
        "from": "MAINTENANCE", "to": "MANUAL", "source": "boot",
    }
    auto = FarmEngine(stored_mode="AUTO", boot_id="safe14c")
    assert auto.mode == "AUTO"

    # Before the control loop validates sensors, nothing is trusted: all
    # pumps/mist/return are off and aerator is on through the NC path.
    for engine in (asserts, maint):
        engine.set_expander(True, 0)
        engine.set_clock(True, BASE_EPOCH)
        snap = engine.tick(0)
        assert snap["mode"] == "MANUAL"
        assert snap["actuators"]["aerator"] == {
            "on": True, "paused": False, "remaining_s": 0,
        }
        for zone in snap["actuators"]["irrigation"]:
            assert zone["on"] is False
        assert snap["actuators"]["mist"]["on"] is False
        assert snap["actuators"]["return_pump"]["on"] is False
        # No manual pump can start while the boot-safe invalid sensors block.
        acks = send(
            engine, "run_actuator", now_ms=1, target="irrigation.zone.1",
            params={"duration_s": 10}, cmd_id="safe14-run-" + engine.boot_id,
        )
        assert acks[0]["status"] == "rejected"
        assert acks[0]["reason_code"] == "E_STOP_ENGAGED"

    # A restored AUTO engine must not start auto watering until valid sensors
    # are available; once they are, AUTO resumes normally.
    auto.set_expander(True, 0)
    auto.set_clock(True, BASE_EPOCH)
    snap = auto.tick(0)
    assert all(z["on"] is False for z in snap["actuators"]["irrigation"])
    assert snap["actuators"]["mist"]["on"] is False
    assert snap["actuators"]["aerator"]["on"] is True
    auto.set_sensors(make_sensors(soil_pct=(30, 50, 50, 50), air_rh=60), 100)
    snap = auto.tick(100)
    assert snap["actuators"]["irrigation"][0]["on"] is True


# ---------------------------------------------------------------------------
# SAFE-15
# ---------------------------------------------------------------------------
def test_safe_15_return_pump_pause_only_maintenance_model_bounded_auto_resume_and_live_reject():
    engine = make_engine(mode="MANUAL")
    acks = send(
        engine, "pause_return_pump", now_ms=0, target="return_pump",
        params={"duration_s": 60}, cmd_id="safe15-outside",
    )
    assert acks[0]["reason_code"] == "MAINTENANCE_REQUIRED"

    _enter_maintenance(engine, now_ms=100)
    acks = send(
        engine, "pause_return_pump", now_ms=100, target="return_pump",
        params={"duration_s": 601}, cmd_id="safe15-long",
    )
    assert acks[0]["reason_code"] == "DURATION_EXCEEDS_LIMIT"

    acks = send(
        engine, "pause_return_pump", now_ms=100, target="return_pump",
        params={"duration_s": 600}, cmd_id="safe15-ok",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    snap = engine.tick(100)
    assert snap["actuators"]["return_pump"] == {
        "on": False, "source": "maintenance", "remaining_s": 600,
        "blocked_by": None,
    }
    snap = engine.tick(100 + 599999)
    assert snap["actuators"]["return_pump"]["on"] is False
    assert snap["actuators"]["return_pump"]["remaining_s"] == 1
    snap = engine.tick(100 + 600000)
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["actuators"]["return_pump"]["source"] == "auto"

    # Live mode rejects new pauses and clears an active one.
    model = config_payload(version=1, site__livestock_mode="model")
    assert engine.apply_config(model)["status"] == "applied"
    assert send(
        engine, "pause_return_pump", now_ms=700000, target="return_pump",
        params={"duration_s": 60}, cmd_id="safe15-model-pause",
    )[0]["status"] == "accepted"
    assert engine.tick(700000)["actuators"]["return_pump"]["on"] is False

    live = config_payload(version=2, site__livestock_mode="live")
    assert engine.apply_config(live)["status"] == "applied"
    snap = engine.tick(700100)
    assert snap["actuators"]["return_pump"]["on"] is True
    acks = send(
        engine, "pause_return_pump", now_ms=700200, target="return_pump",
        params={"duration_s": 60}, cmd_id="safe15-live",
        now_utc=BASE_EPOCH + 3,
    )
    assert acks[0]["reason_code"] == "LIVESTOCK_PROTECTED"
