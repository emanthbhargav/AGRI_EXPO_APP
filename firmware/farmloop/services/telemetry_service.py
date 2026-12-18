"""Telemetry scheduler: state snapshots (QoS0 periodic, QoS1 retained),
events, online status.  Uses the pure payload builders in ``domain.telemetry``.
"""

import time

from ..domain import telemetry
from ..domain.constants import FW_VERSION
from ..domain.timeutil import format_iso_utc


class TelemetryService:
    def __init__(self, engine, mqtt, device_id, fw=FW_VERSION, source="device"):
        self.engine = engine
        self.mqtt = mqtt
        self.device_id = device_id
        self.fw = fw
        self.source = source
        self.last_publish_ms = None
        self.last_retain_ms = None

    def _ts(self):
        if self.engine.clock_synced and self.engine.now_utc is not None:
            return format_iso_utc(self.engine.now_utc)
        return None

    def publish_status_online(self):
        payload = telemetry.build_status(
            self.device_id, True, self.source, self.fw, self._ts()
        )
        return self.mqtt.publish_json("status", payload, retain=True, qos=1)

    def publish_status_offline(self, reason="shutdown"):
        payload = {
            "schema": 1,
            "device_id": self.device_id,
            "online": False,
            "source": self.source,
            "fw": self.fw,
            "ts_utc": self._ts(),
            "reason": reason,
        }
        return self.mqtt.publish_json("status", payload, retain=True, qos=1)

    def publish_events(self):
        events = self.engine.drain_events()
        sent = 0
        for index, event in enumerate(events):
            if self.mqtt.publish_json("events", event, retain=False, qos=1):
                sent += 1
            else:
                # Keep ordering: stop trying until reconnected; this and all
                # remaining events stay queued for the next cycle.
                self.engine.event_queue = events[index:] + self.engine.event_queue
                break
        return sent

    def publish_state_if_due(self, now_ms, rssi_dbm=None, force_retain=False):
        sampling = self.engine.config["sampling"]
        publish_ms = int(sampling["state_publish_s"]) * 1000
        retain_ms = int(sampling["state_retain_s"]) * 1000
        dirty = self.engine.state_dirty
        due = (
            self.last_publish_ms is None
            or time.ticks_diff(now_ms, self.last_publish_ms) >= publish_ms
        )
        if not due and not dirty and not force_retain:
            return False
        snapshot = self.engine.snapshot(now_ms)
        snapshot["wifi"] = {"rssi_dbm": rssi_dbm}
        dirty = self.engine.consume_state_dirty()
        retain = bool(
            dirty
            or force_retain
            or self.last_retain_ms is None
            or time.ticks_diff(now_ms, self.last_retain_ms) >= retain_ms
        )
        ok = self.mqtt.publish_json(
            "state", snapshot, retain=retain, qos=1 if retain else 0
        )
        if ok:
            self.last_publish_ms = now_ms
            if retain:
                self.last_retain_ms = now_ms
        return ok
