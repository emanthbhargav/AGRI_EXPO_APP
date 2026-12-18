"""Config apply/reject semantics (doc 05 §6)."""
from __future__ import annotations

import copy

import pytest

from conftest import (
    acks,
    assert_all_states_valid,
    events,
    make_cmd,
    make_engine,
    states,
)

from simcore import (
    DEFAULT_CONFIG,
    DEFAULT_CONFIG_HASH,
    canonical_config_hash,
    default_config,
    validate_config,
)
from simcore.config import with_hash


def _set_path(cfg: dict, path: tuple, value) -> dict:
    out = copy.deepcopy(cfg)
    target = out
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return out


def _apply(eng, cfg):
    return eng.handle_config(cfg)


def test_default_config_hash_and_validation():
    cfg = default_config()
    assert cfg == DEFAULT_CONFIG
    assert cfg["config_hash"] == DEFAULT_CONFIG_HASH == "8a8224ba"
    assert canonical_config_hash(cfg) == cfg["config_hash"]
    assert validate_config(cfg) is None
    # config_hash itself is excluded from the canonical hash
    alt = copy.deepcopy(cfg)
    alt["config_hash"] = "00000000"
    assert canonical_config_hash(alt) == cfg["config_hash"]
    # changing a field changes the hash
    changed = copy.deepcopy(cfg)
    changed["irrigation"]["zones"][0]["on_below_pct"] = 36
    assert canonical_config_hash(changed) != cfg["config_hash"]
    # default_config returns a fresh copy
    mutated = default_config()
    mutated["mist"]["enabled"] = False
    assert default_config()["mist"]["enabled"] is True


_INVALID_STRUCTURE_CASES = [
    ("schema-2", ("schema",), 2),
    ("schema-missing", ("schema",), None),
    ("version-zero", ("config_version",), 0),
    ("version-str", ("config_version",), "1"),
    ("version-float", ("config_version",), 1.0),
    ("version-bool", ("config_version",), True),
    ("timezone-utc", ("site", "timezone"), "UTC"),
    ("timezone-empty", ("site", "timezone"), ""),
    ("livestock-bad", ("site", "livestock_mode"), "cows"),
    ("zones-3", ("irrigation", "zones"), None),  # replaced specially below
    ("zone-enabled-str", ("irrigation", "zones", 0, "enabled"), "yes"),
    ("zone-on-below-str", ("irrigation", "zones", 0, "on_below_pct"), "35"),
    ("zone-max-run-float", ("irrigation", "zones", 0, "max_run_s"), 8.0),
    ("zone-cooldown-bool", ("irrigation", "zones", 0, "cooldown_s"), True),
    ("zone-calibration-missing", ("irrigation", "zones", 0, "calibration"), None),
    ("zone-cal-dry-float", ("irrigation", "zones", 0, "calibration", "dry_raw"), 3000.0),
    ("mist-enabled-int", ("mist", "enabled"), 1),
    ("mist-on-rh-str", ("mist", "on_below_rh"), "55"),
    ("mist-max-run-float", ("mist", "max_run_s"), 30.0),
    ("aquaponics-return-mode-int", ("aquaponics", "return_pump_mode"), 1),
    ("aquaponics-pause-float", ("aquaponics", "aerator_pause_max_s"), 600.0),
    ("tank-min-str", ("tank_temp", "min_c"), "22"),
    ("sampling-publish-float", ("sampling", "state_publish_s"), 5.0),
    ("sampling-sensor-bool", ("sampling", "sensor_ms"), True),
    ("safety-ttl-str", ("safety", "command_ttl_s"), "30"),
    ("driver-active-high-int", ("driver", "active_high"), 1),
]


