"""UT-08: config bounds, hash and atomic reject retaining previous config."""

import copy
import json
import os

import pytest

from farmloop.domain.config import (
    CONFIG_INVALID,
    CONFIG_OUT_OF_RANGE,
    CONFIG_VERSION_CONFLICT,
    STALE_CONFIG,
    STORAGE_ERROR,
    ConfigStore,
    canonical_json,
    config_hash,
    default_config,
    validate_config,
)
from farmloop.domain.constants import FW_VERSION, HARDWARE_REV
from helpers import config_payload, make_engine, make_sensors

FIRMWARE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _mutate(**mutator):
    return config_payload(version=1, **mutator)


def test_ut08_defaults_json_matches_compiled_config_and_hash():
    assert default_config()["config_hash"] == "8a8224ba"
    path = os.path.join(FIRMWARE_DIR, "config", "defaults.json")
    with open(path, "r", encoding="utf-8") as handle:
        on_disk = json.load(handle)
    assert on_disk == default_config()
    body = {k: v for k, v in on_disk.items() if k != "config_hash"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert canonical_json(body) == text
    import hashlib
    assert hashlib.sha256(text.encode("utf-8")).hexdigest()[:8] == on_disk["config_hash"]
    assert validate_config(on_disk) == (True, None)


def test_ut08_canonical_json_is_sorted_deterministic():
    assert canonical_json({"b": 1, "a": {"z": True, "y": None}}) == (
        '{"a":{"y":null,"z":true},"b":1}'
    )
    assert canonical_json(1.5) == "1.5"
    assert canonical_json([1, "x"]) == '[1,"x"]'


def test_ut08_validate_config_accepts_defaults_and_live_mode():
    assert validate_config(default_config()) == (True, None)
    live = config_payload(site__livestock_mode="live")
    assert validate_config(live) == (True, None)


@pytest.mark.parametrize(
    "mutator, expected",
    [
        (lambda c: c.__setitem__("schema", 2), CONFIG_INVALID),
        (lambda c: c.pop("mist"), CONFIG_INVALID),
        (lambda c: c.__setitem__("config_version", 0), CONFIG_INVALID),
        (lambda c: c["site"].__setitem__("timezone", "UTC"), CONFIG_OUT_OF_RANGE),
        (lambda c: c["site"].__setitem__("livestock_mode", "pets"), CONFIG_INVALID),
        (lambda c: c["irrigation"].__setitem__("manual_max_s", 30), CONFIG_OUT_OF_RANGE),
        (lambda c: c["irrigation"].__setitem__("manual_max_s", "60"), CONFIG_INVALID),
        (lambda c: c["irrigation"].__setitem__("zones", c["irrigation"]["zones"][:3]), CONFIG_INVALID),
        (lambda c: c["irrigation"]["zones"][0].__setitem__("zone", 2), CONFIG_INVALID),
        (lambda c: c["irrigation"]["zones"][0].__setitem__("on_below_pct", 19), CONFIG_OUT_OF_RANGE),
        (lambda c: c["irrigation"]["zones"][0].__setitem__("on_below_pct", 15), CONFIG_OUT_OF_RANGE),
        (lambda c: c["irrigation"]["zones"][0].__setitem__("off_above_pct", 44), CONFIG_OUT_OF_RANGE),
        (lambda c: c["irrigation"]["zones"][0].__setitem__("max_run_s", 2), CONFIG_OUT_OF_RANGE),
        (lambda c: c["irrigation"]["zones"][0].__setitem__("max_run_s", 31), CONFIG_OUT_OF_RANGE),
        (lambda c: c["irrigation"]["zones"][0].__setitem__("cooldown_s", 29), CONFIG_OUT_OF_RANGE),
        (lambda c: c["irrigation"]["zones"][0].__setitem__("cooldown_s", 3601), CONFIG_OUT_OF_RANGE),
        (lambda c: c["irrigation"]["zones"][0].__setitem__("max_runtime_per_day_s", 59), CONFIG_OUT_OF_RANGE),
        (lambda c: c["irrigation"]["zones"][0]["calibration"].__setitem__("wet_raw", 2800), CONFIG_OUT_OF_RANGE),
        (lambda c: c["irrigation"]["zones"][0]["calibration"].__setitem__("dry_raw", 5000), CONFIG_OUT_OF_RANGE),
        (lambda c: c["mist"].__setitem__("on_below_rh", 29), CONFIG_OUT_OF_RANGE),
        (lambda c: c["mist"].__setitem__("off_above_rh", 59), CONFIG_OUT_OF_RANGE),
        (lambda c: c["mist"].__setitem__("enabled", "yes"), CONFIG_INVALID),
        (lambda c: c["mist"].__setitem__("max_run_s", 4), CONFIG_OUT_OF_RANGE),
        (lambda c: c["mist"].__setitem__("cooldown_s", 29), CONFIG_OUT_OF_RANGE),
        (lambda c: c["mist"].__setitem__("max_runtime_per_day_s", 3601), CONFIG_OUT_OF_RANGE),
        (lambda c: c["mist"].__setitem__("manual_max_s", 31), CONFIG_OUT_OF_RANGE),
        (lambda c: c["aquaponics"].__setitem__("return_pump_mode", "off"), CONFIG_OUT_OF_RANGE),
        (lambda c: c["aquaponics"].__setitem__("aerator_pause_max_s", 601), CONFIG_OUT_OF_RANGE),
        (lambda c: c["aquaponics"].__setitem__("return_pump_pause_max_s", 59), CONFIG_OUT_OF_RANGE),
        (lambda c: c["tank_temp"].__setitem__("min_c", 4), CONFIG_OUT_OF_RANGE),
        (lambda c: c["tank_temp"].__setitem__("max_c", 23), CONFIG_OUT_OF_RANGE),
        (lambda c: c["tank_temp"].__setitem__("offset_c", 3.1), CONFIG_OUT_OF_RANGE),
        (lambda c: c["sampling"].__setitem__("sensor_ms", 999), CONFIG_OUT_OF_RANGE),
        (lambda c: c["sampling"].__setitem__("temp_ms", 1999), CONFIG_OUT_OF_RANGE),
        (lambda c: c["sampling"].__setitem__("state_publish_s", 1), CONFIG_OUT_OF_RANGE),
        (lambda c: c["sampling"].__setitem__("state_retain_s", 4), CONFIG_OUT_OF_RANGE),
        (lambda c: c["safety"].__setitem__("command_ttl_s", 31), CONFIG_OUT_OF_RANGE),
        (lambda c: c["safety"].__setitem__("float_debounce_ms", 2000), CONFIG_OUT_OF_RANGE),
        (lambda c: c["safety"].__setitem__("estop_debounce_ms", 100), CONFIG_OUT_OF_RANGE),
        (lambda c: c["driver"].__setitem__("active_high", "true"), CONFIG_INVALID),
    ],
)
def test_ut08_validate_config_bounds(mutator, expected):
    config = default_config()
    mutator(config)
    ok, reason = validate_config(config)
    assert ok is False
    assert reason == expected


def test_ut08_store_apply_happy_path_and_idempotent_same_hash():
    store = ConfigStore()
    assert store.version == 0
    assert store.hash == default_config()["config_hash"]
    calls = []
    payload = config_payload(version=1)
    ack = store.apply(
        payload, persist=lambda config, version, hash_value: calls.append(
            (config, version, hash_value)
        )
    )
    assert ack == {
        "attempted_version": 1,
        "status": "applied",
        "reason_code": None,
        "applied_version": 1,
        "applied_hash": payload["config_hash"],
    }
    assert calls and calls[0][1] == 1
    assert store.version == 1
    assert store.hash == payload["config_hash"]
    assert store.config["config_version"] == 1

    # Re-delivery of same version + same hash is idempotent.
    ack = store.apply(payload)
    assert ack["status"] == "applied"
    assert ack["reason_code"] is None
    assert store.version == 1


def test_ut08_store_rejects_wrong_hash_and_version_conflicts():
    store = ConfigStore()
    payload = config_payload(version=1)
    bad_hash = copy.deepcopy(payload)
    bad_hash["config_hash"] = "00000000"
    ack = store.apply(bad_hash)
    assert ack["status"] == "rejected"
    assert ack["reason_code"] == "CONFIG_INVALID"
    assert store.version == 0

    ack = store.apply(payload)
    assert ack["status"] == "applied"

    # Same version, different hash -> CONFIG_VERSION_CONFLICT.
    conflict = copy.deepcopy(payload)
    conflict["tank_temp"]["offset_c"] = 0.5
    conflict["config_hash"] = config_hash(conflict)
    ack = store.apply(conflict)
    assert ack["status"] == "rejected"
    assert ack["reason_code"] == CONFIG_VERSION_CONFLICT
    assert ack["applied_version"] == 1
    assert ack["applied_hash"] == payload["config_hash"]
    assert store.config["tank_temp"]["offset_c"] == 0.0

    # Apply version 2, then a valid version 1 is stale.
    v2 = copy.deepcopy(payload)
    v2["config_version"] = 2
    v2["config_hash"] = config_hash(v2)
    assert store.apply(v2)["status"] == "applied"
    stale = copy.deepcopy(payload)
    stale["config_version"] = 1
    stale["config_hash"] = config_hash(stale)
    ack = store.apply(stale)
    assert ack["status"] == "rejected"
    assert ack["reason_code"] == STALE_CONFIG
    assert ack["applied_version"] == 2
    assert store.version == 2
    assert store.config["config_version"] == 2


def test_ut08_store_out_of_range_and_storage_error_keep_previous_config():
    store = ConfigStore()
    original_config = copy.deepcopy(store.config)
    original_hash = store.hash

    out_of_range = config_payload(
        version=1, irrigation__zones=None
    ) if False else default_config()
    out_of_range = copy.deepcopy(default_config())
    out_of_range["config_version"] = 1
    out_of_range["tank_temp"]["max_c"] = 60
    out_of_range["config_hash"] = config_hash(out_of_range)
    ack = store.apply(out_of_range)
    assert ack["status"] == "rejected"
    assert ack["reason_code"] == CONFIG_OUT_OF_RANGE
    assert ack["applied_version"] == 0
    assert ack["applied_hash"] == original_hash
    assert store.config == original_config
    assert store.version == 0

    # Persistence failure must not swap in the new config.
    valid = config_payload(version=1)
    observable_version_during_persist = {}

    def failing_persist(config, version, hash_value):
        observable_version_during_persist["version"] = store.version
        observable_version_during_persist["hash"] = store.hash
        raise OSError("NVS full")

    ack = store.apply(valid, persist=failing_persist)
    assert ack["status"] == "rejected"
    assert ack["reason_code"] == STORAGE_ERROR
    assert ack["applied_version"] == 0
    assert ack["applied_hash"] == original_hash
    assert store.version == 0
    assert store.config == original_config
    # Persist is called before the in-memory swap.
    assert observable_version_during_persist == {
        "version": 0, "hash": original_hash,
    }


def test_ut08_engine_config_events_and_state_echo():
    engine = make_engine(mode="MANUAL")
    first = engine.snapshot(0)
    assert first["config_version"] == 0
    assert first["config_hash"] == default_config()["config_hash"]

    ok_payload = config_payload(
        version=1,
        site__livestock_mode="model",
    )
    ok_payload["tank_temp"]["offset_c"] = 0.5
    ok_payload["config_hash"] = config_hash(ok_payload)
    ack = engine.apply_config(ok_payload)
    assert ack["status"] == "applied"
    assert ack["reason_code"] is None
    assert ack["attempted_version"] == 1
    assert ack["applied_version"] == 1
    assert ack["applied_hash"] == ok_payload["config_hash"]
    assert ack["schema"] == 1
    assert ack["device_id"] == engine.device_id
    # Event config.applied uses contract fields.
    applied_events = [
        e for e in engine.event_queue if e["type"] == "config.applied"
    ]
    assert applied_events[-1]["data"] == {
        "config_version": 1, "config_hash": ok_payload["config_hash"],
    }
    snap = engine.snapshot(0)
    assert snap["config_version"] == 1
    assert snap["config_hash"] == ok_payload["config_hash"]

    bad = copy.deepcopy(ok_payload)
    bad["config_version"] = 2
    bad["mist"]["on_below_rh"] = 10
    bad["config_hash"] = config_hash(bad)
    ack = engine.apply_config(bad)
    assert ack["status"] == "rejected"
    assert ack["reason_code"] == CONFIG_OUT_OF_RANGE
    assert ack["applied_version"] == 1
    assert ack["applied_hash"] == ok_payload["config_hash"]
    snap = engine.snapshot(0)
    assert snap["config_version"] == 1
    rejected_events = [
        e for e in engine.event_queue if e["type"] == "config.rejected"
    ]
    assert rejected_events[-1]["reason_code"] == CONFIG_OUT_OF_RANGE
    assert rejected_events[-1]["data"] == {"attempted_version": 2}


def test_ut08_engine_config_malformed_json_payload():
    engine = make_engine(mode="MANUAL")
    ack = engine.apply_config(None)
    assert ack["status"] == "rejected"
    assert ack["reason_code"] == CONFIG_INVALID
    assert ack["attempted_version"] is None
    assert ack["applied_version"] == 0
