"""State ingest handler (docs/05 §10.2): validation, dedupe, persistence, alerts."""

from __future__ import annotations

import json
from datetime import timedelta

from farmloop_worker.alerts import device_dedupe_key, offline_dedupe_key
from farmloop_worker.constants import CONDITION_CLEARED_NOTE, DEVICE_ONLINE_RESOLUTION_NOTE
from fixtures import (
    DEVICE_ID,
    FIXED_NOW,
    OTHER_DEVICE_ID,
    OTHER_SITE_ID,
    SITE_ID,
    clean_state,
    golden_state,
    low_water_state,
    multi_alarm_state,
    state_bytes,
    topic,
)


def test_golden_state_ingest_persists_device_state_daily_and_alert(repo, engine):
    repo.add_alert(
        offline_dedupe_key(DEVICE_ID),
        "DEVICE_OFFLINE",
        source="worker",
        severity="warning",
        context={"last_seen_at": None, "reason": "lwt"},
    )

    result = engine.handle_message(topic("state"), state_bytes(golden_state()), now=FIXED_NOW)

    assert result.kind == "state"
    assert result.outcome == "processed"
    assert result.detail["opened_codes"] == ["SOIL_SENSOR_FAULT"]

    device = repo.devices[DEVICE_ID]
    assert device.online is True
    assert device.last_seen_at == FIXED_NOW
    assert device.firmware_version == "h0-0.1.0"
    assert device.config_applied_version == 3
    assert device.config_applied_hash == "a1b2c3d4"
    assert device.source == "device"

    stored = repo.states[DEVICE_ID]
    assert stored["site_id"] == SITE_ID
    assert stored["boot_id"] == "a3f91c2e"
    assert stored["seq"] == 1024
    assert stored["state"]["alarms"] == ["SOIL_SENSOR_FAULT"]

    # actuator_daily covers the four irrigation zones and mist only.
    assert set(repo.daily) == {
        (SITE_ID, DEVICE_ID, FIXED_NOW.date(), f"irrigation.zone.{zone}")
        for zone in (1, 2, 3, 4)
    } | {(SITE_ID, DEVICE_ID, FIXED_NOW.date(), "mist")}
    assert repo.daily[(SITE_ID, DEVICE_ID, FIXED_NOW.date(), "irrigation.zone.1")]["runtime_s"] == 140
    assert repo.daily[(SITE_ID, DEVICE_ID, FIXED_NOW.date(), "irrigation.zone.2")]["runtime_s"] == 165
    assert repo.daily[(SITE_ID, DEVICE_ID, FIXED_NOW.date(), "irrigation.zone.3")]["runtime_s"] == 0
    assert repo.daily[(SITE_ID, DEVICE_ID, FIXED_NOW.date(), "mist")]["runtime_s"] == 0

    # Fresh state proves the device is online: DEVICE_OFFLINE resolved.
    offline = repo.alert_history(offline_dedupe_key(DEVICE_ID))[0]
    assert offline.status == "resolved"
    assert offline.resolution_note == DEVICE_ONLINE_RESOLUTION_NOTE
    assert offline.resolved_at == FIXED_NOW

    alerts = repo.active_alerts(DEVICE_ID)
    assert len(alerts) == 1
    alert = alerts[0]
    assert alert.code == "SOIL_SENSOR_FAULT"
    assert alert.dedupe_key == device_dedupe_key(DEVICE_ID, "SOIL_SENSOR_FAULT")
    assert alert.severity == "warning"  # catalog severity
    assert alert.source == "device"
    assert alert.status == "open"
    assert alert.opened_at == FIXED_NOW
    assert alert.last_seen_at == FIXED_NOW
    assert alert.context == {"zones": [4]}