@pytest.mark.parametrize("name,path,value", _INVALID_STRUCTURE_CASES)
def test_config_invalid_structures(name, path, value):
    cfg = default_config()
    if name == "zones-3":
        cfg["irrigation"]["zones"] = cfg["irrigation"]["zones"][:3]
    elif name == "schema-missing":
        del cfg["schema"]
    elif name == "zone-calibration-missing":
        del cfg["irrigation"]["zones"][0]["calibration"]
    else:
        cfg = _set_path(cfg, path, value)
    cfg = with_hash(cfg)
    assert validate_config(cfg) == "CONFIG_INVALID", name


def test_config_invalid_missing_sections_duplicates_and_misc():
    cfg = default_config()
    for section in (
        "site",
        "irrigation",
        "mist",
        "aquaponics",
        "tank_temp",
        "sampling",
        "safety",
        "driver",
    ):
        bad = copy.deepcopy(cfg)
        del bad[section]
        assert validate_config(with_hash(bad)) == "CONFIG_INVALID", section

    bad = copy.deepcopy(cfg)
    bad["irrigation"]["zones"][1]["zone"] = 1
    assert validate_config(with_hash(bad)) == "CONFIG_INVALID"

    bad = copy.deepcopy(cfg)
    bad["irrigation"]["zones"][0]["zone"] = 0
    assert validate_config(with_hash(bad)) == "CONFIG_INVALID"

    bad = copy.deepcopy(cfg)
    bad["irrigation"]["zones"] = "not-a-list"
    assert validate_config(with_hash(bad)) == "CONFIG_INVALID"

    bad = copy.deepcopy(cfg)
    bad["config_hash"] = "deadbeef"  # hash mismatch
    assert validate_config(bad) == "CONFIG_INVALID"

    bad = copy.deepcopy(cfg)
    bad["config_hash"] = "xyz"
    assert validate_config(bad) == "CONFIG_INVALID"

    assert validate_config("not json") == "CONFIG_INVALID"
    assert validate_config([]) == "CONFIG_INVALID"
    assert validate_config(None) == "CONFIG_INVALID"

    # mutated content with stale hash must be rejected as CONFIG_INVALID
    bad = copy.deepcopy(cfg)
    bad["irrigation"]["zones"][0]["on_below_pct"] = 36
    assert validate_config(bad) == "CONFIG_INVALID"


