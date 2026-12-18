"""MQTT/TLS transport for the device contract (docs/05 section 3).

Uses umqtt.robust over ssl with certificate verification.  Plaintext fallback
is deliberately not implemented.  Known H0 gap: some ESP32 MicroPython builds
cannot verify the TLS hostname; keep chain verification and document it.
"""

import json
import ssl

try:
    from umqtt.robust import MQTTClient
except ImportError:
    from umqtt.simple import MQTTClient


class MqttService:
    def __init__(self, host, port, device_id, site_id, username, password,
                 ca_cert=None, keepalive=60):
        self.host = host
        self.port = int(port)
        self.device_id = device_id
        self.site_id = site_id
        self.username = username
        self.password = password
        self.ca_cert = ca_cert
        self.keepalive = keepalive
        self.prefix = "farmloop/v1/sites/%s/devices/%s/" % (site_id, device_id)
        self.client = None
        self.connected = False
        self.on_command = None
        self.on_config = None

    def topic(self, channel):
        return self.prefix + channel

    def _dispatch(self, topic, message):
        try:
            text = topic.decode("utf-8") if isinstance(topic, bytes) else topic
        except Exception:
            return
        if text.endswith("/cmd") and self.on_command is not None:
            self.on_command(message)
        elif text.endswith("/config") and self.on_config is not None:
            self.on_config(message)

    def connect(self):
        ssl_params = {"cert_reqs": ssl.CERT_REQUIRED}
        if self.ca_cert:
            ssl_params["cadata"] = self.ca_cert
        client = MQTTClient(
            client_id=self.device_id,
            server=self.host,
            port=self.port,
            user=self.username,
            password=self.password,
            keepalive=self.keepalive,
            ssl=True,
            ssl_params=ssl_params,
        )
        lwt = {
            "schema": 1,
            "device_id": self.device_id,
            "online": False,
            "reason": "lwt",
        }
        client.set_last_will(
            self.topic("status"),
            json.dumps(lwt).encode("utf-8"),
            retain=True,
            qos=1,
        )
        client.set_callback(self._dispatch)
        client.connect(clean_session=False)
        self.client = client
        self.connected = True
        client.subscribe(self.topic("cmd"), qos=1)
        client.subscribe(self.topic("config"), qos=1)
        return True

    def disconnect(self):
        if self.client is not None:
            try:
                self.client.disconnect()
            except Exception:
                pass
        self.connected = False
        self.client = None

    def check_msg(self):
        if not self.connected or self.client is None:
            return False
        try:
            self.client.check_msg()
            return True
        except Exception:
            self.connected = False
            return False

    def publish_json(self, channel, payload, retain=False, qos=1):
        if not self.connected or self.client is None:
            return False
        try:
            data = json.dumps(payload).encode("utf-8")
            self.client.publish(self.topic(channel), data, retain=retain, qos=qos)
            return True
        except Exception:
            self.connected = False
            return False
