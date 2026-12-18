#!/usr/bin/env python3
"""Regenerate the golden fixtures in tools/simulator/fixtures/.

Run from repo root:
    python tools/simulator/scripts/make_fixtures.py

Everything is produced by the real engine/adapter with a fixed clock and fixed
ids so fixtures stay byte-for-byte deterministic.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIM_DIR = HERE.parent
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from simcore import (  # noqa: E402
    DEFAULT_DEVICE_ID,
    DEFAULT_SITE_ID,
    SimulatorEngine,
    assert_state_invariants,
    default_config,
)
from simcore.mqtt_adapter import MqttSettings, SimMqttAdapter  # noqa: E402

FIXTURES = SIM_DIR / "fixtures"

# Fixed battery of timestamps / ids so regenerated fixtures are stable.
START = datetime(2026, 12, 17, 8, 30, 12, tzinfo=timezone.utc)
BOOT_ID = "a3f91c2e"
EVENT_IDS = [
    "8b1f0e8e-3a5e-4e43-9f2e-7a1e6f2c1b10",
    "2c6a9d43-6f14-4c2a-9c7b-5d1f3e9a8b02",
    "4f0d7e21-9a3b-4d6c-8e5f-1a2b3c4d5e6f",
    "6a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d",
]
COMMAND = {
    "schema": 1,
    "cmd_id": "c7d5b0d0-5e3f-4a64-9a4e-2f6d6f1e9a11",
    "site_id": DEFAULT_SITE_ID,
    "device_id": DEFAULT_DEVICE_ID,
    "type": "run_actuator",
    "target": "irrigation.zone.1",
    "params": {"duration_s": 30},
    "issued_at": "2026-12-17T08:31:00Z",
    "expires_at": "2026-12-17T08:31:30Z",
    "actor_id": "5b1c7a0e-9e3b-4f3c-9a6e-2f4b8d7c1a22",
}


class Clock:
    def __init__(self, start: datetime) -> None:
        self.t = start

    def now(self) -> datetime:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t = self.t + timedelta(seconds=seconds)


def _event_ids():
    counter = {"n": 0}

    def factory() -> str:
        idx = counter["n"]
        counter["n"] += 1
        if idx < len(EVENT_IDS):
            return EVENT_IDS[idx]
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"farmloop-sim-fixture-{idx}"))

    return factory


def _engine(clock: Clock, **kwargs) -> SimulatorEngine:
    kwargs.setdefault("boot_id", BOOT_ID)
    kwargs.setdefault("event_id_factory", _event_ids())
    return SimulatorEngine(clock=clock.now, **kwargs)


def _write(name: str, payload: dict) -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    path = FIXTURES / name
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"wrote {path.relative_to(SIM_DIR.parent.parent)}")


def main() -> int:
    # 1. state.json: retained snapshot emitted at boot.
    clock = Clock(START)
    engine = _engine(clock)
    boot_msgs = engine.drain_outbox()
    state = [m for m in boot_msgs if m["channel"] == "state"][0]["payload"]
    assert_state_invariants(state)
    _write("state.json", state)

    # 2/3. status_online.json + status_lwt.json via the adapter's own payload builders.
    settings = MqttSettings(
        host="127.0.0.1",
        port=8883,
        site_id=DEFAULT_SITE_ID,
        device_id=DEFAULT_DEVICE_ID,
        use_tls=True,
    )
    adapter = SimMqttAdapter(engine, settings)
    _write("status_online.json", adapter.online_status_payload())
    _write("status_lwt.json", adapter.lwt_payload())

    # 4. event_alarm_raised.json: LOW_RAIN_WATER raised after 3 s debounce.
    clock = Clock(START)
    engine = _engine(clock)
    engine.drain_outbox()
    engine.toggle_rain_low()  # raw only; applied after 3 s
    clock.advance(3.0)
    alarm_msgs = engine.on_tick()
    raised = [
        m["payload"]
        for m in alarm_msgs
        if m["channel"] == "events"
        and m["payload"].get("type") == "alarm.raised"
        and m["payload"].get("code") == "LOW_RAIN_WATER"
    ]
    assert raised, "expected LOW_RAIN_WATER alarm.raised"
    _write("event_alarm_raised.json", raised[0])

    # 5/6. command_run.json + ack_accepted.json from a real run_actuator command.
    clock = Clock(START + timedelta(minutes=1, seconds=-7))  # 08:30:05Z
    engine = _engine(clock)
    engine.drain_outbox()
    clock.t = datetime(2026, 12, 17, 8, 31, 5, tzinfo=timezone.utc)
    run_msgs = engine.handle_command(COMMAND)
    accepted = [
        m["payload"]
        for m in run_msgs
        if m["channel"] == "ack" and m["payload"].get("status") == "accepted"
    ]
    assert accepted, "expected accepted ack"
    _write("command_run.json", COMMAND)
    _write("ack_accepted.json", accepted[0])

    # 7. config.json: default H0 config (with real canonical hash).
    config = default_config()
    _write("config.json", config)

    # 8. config_ack_applied.json: idempotent v1 config apply ack on a fresh device.
    clock = Clock(START)
    engine = _engine(clock)
    engine.drain_outbox()
    cfg_msgs = engine.handle_config(config)
    acks = [m["payload"] for m in cfg_msgs if m["channel"] == "config_ack"]
    assert len(acks) == 1 and acks[0]["status"] == "applied", cfg_msgs
    _write("config_ack_applied.json", acks[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
