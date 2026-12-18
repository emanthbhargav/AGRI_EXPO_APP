"""Inbound ``cmd`` handler: JSON parse -> engine -> publish acks + events."""

import time

try:
    import ujson as json
except ImportError:
    import json


class CommandService:
    def __init__(self, engine, mqtt, telemetry_service=None):
        self.engine = engine
        self.mqtt = mqtt
        self.telemetry = telemetry_service

    def on_message(self, payload):
        try:
            if isinstance(payload, bytes):
                payload = payload.decode("utf-8")
            command = json.loads(payload)
        except Exception:
            return False
        now_ms = time.ticks_ms()
        utc = self.engine.now_utc if self.engine.clock_synced else None
        self.engine.handle_command(command, now_ms, utc)
        self.flush()
        return True

    def flush(self):
        for ack in self.engine.drain_acks():
            self.mqtt.publish_json("ack", ack, retain=False, qos=1)
        if self.telemetry is not None:
            self.telemetry.publish_events()
