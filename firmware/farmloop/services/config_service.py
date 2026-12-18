"""Inbound ``config`` handler: validate/apply atomically, publish config_ack."""

try:
    import ujson as json
except ImportError:
    import json


class ConfigService:
    def __init__(self, engine, mqtt, telemetry_service=None):
        self.engine = engine
        self.mqtt = mqtt
        self.telemetry = telemetry_service

    def on_message(self, payload):
        try:
            if isinstance(payload, bytes):
                payload = payload.decode("utf-8")
            config_payload = json.loads(payload)
        except Exception:
            # Malformed JSON: report CONFIG_INVALID with no attempted version.
            config_payload = None
        ack = self.engine.apply_config(config_payload)
        self.mqtt.publish_json("config_ack", ack, retain=False, qos=1)
        if self.telemetry is not None:
            self.telemetry.publish_events()
            if ack.get("status") == "applied":
                # Immediate retained state on config apply (docs/05 3.4).
                now_ms = self.engine.now_ms
                self.telemetry.publish_state_if_due(now_ms, force_retain=True)
        return ack
