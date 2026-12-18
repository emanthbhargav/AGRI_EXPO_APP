"""Engine message routing, tick composition, runtime lifecycle and CLI."""

from __future__ import annotations

import json
import threading
import time
from dataclasses import replace
from datetime import timedelta

from farmloop_worker.app import WorkerRuntime
from farmloop_worker.config import WorkerConfig
from farmloop_worker.engine import WorkerEngine
from farmloop_worker.__main__ import main
from fixtures import (
    CONFIG_HASH,
    DEVICE_ID,
    FIXED_NOW,
    OTHER_SITE_ID,
    SITE_ID,
    ack,
    clean_state,
    config_ack,
    event,
    make_uuid,
    state_bytes,
    status_online,
    topic,
)


def test_engine_routes_all_five_ingest_channels(repo, engine):
    cmd = repo.add_command(status="sent")
    repo.set_desired(DEVICE_ID, SITE_ID, config_version=1, config_hash=CONFIG_HASH)
    repo.devices[DEVICE_ID] = replace(
        repo.devices[DEVICE_ID], config_applied_version=1, config_applied_hash=CONFIG_HASH
    )

    r_state = engine.handle_message(topic("state"), state_bytes(clean_state()), now=FIXED_NOW)
    r_status = engine.handle_message(
        topic("status"), json.dumps(status_online()), now=FIXED_NOW + timedelta(seconds=1)
    )
    r_events = engine.handle_message(
        topic("events"),
        json.dumps(event("alarm.raised", code="LOW_RAIN_WATER", data={"rain_tank_low": True})),
        now=FIXED_NOW + timedelta(seconds=2),
    )
    r_ack = engine.handle_message(
        topic("ack"), json.dumps(ack(cmd.id, "accepted")), now=FIXED_NOW + timedelta(seconds=3)
    )
    r_cfg = engine.handle_message(
        topic("config_ack"),
        json.dumps(config_ack("applied", attempted_version=1, applied_version=1, applied_hash=CONFIG_HASH)),
        now=FIXED_NOW + timedelta(seconds=4),
    )

    assert r_state.kind == "state" and r_state.outcome == "processed"
    assert r_status.kind == "status" and r_status.outcome == "processed"
    assert r_events.kind == "events" and r_events.outcome == "processed"
    assert r_ack.kind == "ack" and r_ack.outcome == "processed"
    assert r_cfg.kind == "config_ack" and r_cfg.outcome == "processed"
    assert repo.commands[cmd.id].status == "accepted"


def test_engine_ignores_invalid_and_publish_only_topics(repo, engine):
    r = engine.handle_message("not/a/valid/topic", b"{}", now=FIXED_NOW)
    assert r.outcome == "ignored" and r.detail["reason"] == "invalid_topic"

    r = engine.handle_message(topic("cmd"), b"{}", now=FIXED_NOW)
    assert r.outcome == "ignored" and r.detail["reason"] == "not_an_ingest_channel"

    r = engine.handle_message(topic("config"), b"{}", now=FIXED_NOW)
    assert r.outcome == "ignored" and r.detail["reason"] == "not_an_ingest_channel"

    # Passed but malformed payload still fails validation per handler.
    r = engine.handle_message(topic("state"), b"{}", now=FIXED_NOW)
    assert r.outcome == "rejected"


def test_engine_site_filter_applies_to_all_channels(repo, transport, clock):
    scoped = WorkerEngine(repo, transport, site_id=SITE_ID, clock=clock)
    for channel, payload in [
        ("state", state_bytes(clean_state())),
        ("status", json.dumps(status_online())),
        ("events", json.dumps(event("boot"))),
        ("ack", json.dumps(ack(make_uuid(1), "accepted"))),
        ("config_ack", json.dumps(config_ack("applied"))),
    ]:
        result = scoped.handle_message(
            topic(channel, site_id=OTHER_SITE_ID), payload, now=FIXED_NOW
        )
        assert result.outcome == "ignored", channel
        assert result.detail["reason"] == "site_filtered", channel
    assert repo.write_counts == {}


def test_engine_tick_composes_expiry_dispatch_and_offline(repo, engine):
    repo.devices[DEVICE_ID] = replace(
        repo.devices[DEVICE_ID], online=True, last_seen_at=FIXED_NOW - timedelta(seconds=100)
    )
    repo.set_desired(DEVICE_ID, SITE_ID, config_version=2, config_hash="5f2c9a01")
    cmd = repo.add_command(cmd_id=make_uuid(1), expires_at=FIXED_NOW + timedelta(seconds=30))

    report = engine.tick(now=FIXED_NOW)

    assert report.expiry.expired == []
    assert report.dispatch.dispatched == [cmd.id]
    assert [item.device_id for item in report.offline.offline] == [DEVICE_ID]
    # Device went offline in this tick, so its out-of-sync config is not published.
    assert report.offline.config_published == []