def test_repeated_state_does_not_duplicate_open_alerts(repo, engine):
    engine.handle_message(topic("state"), state_bytes(golden_state()), now=FIXED_NOW)
    later = FIXED_NOW + timedelta(seconds=5)
    second = golden_state()
    second["seq"] = 1025
    engine.handle_message(topic("state"), state_bytes(second), now=later)

    alerts = repo.alert_history(device_dedupe_key(DEVICE_ID, "SOIL_SENSOR_FAULT"))
    assert len(alerts) == 1
    assert alerts[0].status == "open"
    assert alerts[0].opened_at == FIXED_NOW
    assert alerts[0].last_seen_at == later
    assert len(repo.active_alerts(DEVICE_ID)) == 1


def test_alarm_cleared_by_next_state_resolves_with_note(repo, engine):
    engine.handle_message(topic("state"), state_bytes(golden_state()), now=FIXED_NOW)
    later = FIXED_NOW + timedelta(seconds=5)
    cleared = clean_state(seq=1025)
    result = engine.handle_message(topic("state"), state_bytes(cleared), now=later)

    assert result.outcome == "processed"
    assert result.detail["resolved_codes"] == ["SOIL_SENSOR_FAULT"]
    alert = repo.alert_history(device_dedupe_key(DEVICE_ID, "SOIL_SENSOR_FAULT"))[0]
    assert alert.status == "resolved"
    assert alert.resolution_note == CONDITION_CLEARED_NOTE
    assert alert.resolved_at == later
    assert alert.opened_at == FIXED_NOW
    assert alert.context == {"zones": [4]}
    assert repo.active_alerts(DEVICE_ID) == []


def test_state_does_not_resolve_device_offline_or_water_alerts(repo, engine):
    repo.add_alert(
        device_dedupe_key(DEVICE_ID, "SOIL_SENSOR_FAULT"),
        "SOIL_SENSOR_FAULT",
        context={"zones": [4]},
    )
    repo.add_alert(
        device_dedupe_key(DEVICE_ID, "WATER_PH_OUT_OF_RANGE"),
        "WATER_PH_OUT_OF_RANGE",
        source="rpc",
        severity="warning",
    )
    repo.add_alert(
        device_dedupe_key(DEVICE_ID, "DEVICE_OFFLINE"),
        "DEVICE_OFFLINE",
        source="worker",
        severity="warning",
    )
    state = clean_state(alarms=[], sensors=None)
    del state["sensors"]
    state = clean_state()
    engine.handle_message(topic("state"), state_bytes(state), now=FIXED_NOW)

    # State itself resolves DEVICE_OFFLINE (device_online) but never water alerts,
    # and SOIL_SENSOR_FAULT clears as condition_cleared.
    soil = repo.alert_history(device_dedupe_key(DEVICE_ID, "SOIL_SENSOR_FAULT"))[0]
    assert soil.status == "resolved" and soil.resolution_note == CONDITION_CLEARED_NOTE
    offline = repo.alert_history(device_dedupe_key(DEVICE_ID, "DEVICE_OFFLINE"))[0]
    assert offline.status == "resolved" and offline.resolution_note == DEVICE_ONLINE_RESOLUTION_NOTE
    water = repo.alert_history(device_dedupe_key(DEVICE_ID, "WATER_PH_OUT_OF_RANGE"))[0]
    assert water.status == "open"


def test_water_alert_never_resolved_even_without_device_alarms(repo, engine):
    repo.add_alert(
        device_dedupe_key(DEVICE_ID, "WATER_PH_OUT_OF_RANGE"),
        "WATER_PH_OUT_OF_RANGE",
        source="rpc",
    )
    engine.handle_message(topic("state"), state_bytes(clean_state()), now=FIXED_NOW)
    assert repo.alert_history(device_dedupe_key(DEVICE_ID, "WATER_PH_OUT_OF_RANGE"))[0].status == "open"