_OUT_OF_RANGE_CASES = [
    ("irr-manual-low", ("irrigation", "manual_max_s"), 59),
    ("irr-manual-high", ("irrigation", "manual_max_s"), 61),
    ("zone-on-low", ("irrigation", "zones", 0, "on_below_pct"), 19),
    ("zone-on-high", ("irrigation", "zones", 0, "on_below_pct"), 51),
    ("zone-off-low", ("irrigation", "zones", 0, "off_above_pct"), 39),
    ("zone-off-high", ("irrigation", "zones", 0, "off_above_pct"), 81),
    ("zone-hysteresis", ("irrigation", "zones", 0, "on_below_pct"), 50),
    ("zone-max-run-low", ("irrigation", "zones", 0, "max_run_s"), 2),
    ("zone-max-run-high", ("irrigation", "zones", 0, "max_run_s"), 31),
    ("zone-cooldown-low", ("irrigation", "zones", 0, "cooldown_s"), 29),
    ("zone-cooldown-high", ("irrigation", "zones", 0, "cooldown_s"), 3601),
    ("zone-daily-low", ("irrigation", "zones", 0, "max_runtime_per_day_s"), 59),
    ("zone-daily-high", ("irrigation", "zones", 0, "max_runtime_per_day_s"), 1801),
    ("cal-dry-high", ("irrigation", "zones", 0, "calibration", "dry_raw"), 4096),
    ("cal-wet-negative", ("irrigation", "zones", 0, "calibration", "wet_raw"), -1),
    ("cal-diff-small", ("irrigation", "zones", 0, "calibration", "wet_raw"), 2701),
    ("mist-on-low", ("mist", "on_below_rh"), 29),
    ("mist-on-high", ("mist", "on_below_rh"), 71),
    ("mist-off-low", ("mist", "off_above_rh"), 49),
    ("mist-off-high", ("mist", "off_above_rh"), 91),
    ("mist-diff-small", ("mist", "on_below_rh"), 61),
    ("mist-max-run-low", ("mist", "max_run_s"), 4),
    ("mist-max-run-high", ("mist", "max_run_s"), 61),
    ("mist-cooldown-low", ("mist", "cooldown_s"), 29),
    ("mist-cooldown-high", ("mist", "cooldown_s"), 601),
    ("mist-daily-low", ("mist", "max_runtime_per_day_s"), 59),
    ("mist-daily-high", ("mist", "max_runtime_per_day_s"), 3601),
    ("mist-manual-low", ("mist", "manual_max_s"), 4),
    ("mist-manual-high", ("mist", "manual_max_s"), 31),
    ("return-pump-mode", ("aquaponics", "return_pump_mode"), "off"),
    ("aerator-pause-low", ("aquaponics", "aerator_pause_max_s"), 59),
    ("aerator-pause-high", ("aquaponics", "aerator_pause_max_s"), 601),
    ("return-pause-low", ("aquaponics", "return_pump_pause_max_s"), 59),
    ("return-pause-high", ("aquaponics", "return_pump_pause_max_s"), 601),
    ("tank-min-low", ("tank_temp", "min_c"), 4),
    ("tank-min-high", ("tank_temp", "min_c"), 41),
    ("tank-max-low", ("tank_temp", "max_c"), 9),
    ("tank-max-high", ("tank_temp", "max_c"), 46),
    ("tank-span-small", ("tank_temp", "max_c"), 23),
    ("tank-offset-low", ("tank_temp", "offset_c"), -3.1),
    ("tank-offset-high", ("tank_temp", "offset_c"), 3.1),
    ("sensor-ms-low", ("sampling", "sensor_ms"), 999),
    ("sensor-ms-high", ("sampling", "sensor_ms"), 5001),
    ("temp-ms-low", ("sampling", "temp_ms"), 1999),
    ("temp-ms-high", ("sampling", "temp_ms"), 30001),
    ("publish-low", ("sampling", "state_publish_s"), 1),
    ("publish-high", ("sampling", "state_publish_s"), 61),
    ("retain-low", ("sampling", "state_retain_s"), 9),
    ("retain-high", ("sampling", "state_retain_s"), 301),
    ("ttl-changed", ("safety", "command_ttl_s"), 31),
    ("float-debounce-changed", ("safety", "float_debounce_ms"), 4000),
    ("estop-debounce-changed", ("safety", "estop_debounce_ms"), 150),
    ("active-low", ("driver", "active_high"), False),
]


@pytest.mark.parametrize("name,path,value", _OUT_OF_RANGE_CASES)
def test_config_out_of_range(name, path, value):
    cfg = _set_path(default_config(), path, value)
    cfg = with_hash(cfg)
    assert validate_config(cfg) == "CONFIG_OUT_OF_RANGE", name


def test_config_out_of_range_retain_below_publish():
    cfg = default_config()
    cfg["sampling"]["state_publish_s"] = 20
    cfg["sampling"]["state_retain_s"] = 10
    assert validate_config(with_hash(cfg)) == "CONFIG_OUT_OF_RANGE"

    # boundary values are accepted
    cfg = default_config()
    cfg["irrigation"]["zones"][0].update(
        {"on_below_pct": 20, "off_above_pct": 40, "max_run_s": 3, "cooldown_s": 30}
    )
    cfg["irrigation"]["zones"][1].update(
        {"on_below_pct": 50, "off_above_pct": 80, "max_run_s": 30, "cooldown_s": 3600}
    )
    cfg["mist"].update(
        {"on_below_rh": 30, "off_above_rh": 50, "max_run_s": 5, "cooldown_s": 30, "manual_max_s": 5}
    )
    assert validate_config(with_hash(cfg)) is None


