"""Alarm debounce, hysteresis and alert-event contract tests (docs/05 §11)."""

from farmloop.domain.alarms import AlarmEngine
from farmloop.domain.constants import ALARM_SEVERITY
from helpers import BASE_EPOCH, make_engine, make_sensors, send


def _codes(transitions):
    return [(code, raised) for code, raised in transitions]


def test_rain_and_sump_float_alarm_debounce_3s_open_5s_clear():
    for code, signal in (
        ("LOW_RAIN_WATER", "rain"),
        ("SUMP_LOW", "sump"),
    ):
        alarms = AlarmEngine()
        low_key = signal + "_low"
        ok_key = signal + "_ok"

        # Condition starts at t=0.
        assert alarms.update(0, {low_key: True, ok_key: False}) == []
        assert alarms.update(2999, {low_key: True, ok_key: False}) == []
        assert _codes(alarms.update(3000, {low_key: True, ok_key: False})) == [
            (code, True)
        ]
        # Held condition does not re-raise.
        assert alarms.update(4000, {low_key: True, ok_key: False}) == []

        # Recovery must be stable for 5 s.
        assert alarms.update(5000, {low_key: False, ok_key: True}) == []
        assert alarms.update(9999, {low_key: False, ok_key: True}) == []
        assert _codes(alarms.update(10000, {low_key: False, ok_key: True})) == [
            (code, False)
        ]
        # Re-open the alarm, then prove a glitch resets the 5 s clear timer.
        assert alarms.update(11000, {low_key: True, ok_key: False}) == []
        assert alarms.update(13999, {low_key: True, ok_key: False}) == []
        assert _codes(
            alarms.update(14000, {low_key: True, ok_key: False})
        ) == [(code, True)]
        assert alarms.update(15000, {low_key: False, ok_key: True}) == []
        assert alarms.update(16000, {low_key: True, ok_key: False}) == []
        assert alarms.update(17000, {low_key: False, ok_key: True}) == []
        assert alarms.update(21999, {low_key: False, ok_key: True}) == []
        assert _codes(
            alarms.update(22000, {low_key: False, ok_key: True})
        ) == [(code, False)]


def test_estop_alarm_debounce_200ms_open_and_clear():
    alarms = AlarmEngine()
    assert alarms.update(0, {"estop_engaged": True, "estop_ok": False}) == []
    assert alarms.update(199, {"estop_engaged": True, "estop_ok": False}) == []
    assert _codes(
        alarms.update(200, {"estop_engaged": True, "estop_ok": False})
    ) == [("E_STOP_ENGAGED", True)]
    assert alarms.update(300, {"estop_engaged": False, "estop_ok": True}) == []
    assert alarms.update(499, {"estop_engaged": False, "estop_ok": True}) == []
    assert _codes(
        alarms.update(500, {"estop_engaged": False, "estop_ok": True})
    ) == [("E_STOP_ENGAGED", False)]


def test_dht_alarm_requires_3_consecutive_failures_and_3_valid_reads_to_clear():
    alarms = AlarmEngine()
    assert alarms.update(0, {"dht_fail_streak": 1, "dht_valid_streak": 0}) == []
    assert alarms.update(1000, {"dht_fail_streak": 2, "dht_valid_streak": 0}) == []
    assert _codes(
        alarms.update(2000, {"dht_fail_streak": 3, "dht_valid_streak": 0})
    ) == [("DHT_FAULT", True)]
    assert alarms.update(3000, {"dht_fail_streak": 0, "dht_valid_streak": 1}) == []
    assert alarms.update(4000, {"dht_fail_streak": 0, "dht_valid_streak": 2}) == []
    assert _codes(
        alarms.update(5000, {"dht_fail_streak": 0, "dht_valid_streak": 3})
    ) == [("DHT_FAULT", False)]
    # A failure resets the valid streak.
    assert _codes(
        alarms.update(6000, {"dht_fail_streak": 3, "dht_valid_streak": 0})
    ) == [("DHT_FAULT", True)]
    assert alarms.update(7000, {"dht_fail_streak": 0, "dht_valid_streak": 2}) == []
    assert alarms.update(8000, {"dht_fail_streak": 1, "dht_valid_streak": 0}) == []
    assert alarms.update(9000, {"dht_fail_streak": 0, "dht_valid_streak": 2}) == []
    assert "DHT_FAULT" in alarms.snapshot()


