"""UT-02: AUTO irrigation hysteresis, max run, cooldown and daily cap."""

from farmloop.domain.config import default_config
from farmloop.domain.rules import auto_irrigation_decision
from helpers import BASE_EPOCH, event_types, make_engine, make_sensors

ZONE_CFG = {
    "enabled": True,
    "on_below_pct": 35,
    "off_above_pct": 55,
    "max_run_s": 8,
    "cooldown_s": 300,
    "max_runtime_per_day_s": 360,
}


def test_ut02_auto_irrigation_pure_decision_boundaries():
    # Start at or below on_below_pct, not above it.
    assert auto_irrigation_decision(
        False, 0, None, 35.0, ZONE_CFG
    ) == ("start", "AUTO")
    assert auto_irrigation_decision(
        False, 0, None, 35.1, ZONE_CFG
    ) == (None, None)
    # Hysteresis: stays on between thresholds, stops at off_above_pct.
    assert auto_irrigation_decision(
        True, 1000, 0, 50.0, ZONE_CFG
    ) == (None, None)
    assert auto_irrigation_decision(
        True, 1000, 0, 55.0, ZONE_CFG
    ) == ("stop", "MOISTURE_OK")
    # Max run clamps an active run even if the soil stays dry.
    assert auto_irrigation_decision(
        True, 8000, 0, 20.0, ZONE_CFG
    ) == ("stop", "MAX_RUN")
    assert auto_irrigation_decision(
        True, 7999, 0, 20.0, ZONE_CFG
    ) == (None, None)
    # Cooldown is measured from the last stop.
    assert auto_irrigation_decision(
        False, 299999, None, 20.0, ZONE_CFG, cooldown_started_ms=0
    ) == (None, "COOLDOWN")
    assert auto_irrigation_decision(
        False, 300000, None, 20.0, ZONE_CFG, cooldown_started_ms=0
    ) == ("start", "AUTO")
    # Daily runtime cap blocks new automatic starts.
    assert auto_irrigation_decision(
        False, 0, None, 20.0, ZONE_CFG, runtime_today_s=360
    ) == (None, "DAILY_LIMIT")
    assert auto_irrigation_decision(
        False, 0, None, 20.0, ZONE_CFG, runtime_today_s=359
    ) == ("start", "AUTO")
    # Invalid/missing sensor and hard blocks.
    assert auto_irrigation_decision(
        False, 0, None, None, ZONE_CFG
    ) == (None, "SENSOR_INVALID")
    assert auto_irrigation_decision(
        False, 0, None, 20.0, ZONE_CFG, blocked="LOW_RAIN_WATER"
    ) == (None, "LOW_RAIN_WATER")
    assert auto_irrigation_decision(
        True, 1000, 0, 20.0, ZONE_CFG, blocked="LOW_RAIN_WATER"
    ) == ("stop", "LOW_RAIN_WATER")


def test_ut02_auto_irrigation_engine_runs_max_8s_then_cooldown_300s():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 50, 50, 50))
    )
    snap = engine.tick(0)
    zone1 = snap["actuators"]["irrigation"][0]
    assert zone1["on"] is True
    assert zone1["source"] == "auto"
    assert zone1["remaining_s"] == 8
    assert zone1["blocked_by"] is None
    # Other zones are above threshold and stay off.
    for index in (1, 2, 3):
        assert snap["actuators"]["irrigation"][index]["on"] is False

    snap = engine.tick(3000)
    zone1 = snap["actuators"]["irrigation"][0]
    assert zone1["on"] is True
    assert zone1["remaining_s"] == 5
    assert zone1["today_runtime_s"] == 3

    events_before = len(engine.event_queue)
    snap = engine.tick(8000)
    zone1 = snap["actuators"]["irrigation"][0]
    assert zone1["on"] is False
    assert zone1["source"] == "off"
    assert zone1["blocked_by"] == "COOLDOWN"
    stopped = [
        e for e in engine.event_queue[events_before:]
        if e["type"] == "actuator.stopped"
    ]
    assert len(stopped) == 1
    assert stopped[0]["target"] == "irrigation.zone.1"
    assert stopped[0]["data"]["reason"] == "MAX_RUN"
    assert stopped[0]["data"]["source"] == "auto"
    assert stopped[0]["data"]["runtime_s"] == 8
    assert engine.cooldown_started_ms["irrigation.zone.1"] == 8000

    # Still in cooldown at 299.999 s after stop.
    snap = engine.tick(307999)
    zone1 = snap["actuators"]["irrigation"][0]
    assert zone1["on"] is False
    assert zone1["blocked_by"] == "COOLDOWN"

    # Exactly 300 s after stop the next automatic run starts.
    snap = engine.tick(308000)
    zone1 = snap["actuators"]["irrigation"][0]
    assert zone1["on"] is True
    assert zone1["source"] == "auto"
    assert zone1["blocked_by"] is None