def test_apply_new_version_emits_event_ack_and_retained_state(engine, clock):
    cfg = default_config()
    cfg["config_version"] = 2
    cfg["irrigation"]["zones"][0]["on_below_pct"] = 45
    cfg["irrigation"]["zones"][0]["off_above_pct"] = 55
    cfg["mist"]["manual_max_s"] = 10
    cfg["tank_temp"]["offset_c"] = 1.5
    cfg = with_hash(cfg)
    h2 = cfg["config_hash"]
    assert h2 != DEFAULT_CONFIG_HASH

    msgs = _apply(engine, cfg)
    assert [m["channel"] for m in msgs] == ["events", "config_ack", "state"]
    applied = events(msgs, "config.applied")[0]
    assert applied["data"] == {"config_version": 2, "config_hash": h2}
    assert applied["severity"] is None and applied["reason_code"] is None
    ack = msgs[1]["payload"]
    assert ack == {
        "schema": 1,
        "device_id": "fl-esp32-001",
        "attempted_version": 2,
        "status": "applied",
        "reason_code": None,
        "applied_version": 2,
        "applied_hash": h2,
        "ts_utc": "2026-12-17T08:30:12Z",
    }
    assert msgs[2]["retain"] is True
    st = msgs[2]["payload"]
    assert st["config_version"] == 2 and st["config_hash"] == h2
    assert st["sensors"]["tank_water"]["temp_c"] == 26.6  # 25.1 + 1.5 offset
    assert_all_states_valid(msgs)
    assert engine.build_state()["config_version"] == 2

    # New mist manual limit is enforced.
    rej = engine.handle_command(
        make_cmd(engine, clock, "run_actuator", "mist", {"duration_s": 11}, cmd_id="cfg-mist")
    )
    assert acks(rej)[0]["reason_code"] == "DURATION_EXCEEDS_LIMIT"
    ok = engine.handle_command(
        make_cmd(engine, clock, "run_actuator", "mist", {"duration_s": 10}, cmd_id="cfg-mist2")
    )
    assert acks(ok)[0]["status"] == "accepted"

    # New zone 1 threshold makes zone 1 auto-start in AUTO mode.
    clock.advance(11)
    engine.on_tick()
    engine.handle_command(make_cmd(engine, clock, "set_mode", params={"mode": "AUTO"}, cmd_id="m"))
    msgs = engine.on_tick()
    started = [(e["target"], e["data"]) for e in events(msgs, "actuator.started")]
    assert ("irrigation.zone.1", {"source": "auto", "reason": "soil_dry"}) in started
    assert_all_states_valid(msgs)


def test_apply_config_updates_sampling_cadence(engine, clock):
    cfg = default_config()
    cfg["config_version"] = 2
    cfg["sampling"]["state_publish_s"] = 2
    cfg["sampling"]["state_retain_s"] = 10
    cfg = with_hash(cfg)
    engine.handle_config(cfg)  # retained state at t0
    assert engine.on_tick() == []
    clock.advance(1)
    assert engine.on_tick() == []
    clock.advance(1)
    m2 = engine.on_tick()
    assert len(m2) == 1 and m2[0]["channel"] == "state" and m2[0]["retain"] is False
    for _ in range(3):
        clock.advance(2)
        msgs = engine.on_tick()
        assert len(msgs) == 1 and msgs[0]["retain"] is False
    clock.advance(2)  # t + 10 -> retain due
    msgs = engine.on_tick()
    assert len(msgs) == 1 and msgs[0]["retain"] is True


