"""Pydantic validation of schema-1 payloads: structure, enums, types and invariants."""

from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError

from farmloop_worker.models import (
    AckMessage,
    ConfigAckMessage,
    EventMessage,
    StateMessage,
    StatusMessage,
    summarize_validation_error,
)
from fixtures import (
    DEVICE_ID,
    ack,
    clean_state,
    config_ack,
    event,
    golden_state,
    low_water_state,
    make_uuid,
    status_offline,
    status_online,
)


def test_golden_state_parses_and_serializes():
    payload = golden_state()
    payload["future_optional_field"] = {"ignored": True}
    model = StateMessage.model_validate(payload)
    dumped = model.model_dump(mode="json")
    assert dumped["schema"] == 1
    assert dumped["device_id"] == DEVICE_ID
    assert dumped["day"] == "2026-12-17"
    assert dumped["ts_utc"] == "2026-12-17T08:30:12Z"
    assert dumped["alarms"] == ["SOIL_SENSOR_FAULT"]
    assert "future_optional_field" not in dumped
    assert len(dumped["sensors"]["soil"]) == 4
    assert len(dumped["actuators"]["irrigation"]) == 4


def test_alarm_codes_are_deduplicated_preserving_order():
    state = clean_state(alarms=["LOW_RAIN_WATER", "SOIL_SENSOR_FAULT", "LOW_RAIN_WATER"])
    model = StateMessage.model_validate(state)
    assert model.alarms == ["LOW_RAIN_WATER", "SOIL_SENSOR_FAULT"]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda s: s.pop("mode"),
        lambda s: s.pop("sensors"),
        lambda s: s["sensors"].pop("rain_tank"),
        lambda s: s["actuators"]["mist"].pop("today_runtime_s"),
        lambda s: s.pop("boot_id"),
        lambda s: s.pop("alarms"),
    ],
)
def test_state_missing_required_field_rejected(mutate):
    state = golden_state()
    mutate(state)
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema", 2),
        ("schema", "1"),
        ("source", "cloud"),
        ("mode", "OFF"),
        ("livestock_mode", "fish"),
        ("config_hash", "ABCDEF12"),
        ("config_hash", "short"),
        ("seq", -1),
        ("seq", "1024"),
        ("seq", True),
        ("uptime_ms", -5),
        ("config_version", -1),
        ("device_id", "FL-ESP32-001"),
    ],
)
def test_state_invalid_scalar_values_rejected(field, value):
    state = clean_state()
    state[field] = value
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)


def test_state_rejects_numeric_strings_and_non_finite_numbers():
    state = clean_state()
    state["sensors"]["soil"][0]["pct"] = "42.5"
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = clean_state()
    state["sensors"]["air"]["temp_c"] = True
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)


def test_state_timestamps_must_be_aware():
    state = clean_state(ts_utc="2026-12-17T08:30:12")
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)


def test_clock_synced_requires_ts_and_day():
    state = clean_state(ts_utc=None)
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = clean_state(day=None)
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    unsynced = clean_state(clock_synced=False, ts_utc=None, day=None)
    model = StateMessage.model_validate(unsynced)
    assert model.clock_synced is False
    assert model.ts_utc is None
    assert model.day is None


def test_state_requires_ordered_zones():
    state = clean_state()
    state["sensors"]["soil"] = list(reversed(state["sensors"]["soil"]))
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = clean_state()
    state["actuators"]["irrigation"] = state["actuators"]["irrigation"][:3]
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = clean_state()
    state["sensors"]["ir"] = state["sensors"]["ir"][:3]
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)


