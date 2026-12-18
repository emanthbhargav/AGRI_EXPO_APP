"""UT-03: low rain water blocks all irrigation and stops running pumps."""

from helpers import (
    BASE_EPOCH,
    make_cmd,
    make_engine,
    make_sensors,
    send,
)


def test_ut03_auto_pump_stops_within_one_cycle_when_rain_low():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 50, 50, 50))
    )
    assert engine.tick(0)["actuators"]["irrigation"][0]["on"] is True

    engine.update_fast_inputs(
        rain_tank={"low": True, "valid": True}, now_ms=100
    )
    snap = engine.tick(100)
    zone1 = snap["actuators"]["irrigation"][0]
    assert zone1["on"] is False
    assert zone1["source"] == "off"
    assert zone1["blocked_by"] == "LOW_RAIN_WATER"
    assert "LOW_RAIN_WATER" in engine.blocks.values() or any(
        code == "LOW_RAIN_WATER" for code in engine.blocks.values()
    )
    stopped = [
        e for e in engine.event_queue
        if e["type"] == "actuator.stopped"
        and e["target"] == "irrigation.zone.1"
    ]
    assert stopped[-1]["data"]["reason"] == "LOW_RAIN_WATER"
    # Every irrigation zone reports the block.
    for zone in snap["actuators"]["irrigation"]:
        assert zone["blocked_by"] == "LOW_RAIN_WATER"


def test_ut03_new_and_manual_irrigation_rejected_with_low_rain_water():
    engine = make_engine(
        mode="MANUAL", sensors=make_sensors(rain_low=True)
    )
    acks = send(
        engine,
        "run_actuator",
        now_ms=0,
        target="irrigation.zone.1",
        params={"duration_s": 10},
        cmd_id="rain-reject",
    )
    assert len(acks) == 1
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "LOW_RAIN_WATER"
    snap = engine.tick(100)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["irrigation"][0]["blocked_by"] == "LOW_RAIN_WATER"


def test_ut03_running_manual_pump_fails_and_stops_on_low_rain():
    engine = make_engine(mode="MANUAL")
    acks = send(
        engine,
        "run_actuator",
        now_ms=0,
        target="irrigation.zone.2",
        params={"duration_s": 30},
        cmd_id="rain-manual",
    )
    assert [a["status"] for a in acks] == ["accepted"]
    engine.drain_acks()
    snap = engine.tick(1000)
    assert snap["actuators"]["irrigation"][1]["on"] is True

    engine.update_fast_inputs(
        rain_tank={"low": True, "valid": True}, now_ms=1100
    )
    snap = engine.tick(1100)
    assert snap["actuators"]["irrigation"][1]["on"] is False
    assert snap["actuators"]["irrigation"][1]["blocked_by"] == "LOW_RAIN_WATER"
    failed = engine.drain_acks()
    assert len(failed) == 1
    assert failed[0]["cmd_id"] == "rain-manual"
    assert failed[0]["status"] == "failed"
    assert failed[0]["reason_code"] == "LOW_RAIN_WATER"


def test_ut03_open_rain_float_wire_fails_safe_low():
    engine = make_engine(
        mode="MANUAL",
        sensors=make_sensors(rain_low=False, rain_valid=False),
    )
    snap = engine.tick(0)
    assert engine.blocks["irrigation.zone.1"] == "LOW_RAIN_WATER"
    assert snap["sensors"]["rain_tank"] == {"low": False, "valid": False}
    assert snap["actuators"]["irrigation"][0]["blocked_by"] == "LOW_RAIN_WATER"

    cmd = make_cmd(
        engine,
        "run_actuator",
        target="irrigation.zone.1",
        params={"duration_s": 10},
        cmd_id="rain-open-wire",
        issued=BASE_EPOCH,
        expires=BASE_EPOCH + 30,
    )
    acks = engine.handle_command(cmd, 0, BASE_EPOCH)
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "LOW_RAIN_WATER"


def test_ut03_rain_does_not_block_mist_or_return_pump():
    engine = make_engine(
        mode="AUTO",
        sensors=make_sensors(rain_low=True, air_rh=50),
    )
    snap = engine.tick(0)
    assert snap["actuators"]["mist"]["on"] is True
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["actuators"]["aerator"]["on"] is True
