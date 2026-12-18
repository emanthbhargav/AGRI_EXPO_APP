"""Shared pytest helpers for the Farm Loop H0 simulator tests."""
from __future__ import annotations

import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

import pytest

SIM_DIR = Path(__file__).resolve().parents[1]
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from simcore import (  # noqa: E402
    DEFAULT_DEVICE_ID,
    DEFAULT_SITE_ID,
    SimulatorEngine,
    assert_state_invariants,
    iso_z,
)

FIXTURES_DIR = SIM_DIR / "fixtures"
T0 = datetime(2026, 12, 17, 8, 30, 12, tzinfo=timezone.utc)


class FakeClock:
    def __init__(self, start: datetime = T0) -> None:
        self.t = start

    def now(self) -> datetime:
        return self.t

    def advance(self, seconds: float) -> datetime:
        self.t = self.t + timedelta(seconds=seconds)
        return self.t

    def set(self, when: datetime) -> None:
        self.t = when


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(T0)


def deterministic_event_ids():
    counter = {"n": 0}

    def factory() -> str:
        idx = counter["n"]
        counter["n"] += 1
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"farmloop-test-event-{idx}"))

    return factory


@pytest.fixture
def engine(clock: FakeClock) -> SimulatorEngine:
    eng = SimulatorEngine(
        clock=clock.now,
        boot_id="a3f91c2e",
        event_id_factory=deterministic_event_ids(),
    )
    boot = eng.drain_outbox()
    assert [m["channel"] for m in boot] == ["events", "state"]
    return eng


def make_engine(
    clock: FakeClock,
    *,
    initial_mode: str = "MANUAL",
    clock_synced: bool = True,
    device_id: str = DEFAULT_DEVICE_ID,
    site_id: str = DEFAULT_SITE_ID,
) -> SimulatorEngine:
    eng = SimulatorEngine(
        device_id=device_id,
        site_id=site_id,
        clock=clock.now,
        initial_mode=initial_mode,
        clock_synced=clock_synced,
        boot_id="a3f91c2e",
        event_id_factory=deterministic_event_ids(),
    )
    eng.drain_outbox()
    return eng


def make_cmd(
    eng: SimulatorEngine,
    clock: FakeClock,
    ctype: str,
    target: str | None = None,
    params: dict[str, Any] | None = None,
    *,
    cmd_id: str | None = None,
    ttl: float = 30,
    issued_at: datetime | None = None,
    expires_at: datetime | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    issued = issued_at or clock.now()
    expires = expires_at or (issued + timedelta(seconds=ttl))
    payload: dict[str, Any] = {
        "schema": 1,
        "cmd_id": cmd_id or str(uuid.uuid4()),
        "site_id": eng.site_id,
        "device_id": eng.device_id,
        "type": ctype,
        "target": target,
        "params": {} if params is None else params,
        "issued_at": iso_z(issued),
        "expires_at": iso_z(expires),
        "actor_id": "5b1c7a0e-9e3b-4f3c-9a6e-2f4b8d7c1a22",
    }
    payload.update(overrides)
    return payload


def by_channel(messages: Iterable[dict[str, Any]], channel: str) -> list[dict[str, Any]]:
    return [m for m in messages if m.get("channel") == channel]


def payloads(messages: Iterable[dict[str, Any]], channel: str) -> list[dict[str, Any]]:
    return [m["payload"] for m in messages if m.get("channel") == channel]


def acks(messages: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return payloads(messages, "ack")


def events(messages: Iterable[dict[str, Any]], etype: str | None = None) -> list[dict[str, Any]]:
    out = payloads(messages, "events")
    if etype is not None:
        out = [e for e in out if e["type"] == etype]
    return out


def states(messages: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return payloads(messages, "state")


def tick_for(
    eng: SimulatorEngine,
    clock: FakeClock,
    seconds: float,
    *,
    step: float = 1.0,
) -> list[dict[str, Any]]:
    """Advance the fake clock in steps, calling on_tick and collecting messages."""
    out: list[dict[str, Any]] = []
    remaining = float(seconds)
    if remaining <= 0:
        return eng.on_tick()
    while remaining > 1e-9:
        dt = step if remaining >= step else remaining
        clock.advance(dt)
        out.extend(eng.on_tick())
        remaining -= dt
    return out


def assert_all_states_valid(messages: Iterable[dict[str, Any]]) -> None:
    for state in states(messages):
        assert_state_invariants(state)


def event_id_factory():
    return deterministic_event_ids()