def test_on_true_with_block_or_off_source_rejected():
    state = clean_state()
    state["actuators"]["irrigation"][0].update(
        {"on": True, "source": "manual", "blocked_by": "LOW_RAIN_WATER"}
    )
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = clean_state()
    state["actuators"]["irrigation"][0].update({"on": True, "source": "off"})
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = clean_state()
    state["actuators"]["mist"].update(
        {"on": True, "source": "auto", "blocked_by": "DHT_INVALID"}
    )
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = clean_state()
    state["actuators"]["return_pump"].update({"on": True, "blocked_by": "SUMP_LOW"})
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    valid = clean_state()
    valid["actuators"]["irrigation"][2].update(
        {"on": True, "source": "manual", "blocked_by": None, "remaining_s": 10}
    )
    StateMessage.model_validate(valid)


def test_low_water_invariant_rejects_running_or_unblocked_irrigation():
    state = low_water_state()
    state["actuators"]["irrigation"][0].update(
        {"on": True, "source": "manual", "blocked_by": None}
    )
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = low_water_state()
    state["actuators"]["irrigation"][1]["blocked_by"] = "SENSOR_INVALID"
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = low_water_state()
    state["actuators"]["irrigation"][1]["blocked_by"] = "E_STOP_ENGAGED"
    # higher-priority block wins; still consistent with low water
    StateMessage.model_validate(state)


def test_estop_invariant_requires_actuation_off_and_blocked():
    state = clean_state()
    state["sensors"]["estop"] = {"engaged": True, "valid": True}
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = clean_state()
    state["sensors"]["estop"] = {"engaged": True, "valid": True}
    for entry in state["actuators"]["irrigation"]:
        entry.update({"on": False, "source": "off", "blocked_by": "E_STOP_ENGAGED"})
    state["actuators"]["mist"].update(
        {"on": False, "source": "off", "blocked_by": "E_STOP_ENGAGED"}
    )
    state["actuators"]["return_pump"].update({"on": False, "blocked_by": "E_STOP_ENGAGED"})
    model = StateMessage.model_validate(state)
    assert model.sensors.estop.engaged is True


def test_estop_invalid_flag_also_requires_blocks():
    state = clean_state()
    state["sensors"]["estop"] = {"engaged": False, "valid": False}
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)


def test_sump_low_requires_return_pump_off_and_blocked():
    state = clean_state()
    state["sensors"]["sump"] = {"low": True, "valid": True}
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state["actuators"]["return_pump"].update(
        {"on": False, "source": "off", "blocked_by": "SUMP_LOW"}
    )
    model = StateMessage.model_validate(state)
    assert model.sensors.sump.low is True


def test_aerator_off_only_during_maintenance_pause_on_model_site():
    state = clean_state(mode="AUTO")
    state["actuators"]["aerator"] = {"on": False, "paused": True, "remaining_s": 60}
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = clean_state(mode="MAINTENANCE")
    state["actuators"]["aerator"] = {"on": False, "paused": True, "remaining_s": 60}
    StateMessage.model_validate(state)

    state = clean_state(mode="MAINTENANCE", livestock_mode="live")
    state["actuators"]["aerator"] = {"on": False, "paused": True, "remaining_s": 60}
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = clean_state(mode="MAINTENANCE")
    state["actuators"]["aerator"] = {"on": False, "paused": True, "remaining_s": 0}
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)

    state = clean_state(mode="MAINTENANCE")
    state["actuators"]["aerator"] = {"on": False, "paused": False, "remaining_s": 60}
    with pytest.raises(ValidationError):
        StateMessage.model_validate(state)


def test_validation_summary_does_not_leak_payload_values():
    state = clean_state(mode="SECRET_VALUE_SHOULD_NOT_LEAK")
    with pytest.raises(ValidationError) as excinfo:
        StateMessage.model_validate(state)
    summary = " ".join(summarize_validation_error(excinfo.value))
    assert "SECRET_VALUE_SHOULD_NOT_LEAK" not in summary
    assert "mode" in summary