def test_ut02_engine_hysteresis_prevents_oscillation():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 50, 50, 50))
    )
    assert engine.tick(0)["actuators"]["irrigation"][0]["on"] is True

    # Between thresholds (50%) the pump keeps running.
    engine.update_soil(make_sensors(soil_pct=(50, 50, 50, 50))["soil"], 1000)
    assert engine.tick(1000)["actuators"]["irrigation"][0]["on"] is True

    # At/above off_above_pct (55%) it stops.
    engine.update_soil(make_sensors(soil_pct=(55, 50, 50, 50))["soil"], 2000)
    snap = engine.tick(2000)
    assert snap["actuators"]["irrigation"][0]["on"] is False

    # Falling into the dead-band (40%) reports no demand; a genuine dry
    # reading (30%) is held off by cooldown rather than restarting.
    engine.update_soil(make_sensors(soil_pct=(40, 50, 50, 50))["soil"], 3000)
    snap = engine.tick(3000)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["irrigation"][0]["blocked_by"] is None
    engine.update_soil(make_sensors(soil_pct=(30, 50, 50, 50))["soil"], 4000)
    snap = engine.tick(4000)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["irrigation"][0]["blocked_by"] == "COOLDOWN"


def test_ut02_engine_daily_cap_blocks_auto_start_with_daily_limit():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 50, 50, 50))
    )
    engine.counters._runtime_ms["irrigation.zone.1"] = 360 * 1000
    snap = engine.tick(0)
    zone1 = snap["actuators"]["irrigation"][0]
    assert zone1["on"] is False
    assert zone1["blocked_by"] == "DAILY_LIMIT"
    assert zone1["today_runtime_s"] == 360


def test_ut02_engine_respects_configured_max_run_s():
    config = default_config()
    config["irrigation"]["zones"][0]["max_run_s"] = 5
    engine = make_engine(
        mode="AUTO",
        sensors=make_sensors(soil_pct=(30, 50, 50, 50)),
        config=config,
    )
    assert engine.tick(0)["actuators"]["irrigation"][0]["remaining_s"] == 5
    assert engine.tick(4999)["actuators"]["irrigation"][0]["on"] is True
    assert engine.tick(5000)["actuators"]["irrigation"][0]["on"] is False


def test_ut02_manual_run_starts_cooldown_for_auto():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 50, 50, 50))
    )
    engine.start_manual("irrigation.zone.1", 10, "cmd-manual", 0)
    snap = engine.tick(1000)
    assert snap["actuators"]["irrigation"][0]["source"] == "manual"
    # Manual run overrides auto; when it ends cooldown blocks auto restart.
    snap = engine.tick(10000)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    assert snap["actuators"]["irrigation"][0]["blocked_by"] == "COOLDOWN"
    snap = engine.tick(309999)
    assert snap["actuators"]["irrigation"][0]["on"] is False
    snap = engine.tick(310000)
    assert snap["actuators"]["irrigation"][0]["on"] is True
    assert snap["actuators"]["irrigation"][0]["source"] == "auto"
    assert "actuator.completed" in event_types(engine.event_queue)