def test_soil_fault_30s_any_invalid_and_10s_all_valid_timers():
    alarms = AlarmEngine()
    assert alarms.update(30000, {"soil_any_invalid_ms": 29999,
                                 "soil_all_valid_ms": 0}) == []
    assert _codes(
        alarms.update(30001, {"soil_any_invalid_ms": 30000,
                              "soil_all_valid_ms": 0})
    ) == [("SOIL_SENSOR_FAULT", True)]
    assert alarms.update(40000, {"soil_any_invalid_ms": 0,
                                 "soil_all_valid_ms": 9999}) == []
    assert _codes(
        alarms.update(40001, {"soil_any_invalid_ms": 0,
                              "soil_all_valid_ms": 10000})
    ) == [("SOIL_SENSOR_FAULT", False)]


def test_tank_temp_high_and_low_debounce_10s_and_0_5c_hysteresis():
    engine = make_engine(
        mode="MANUAL",
        sensors=make_sensors(tank_temp=30.6, tank_valid=True),
    )
    assert "TANK_TEMP_HIGH" not in engine.tick(0)["alarms"]
    assert "TANK_TEMP_HIGH" not in engine.tick(9999)["alarms"]
    snap = engine.tick(10000)
    assert "TANK_TEMP_HIGH" in snap["alarms"]
    raised = [
        e for e in engine.event_queue
        if e["type"] == "alarm.raised" and e["code"] == "TANK_TEMP_HIGH"
    ]
    assert len(raised) == 1
    assert raised[0]["severity"] == "warning"
    assert raised[0]["data"] == {"temp_c": 30.6, "min_c": 22, "max_c": 30}

    # Inside the 0.5 C hysteresis band (30 >= temp >= 29.5): stays raised.
    engine.update_tank({"temp_c": 29.8, "valid": True}, 20000)
    assert "TANK_TEMP_HIGH" in engine.tick(30000)["alarms"]
    assert "TANK_TEMP_HIGH" in engine.tick(60000)["alarms"]

    # Only temp < max_c - 0.5 starts the 10 s clear timer.
    engine.update_tank({"temp_c": 29.4, "valid": True}, 61000)
    engine.tick(61000)
    assert "TANK_TEMP_HIGH" in engine.tick(70999)["alarms"]
    assert "TANK_TEMP_HIGH" not in engine.tick(71000)["alarms"]

    # Low threshold: strict < min_c (22) for 10 s, clear when > 22.5 for 10 s.
    engine.update_tank({"temp_c": 21.6, "valid": True}, 80000)
    engine.tick(80000)
    assert "TANK_TEMP_LOW" not in engine.tick(89999)["alarms"]
    assert "TANK_TEMP_LOW" in engine.tick(90000)["alarms"]
    # 22.3 is inside hysteresis (not > 22.5), so it stays raised.
    engine.update_tank({"temp_c": 22.3, "valid": True}, 100000)
    assert "TANK_TEMP_LOW" in engine.tick(120000)["alarms"]
    engine.update_tank({"temp_c": 22.6, "valid": True}, 130000)
    engine.tick(130000)
    assert "TANK_TEMP_LOW" in engine.tick(139999)["alarms"]
    assert "TANK_TEMP_LOW" not in engine.tick(140000)["alarms"]


def test_tank_temp_offset_is_applied_before_threshold_checks():
    engine = make_engine(
        mode="MANUAL",
        sensors=make_sensors(tank_temp=29.2, tank_valid=True),
    )
    import copy

    from farmloop.domain.config import config_hash

    # Apply a true v1 config with offset +1.0 C -> effective 30.2 C > max 30.
    payload = copy.deepcopy(engine.config)
    payload["config_version"] = 1
    payload["tank_temp"]["offset_c"] = 1.0
    payload["config_hash"] = config_hash(payload)
    assert engine.apply_config(payload)["status"] == "applied"
    engine.tick(0)
    assert "TANK_TEMP_HIGH" not in engine.tick(9999)["alarms"]
    snap = engine.tick(10000)
    assert "TANK_TEMP_HIGH" in snap["alarms"]
    assert snap["sensors"]["tank_water"]["temp_c"] == 30.2