def test_status_model_valid_and_invalid():
    assert StatusMessage.model_validate(status_online()).online is True
    lwt = StatusMessage.model_validate(status_offline("lwt"))
    assert lwt.online is False and lwt.reason == "lwt"
    minimal_online = StatusMessage.model_validate(
        {"schema": 1, "device_id": DEVICE_ID, "online": True}
    )
    assert minimal_online.source is None and minimal_online.fw is None

    for bad in [
        {"schema": 2, "device_id": DEVICE_ID, "online": True},
        {"schema": 1, "device_id": DEVICE_ID, "online": "yes"},
        {"schema": 1, "device_id": DEVICE_ID, "online": True, "source": "cloud"},
        {"schema": 1, "device_id": "BAD", "online": True},
        {"schema": 1, "online": True},
    ]:
        with pytest.raises(ValidationError):
            StatusMessage.model_validate(bad)


def test_event_model_validation():
    base = event("alarm.raised", code="LOW_RAIN_WATER", severity="critical", data={"rain_tank_low": True})
    assert EventMessage.model_validate(base).code == "LOW_RAIN_WATER"

    unknown = event("future.event.type", data={"anything": 1})
    assert EventMessage.model_validate(unknown).type == "future.event.type"

    invalid_payloads = [
        event("alarm.raised"),  # missing code
        event("alarm.cleared"),  # missing code
        event("actuator.started", target="irrigation.zone.9"),
        event("actuator.started", target=None),
        event("actuator.stopped", target="mist", data={"runtime_s": -1}),
        event("actuator.stopped", target="mist", data={"runtime_s": "12"}),
        event("actuator.stopped", target="mist", data={"runtime_s": True}),
        event("actuator.started", target="mist", data={"source": 5}),
        event("command.rejected", reason_code="LOW_RAIN_WATER"),  # missing cmd_id
        event("command.rejected", cmd_id=make_uuid(5)),  # missing reason_code
        event("alarm.raised", code="X", schema=2),
        event("alarm.raised", code="X", data=["not", "dict"]),
        event("alarm.raised", code="X", cmd_id="not-a-uuid"),
    ]
    for payload in invalid_payloads:
        with pytest.raises(ValidationError):
            EventMessage.model_validate(payload)

    completed = event(
        "actuator.completed",
        target="irrigation.zone.2",
        cmd_id=make_uuid(9),
        data={"runtime_s": 30, "source": "manual"},
    )
    model = EventMessage.model_validate(completed)
    assert str(model.cmd_id) == make_uuid(9)


def test_ack_model_validation():
    valid = AckMessage.model_validate(ack(make_uuid(1), "accepted"))
    assert valid.status == "accepted"
    assert str(valid.cmd_id) == make_uuid(1)

    AckMessage.model_validate(ack(make_uuid(1), "rejected", reason_code="LOW_RAIN_WATER"))
    for payload in [
        ack(make_uuid(1), "done"),
        ack(make_uuid(1), "rejected"),
        ack(make_uuid(1), "failed"),
        {**ack(make_uuid(1), "accepted"), "cmd_id": "not-a-uuid"},
        ack(make_uuid(1), "accepted", schema=2),
        ack(make_uuid(1), "accepted", device_id="BAD"),
    ]:
        with pytest.raises(ValidationError):
            AckMessage.model_validate(payload)


def test_config_ack_model_validation():
    model = ConfigAckMessage.model_validate(config_ack("applied"))
    assert model.status == "applied"
    ConfigAckMessage.model_validate(
        config_ack("rejected", reason_code="CONFIG_OUT_OF_RANGE", applied_version=1, applied_hash="a1b2c3d4")
    )
    for payload in [
        config_ack("rejected"),  # missing reason_code
        config_ack("rejected", reason_code="NOT_A_CODE"),
        config_ack("applied", applied_hash="ABCDEF12"),
        config_ack("applied", applied_version=-1),
        config_ack("applied", attempted_version=0),
        config_ack("applied", schema=2),
        config_ack("maybe"),
    ]:
        with pytest.raises(ValidationError):
            ConfigAckMessage.model_validate(payload)
    with pytest.raises(ValidationError):
        ConfigAckMessage.model_validate(
            {k: v for k, v in config_ack("applied").items() if k != "applied_hash"}
        )