def test_idempotent_same_version_and_hash_ack_only(engine, clock):
    msgs = _apply(engine, default_config())
    assert [m["channel"] for m in msgs] == ["config_ack"]
    ack = msgs[0]["payload"]
    assert ack["status"] == "applied"
    assert ack["attempted_version"] == 1
    assert ack["applied_version"] == 1
    assert ack["applied_hash"] == DEFAULT_CONFIG_HASH
    assert ack["reason_code"] is None

    cfg = default_config()
    cfg["config_version"] = 2
    cfg["mist"]["enabled"] = False
    cfg = with_hash(cfg)
    first = _apply(engine, cfg)
    assert any(m["channel"] == "events" for m in first)
    again = _apply(engine, cfg)
    assert [m["channel"] for m in again] == ["config_ack"]
    assert again[0]["payload"]["status"] == "applied"
    assert again[0]["payload"]["attempted_version"] == 2
    assert again[0]["payload"]["applied_version"] == 2
    assert again[0]["payload"]["applied_hash"] == cfg["config_hash"]

    # retained config delivered as raw JSON string / bytes also works
    as_json = engine.handle_config(__import__("json").dumps(cfg))
    assert [m["channel"] for m in as_json] == ["config_ack"]
    as_bytes = engine.handle_config(__import__("json").dumps(cfg).encode("utf-8"))
    assert [m["channel"] for m in as_bytes] == ["config_ack"]


def test_same_version_different_hash_conflict_reports_current(engine, clock):
    cfg = default_config()
    cfg["config_version"] = 2
    cfg["mist"]["enabled"] = False
    cfg = with_hash(cfg)
    engine.handle_config(cfg)
    engine.drain_outbox()

    conflict = copy.deepcopy(cfg)
    conflict["mist"]["enabled"] = True
    conflict = with_hash(conflict)
    assert conflict["config_hash"] != cfg["config_hash"]
    msgs = _apply(engine, conflict)
    assert [m["channel"] for m in msgs] == ["events", "config_ack"]
    rej = events(msgs, "config.rejected")[0]
    assert rej["reason_code"] == "CONFIG_VERSION_CONFLICT"
    assert rej["data"] == {"attempted_version": 2}
    ack = msgs[1]["payload"]
    assert ack["status"] == "rejected"
    assert ack["reason_code"] == "CONFIG_VERSION_CONFLICT"
    assert ack["attempted_version"] == 2
    assert ack["applied_version"] == 2
    assert ack["applied_hash"] == cfg["config_hash"]
    st = engine.build_state()
    assert st["config_hash"] == cfg["config_hash"]


def test_stale_config_rejected_with_current_applied(engine, clock):
    cfg2 = default_config()
    cfg2["config_version"] = 2
    cfg2["mist"]["enabled"] = False
    cfg2 = with_hash(cfg2)
    engine.handle_config(cfg2)
    engine.drain_outbox()

    msgs = _apply(engine, default_config())  # v1 < v2
    assert [m["channel"] for m in msgs] == ["events", "config_ack"]
    rej = events(msgs, "config.rejected")[0]
    assert rej["reason_code"] == "STALE_CONFIG"
    assert rej["data"] == {"attempted_version": 1}
    ack = msgs[1]["payload"]
    assert ack["status"] == "rejected"
    assert ack["reason_code"] == "STALE_CONFIG"
    assert ack["attempted_version"] == 1
    assert ack["applied_version"] == 2
    assert ack["applied_hash"] == cfg2["config_hash"]
    assert engine.build_state()["config_version"] == 2


