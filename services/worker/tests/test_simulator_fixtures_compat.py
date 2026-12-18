"""Read-only compatibility checks against golden fixtures published by the simulator.

If ``tools/simulator/fixtures`` is absent (e.g. running the worker package in
isolation) the tests skip cleanly. These fixtures are owned by A3; the worker
only consumes them as contract examples.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from farmloop_worker.alerts import default_alarm_context
from farmloop_worker.commands import build_command_payload
from farmloop_worker.config_sync import build_config_payload
from farmloop_worker.models import (
    AckMessage,
    ConfigAckMessage,
    EventMessage,
    StateMessage,
    StatusMessage,
)
from farmloop_worker.repository import CommandRow

FIXTURE_DIR = Path(__file__).resolve().parents[3] / "tools" / "simulator" / "fixtures"

pytestmark = pytest.mark.skipif(
    not FIXTURE_DIR.is_dir(),
    reason="tools/simulator/fixtures not present",
)


def _load(name: str):
    import json

    path = FIXTURE_DIR / name
    if not path.is_file():
        pytest.skip(f"fixture {name} not present")
    return json.loads(path.read_text(encoding="utf-8"))


def test_state_fixture_validates_against_state_model():
    payload = _load("state.json")
    model = StateMessage.model_validate(payload)
    assert model.device_id == "fl-esp32-001"
    assert model.mode == "MANUAL"
    assert model.alarms == []
    assert model.clock_synced is True


def test_status_and_event_ack_fixtures_validate():
    assert StatusMessage.model_validate(_load("status_online.json")).online is True
    lwt = StatusMessage.model_validate(_load("status_lwt.json"))
    assert lwt.online is False and lwt.reason == "lwt"
    raised = EventMessage.model_validate(_load("event_alarm_raised.json"))
    assert raised.type == "alarm.raised"
    assert raised.code == "LOW_RAIN_WATER"
    assert raised.data == {"rain_tank_low": True}
    ack = AckMessage.model_validate(_load("ack_accepted.json"))
    assert ack.status == "accepted"
    config_ack = ConfigAckMessage.model_validate(_load("config_ack_applied.json"))
    assert config_ack.status == "applied"


def test_command_fixture_matches_dispatcher_payload_shape():
    fixture = _load("command_run.json")
    row = CommandRow(
        id=fixture["cmd_id"],
        site_id=fixture["site_id"],
        device_id=fixture["device_id"],
        type=fixture["type"],
        target=fixture["target"],
        params=fixture["params"],
        status="pending",
        reason_code=None,
        issued_by=fixture["actor_id"],
        issued_at=datetime.fromisoformat(fixture["issued_at"].replace("Z", "+00:00")),
        expires_at=datetime.fromisoformat(fixture["expires_at"].replace("Z", "+00:00")),
    )
    assert build_command_payload(row) == fixture


def test_config_fixture_payload_builder_overrides_embedded_metadata():
    fixture = _load("config.json")
    payload = build_config_payload(7, "0123abcd", fixture)
    assert payload["schema"] == 1
    assert payload["config_version"] == 7
    assert payload["config_hash"] == "0123abcd"
    for key, value in fixture.items():
        if key in ("schema", "config_version", "config_hash"):
            continue
        assert payload[key] == value


def test_alarm_raised_fixture_context_shape_is_preserved():
    raised = EventMessage.model_validate(_load("event_alarm_raised.json"))
    assert raised.data == {"rain_tank_low": True}
    assert default_alarm_context("LOW_RAIN_WATER") == {"rain_tank_low": True}