def test_tank_sensor_fault_2_failures_or_15s_invalid_clears_after_3_valid():
    alarms = AlarmEngine()
    assert alarms.update(0, {"tank_fail_streak": 1, "tank_valid_streak": 0,
                             "tank_invalid_ms": 0}) == []
    assert _codes(alarms.update(
        1, {"tank_fail_streak": 2, "tank_valid_streak": 0, "tank_invalid_ms": 0}
    )) == [("TANK_TEMP_SENSOR_FAULT", True)]
    assert alarms.update(2, {"tank_fail_streak": 0, "tank_valid_streak": 1,
                             "tank_invalid_ms": 0}) == []
    assert alarms.update(3, {"tank_fail_streak": 0, "tank_valid_streak": 2,
                             "tank_invalid_ms": 0}) == []
    assert _codes(alarms.update(
        4, {"tank_fail_streak": 0, "tank_valid_streak": 3, "tank_invalid_ms": 0}
    )) == [("TANK_TEMP_SENSOR_FAULT", False)]

    # Invalid for 15 s opens the fault even with only one failed read.
    alarms2 = AlarmEngine()
    assert alarms2.update(0, {"tank_fail_streak": 1, "tank_invalid_ms": 14999}) == []
    assert _codes(alarms2.update(
        1, {"tank_fail_streak": 1, "tank_invalid_ms": 15000}
    )) == [("TANK_TEMP_SENSOR_FAULT", True)]

    # Engine integration: two consecutive failed reads raise; 3 valid clear.
    engine = make_engine()
    engine.update_tank({"temp_c": None, "valid": False}, 0)
    assert "TANK_TEMP_SENSOR_FAULT" not in engine.tick(0)["alarms"]
    engine.update_tank({"temp_c": None, "valid": False}, 1000)
    assert "TANK_TEMP_SENSOR_FAULT" in engine.tick(1000)["alarms"]
    engine.update_tank({"temp_c": 25.0, "valid": True}, 2000)
    assert "TANK_TEMP_SENSOR_FAULT" in engine.tick(2000)["alarms"]
    engine.update_tank({"temp_c": 25.0, "valid": True}, 3000)
    assert "TANK_TEMP_SENSOR_FAULT" in engine.tick(3000)["alarms"]
    engine.update_tank({"temp_c": 25.0, "valid": True}, 4000)
    assert "TANK_TEMP_SENSOR_FAULT" not in engine.tick(4000)["alarms"]

    # Engine integration: one failed read then 15 s invalid raises.
    engine2 = make_engine()
    engine2.update_tank({"temp_c": None, "valid": False}, 0)
    assert "TANK_TEMP_SENSOR_FAULT" not in engine2.tick(14999)["alarms"]
    assert "TANK_TEMP_SENSOR_FAULT" in engine2.tick(15000)["alarms"]


def test_clock_unsynced_alarm_after_30s_and_clears_when_synced():
    engine = make_engine(mode="MANUAL", clock_synced=False)
    assert "CLOCK_UNSYNCED" not in engine.tick(30000)["alarms"]
    snap = engine.tick(30001)
    assert "CLOCK_UNSYNCED" in snap["alarms"]
    raised = [
        e for e in engine.event_queue
        if e["type"] == "alarm.raised" and e["code"] == "CLOCK_UNSYNCED"
    ]
    assert raised and raised[0]["severity"] == "warning"
    engine.set_clock(True, BASE_EPOCH)
    snap = engine.tick(30002)
    assert "CLOCK_UNSYNCED" not in snap["alarms"]
    cleared = [
        e for e in engine.event_queue
        if e["type"] == "alarm.cleared" and e["code"] == "CLOCK_UNSYNCED"
    ]
    assert cleared and cleared[0]["severity"] == "warning"


