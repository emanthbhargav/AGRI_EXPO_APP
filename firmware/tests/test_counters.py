"""Daily runtime counters, local-day rollover and time helpers."""

from farmloop.domain.constants import (
    AERATOR_TARGET,
    IRRIGATION_TARGETS,
    MIST_TARGET,
    RETURN_PUMP_TARGET,
)
from farmloop.domain.counters import COUNTER_ACTUATORS, RuntimeCounters
from farmloop.domain.timeutil import (
    ceil_seconds,
    day_start_epoch,
    format_iso_utc,
    local_day,
    parse_iso_utc,
)
from helpers import BASE_EPOCH, make_engine, make_sensors, send


def test_timeutil_parse_format_and_local_day_roundtrip():
    assert parse_iso_utc("2026-12-17T08:30:00Z") == BASE_EPOCH
    assert format_iso_utc(BASE_EPOCH) == "2026-12-17T08:30:00Z"
    assert parse_iso_utc("2026-12-17T14:00:00+05:30") == BASE_EPOCH
    assert local_day(BASE_EPOCH) == "2026-12-17"
    # Asia/Kolkata midnight is 18:30 UTC (UTC+05:30, no DST).
    assert local_day(parse_iso_utc("2026-12-17T18:29:59Z")) == "2026-12-17"
    assert local_day(parse_iso_utc("2026-12-17T18:30:00Z")) == "2026-12-18"
    midnight = parse_iso_utc("2026-12-17T18:30:00Z")
    assert day_start_epoch("2026-12-18") == midnight
    # Leap day roundtrip.
    leap = parse_iso_utc("2028-02-29T12:00:00Z")
    assert format_iso_utc(leap) == "2028-02-29T12:00:00Z"
    assert local_day(leap) == "2028-02-29"
    assert ceil_seconds(0) == 0
    assert ceil_seconds(1) == 1
    assert ceil_seconds(1000) == 1
    assert ceil_seconds(1001) == 2
    assert ceil_seconds(-50) == 0


def test_counters_accumulate_per_actuator_and_serialize_roundtrip():
    counters = RuntimeCounters()
    active = {name: False for name in COUNTER_ACTUATORS}
    active["irrigation.zone.1"] = True
    active["mist"] = True
    counters.tick(0, BASE_EPOCH, active)
    assert counters.day == "2026-12-17"
    counters.tick(1500, BASE_EPOCH + 1, active)
    counters.tick(2500, BASE_EPOCH + 2, active)
    # millisecond accuracy, published as whole seconds (floor).
    assert counters.today_runtime_ms("irrigation.zone.1") == 2500
    assert counters.today_runtime_s("irrigation.zone.1") == 2
    assert counters.today_runtime_s("mist") == 2
    assert counters.today_runtime_s("aerator") == 0
    assert list(counters.snapshot().keys()) == list(COUNTER_ACTUATORS)

    stored = counters.to_dict()
    assert stored == {"day": "2026-12-17", "runtime_s": counters.snapshot()}
    restored = RuntimeCounters.from_dict(stored)
    assert restored.day == "2026-12-17"
    assert restored.snapshot() == counters.snapshot()

    # Corrupt/legacy NVS shapes degrade safely.
    assert RuntimeCounters.from_dict(None).snapshot() == {
        name: 0 for name in COUNTER_ACTUATORS
    }
    dirty = RuntimeCounters.from_dict({
        "day": "bogus",
        "runtime_s": {"irrigation.zone.1": -5, "mist": "x", "aerator": True},
    })
    assert dirty.day is None
    assert dirty.snapshot() == {name: 0 for name in COUNTER_ACTUATORS}


def test_counters_roll_over_at_local_midnight_and_reset_all_actuators():
    before = parse_iso_utc("2026-12-17T18:29:00Z")
    midnight = parse_iso_utc("2026-12-17T18:30:00Z")
    counters = RuntimeCounters()
    active = {name: True for name in COUNTER_ACTUATORS}
    counters.tick(0, before, active)
    counters.tick(30000, before + 30, active)
    assert counters.day == "2026-12-17"
    assert counters.today_runtime_s("irrigation.zone.1") == 30
    assert counters.today_runtime_s("return_pump") == 30
    assert counters.today_runtime_s("aerator") == 30

    # First tick after local midnight rolls the day and zeroes every counter.
    counters.tick(31000, midnight, active)
    assert counters.day == "2026-12-18"
    assert counters.snapshot() == {name: 0 for name in COUNTER_ACTUATORS}

    # Same local day after midnight does not reset again.
    counters.tick(40000, midnight + 9, active)
    assert counters.today_runtime_s("irrigation.zone.1") == 9
    assert counters.today_runtime_s("return_pump") == 9
    assert counters.today_runtime_s("aerator") == 9


def test_counter_engine_snapshot_rolls_day_and_prior_runtime_blocks_auto():
    engine = make_engine(
        mode="AUTO", sensors=make_sensors(soil_pct=(30, 50, 50, 50))
    )
    engine.tick(0)
    snap = engine.tick(8000)
    assert snap["day"] == "2026-12-17"
    assert snap["actuators"]["irrigation"][0]["today_runtime_s"] == 8

    before = parse_iso_utc("2026-12-17T18:29:59Z")
    after = parse_iso_utc("2026-12-17T18:30:00Z")
    engine.set_clock(True, before)
    engine.tick(8000)
    assert engine.counters.day == "2026-12-17"
    engine.set_clock(True, after)
    snap = engine.tick(8100)
    assert snap["day"] == "2026-12-18"
    assert snap["actuators"]["irrigation"][0]["today_runtime_s"] == 0
    # The cooldown still applies; the next day only reset the daily counters.
    assert snap["actuators"]["irrigation"][0]["on"] is False


def test_engine_clock_unsynced_publishes_null_day_and_keeps_stored_day():
    fresh = make_engine(mode="MANUAL", clock_synced=False)
    snap = fresh.tick(1000)
    assert snap["clock_synced"] is False
    assert snap["day"] is None
    assert snap["ts_utc"] is None

    persisted = make_engine(
        mode="MANUAL",
        clock_synced=False,
        stored_counters={"day": "2026-12-17", "runtime_s": {
            "irrigation.zone.1": 25, "mist": 5, "return_pump": 100,
            "aerator": 100,
        }},
    )
    snap = persisted.tick(1000)
    assert snap["day"] == "2026-12-17"
    assert snap["clock_synced"] is False
    assert snap["ts_utc"] is None
    assert snap["actuators"]["irrigation"][0]["today_runtime_s"] == 25
    # Once synced to a new local date the counters roll for the new day.
    persisted.set_clock(True, parse_iso_utc("2026-12-17T19:00:00Z"))
    snap = persisted.tick(2000)
    assert snap["day"] == "2026-12-18"
    assert snap["actuators"]["irrigation"][0]["today_runtime_s"] == 0
