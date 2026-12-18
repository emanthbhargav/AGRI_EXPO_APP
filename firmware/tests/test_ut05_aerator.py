"""UT-05: aerator / return-pump pause boundaries and auto-resume."""

from farmloop.domain.config import default_config
from farmloop.domain.engine import FarmEngine
from farmloop.domain.safety import invariant_violations
from helpers import (
    BASE_EPOCH,
    config_payload,
    event_types,
    make_engine,
    make_sensors,
    send,
)


def _enter_maintenance(engine, now_ms=0, cmd_id="enter-maint"):
    acks = send(
        engine, "enter_maintenance", now_ms=now_ms, cmd_id=cmd_id,
        now_utc=BASE_EPOCH,
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    assert engine.mode == "MAINTENANCE"
    engine.drain_acks()


def test_ut05_pause_rejected_outside_maintenance():
    engine = make_engine(mode="AUTO")
    for cmd_type, target in (
        ("pause_aerator", "aerator"),
        ("pause_return_pump", "return_pump"),
    ):
        acks = send(
            engine, cmd_type, target=target,
            params={"duration_s": 60}, cmd_id="pause-" + cmd_type,
        )
        assert acks[0]["status"] == "rejected"
        assert acks[0]["reason_code"] == "MAINTENANCE_REQUIRED"


def test_ut05_pause_duration_boundaries_and_already_running():
    engine = make_engine(mode="MANUAL")
    _enter_maintenance(engine, now_ms=1000)

    cases = [
        (59, "INVALID_DURATION"),
        (601, "DURATION_EXCEEDS_LIMIT"),
        ("60", "INVALID_DURATION"),
        (True, "INVALID_DURATION"),
    ]
    for index, (duration, reason) in enumerate(cases):
        acks = send(
            engine,
            "pause_aerator",
            now_ms=1000,
            target="aerator",
            params={"duration_s": duration},
            cmd_id="pause-bad-%d" % index,
            now_utc=BASE_EPOCH,
        )
        assert acks[0]["status"] == "rejected"
        assert acks[0]["reason_code"] == reason

    acks = send(
        engine, "pause_aerator", now_ms=1000, target="aerator",
        params={"duration_s": 600}, cmd_id="pause-ok",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    snap = engine.tick(1000)
    assert snap["actuators"]["aerator"] == {
        "on": False, "paused": True, "remaining_s": 600,
    }
    assert invariant_violations(snap) == []

    acks = send(
        engine, "pause_aerator", now_ms=2000, target="aerator",
        params={"duration_s": 60}, cmd_id="pause-again",
    )
    assert acks[0]["status"] == "rejected"
    assert acks[0]["reason_code"] == "ALREADY_RUNNING"


def test_ut05_aerator_pause_auto_resumes_on_expiry():
    engine = make_engine(mode="MANUAL")
    _enter_maintenance(engine, now_ms=1000)
    send(
        engine, "pause_aerator", now_ms=1000, target="aerator",
        params={"duration_s": 60}, cmd_id="pause-expiry",
    )
    snap = engine.tick(1000)
    assert snap["actuators"]["aerator"]["on"] is False
    assert snap["actuators"]["aerator"]["remaining_s"] == 60
    engine.drain_events()

    snap = engine.tick(60999)
    assert snap["actuators"]["aerator"]["paused"] is True
    assert snap["actuators"]["aerator"]["remaining_s"] == 1

    snap = engine.tick(61000)
    assert snap["actuators"]["aerator"] == {
        "on": True, "paused": False, "remaining_s": 0,
    }
    events = [e for e in engine.event_queue if e["type"] == "actuator.started"]
    assert len(events) == 1
    assert events[0]["target"] == "aerator"
    assert events[0]["data"]["source"] == "maintenance"
    assert events[0]["data"]["reason"] == "PAUSE_EXPIRED"
    assert invariant_violations(snap) == []


def test_ut05_exit_maintenance_resumes_aerator_and_return_pump():
    engine = make_engine(mode="AUTO")
    _enter_maintenance(engine, now_ms=1000)
    send(
        engine, "pause_aerator", now_ms=1000, target="aerator",
        params={"duration_s": 300}, cmd_id="pause-exit-a",
    )
    send(
        engine, "pause_return_pump", now_ms=1000, target="return_pump",
        params={"duration_s": 300}, cmd_id="pause-exit-r",
    )
    snap = engine.tick(1000)
    assert snap["actuators"]["aerator"]["on"] is False
    assert snap["actuators"]["return_pump"] == {
        "on": False, "source": "maintenance", "remaining_s": 300,
        "blocked_by": None,
    }
    assert invariant_violations(snap) == []

    acks = send(
        engine, "exit_maintenance", now_ms=2000, cmd_id="exit-maint"
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    snap = engine.tick(2000)
    assert snap["mode"] == "AUTO"
    assert snap["actuators"]["aerator"]["on"] is True
    assert snap["actuators"]["aerator"]["paused"] is False
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["actuators"]["return_pump"]["source"] == "auto"
    reasons = [
        e["data"]["reason"] for e in engine.event_queue
        if e["type"] == "actuator.started"
        and e["target"] in ("aerator", "return_pump")
    ]
    assert "MAINTENANCE_EXIT" in reasons


def test_ut05_live_mode_rejects_pauses_and_clears_existing_pause():
    # Pause allowed in model, then config switches to live -> pause cancels.
    engine = make_engine(mode="MANUAL")
    _enter_maintenance(engine, now_ms=1000)
    send(
        engine, "pause_aerator", now_ms=1000, target="aerator",
        params={"duration_s": 100}, cmd_id="pause-model",
    )
    assert engine.tick(1000)["actuators"]["aerator"]["on"] is False
    live = config_payload(version=1, site__livestock_mode="live")
    ack = engine.apply_config(live)
    assert ack["status"] == "applied"
    snap = engine.tick(1100)
    assert snap["livestock_mode"] == "live"
    assert snap["actuators"]["aerator"]["on"] is True
    assert snap["actuators"]["aerator"]["paused"] is False

    for cmd_type, target in (
        ("pause_aerator", "aerator"),
        ("pause_return_pump", "return_pump"),
    ):
        acks = send(
            engine, cmd_type, now_ms=2000, target=target,
            params={"duration_s": 60}, cmd_id="live-" + cmd_type,
            now_utc=BASE_EPOCH + 1,
        )
        assert acks[0]["status"] == "rejected"
        assert acks[0]["reason_code"] == "LIVESTOCK_PROTECTED"


def test_ut05_safety_fault_cancels_pause_and_keeps_aerator_on():
    engine = make_engine(mode="MANUAL")
    _enter_maintenance(engine, now_ms=1000)
    send(
        engine, "pause_aerator", now_ms=1000, target="aerator",
        params={"duration_s": 60}, cmd_id="pause-fault",
    )
    engine.tick(1000)
    assert engine.aerator_pause.paused is True

    engine.update_fast_inputs(
        estop={"engaged": True, "valid": True}, now_ms=1100
    )
    snap = engine.tick(1100)
    assert snap["actuators"]["aerator"]["on"] is True
    assert snap["actuators"]["aerator"]["paused"] is False

    # Expander fault also cancels a pause if one were somehow active.
    engine.set_expander(False, 1200)
    snap = engine.tick(1200)
    assert snap["actuators"]["aerator"]["on"] is True


def test_ut05_return_pump_pause_and_resume_on_expiry():
    engine = make_engine(mode="MANUAL")
    _enter_maintenance(engine, now_ms=1000)
    assert engine.tick(1000)["actuators"]["return_pump"]["on"] is True
    acks = send(
        engine, "pause_return_pump", now_ms=1000, target="return_pump",
        params={"duration_s": 60}, cmd_id="pause-ret-ok",
    )
    assert [a["status"] for a in acks] == ["accepted", "completed"]
    snap = engine.tick(1000)
    assert snap["actuators"]["return_pump"]["on"] is False
    assert snap["actuators"]["return_pump"]["source"] == "maintenance"
    assert snap["actuators"]["return_pump"]["remaining_s"] == 60
    snap = engine.tick(61000)
    assert snap["actuators"]["return_pump"]["on"] is True
    assert snap["actuators"]["return_pump"]["source"] == "auto"
    assert snap["actuators"]["return_pump"]["remaining_s"] == 0


def test_ut05_reboot_during_maintenance_boots_manual_without_pause():
    engine = FarmEngine(stored_mode="MAINTENANCE", boot_id="boot0001")
    engine.set_clock(True, BASE_EPOCH)
    assert engine.mode == "MANUAL"
    engine.record_boot("WDT_RESET", "MAINTENANCE")
    events = engine.drain_events()
    types = [e["type"] for e in events]
    assert "boot" in types
    assert "maintenance.aborted_on_boot" in types
    mode_event = [e for e in events if e["type"] == "mode.changed"][0]
    assert mode_event["data"] == {
        "from": "MAINTENANCE", "to": "MANUAL", "source": "boot",
    }
    assert engine.aerator_pause.paused is False
    snap = engine.tick(0)
    assert snap["actuators"]["aerator"]["on"] is True
    assert snap["mode"] == "MANUAL"