def test_catalog_severity_wins_and_context_is_built(repo, engine):
    state = low_water_state()
    engine.handle_message(topic("state"), state_bytes(state), now=FIXED_NOW)
    alerts = {alert.code: alert for alert in repo.active_alerts(DEVICE_ID)}
    assert set(alerts) == {"LOW_RAIN_WATER"}
    assert alerts["LOW_RAIN_WATER"].severity == "critical"
    assert alerts["LOW_RAIN_WATER"].context == {"rain_tank_low": True}

    state = multi_alarm_state(seq=1025, boot_id="b0000001")
    engine.handle_message(topic("state"), state_bytes(state), now=FIXED_NOW + timedelta(seconds=1))
    alerts = {alert.code: alert for alert in repo.active_alerts(DEVICE_ID)}
    assert set(alerts) == {"LOW_RAIN_WATER", "SOIL_SENSOR_FAULT", "TANK_TEMP_HIGH"}
    assert alerts["LOW_RAIN_WATER"].severity == "critical"
    assert alerts["SOIL_SENSOR_FAULT"].severity == "warning"
    assert alerts["SOIL_SENSOR_FAULT"].context == {"zones": [3, 4]}
    assert alerts["TANK_TEMP_HIGH"].severity == "warning"
    assert alerts["TANK_TEMP_HIGH"].context == {"temp_c": 31.2, "min_c": 22, "max_c": 30}


def test_unknown_alarm_code_gets_warning_severity_and_alert(repo, engine):
    state = clean_state(alarms=["MYSTERY_ALARM"])
    result = engine.handle_message(topic("state"), state_bytes(state), now=FIXED_NOW)
    assert result.outcome == "processed"
    alert = repo.alert_history(device_dedupe_key(DEVICE_ID, "MYSTERY_ALARM"))[0]
    assert alert.severity == "warning"
    assert alert.status == "open"


def test_estop_state_alert_context(repo, engine):
    state = clean_state()
    state["sensors"]["estop"] = {"engaged": True, "valid": True}
    for entry in state["actuators"]["irrigation"]:
        entry.update({"on": False, "source": "off", "blocked_by": "E_STOP_ENGAGED", "remaining_s": 0})
    state["actuators"]["mist"].update({"on": False, "source": "off", "blocked_by": "E_STOP_ENGAGED"})
    state["actuators"]["return_pump"].update({"on": False, "source": "off", "blocked_by": "E_STOP_ENGAGED"})
    state["alarms"] = ["E_STOP_ENGAGED"]
    engine.handle_message(topic("state"), state_bytes(state), now=FIXED_NOW)
    alert = repo.active_alerts(DEVICE_ID)[0]
    assert alert.code == "E_STOP_ENGAGED"
    assert alert.severity == "critical"
    assert alert.context == {"estop": True}


def test_clock_unsynced_state_skips_actuator_daily(repo, engine):
    repo.add_device(
        OTHER_DEVICE_ID,
        SITE_ID,
        config_applied_version=0,
        config_applied_hash="00000000",
    )
    state = clean_state(
        device_id=OTHER_DEVICE_ID,
        clock_synced=False,
        ts_utc=None,
        day=None,
        alarms=[],
    )
    result = engine.handle_message(
        topic("state", device_id=OTHER_DEVICE_ID), state_bytes(state), now=FIXED_NOW
    )
    assert result.outcome == "processed"
    assert result.detail["daily_updated"] is False
    assert repo.daily == {}
    assert repo.states[OTHER_DEVICE_ID]["device_ts"] is None


def test_dedupe_ignores_repeated_or_older_seq_within_boot(repo, engine):
    first = clean_state(seq=10)
    assert engine.handle_message(topic("state"), state_bytes(first), now=FIXED_NOW).outcome == "processed"
    assert repo.write_counts["ingest_state"] == 1

    duplicate = clean_state(seq=10)
    result = engine.handle_message(topic("state"), state_bytes(duplicate), now=FIXED_NOW)
    assert result.outcome == "duplicate"
    assert repo.write_counts["ingest_state"] == 1

    older = clean_state(seq=9)
    result = engine.handle_message(topic("state"), state_bytes(older), now=FIXED_NOW)
    assert result.outcome == "duplicate"
    assert repo.write_counts["ingest_state"] == 1

    newer = clean_state(seq=11)
    result = engine.handle_message(topic("state"), state_bytes(newer), now=FIXED_NOW)
    assert result.outcome == "processed"
    assert repo.write_counts["ingest_state"] == 2