def test_alarm_events_use_catalog_severity_and_context_and_do_not_duplicate():
    assert ALARM_SEVERITY == {
        "LOW_RAIN_WATER": "critical",
        "SUMP_LOW": "critical",
        "E_STOP_ENGAGED": "critical",
        "IO_EXPANDER_FAULT": "critical",
        "DHT_FAULT": "warning",
        "SOIL_SENSOR_FAULT": "warning",
        "TANK_TEMP_HIGH": "warning",
        "TANK_TEMP_LOW": "warning",
        "TANK_TEMP_SENSOR_FAULT": "warning",
        "CLOCK_UNSYNCED": "warning",
    }
    engine = make_engine(
        mode="MANUAL",
        sensors=make_sensors(
            rain_low=True, soil_valid=(False, True, True, True)
        ),
    )
    engine.tick(0)
    engine.tick(3000)
    engine.tick(30000)
    events = [
        e for e in engine.event_queue
        if e["type"] in ("alarm.raised", "alarm.cleared")
    ]
    rain = [e for e in events if e["code"] == "LOW_RAIN_WATER"]
    assert len(rain) == 1
    assert rain[0]["type"] == "alarm.raised"
    assert rain[0]["severity"] == "critical"
    assert rain[0]["data"] == {"rain_tank_low": True}
    soil = [e for e in events if e["code"] == "SOIL_SENSOR_FAULT"]
    assert len(soil) == 1
    assert soil[0]["severity"] == "warning"
    assert soil[0]["data"] == {"zones": [1]}

    # Holding the condition for several cycles does not duplicate events.
    engine.drain_events()
    engine.tick(31000)
    engine.tick(32000)
    assert engine.event_queue == []

    # Clearing rain emits cleared with false context.
    engine.update_fast_inputs(
        rain_tank={"low": False, "valid": True}, now_ms=33000
    )
    engine.tick(33000)
    engine.tick(38000)
    cleared = [
        e for e in engine.event_queue
        if e["type"] == "alarm.cleared" and e["code"] == "LOW_RAIN_WATER"
    ]
    assert len(cleared) == 1
    assert cleared[0]["data"] == {"rain_tank_low": False}


def test_soil_sensor_fault_engine_timer_and_clear_timers():
    engine = make_engine(mode="MANUAL")
    engine.tick(0)
    engine.update_soil(
        make_sensors(soil_valid=(False, True, True, True))["soil"], 1000
    )
    assert "SOIL_SENSOR_FAULT" not in engine.tick(30999)["alarms"]
    snap = engine.tick(31000)
    assert "SOIL_SENSOR_FAULT" in snap["alarms"]
    zones = [
        e["data"]["zones"] for e in engine.event_queue
        if e["type"] == "alarm.raised" and e["code"] == "SOIL_SENSOR_FAULT"
    ]
    assert zones == [[1]]

    engine.update_soil(make_sensors()["soil"], 32000)
    engine.tick(32000)
    assert "SOIL_SENSOR_FAULT" in engine.tick(41999)["alarms"]
    assert "SOIL_SENSOR_FAULT" not in engine.tick(42000)["alarms"]


def test_dht_fault_engine_streaks_raise_and_clear():
    engine = make_engine(mode="MANUAL")
    for index in range(2):
        engine.update_air(
            {"temp_c": None, "rh_pct": None, "valid": False}, index * 1000
        )
        assert "DHT_FAULT" not in engine.tick(index * 1000)["alarms"]
    engine.update_air(
        {"temp_c": None, "rh_pct": None, "valid": False}, 2000
    )
    assert "DHT_FAULT" in engine.tick(2000)["alarms"]
    for index in range(2):
        engine.update_air(
            {"temp_c": 28.0, "rh_pct": 60.0, "valid": True},
            3000 + index * 1000,
        )
        assert "DHT_FAULT" in engine.tick(3000 + index * 1000)["alarms"]
    engine.update_air(
        {"temp_c": 28.0, "rh_pct": 60.0, "valid": True}, 5000
    )
    assert "DHT_FAULT" not in engine.tick(5000)["alarms"]


def test_expander_fault_alarm_immediate_and_clears_on_third_ok_read():
    engine = make_engine(mode="MANUAL")
    engine.tick(0)
    engine.set_expander(False, 100)
    snap = engine.tick(100)
    assert "IO_EXPANDER_FAULT" in snap["alarms"]
    raised = [
        e for e in engine.event_queue
        if e["type"] == "alarm.raised" and e["code"] == "IO_EXPANDER_FAULT"
    ]
    assert raised and raised[0]["severity"] == "critical"
    assert raised[0]["data"] == {}

    engine.set_expander(True, 200)
    assert "IO_EXPANDER_FAULT" in engine.tick(200)["alarms"]
    engine.set_expander(True, 300)
    assert "IO_EXPANDER_FAULT" in engine.tick(300)["alarms"]
    engine.set_expander(True, 400)
    snap = engine.tick(400)
    assert "IO_EXPANDER_FAULT" not in snap["alarms"]
    cleared = [
        e for e in engine.event_queue
        if e["type"] == "alarm.cleared" and e["code"] == "IO_EXPANDER_FAULT"
    ]
    assert len(cleared) == 1
