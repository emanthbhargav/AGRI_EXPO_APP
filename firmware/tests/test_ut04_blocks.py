"""UT-04: sump-low, E-stop and expander-fault blocks; aerator stays on."""

from farmloop.domain.safety import evaluate_blocks, highest_priority
from helpers import make_engine, make_sensors, send


def test_ut04_sump_low_blocks_return_pump_only():
    engine = make_engine(mode="AUTO", sensors=make_sensors(air_rh=50))
    snap = engine.tick(0)
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["actuators"]["return_pump"]["source"] == "auto"

    engine.update_fast_inputs(sump={"low": True, "valid": True}, now_ms=100)
    snap = engine.tick(100)
    ret = snap["actuators"]["return_pump"]
    assert ret["on"] is False
    assert ret["source"] == "off"
    assert ret["blocked_by"] == "SUMP_LOW"
    assert snap["actuators"]["mist"]["on"] is True
    assert snap["actuators"]["aerator"]["on"] is True
    assert snap["sensors"]["sump"] == {"low": True, "valid": True}

    # Return-pump pause is rejected while sump is low (in maintenance).
    send(engine, "enter_maintenance", now_ms=200, cmd_id="maint")
    acks = send(
        engine,
        "pause_return_pump",
        now_ms=300,
        target="return_pump",
        params={"duration_s": 60},
        cmd_id="pause-ret-sump",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "SUMP_LOW"

    # Clearing sump low lets the return pump resume in AUTO.
    engine.update_fast_inputs(sump={"low": False, "valid": True}, now_ms=400)
    engine.exit_maintenance(400)
    snap = engine.tick(400)
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["actuators"]["return_pump"]["blocked_by"] is None


def test_ut04_estop_blocks_irrigation_mist_return_and_keeps_aerator_on():
    engine = make_engine(
        mode="AUTO",
        sensors=make_sensors(soil_pct=(30, 50, 50, 50), air_rh=50),
    )
    snap = engine.tick(0)
    assert snap["actuators"]["irrigation"][0]["on"] is True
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
    assert snap["actuators"]["mist"]["on"] is False
    assert snap["actuators"]["mist"]["blocked_by"] == "E_STOP_ENGAGED"
    assert snap["actuators"]["return_pump"]["on"] is False
    assert snap["actuators"]["return_pump"]["blocked_by"] == "E_STOP_ENGAGED"
    assert snap["actuators"]["aerator"] == {
        "on": True, "paused": False, "remaining_s": 0,
    }

    acks = send(
        engine,
        "run_actuator",
        now_ms=200,
        target="irrigation.zone.1",
        params={"duration_s": 10},
        cmd_id="estop-reject",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "E_STOP_ENGAGED"

    # E-stop sense unreadable fails safe as engaged.
    engine.update_fast_inputs(
        estop={"engaged": False, "valid": False}, now_ms=300
    )
    snap = engine.tick(300)
    assert snap["actuators"]["return_pump"]["blocked_by"] == "E_STOP_ENGAGED"
    assert snap["actuators"]["aerator"]["on"] is True


def test_ut04_expander_fault_blocks_all_but_aerator_and_recovers_after_3_ok():
    engine = make_engine(
        mode="AUTO",
        sensors=make_sensors(soil_pct=(30, 50, 50, 50), air_rh=50),
    )
    engine.tick(0)
    engine.set_expander(False, 100)
    snap = engine.tick(100)
    for zone in snap["actuators"]["irrigation"]:
        assert zone["on"] is False
        assert zone["blocked_by"] == "IO_EXPANDER_FAULT"
    assert snap["actuators"]["mist"]["blocked_by"] == "IO_EXPANDER_FAULT"
    assert snap["actuators"]["return_pump"]["on"] is False
    assert snap["actuators"]["return_pump"]["blocked_by"] == "IO_EXPANDER_FAULT"
    assert snap["actuators"]["aerator"]["on"] is True
    assert snap["sensors"]["sump"]["valid"] is False
    assert snap["sensors"]["estop"]["valid"] is False
    assert "IO_EXPANDER_FAULT" in snap["alarms"]

    acks = send(
        engine,
        "pause_aerator",
        now_ms=200,
        target="aerator",
        params={"duration_s": 60},
        cmd_id="expander-pause",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "IO_EXPANDER_FAULT"

    # Needs 3 consecutive OK reads before clearing the fault.
    engine.set_expander(True, 200)
    assert engine.expander_ok is False
    engine.set_expander(True, 300)
    assert engine.expander_ok is False
    engine.set_expander(True, 400)
    assert engine.expander_ok is True
    snap = engine.tick(400)
    assert snap["actuators"]["return_pump"]["on"] is True
    assert "IO_EXPANDER_FAULT" not in snap["alarms"]
    cleared = [
        e for e in engine.event_queue
        if e["type"] == "alarm.cleared" and e["code"] == "IO_EXPANDER_FAULT"
    ]
    assert len(cleared) == 1


def test_ut04_block_priority_order():
    blocks = evaluate_blocks(
        expander_ok=False,
        estop_engaged=True,
        estop_valid=True,
        rain_low=True,
        rain_valid=True,
        sump_low=True,
        sump_valid=True,
        dht_valid=False,
        soil_valid=(False, False, False, False),
    )
    assert blocks["irrigation.zone.1"] == "IO_EXPANDER_FAULT"
    assert blocks["mist"] == "IO_EXPANDER_FAULT"
    assert blocks["return_pump"] == "IO_EXPANDER_FAULT"
    assert "aerator" not in blocks
    assert highest_priority(
        ["COOLDOWN", "LOW_RAIN_WATER", "E_STOP_ENGAGED"]
    ) == "E_STOP_ENGAGED"

    engine = make_engine(
        mode="MANUAL",
        sensors=make_sensors(rain_low=True, estop=True),
    )
    snap = engine.tick(0)
    assert snap["actuators"]["irrigation"][0]["blocked_by"] == "E_STOP_ENGAGED"
    engine.set_expander(False, 100)
    snap = engine.tick(100)
    assert snap["actuators"]["irrigation"][0]["blocked_by"] == "IO_EXPANDER_FAULT"
