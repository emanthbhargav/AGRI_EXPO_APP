"""UT-07: mist DHT-invalid behaviour and humidity hysteresis."""

from farmloop.domain.rules import auto_mist_decision
from helpers import make_engine, make_sensors, send

MIST_CFG = {
    "enabled": True,
    "on_below_rh": 55,
    "off_above_rh": 65,
    "max_run_s": 30,
    "cooldown_s": 60,
    "max_runtime_per_day_s": 1200,
}


def test_ut07_mist_pure_decision_boundaries():
    assert auto_mist_decision(
        False, 0, None, 55.0, MIST_CFG
    ) == ("start", "AUTO")
    assert auto_mist_decision(
        False, 0, None, 55.1, MIST_CFG
    ) == (None, None)
    assert auto_mist_decision(
        True, 1000, 0, 60.0, MIST_CFG
    ) == (None, None)
    assert auto_mist_decision(
        True, 1000, 0, 65.0, MIST_CFG
    ) == ("stop", "HUMIDITY_OK")
    assert auto_mist_decision(
        True, 30000, 0, 20.0, MIST_CFG
    ) == ("stop", "MAX_RUN")
    assert auto_mist_decision(
        False, 59999, None, 20.0, MIST_CFG, cooldown_started_ms=0
    ) == (None, "COOLDOWN")
    assert auto_mist_decision(
        False, 60000, None, 20.0, MIST_CFG, cooldown_started_ms=0
    ) == ("start", "AUTO")
    assert auto_mist_decision(
        False, 0, None, 20.0, MIST_CFG, runtime_today_s=1200
    ) == (None, "DAILY_LIMIT")
    assert auto_mist_decision(
        False, 0, None, 20.0, MIST_CFG, dht_valid=False
    ) == (None, "DHT_INVALID")
    assert auto_mist_decision(
        True, 1000, 0, 20.0, MIST_CFG, dht_valid=False
    ) == ("stop", "DHT_INVALID")
    assert auto_mist_decision(
        False, 0, None, 20.0, MIST_CFG, blocked="E_STOP_ENGAGED"
    ) == (None, "E_STOP_ENGAGED")
    disabled = dict(MIST_CFG)
    disabled["enabled"] = False
    assert auto_mist_decision(False, 0, None, 20.0, disabled) == (None, None)


def test_ut07_engine_mist_hysteresis_max_run_and_cooldown():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(air_rh=50.0)
    )
    snap = engine.tick(0)
    mist = snap["actuators"]["mist"]
    assert mist["on"] is True
    assert mist["source"] == "auto"
    assert mist["remaining_s"] == 30
    assert mist["blocked_by"] is None

    # 60% RH is in the hysteresis dead-band: mist keeps running.
    engine.update_air({"temp_c": 28.0, "rh_pct": 60.0, "valid": True}, 1000)
    snap = engine.tick(1000)
    assert snap["actuators"]["mist"]["on"] is True
    assert snap["actuators"]["mist"]["remaining_s"] == 29

    # At/above 65% RH it stops.
    engine.update_air({"temp_c": 28.0, "rh_pct": 65.0, "valid": True}, 2000)
    snap = engine.tick(2000)
    assert snap["actuators"]["mist"]["on"] is False
    assert snap["actuators"]["mist"]["source"] == "off"
    stopped = [
        e for e in engine.event_queue
        if e["type"] == "actuator.stopped" and e["target"] == "mist"
    ]
    assert stopped[-1]["data"]["reason"] == "HUMIDITY_OK"

    # Dry again but still inside the 60 s cooldown.
    engine.update_air({"temp_c": 28.0, "rh_pct": 50.0, "valid": True}, 3000)
    snap = engine.tick(3000)
    assert snap["actuators"]["mist"]["on"] is False
    assert snap["actuators"]["mist"]["blocked_by"] == "COOLDOWN"

    # Cooldown ends 60 s after the stop at t=2000.
    snap = engine.tick(61999)
    assert snap["actuators"]["mist"]["on"] is False
    snap = engine.tick(62000)
    assert snap["actuators"]["mist"]["on"] is True
    assert snap["actuators"]["mist"]["remaining_s"] == 30

    # Max run stops after 30 s even if it is still dry.
    snap = engine.tick(92000)
    assert snap["actuators"]["mist"]["on"] is False
    stopped = [
        e for e in engine.event_queue
        if e["type"] == "actuator.stopped" and e["target"] == "mist"
    ]
    assert stopped[-1]["data"]["reason"] == "MAX_RUN"


def test_ut07_dht_invalid_stops_mist_immediately_and_blocks_manual():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(air_rh=50.0)
    )
    assert engine.tick(0)["actuators"]["mist"]["on"] is True

    engine.update_air({"temp_c": None, "rh_pct": None, "valid": False}, 100)
    snap = engine.tick(100)
    mist = snap["actuators"]["mist"]
    assert mist["on"] is False
    assert mist["source"] == "off"
    assert mist["blocked_by"] == "DHT_INVALID"
    stopped = [
        e for e in engine.event_queue
        if e["type"] == "actuator.stopped" and e["target"] == "mist"
    ]
    assert stopped[-1]["data"]["reason"] == "DHT_INVALID"

    acks = send(
        engine, "run_actuator", now_ms=200, target="mist",
        params={"duration_s": 10}, cmd_id="dht-manual-block",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "DHT_INVALID"

    # No automatic restart while DHT stays invalid.
    snap = engine.tick(70000)
    assert snap["actuators"]["mist"]["on"] is False
    assert snap["actuators"]["mist"]["blocked_by"] == "DHT_INVALID"


def test_ut07_dht_valid_recovers_mist_automation():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(air_rh=50.0, air_valid=False)
    )
    snap = engine.tick(0)
    assert snap["actuators"]["mist"]["on"] is False
    assert snap["actuators"]["mist"]["blocked_by"] == "DHT_INVALID"
    # Even after cooldown time, invalid DHT cannot start mist.
    assert engine.tick(100000)["actuators"]["mist"]["on"] is False

    engine.update_air({"temp_c": 28.0, "rh_pct": 50.0, "valid": True}, 100100)
    snap = engine.tick(100100)
    assert snap["actuators"]["mist"]["on"] is True
    assert snap["actuators"]["mist"]["blocked_by"] is None