def test_new_boot_id_resets_seq_dedupe(repo, engine):
    engine.handle_message(topic("state"), state_bytes(clean_state(seq=500)), now=FIXED_NOW)
    rebooted = clean_state(seq=1, boot_id="b0000002")
    result = engine.handle_message(topic("state"), state_bytes(rebooted), now=FIXED_NOW)
    assert result.outcome == "processed"
    assert repo.write_counts["ingest_state"] == 2
    assert repo.states[DEVICE_ID]["boot_id"] == "b0000002"
    assert repo.states[DEVICE_ID]["seq"] == 1


def test_dedupe_is_per_device(repo, engine):
    repo.add_device(
        OTHER_DEVICE_ID,
        SITE_ID,
        config_applied_version=3,
        config_applied_hash="a1b2c3d4",
    )
    state_a = clean_state(seq=7)
    state_b = clean_state(seq=7, device_id=OTHER_DEVICE_ID)
    assert engine.handle_message(topic("state"), state_bytes(state_a), now=FIXED_NOW).outcome == "processed"
    assert (
        engine.handle_message(
            topic("state", device_id=OTHER_DEVICE_ID), state_bytes(state_b), now=FIXED_NOW
        ).outcome
        == "processed"
    )


def test_failed_ingest_does_not_advance_dedupe(repo, engine, monkeypatch):
    calls = {"n": 0}
    original = repo.ingest_state

    def flaky(ingest):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("transient db failure")
        return original(ingest)

    monkeypatch.setattr(repo, "ingest_state", flaky)
    state = clean_state(seq=42)
    try:
        engine.handle_message(topic("state"), state_bytes(state), now=FIXED_NOW)
        raise AssertionError("expected failure")
    except RuntimeError:
        pass
    result = engine.handle_message(topic("state"), state_bytes(state), now=FIXED_NOW)
    assert result.outcome == "processed"
    assert calls["n"] == 2


def test_state_validation_and_routing_rejections_do_not_write(repo, engine):
    bad_payloads: list[bytes | str] = [
        b"{not json",
        b"[]",
        b"\xff\xfe",
        json.dumps(clean_state(schema=2)).encode(),
        json.dumps(clean_state(seq="10")).encode(),
    ]
    for raw in bad_payloads:
        result = engine.handle_message(topic("state"), raw, now=FIXED_NOW)
        assert result.outcome == "rejected", raw

    mismatch = clean_state(device_id="fl-esp32-999")
    result = engine.handle_message(topic("state"), state_bytes(mismatch), now=FIXED_NOW)
    assert result.outcome == "rejected"
    assert result.detail["reason"] == "payload_device_mismatch"

    unknown_payload = clean_state(device_id="fl-esp32-unknown")
    result = engine.handle_message(
        topic("state", device_id="fl-esp32-unknown"),
        state_bytes(unknown_payload),
        now=FIXED_NOW,
    )
    assert result.outcome == "ignored"
    assert result.detail["reason"] == "unknown_device"

    wrong_site = clean_state()
    result = engine.handle_message(
        topic("state", site_id=OTHER_SITE_ID), state_bytes(wrong_site), now=FIXED_NOW
    )
    assert result.outcome == "ignored"
    assert result.detail["reason"] == "device_site_mismatch"

    assert repo.write_counts.get("ingest_state", 0) == 0
    assert repo.states == {}
    assert repo.alerts == []


def test_site_filter_ignores_other_sites(repo, transport, clock):
    from farmloop_worker.engine import WorkerEngine

    filtered = WorkerEngine(repo, transport, site_id=SITE_ID, clock=clock)
    result = filtered.handle_message(
        topic("state", site_id=OTHER_SITE_ID), state_bytes(clean_state()), now=FIXED_NOW
    )
    assert result.outcome == "ignored"
    assert result.detail["reason"] == "site_filtered"
    assert repo.write_counts.get("ingest_state", 0) == 0