def test_rejections_always_report_current_applied_and_attempted(engine, clock):
    # hash mismatch at version 3
    bad_hash = default_config()
    bad_hash["config_version"] = 3
    bad_hash["config_hash"] = "deadbeef"
    msgs = _apply(engine, bad_hash)
    assert [m["channel"] for m in msgs] == ["events", "config_ack"]
    assert events(msgs, "config.rejected")[0]["reason_code"] == "CONFIG_INVALID"
    ack = msgs[1]["payload"]
    assert ack["status"] == "rejected"
    assert ack["attempted_version"] == 3
    assert ack["applied_version"] == 1
    assert ack["applied_hash"] == DEFAULT_CONFIG_HASH

    # out of range at version 4
    oor = default_config()
    oor["config_version"] = 4
    oor["mist"]["max_run_s"] = 99
    oor = with_hash(oor)
    msgs = _apply(engine, oor)
    assert events(msgs, "config.rejected")[0]["reason_code"] == "CONFIG_OUT_OF_RANGE"
    assert msgs[1]["payload"]["reason_code"] == "CONFIG_OUT_OF_RANGE"
    assert msgs[1]["payload"]["attempted_version"] == 4
    assert msgs[1]["payload"]["applied_version"] == 1
    assert msgs[1]["payload"]["applied_hash"] == DEFAULT_CONFIG_HASH

    # malformed version -> attempted_version 0
    broken = default_config()
    del broken["config_version"]
    broken = with_hash(broken)
    msgs = _apply(engine, {"config_version": "abc"})
    assert events(msgs, "config.rejected")[0]["reason_code"] == "CONFIG_INVALID"
    assert msgs[1]["payload"]["attempted_version"] == 0
    assert msgs[1]["payload"]["applied_version"] == 1

    # non-JSON payload
    for raw in ("{oops", b"{oops", 42, None):
        msgs = _apply(engine, raw)
        assert [m["channel"] for m in msgs] == ["events", "config_ack"]
        assert events(msgs, "config.rejected")[0]["reason_code"] == "CONFIG_INVALID"
        ack = msgs[1]["payload"]
        assert ack["status"] == "rejected"
        assert ack["attempted_version"] == 0
        assert ack["applied_version"] == 1
        assert ack["applied_hash"] == DEFAULT_CONFIG_HASH

    # state never changed throughout
    st = engine.build_state()
    assert st["config_version"] == 1 and st["config_hash"] == DEFAULT_CONFIG_HASH


def test_live_mode_apply_resumes_paused_aerator_and_return_pump(engine, clock):
    engine.handle_command(make_cmd(engine, clock, "enter_maintenance", cmd_id="em"))
    engine.handle_command(
        make_cmd(engine, clock, "pause_aerator", "aerator", {"duration_s": 60}, cmd_id="pa")
    )
    engine.handle_command(
        make_cmd(engine, clock, "pause_return_pump", "return_pump", {"duration_s": 60}, cmd_id="pr")
    )
    engine.drain_outbox()
    assert engine.build_state()["actuators"]["aerator"]["paused"] is True
    assert engine.build_state()["actuators"]["return_pump"]["on"] is False

    cfg = default_config()
    cfg["config_version"] = 2
    cfg["site"]["livestock_mode"] = "live"
    cfg = with_hash(cfg)
    msgs = _apply(engine, cfg)
    started = [(e["target"], e["data"]) for e in events(msgs, "actuator.started")]
    assert ("aerator", {"source": "maintenance", "reason": "config_changed"}) in started
    assert ("return_pump", {"source": "maintenance", "reason": "config_changed"}) in started
    assert events(msgs, "config.applied")[0]["data"]["config_version"] == 2
    assert msgs[-1]["channel"] == "state" and msgs[-1]["retain"] is True
    st = msgs[-1]["payload"]
    assert st["mode"] == "MAINTENANCE"
    assert st["livestock_mode"] == "live"
    assert st["actuators"]["aerator"] == {"on": True, "paused": False, "remaining_s": 0}
    assert st["actuators"]["return_pump"] == {
        "on": True,
        "source": "maintenance",
        "remaining_s": 0,
        "blocked_by": None,
    }
    assert_all_states_valid(msgs)

    # live rejects new maintenance pauses and also rejects mid-pause switch back
    rej = engine.handle_command(
        make_cmd(engine, clock, "pause_aerator", "aerator", {"duration_s": 60}, cmd_id="pa-live")
    )
    assert acks(rej)[0]["reason_code"] == "LIVESTOCK_PROTECTED"


def test_unknown_keys_tolerated_and_hashed(engine, clock):
    cfg = default_config()
    cfg["config_version"] = 2
    cfg["future_field"] = {"nested": [1, 2, 3]}
    cfg = with_hash(cfg)
    assert validate_config(cfg) is None
    msgs = _apply(engine, cfg)
    assert events(msgs, "config.applied")[0]["data"]["config_hash"] == cfg["config_hash"]
    assert engine.build_state()["config_version"] == 2
    assert engine.build_state()["config_hash"] == cfg["config_hash"]