class TestRuntime:
    def _config(self):
        return WorkerConfig(
            mqtt_host="127.0.0.1",
            mqtt_port=1883,
            mqtt_username="bridge-h0",
            mqtt_password="pw",
            database_url="postgresql://postgres@127.0.0.1:55432/postgres",
            mqtt_allow_plaintext=True,
            site_id=SITE_ID,
            log_level="CRITICAL",
            config_republish_delay_s=2.0,
        )

    def test_runtime_wires_transport_to_engine_and_runs_until_stop(self, repo, transport, clock):
        engine = WorkerEngine(repo, transport, site_id=SITE_ID, clock=clock)
        runtime = WorkerRuntime(self._config(), repo=repo, transport=transport, engine=engine, clock=clock)
        stop = threading.Event()
        thread = threading.Thread(target=runtime.run, args=(stop,), daemon=True)
        thread.start()
        deadline = time.monotonic() + 3.0
        while not transport.started and time.monotonic() < deadline:
            time.sleep(0.01)
        assert transport.started is True

        transport.deliver(topic("state"), clean_state())
        stop.set()
        thread.join(timeout=3.0)
        assert not thread.is_alive()
        assert transport.stopped is True
        assert repo.closed is True
        assert repo.devices[DEVICE_ID].online is True

    def test_runtime_run_once_ticks_and_cleans_up(self, repo, transport, clock):
        repo.devices[DEVICE_ID] = replace(
            repo.devices[DEVICE_ID], online=True, last_seen_at=FIXED_NOW - timedelta(seconds=100)
        )
        cmd = repo.add_command(cmd_id=make_uuid(1), expires_at=FIXED_NOW + timedelta(seconds=30))
        engine = WorkerEngine(repo, transport, site_id=SITE_ID, clock=clock)
        runtime = WorkerRuntime(self._config(), repo=repo, transport=transport, engine=engine, clock=clock)

        report = runtime.run_once(now=FIXED_NOW, connect_timeout_s=0.2)

        assert report.dispatch.dispatched == [cmd.id]
        assert [item.device_id for item in report.offline.offline] == [DEVICE_ID]
        assert transport.started is True
        assert transport.stopped is True
        assert repo.closed is True

    def test_runtime_guards_handler_and_scheduler_exceptions(self, repo, transport, clock, monkeypatch):
        engine = WorkerEngine(repo, transport, site_id=SITE_ID, clock=clock)
        runtime = WorkerRuntime(self._config(), repo=repo, transport=transport, engine=engine, clock=clock)

        def boom(*args, **kwargs):
            raise RuntimeError("boom")

        monkeypatch.setattr(engine, "handle_message", boom)
        monkeypatch.setattr(engine, "expiry_tick", boom)
        # Transport callback swallows handler errors.
        runtime._on_transport_message(topic("state"), b"{}")
        # Guarded scheduler task swallows tick errors.
        runtime._run_guarded("expiry", lambda: engine.expiry_tick())


def test_main_check_config_reads_env_and_returns_status(monkeypatch, capsys, tmp_path):
    for key in ("MQTT_HOST", "MQTT_PORT", "MQTT_USERNAME", "MQTT_PASSWORD", "DATABASE_URL", "MQTT_CA_PATH", "SITE_ID", "LOG_LEVEL", "MQTT_ALLOW_PLAINTEXT"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("MQTT_HOST", "127.0.0.1")
    monkeypatch.setenv("MQTT_PORT", "1883")
    monkeypatch.setenv("MQTT_USERNAME", "bridge-h0")
    monkeypatch.setenv("MQTT_PASSWORD", "cli-secret-pw")
    monkeypatch.setenv("DATABASE_URL", "postgresql://postgres@127.0.0.1:55432/postgres")
    monkeypatch.setenv("MQTT_ALLOW_PLAINTEXT", "true")
    monkeypatch.setenv("LOG_LEVEL", "CRITICAL")
    monkeypatch.setenv("SITE_ID", SITE_ID)

    assert main(["--check-config"]) == 0
    captured = capsys.readouterr()
    assert "cli-secret-pw" not in captured.out + captured.err
    assert "postgresql://" not in captured.out + captured.err

    monkeypatch.delenv("MQTT_PASSWORD")
    assert main(["--check-config"]) == 2
    captured = capsys.readouterr()
    assert "MQTT_PASSWORD" in captured.err
